#!/usr/bin/env python3
"""Construit le catalogue hors ligne de la Boutique pouOS à partir de packagesite.yaml.
Sortie : catalogue.tsv.gz  (nom, version, description, catégories, site, taille Mo)
Usage : catalogue.py packagesite.yaml sortie.tsv.gz [descriptions.tsv.gz]
"""
import gzip, json, re, sys

EXCLURE_NOM = re.compile(r"^(lib(?!reoffice|virt|rewolf)|py3\d*-|p5-|rubygem-|php\d*-|node\d*-|npm-|ocaml-|go-|rust-|linux-.*-lib|gstreamer1-plugins-|xorg-|xf86-|font-|compat\d)|-(devel|docs?|nls|static|dev|lib|libs|data|common)$")
EXCLURE_CAT = {"devel", "dns", "ports-mgmt", "base"}
n = 0
# descriptions détaillées (fiche d'une application) : fichier séparé, lu seulement à l'ouverture d'une fiche
sortie_desc = sys.argv[3] if len(sys.argv) > 3 else None
desc = gzip.open(sortie_desc, "wt", encoding="utf-8", compresslevel=9) if sortie_desc else None
with gzip.open(sys.argv[2], "wt", encoding="utf-8", compresslevel=9) as out:
    for l in open(sys.argv[1], encoding="utf-8"):
        try:
            p = json.loads(l)
        except ValueError:
            continue
        nom = p["name"]
        cats = p.get("categories", [])
        if EXCLURE_NOM.search(nom) or (cats and set(cats) <= EXCLURE_CAT and not re.search(r"(code|editor|studio|git|cmake|clang|python3?$)", nom)):
            continue
        d = re.sub(r"[\t\n]", " ", p.get("comment", ""))[:120]
        out.write("%s\t%s\t%s\t%s\t%s\t%d\n" % (nom, p["version"].split(",")[0], d, " ".join(cats), p.get("www", ""), p.get("flatsize", 0) // (1 << 20)))
        n += 1
        if desc:
            long = re.sub(r"\s*\n\s*", " ", p.get("desc", "")).strip()
            long = re.split(r"\s*WWW:\s", long)[0][:1200]
            desc.write("%s\t%s\t%s\n" % (nom, ",".join(p.get("licenses", [])[:3]), long.replace("\t", " ")))
if desc:
    desc.close()
print(n, "entrées")
