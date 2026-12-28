import sys, os, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
src = open("/home/claude/w12/enr64.new").read()
sombre = sys.argv[1] == "sombre"; lng = sys.argv[2]
src = src.replace('''    barre.show()
    return app.exec()''', '''    barre.show(); barre.adjustSize()
    barre.grab().save(OUT + "-barre.png")
    barre.menu_son.aboutToShow.emit()
    barre.menu_son.adjustSize(); barre.menu_son.grab().save(OUT + "-son.png")
    c = Compteur(lambda: None, "x"); c.grab().save(OUT + "-compteur.png")
    return 0''')
src = src.replace('LNG = langue()', 'LNG = "%s"' % lng)
g = {"__name__": "rendu", "OUT": "%s-%s" % (sys.argv[1], lng)}
exec(compile(src, "enr", "exec"), g)
def faux_sh(*a, timeout=10):
    if a[:2] == ("pactl", "list"):
        return "Name: alsa_output.monitor\nDescription: Monitor of Saída analógica\nName: oss_input.dsp0\nDescription: Microfone interno\n"
    if a[:2] == ("pou-amplificateur", "etat"):
        return json.dumps([{"source": "oss_input.dsp0", "description": "Microfone interno", "actif": True, "base_db": -3.0, "methode": "logiciel"}])
    if a[:2] == ("pactl", "get-source-volume"):
        return "Volume: front-left: 65536 / 100% / 0.00 dB"
    return ""
g["sh"] = faux_sh
g["sombre_systeme"] = lambda app: sombre
g["main"]()
