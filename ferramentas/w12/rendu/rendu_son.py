import os, sys, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
src = open(sys.argv[1]).read()
g = {"__name__": "rendu"}
exec(compile(src, "reg", "exec"), g)
from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
def faux_run(cmd, timeout=30, inp=None):
    if cmd[:2] == ["pou-amplificateur", "etat"]:
        return json.dumps([{"source": "oss_input.dsp0", "description": "Microfone interno", "actif": True, "base_db": -3.0}])
    if cmd[:3] == ["pactl", "--format=json", "list"] and cmd[3] == "sinks":
        return json.dumps([{"name": "oss_output.dsp0", "description": "Saída analógica", "mute": False, "volume": {"front-left": {"value_percent": "80%"}}}])
    if cmd[:3] == ["pactl", "--format=json", "list"]:
        return json.dumps([{"name": "oss_input.dsp0", "description": "Microfone interno", "mute": False, "volume": {"front-left": {"value_percent": "100%"}}},
                           {"name": "oss_output.dsp0.monitor", "description": "Monitor", "mute": False, "volume": {}}])
    return "pcm0: <Realtek ALC269> (play/rec) default\n" if cmd[:1] == ["cat"] else ""
g["run"] = faux_run
for k in ("LNG", "LANGUE", "langue_courante"):
    pass
p = g["PageSon"](None)
p.resize(760, 560)
r = p.afficher.__func__  # appel synchrone
f = lambda: (g["pactl_json"]("list", "sinks"), g["pactl_json"]("list", "sources"), "oss_output.dsp0", "oss_input.dsp0", faux_run(["cat"]))
p.amplif = {e["source"]: e for e in json.loads(faux_run(["pou-amplificateur", "etat"]))}
p.maj(f()); p.show(); app.processEvents()
p.grab().save(sys.argv[2]); print("ok")
