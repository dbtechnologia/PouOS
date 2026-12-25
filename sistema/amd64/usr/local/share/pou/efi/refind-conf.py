#!/usr/bin/env python3
"""Génère les configurations du menu graphique pouOS (rEFInd), une par langue.

Usage : refind-conf.py refind_x64.efi dossier_EFI {live|installe} [langue_par_defaut]

Produit dans dossier_EFI :
  BOOT/BOOTX64.EFI + BOOT/refind.conf       menu dans la langue par défaut
  pouOS/lang/<langue>/refind_x64.efi + refind.conf   une copie par langue
Les textes internes de rEFInd (éteindre, redémarrer, compte à rebours…) sont
traduits en modifiant les chaînes UTF-16 du binaire (jamais plus longues que
l'original). L'icône « Langue » lance la copie de la langue choisie : tout le
menu change immédiatement. Le choix est transmis au chargeur FreeBSD
(pou.lang=…), qui le transmet au système.
"""
import sys

import os
BINAIRE, EFI, CIBLE = sys.argv[1], sys.argv[2], sys.argv[3]
DEFAUT = sys.argv[4] if len(sys.argv) > 4 else "fr"
LIVE = CIBLE == "live"
CHARGEUR = r"\EFI\pouOS\loader.efi"
CHARGEUR_TEXTE = r"\EFI\pouOS\loader-texte.efi"   # chargeur d'origine, bavard : modes texte / vidéo sans échec

LANGUES = ["fr", "ptbr", "pt", "es", "it", "de", "pl", "ja", "en"]
NOMS = {"fr": "Francais", "ptbr": "Portugues (Brasil)", "pt": "Portugues (Portugal)",
        "es": "Espanol", "it": "Italiano", "de": "Deutsch", "pl": "Polski",
        "ja": "Nihongo", "en": "English"}
T = {
 "fr": ("Demarrer pouOS Live", "Demarrer pouOS", "Installer pouOS sur ce PC", "Video sans echec",
        "Mode texte - diagnostic", "Nettoyer caches et temporaires", "Langue : Francais", "Menu texte avance"),
 "ptbr": ("Iniciar pouOS Live", "Iniciar pouOS", "Instalar pouOS neste PC", "Video seguro",
        "Modo texto - diagnostico", "Limpar caches e temporarios", "Idioma: Portugues (Brasil)", "Menu de texto avancado"),
 "pt": ("Iniciar pouOS Live", "Iniciar pouOS", "Instalar pouOS neste PC", "Video seguro",
        "Modo de texto - diagnostico", "Limpar caches e temporarios", "Idioma: Portugues (Portugal)", "Menu de texto avancado"),
 "es": ("Iniciar pouOS Live", "Iniciar pouOS", "Instalar pouOS en este PC", "Video seguro",
        "Modo texto - diagnostico", "Limpiar caches y temporales", "Idioma: Espanol", "Menu de texto avanzado"),
 "it": ("Avvia pouOS Live", "Avvia pouOS", "Installa pouOS su questo PC", "Video sicuro",
        "Modalita testo - diagnostica", "Pulisci cache e temporanei", "Lingua: Italiano", "Menu testuale avanzato"),
 "de": ("pouOS Live starten", "pouOS starten", "pouOS auf diesem PC installieren", "Sicherer Videomodus",
        "Textmodus - Diagnose", "Caches und Temporaeres leeren", "Sprache: Deutsch", "Erweitertes Textmenue"),
 "pl": ("Uruchom pouOS Live", "Uruchom pouOS", "Zainstaluj pouOS na tym PC", "Bezpieczny tryb wideo",
        "Tryb tekstowy - diagnostyka", "Wyczysc pamiec podreczna", "Jezyk: Polski", "Zaawansowane menu tekstowe"),
 "ja": ("pouOS Live o kidou", "pouOS o kidou", "pouOS o insutoru", "Anzen bideo modo",
        "Tekisuto modo - shindan", "Kyasshu o sakujo", "Gengo: Nihongo", "Tekisuto menyu"),
 "en": ("Start pouOS Live", "Start pouOS", "Install pouOS on this PC", "Safe video mode",
        "Text mode - diagnostics", "Clear caches and temp files", "Language: English", "Advanced text menu"),
}

# (Éteindre, Redémarrer, Réglages firmware, « Démarrage auto », Retour)
OUTILS = {
 "fr": ("Eteindre", "Redemarrer", "Reglages du firmware (UEFI)", "Demarrage", "Retour au menu"),
 "ptbr": ("Desligar", "Reiniciar", "Configuracao do firmware", "Iniciando", "Voltar ao menu"),
 "pt": ("Desligar", "Reiniciar", "Configuracao do firmware", "A iniciar", "Voltar ao menu"),
 "es": ("Apagar", "Reiniciar", "Configuracion del firmware", "Inicio", "Volver al menu"),
 "it": ("Spegni", "Riavvia", "Impostazioni firmware", "Avvio", "Torna al menu"),
 "de": ("Ausschalten", "Neustart", "Firmware-Einstellungen", "Start", "Zurueck"),
 "pl": ("Wylacz", "Restartuj", "Ustawienia firmware", "Start", "Powrot do menu"),
 "ja": ("Shattodaun", "Saikidou", "Faamuuea settei", "Kidou", "Menyu ni modoru"),
 "en": ("Shut down", "Restart", "Firmware settings", "Starting", "Back to menu"),
}
ORIGINAUX = ("Shut Down Computer", "Reboot Computer", "Reboot to Computer Setup Utility",
             "Automatic boot", "Return to Main Menu")
ORIG = open(BINAIRE, "rb").read()


