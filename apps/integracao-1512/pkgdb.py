#!/usr/bin/env python3
"""pkgdb.py EDITION DB_LOCAL — atualiza o banco do pkg (cópia local do local.sqlite) para PixelLab 2.0.0,
Directeur 0.6.0 e Sinusoïdale 1.4.0, e registra os pacotes novos usados por eles (frei0r, swhplugins, swh-lv2 e,
no 64 bits, py312-onnxruntime com py312-flatbuffers e py312-protobuf)."""
import glob, hashlib, json, os, sqlite3, subprocess, sys, time

ed, db = sys.argv[1], sys.argv[2]
S = "/home/claude/apps1512/stage"
APPS = {
    "pixellab": ("2.0.0", S + "/pixellab",
                 "Editor de imagens, revelador de fotos, quadro infinito e criador de imagens",
                 "PixelLab 2.0: edição em camadas, revelação não destrutiva de fotos, quadro infinito, criação de imagens "
                 "a partir de texto e ferramentas de IA locais (remover fundo, textos e objetos, super resolução), sem internet."),
    "directeur": ("0.6.0", S + "/directeur", "Editor de vídeo não linear do pouOS",
                  "Directeur 0.6: linha do tempo magnética, trilhas ilimitadas, efeitos e transições, plugins frei0r, "
                  "LADSPA e LV2, títulos, keyframes, chroma key, máscaras, escopos e prévia em segundo plano."),
    "sinusoidale": ("1.4.0", S + "/sinus-" + ed, "Estação de trabalho de áudio digital (DAW)",
                    "Sinusoïdale 1.4: gravação multipista de áudio e MIDI, piano roll, partitura, mixer com automação, "
                    "instrumentos internos e plugins LADSPA, LV2, CLAP e VST3."),
}
IA = S + "/ia"


def arvore(raiz):
    out, flat = {}, 0
    for r, ds, fs in os.walk(raiz):
        for f in fs:
            p = os.path.join(r, f)
            out["/" + os.path.relpath(p, raiz)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
            flat += os.path.getsize(p)
    return out, flat


c = sqlite3.connect(db)
agora = int(os.environ.get("POU_TEMPS", "1797300000"))
for nome, (ver, raiz, com, desc) in APPS.items():
    pid = c.execute("select id from packages where name=?", (nome,)).fetchone()[0]
    arqs, flat = arvore(raiz)
    if nome == "pixellab":                       # modelos de IA (pacote pixellab-ia) fazem parte da instalação
        a2, f2 = arvore(IA); arqs.update(a2); flat += f2
    c.execute("update packages set version=?, comment=?, desc=?, flatsize=?, time=? where id=?",
              (ver, com, desc, flat, agora, pid))
    c.execute("delete from files where package_id=?", (pid,))
    for p, h in arqs.items():
        c.execute("insert or replace into files(path,sha256,package_id) values(?,?,?)", (p, h, pid))
    print(ed, nome, ver, len(arqs), "arquivos")

pk = {"amd64": "/home/claude/sysr/pk-ort", "i386": "/home/claude/sysr/pk-ext386"}[ed]
for f in sorted(glob.glob(pk + "/*.pkg")):
    m = json.loads(subprocess.run(["bsdtar", "-xOf", f, "+MANIFEST"], capture_output=True, text=True).stdout)
    if c.execute("select 1 from packages where name=?", (m["name"],)).fetchone():
        print(ed, m["name"], "já registrado"); continue
    cur = c.execute("insert into packages(origin,name,version,comment,desc,arch,maintainer,www,prefix,flatsize,automatic,"
                    "locked,licenselogic,time,vital) values(?,?,?,?,?,?,?,?,?,?,1,0,?,?,0)",
                    (m["origin"], m["name"], m["version"], m["comment"], m.get("desc", ""), m["arch"], m["maintainer"],
                     m.get("www", ""), m.get("prefix", "/usr/local"), m.get("flatsize", 0),
                     {"single": 1, "or": 124, "and": 38}.get(m.get("licenselogic", "single"), 1), agora))
    pid = cur.lastrowid
    for p, h in (m.get("files") or {}).items():
        c.execute("insert or ignore into files(path,sha256,package_id) values(?,?,?)",
                  (p, h.get("sum") if isinstance(h, dict) else h, pid))
    for d in (m.get("deps") or {}):
        c.execute("insert or ignore into deps(origin,name,version,package_id) values(?,?,?,?)",
                  (m["deps"][d]["origin"], d, m["deps"][d]["version"], pid))
    print(ed, m["name"], m["version"], "registrado")
c.commit()
c.close()
