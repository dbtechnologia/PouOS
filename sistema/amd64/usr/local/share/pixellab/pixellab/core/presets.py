"""Predefinições de ajustes (looks) e armazenamento das do usuário."""
import json
import os

from .adjustments import normalize
from .paths import data_dir

BUILTIN = {
    "Natural": {},
    "Vívido": {"vibrance": 35, "saturation": 10, "contrast": 15, "clarity": 15},
    "Retrato suave": {"exposure": 0.15, "contrast": -8, "clarity": -20, "vibrance": 10, "temperature": 8,
                      "hsl": {"orange": [0, -5, 10]}},
    "Paisagem": {"vibrance": 30, "clarity": 25, "dehaze": 20, "highlights": -30, "shadows": 25,
                 "hsl": {"blue": [0, 15, -10], "green": [0, 10, 0]}},
    "Dramático": {"contrast": 40, "clarity": 45, "highlights": -40, "shadows": 30, "vignette": 35,
                  "saturation": -15},
    "P&B clássico": {"bw": 100, "contrast": 25, "clarity": 20},
    "P&B suave": {"bw": 100, "contrast": -10, "fade": 25},
    "Vintage": {"fade": 35, "sepia": 30, "vignette": 25, "grain": 25, "contrast": -10,
                "curve": [[0, 0.06], [0.5, 0.52], [1, 0.94]]},
    "Cinema": {"contrast": 20, "saturation": -15, "temperature": -10,
               "curve": [[0, 0.04], [0.25, 0.2], [0.75, 0.8], [1, 0.96]],
               "hsl": {"orange": [0, 15, 5], "blue": [-10, 10, -10]}},
    "Quente": {"temperature": 30, "tint": 5, "vibrance": 15},
    "Frio": {"temperature": -30, "vibrance": 10, "clarity": 10},
    "Noite neon": {"contrast": 30, "vibrance": 50, "hsl": {"purple": [0, 30, 0], "cyan": [0, 30, 0]},
                   "vignette": 40},
    "Filme 70": {"fade": 20, "temperature": 18, "grain": 35, "saturation": -10,
                 "curve": [[0, 0.08], [0.5, 0.5], [1, 0.92]]},
}


def _user_file():
    return os.path.join(data_dir(), "presets.json")


def user_presets():
    try:
        with open(_user_file(), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_user_preset(name, params):
    d = user_presets()
    d[name] = normalize(params)
    with open(_user_file(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def delete_user_preset(name):
    d = user_presets()
    d.pop(name, None)
    with open(_user_file(), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def all_presets():
    out = dict(BUILTIN)
    out.update(user_presets())
    return out


def preset_params(name, strength=1.0):
    """Parâmetros da predefinição, com intensidade 0..1 (interpola com o neutro)."""
    p = normalize(all_presets().get(name, {}))
    if strength >= 0.999:
        return p
    base = normalize({})
    for k, v in p.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            p[k] = base[k] + (v - base[k]) * strength
        elif k == "hsl":
            p[k] = {c: [x * strength for x in vals] for c, vals in v.items()}
        elif k == "curve":
            p[k] = [[x, x + (y - x) * strength] for x, y in v]
    return p