def remplace(b, ancien, nouveau):
    a = ancien.encode("utf-16-le")
    n = nouveau.encode("utf-16-le")
    assert len(n) <= len(a), (ancien, nouveau)
    n = n + b"\0" * (len(a) - len(n))
    assert a in b, ancien
    return b.replace(a, n)


def binaire(l):
    b = ORIG
    # « Boot <titre> from <volume> » -> « <titre> »
    b = remplace(b, "Boot %s from %s", "%s")
    for a, n in zip(ORIGINAUX, OUTILS[l]):
        b = remplace(b, a, n)
    return b


ENTETE = r"""# pouOS - menu de demarrage graphique (rEFInd). Fichier genere par
# tools/refind-conf.py : ne pas modifier a la main.
timeout 5
use_graphics_for windows,osx,linux,grub,elilo
enable_mouse
mouse_size 20
mouse_speed 6
resolution 1280 720
banner \EFI\pouOS\theme\@L@\fond.png
banner_scale fillscreen
selection_big \EFI\pouOS\theme\@L@\selection_big.png
selection_small \EFI\pouOS\theme\@L@\selection_small.png
big_icon_size 128
small_icon_size 96
hideui singleuser,hints,badges,hwtest,editor,label
showtools shutdown,reboot,firmware
scanfor manual
icons_dir \EFI\pouOS\theme\@L@

default_selection 1
"""


# Support d'installation : entrée « pouOS installé » (le chargeur du support le cherche ; s'il ne le voit pas, le noyau du
# support le trouve et bascule dessus : rc.d/pou_installe). Système installé : le support d'installation branché (clé,
# carte, DVD) est trouvé par l'analyse automatique (\EFI\pouOSmedia\pou-media.efi + son icône), donc affiché seulement s'il est là.
TINSTALLE = {"fr": "pouOS installe", "ptbr": "pouOS instalado", "pt": "pouOS instalado", "es": "pouOS instalado",
             "it": "pouOS installato", "de": "Installiertes pouOS", "pl": "Zainstalowany pouOS",
             "ja": "Insutoru-zumi pouOS", "en": "Installed pouOS"}


def entree(titre, icone, options, extra="", chargeur=None):
    return (f'menuentry "{titre}" {{\n    icon \\EFI\\pouOS\\theme\\{LANGUE}\\{icone}.png\n'
            f'    loader {chargeur or CHARGEUR}\n    graphics on\n    options "{options}"\n{extra}}}\n\n')


for l in LANGUES:
    LANGUE = l
    live, normal, inst, video, texte, nett, langue, avance = T[l]
    mode = "live" if LIVE else "normal"
    base = f"pou.direct=1 pou.lang.efi={l}"
    s = ENTETE.replace("@L@", l)
    if not LIVE:
        # Système installé : Windows / autres systèmes du disque apparaissent aussi
        # scan_delay 1 : laisse au firmware le temps de brancher les clés USB / lecteurs de cartes avant l'analyse
        s = s.replace("scanfor manual\n", "scanfor manual,internal,external,optical\nscan_delay 1\n"
                      "dont_scan_dirs ESP:/EFI/BOOT,ESP:/EFI/pouOS\n"
                      "dont_scan_files loader.efi,loader-texte.efi,refind_x64.efi\n")
    if LIVE:
        # 9 entrées sur une ligne (entrée « pouOS installé » en plus) : icônes un peu plus petites, sans flèche de défilement
        s = s.replace("big_icon_size 128\n", "big_icon_size 112\n")
    s += entree(live if LIVE else normal, "live" if LIVE else "normal", f"{base} pou.mode={mode}")
    if LIVE:
        s += entree(TINSTALLE[l], "installe", f"{base} pou.mode=installe")
        s += entree(inst, "installer", f"{base} pou.mode=installer")
    s += entree(video, "video", f"{base} pou.mode={mode} pou.video=safe boot_mute=NO", chargeur=CHARGEUR_TEXTE)
    s += entree(texte, "texte", f"{base} pou.mode=texte boot_mute=NO", chargeur=CHARGEUR_TEXTE)
    s += entree(nett, "nettoyer", f"{base} pou.mode={mode} pou.nettoyage=1")
    # Langue : une sous-entrée par langue, qui recharge le menu traduit
    # Clic : langue suivante ; sous-menu (touche F2/Insert ou Tab) : liste
    suiv = LANGUES[(LANGUES.index(l) + 1) % len(LANGUES)]
    sous = ""
    for k in LANGUES:
        sous += (f'    submenuentry "{NOMS[k]}" {{\n'
                 f'        loader \\EFI\\pouOS\\lang\\{k}\\refind_x64.efi\n    }}\n')
    s += (f'menuentry "{langue}" {{\n    icon \\EFI\\pouOS\\theme\\{l}\\langue.png\n'
          f'    loader \\EFI\\pouOS\\lang\\{suiv}\\refind_x64.efi\n{sous}}}\n\n')
    s += entree(avance, "avance", f"pou.lang.efi={l}")
    d = os.path.join(EFI, "pouOS", "lang", l)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "refind.conf"), "w").write(s)
    open(os.path.join(d, "refind_x64.efi"), "wb").write(binaire(l))

os.makedirs(os.path.join(EFI, "BOOT"), exist_ok=True)
d = os.path.join(EFI, "pouOS", "lang", DEFAUT)
open(os.path.join(EFI, "BOOT", "refind.conf"), "w").write(open(os.path.join(d, "refind.conf")).read())
open(os.path.join(EFI, "BOOT", "BOOTX64.EFI"), "wb").write(open(os.path.join(d, "refind_x64.efi"), "rb").read())
print("refind.conf OK")
