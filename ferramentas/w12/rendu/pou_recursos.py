"""pouOS — fiches explicatives des cinq recettes (Gouverneur, Canivete, Eau, Flacon, Crossfade).

Partagé par « À propos de ce pouOS » et par Réglages : même présentation, même importance pour chacune.
Textes : /usr/local/share/pou/recursos.json (9 langues).
"""
import json
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

import os
CHEMIN = os.environ.get("POU_RECURSOS", "/usr/local/share/pou/recursos.json")
COULEURS = {"gouverneur": "#E65100", "canivete": "#C21F2E", "eau": "#0A66C2", "flacon": "#00897B", "crossfade": "#5E35B1"}
ORDRE = ["gouverneur", "canivete", "eau", "flacon", "crossfade"]


def charger():
    try:
        return json.load(open(CHEMIN, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def icone(cle, taille=64):
    ic = QIcon("/usr/local/share/icons/hicolor/scalable/apps/pou-%s.svg" % cle)
    l = QLabel(); l.setPixmap(ic.pixmap(QSize(taille, taille))); l.setFixedSize(taille, taille)
    return l


def _titre(texte, couleur):
    l = QLabel("<span style='color:%s;font-size:12px;font-weight:700;letter-spacing:1px'>%s</span>" % (couleur, texte.upper()))
    l.setContentsMargins(0, 8, 0, 0)
    return l


def fiche(cle, lng, actuel="", bouton=None, statut=None):
    """Retourne un QFrame : en-tête, résumé, fonctions, résultats, mode d'emploi, limite (+ état en direct)."""
    d = charger()
    if not d or cle not in d["recursos"]:
        return QLabel("—")
    r = d["recursos"][cle]; e = d["etiquetas"]
    g = lng if lng in r["resume"] else "en"
    c = COULEURS[cle]
    f = QFrame(); f.setObjectName("fiche")
    f.setStyleSheet("QFrame#fiche { border: 1px solid rgba(128,128,128,0.35); border-left: 5px solid %s; border-radius: 12px; "
                    "background: rgba(128,128,128,0.06); }" % c)
    h = QHBoxLayout(f); h.setContentsMargins(16, 14, 16, 14); h.setSpacing(16)
    h.addWidget(icone(cle, 72), 0, Qt.AlignmentFlag.AlignTop)
    v = QVBoxLayout(); v.setSpacing(4)
    ligne = QHBoxLayout()
    t = QLabel("<b style='font-size:20px'>%s</b>" % r["nome"][g]); ligne.addWidget(t)
    if statut:
        s = QLabel(statut); s.setStyleSheet("color:white;background:#34C759;border-radius:8px;padding:1px 9px;font-size:11px;font-weight:600")
        ligne.addWidget(s)
    ligne.addStretch(1)
    if bouton:
        b = QPushButton(bouton[0]); b.setObjectName("principal"); b.clicked.connect(bouton[1]); ligne.addWidget(b)
    v.addLayout(ligne)
    resume = QLabel(r["resume"][g]); resume.setWordWrap(True); resume.setStyleSheet("font-size:13px"); v.addWidget(resume)
    if actuel:
        a = QLabel("<b>%s :</b> %s" % (e["agora"][g], actuel)); a.setWordWrap(True)
        a.setStyleSheet("color:%s;background:rgba(128,128,128,0.10);border-radius:8px;padding:6px 10px" % c)
        a.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); v.addWidget(a)
    v.addWidget(_titre(e["faz"][g], c))
    for x in r["faz"][g]:
        li = QLabel("•  " + x); li.setWordWrap(True); li.setContentsMargins(8, 0, 0, 0); v.addWidget(li)
    v.addWidget(_titre(e["res"][g], c))
    for x in r["res"][g]:
        li = QLabel("✓  " + x); li.setWordWrap(True); li.setContentsMargins(8, 0, 0, 0); v.addWidget(li)
    v.addWidget(_titre(e["como"][g], c))
    co = QLabel(r["como"][g]); co.setWordWrap(True); co.setContentsMargins(8, 0, 0, 0); v.addWidget(co)
    lm = QLabel("<i><b>%s :</b> %s</i>" % (e["lim"][g], r["lim"][g])); lm.setWordWrap(True)
    lm.setStyleSheet("color:gray;margin-top:8px"); v.addWidget(lm)
    h.addLayout(v, 1)
    return f
