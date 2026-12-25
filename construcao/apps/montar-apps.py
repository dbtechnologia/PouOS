#!/usr/bin/env python3
"""pouOS : instala PixelLab, Directeur e Sinusoïdale numa árvore (DEST) e gera os manifestos do pkg.

Uso: montar-apps.py DEST MANIFESTOS PACKAGESITE.yaml SINUS_BUILD_DIR [PYVER=312]

  DEST               árvore de destino (a raiz do sistema; os arquivos vão para DEST/usr/local)
  MANIFESTOS         pasta onde gravar pixellab.json, directeur.json, sinusoidale.json (formato +MANIFEST)
  PACKAGESITE.yaml   índice do repositório (para gravar versão/origem exatas das dependências)
  SINUS_BUILD_DIR    pasta de compilação do Sinusoïdale já feita (cmake --build) para a arquitetura-alvo

Os programas Python não dependem de arquitetura (i386, amd64, ...). O Sinusoïdale é compilado
para a arquitetura da imagem (veja compilar-sinusoidale.sh).
"""
import hashlib, json, os, shutil, subprocess, sys, tarfile, tempfile

dest, mandir, site_yaml, sinus_build = sys.argv[1:5]
pyver = sys.argv[5] if len(sys.argv) > 5 else "312"
pydot = f"{pyver[0]}.{pyver[1:]}"
AQUI = os.path.dirname(os.path.abspath(__file__))
FONTES = os.path.join(AQUI, "fontes")
ABI = os.environ.get("POU_ABI", "FreeBSD:15:amd64")

site = {}
for linha in open(site_yaml):
    p = json.loads(linha)
    site[p["name"]] = p


def dep(nome):
    n = nome.replace("PY", f"py{pyver}")
    if n not in site:
        sys.exit(f"dependência ausente no repositório: {n}")
    return n, {"origin": site[n]["origin"], "version": site[n]["version"]}


