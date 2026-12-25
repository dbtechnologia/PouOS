#!/usr/bin/env python3
"""Gera o pacote juntar-pouos.zip a partir das partes reais.
   uso: gerer_juntar.py DIR_PARTES SAIDA_DIR ISO_SHA256 ISO_BYTES"""
import hashlib, os, re, sys, zipfile
dir_partes, saida, iso_sha, iso_bytes = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
ici = os.path.dirname(os.path.abspath(__file__))
if os.path.isfile(dir_partes):   # manifeste déjà calculé (parties envoyées par lots puis effacées)
    lignes = [l.strip() for l in open(dir_partes) if l.strip()]
    partes = [l.split("|")[1] for l in lignes]
else:
    partes = sorted(f for f in os.listdir(dir_partes) if re.fullmatch(r"pouos-1\.0-universal\.part\d+\.tar\.xz", f))
    lignes = []
assert partes, "aucune partie trouvée"
for f in (partes if not lignes else []):
    h = hashlib.sha256()
    with open(os.path.join(dir_partes, f), "rb") as fh:
        for bloc in iter(lambda: fh.read(1 << 22), b""):
            h.update(bloc)
    n = re.search(r"part(\d+)", f).group(1)
    lignes.append("%s|%s|%d|%s" % (n, f, os.path.getsize(os.path.join(dir_partes, f)), h.hexdigest()))
man = "\n".join(lignes)
def rempl(t):
    return (t.replace("@@TOTAL@@", str(len(partes))).replace("@@ISO_SHA@@", iso_sha)
             .replace("@@ISO_BYTES@@", str(iso_bytes)).replace("@@MANIFESTE@@", man)
             .replace("@@ISO_GB@@", ("%.1f" % (iso_bytes / 1e9)).replace(".", ",")).replace("@@LIVRE_GB@@", str(int(iso_bytes / 1e9) + 3)))
os.makedirs(saida, exist_ok=True)
sh = rempl(open(f"{ici}/Juntar-pouOS.command.modele", encoding="utf-8").read())
open(f"{saida}/Juntar-pouOS.command", "w", encoding="utf-8").write(sh); os.chmod(f"{saida}/Juntar-pouOS.command", 0o755)
open(f"{saida}/Juntar-pouOS.ps1", "w", encoding="utf-8-sig", newline="\r\n").write(rempl(open(f"{ici}/Juntar-pouOS.ps1.modele", encoding="utf-8").read()))
open(f"{saida}/Juntar-pouOS.bat", "w", encoding="utf-8", newline="\r\n").write(
    "@echo off\r\nchcp 65001 >nul\r\npowershell -NoProfile -ExecutionPolicy Bypass -File \"%~dp0Juntar-pouOS.ps1\"\r\npause\r\n")
open(f"{saida}/LEIA-ME.txt", "w", encoding="utf-8").write(rempl(open(f"{ici}/LEIA-ME.modele", encoding="utf-8").read()))
open(f"{saida}/pouos-1.0-universal.iso.sha256", "w").write(f"{iso_sha}  pouos-1.0-universal.iso\n")
with zipfile.ZipFile(f"{saida}/juntar-pouos.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for n in ("Juntar-pouOS.command", "Juntar-pouOS.bat", "Juntar-pouOS.ps1", "LEIA-ME.txt"):
        zi = zipfile.ZipInfo.from_file(f"{saida}/{n}", n)
        zi.create_system = 3
        zi.external_attr = (0o100644 << 16)
        if n.endswith(".command"): zi.external_attr = (0o100755 << 16)
        z.writestr(zi, open(f"{saida}/{n}", "rb").read(), zipfile.ZIP_DEFLATED)
print("partes:", len(partes), "zip:", os.path.getsize(f"{saida}/juntar-pouos.zip"), "bytes")
