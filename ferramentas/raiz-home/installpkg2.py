"""installpkg2.py ISO EDITION PKG... — comme /tmp/installpkg.py, avec filtre (docs, en-têtes, langues hors des 9
langues de pouOS) et une seule ouverture de l'ISO par fichier posé via isoedit.poser."""
import sys, os, subprocess, tempfile, importlib.machinery, re, time
g = importlib.machinery.SourceFileLoader("ie", "/home/claude/pou-build/tools/isoedit.py").load_module()
iso, ed = sys.argv[1], sys.argv[2]
GARDER = {"C", "fr", "pt_BR", "pt", "es", "it", "de", "pl", "ja", "en", "en_GB", "en_US"}
EXCL = [r"^/usr/local/include/", r"^/usr/local/share/(doc|gtk-doc|man|vala|gir-1\.0|devhelp|installed-tests|examples)/",
        r"^/usr/local/man/", r"^/usr/local/libdata/pkgconfig/", r"\.a$", r"^/usr/local/lib/cmake/"]


def exclu(ch):
    if any(re.search(e, ch) for e in EXCL):
        return True
    m = re.match(r"^/usr/local/share/(locale|help)/([^/]+)/", ch)
    if m and m.group(2).split("@")[0] not in GARDER:
        return True
    return False


n = sauts = 0
t0 = time.time()
for pkg in sys.argv[3:]:
    tmp = tempfile.mkdtemp(dir="/home/claude/tmpx")
    subprocess.run(["bsdtar", "-xpf", pkg, "-C", tmp], check=True)
    liens = []
    for rac, ds, fs in os.walk(tmp):
        for nm in sorted(fs):
            local = os.path.join(rac, nm); chemin = "/" + os.path.relpath(local, tmp)
            if nm.startswith("+") and rac == tmp:
                continue
            if exclu(chemin):
                sauts += 1; continue
            if os.path.islink(local):
                liens.append((chemin, os.readlink(local)))
            else:
                g.poser(iso, ed, chemin, local, os.lstat(local).st_mode & 0o7777); n += 1
    for chemin, cible in liens:
        if re.match(r"^/usr/local/lib/[^/]+\.so$", chemin):
            continue   # lien de développement (libX.so -> libX.so.N) : inutile à l'exécution
        absolu = cible if cible.startswith("/") else os.path.normpath(os.path.join(os.path.dirname(chemin), cible))
        local = os.path.join(tmp, absolu.lstrip("/"))
        if chemin.startswith("/usr/local/bin/") and os.path.isfile(local):
            w = os.path.join(tmp, "wrap"); open(w, "w").write('#!/bin/sh\nexec "%s" "$@"\n' % absolu)
            g.poser(iso, ed, chemin, w, 0o755)
        elif os.path.isfile(local):
            g.poser(iso, ed, chemin, local, os.stat(local).st_mode & 0o7777)
        elif os.path.isdir(local):
            pass   # lien vers un répertoire (rare) : ignoré
        else:
            print("LIEN NON RÉSOLU", chemin, cible)
        n += 1
    subprocess.run(["rm", "-rf", tmp])
    print("PAQUET OK", ed, os.path.basename(pkg), n, "fichiers", sauts, "exclus", int(time.time() - t0), "s", flush=True)