def sh(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def extrair(tarball, para):
    with tarfile.open(tarball) as t:
        t.extractall(para, filter="data")
    return para


def arvore_para_manifesto(raiz, prefixo="/usr/local"):
    """(arquivos {caminho: sha256}, diretórios) de uma árvore instalada em raiz/usr/local."""
    arquivos, dirs = {}, {}
    base = os.path.join(raiz, prefixo.lstrip("/"))
    flat = 0
    for r, ds, fs in os.walk(base):
        for d in ds:
            dirs["/" + os.path.relpath(os.path.join(r, d), raiz)] = {"uname": "root", "gname": "wheel", "perm": "0755"}
        for f in fs:
            p = os.path.join(r, f)
            rel = "/" + os.path.relpath(p, raiz)
            if os.path.islink(p):
                arquivos[rel] = "-"
                continue
            h = hashlib.sha256(open(p, "rb").read()).hexdigest()
            arquivos[rel] = h
            flat += os.path.getsize(p)
    # só os diretórios próprios do programa (os comuns, como /usr/local/bin, pertencem ao sistema)
    return arquivos, flat


def manifesto(nome, versao, origem, comentario, desc, www, licenca, categorias, deps, arvore):
    arquivos, flat = arvore_para_manifesto(arvore)
    proprios = {}
    for c in arquivos:
        partes = c.split("/")
        # pastas específicas do app: .../share/<nome>, .../share/doc/<nome>
        for i in range(4, len(partes)):
            d = "/".join(partes[:i])
            if partes[i - 1] in (nome, "pixellab", "directeur", "sinusoidale") and d.startswith("/usr/local/share"):
                proprios[d] = {"uname": "root", "gname": "wheel", "perm": "0755"}
    m = {
        "name": nome, "origin": origem, "version": versao, "comment": comentario, "desc": desc,
        "maintainer": f"{nome}@localhost", "www": www, "abi": ABI, "arch": ABI, "prefix": "/usr/local",
        "flatsize": flat, "licenselogic": "single", "licenses": [licenca], "categories": categorias,
        "deps": dict(deps), "files": {c: {"sum": h, "uname": "root", "gname": "wheel", "perm": "0755" if "/bin/" in c else "0644"} for c, h in arquivos.items()},
        "directories": proprios,
    }
    os.makedirs(mandir, exist_ok=True)
    json.dump(m, open(os.path.join(mandir, nome + ".json"), "w"), ensure_ascii=False, indent=1)
    return arquivos


work = tempfile.mkdtemp(prefix="pou-apps-")
os.makedirs(dest, exist_ok=True)
saidas = {}

# ------------------------------------------------------------------ PixelLab
src = extrair(os.path.join(FONTES, "pixellab-1.0.0-fonte.tar.gz"), os.path.join(work, "pl"))
raiz = os.path.join(src, "pixellab-1.0.0")
st = os.path.join(work, "st-pixellab")
sh("sh", os.path.join(raiz, "scripts/stage.sh"), st, "/usr/local")
saidas["pixellab"] = (st, manifesto(
    "pixellab", "1.0.0", "graphics/pixellab",
    "Editor de imagens, revelador de fotos, quadro infinito e criador de imagens",
    "PixelLab: edição em camadas, revelação não destrutiva de fotos, quadro infinito e criação de imagens "
    "a partir de texto. Ferramentas inteligentes locais, sem internet.",
    "https://example.invalid/pixellab", "GPLv3", ["graphics"],
    [dep(n) for n in (f"PY-qt5-pyqt", "PY-numpy", "PY-pillow", "desktop-file-utils", "shared-mime-info", f"python{pyver}")], st))

# ------------------------------------------------------------------ Directeur
src = extrair(os.path.join(FONTES, "directeur-0.5.0.tar.gz"), os.path.join(work, "di"))
raiz = os.path.join(src, "directeur")
st = os.path.join(work, "st-directeur")
sh("make", "-C", raiz, "install", f"DESTDIR={st}", "PREFIX=/usr/local")
lan = os.path.join(st, "usr/local/bin/directeur")
txt = open(lan).read().replace("${DIRECTEUR_PYTHON:-python3}", "${DIRECTEUR_PYTHON:-python%s}" % pydot)
open(lan, "w").write(txt)
saidas["directeur"] = (st, manifesto(
    "directeur", "0.5.0", "multimedia/directeur", "Editor de vídeo não linear, livre e leve",
    "Directeur: editor de vídeo com linha do tempo, cortes, transições, títulos e exportação.",
    "https://example.invalid/directeur", "GPLv3", ["multimedia"],
    [dep(n) for n in ("PY-qt5-pyqt", "PY-numpy", "qt5-multimedia", "ffmpeg", "gstreamer1-plugins-good",
                      "gstreamer1-plugins-bad", "gstreamer1-libav", "shared-mime-info", "desktop-file-utils", f"python{pyver}")], st))

# ------------------------------------------------------------------ Sinusoïdale
st = os.path.join(work, "st-sinusoidale")
sh("cmake", "--install", sinus_build, "--prefix", "/usr/local", env=dict(os.environ, DESTDIR=st))
exe = os.path.join(st, "usr/local/bin/sinusoidale")
sh("llvm-strip", exe)
saidas["sinusoidale"] = (st, manifesto(
    "sinusoidale", "1.2.1", "audio/sinusoidale", "Estação de trabalho de áudio digital (DAW)",
    "Sinusoïdale: gravação multipista, MIDI, mixer, efeitos, instrumentos internos e plugins LADSPA/LV2.",
    "https://example.invalid/sinusoidale", "MIT", ["audio"],
    [dep(n) for n in ("sdl2", "lilv", "dejavu", "libglvnd")], st))

# ------------------------------------------------------------------ pré-compilação Python (3.12 gera o mesmo formato do FreeBSD)
for nome in ("pixellab", "directeur"):
    pasta = os.path.join(saidas[nome][0], "usr/local/share", nome)
    py = shutil.which(f"python{pydot}") or sys.executable
    sh(py, "-m", "compileall", "-q", "-j", "2", "--invalidation-mode", "unchecked-hash", pasta)

# recalcula os manifestos (inclui os .pyc)
for nome, (st, _) in saidas.items():
    m = json.load(open(os.path.join(mandir, nome + ".json")))
    arquivos, flat = arvore_para_manifesto(st)
    m["flatsize"] = flat
    m["files"] = {c: {"sum": h, "uname": "root", "gname": "wheel", "perm": "0755" if "/bin/" in c else "0644"} for c, h in arquivos.items()}
    json.dump(m, open(os.path.join(mandir, nome + ".json"), "w"), ensure_ascii=False, indent=1)
    sh("cp", "-a", st + "/.", dest)

print("ok:", ", ".join(f"{n} ({len(json.load(open(os.path.join(mandir, n + '.json')))['files'])} arquivos)" for n in saidas))
shutil.rmtree(work)
