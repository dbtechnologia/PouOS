"""Assistente: entende pedidos em linguagem natural e os converte em ações.

* Sempre disponível (offline): intérprete por regras em português e inglês.
* Integração com a IA do sistema: se houver um modelo de linguagem local
  (Ollama, llama.cpp, LocalAI, LM Studio ou qualquer servidor compatível com
  a API da OpenAI), ele é detectado e usado para pedidos mais livres.
  Também pode apontar para um serviço online, se o usuário configurar.
"""
import json
import re
import unicodedata
import urllib.request

from . import effects
from .presets import all_presets

ACTIONS_DOC = """Ações possíveis (responda SOMENTE com JSON: {"actions": [...], "reply": "texto curto em português"}):
{"action":"adjust","params":{...}}  — variações relativas: exposure (-2..2), contrast, saturation, vibrance,
   temperature, tint, highlights, shadows, whites, blacks, clarity, sharpen, vignette, grain, fade, dehaze (-100..100),
   bw (0..100), sepia (0..100); para uma cor: "hsl":{"blue":[matiz,saturação,luminância]} (red, orange, yellow, green, cyan, blue, purple, magenta)
{"action":"tool","name":"remove_bg"|"remove_text"|"vectorize"|"select_subject"|"enhance"|"denoise"|"straighten"|"blur_background"|"repair_selection"|"undo"|"redo"|"export"}
{"action":"tool","name":"upscale","factor":2|4}
{"action":"tool","name":"rotate","degrees":90|-90|180}
{"action":"tool","name":"flip","direction":"h"|"v"}
{"action":"effect","id":"<id do efeito>","params":{}}   ids: %s
{"action":"look","name":"<nome>"}   looks: %s
{"action":"generate","prompt":"<descrição da imagem>","style":"illustration|animation|watercolor|sketch|oil|pixel|neon|photo"}
{"action":"note","text":"<texto da nota para o Quadro>"}
"""


def _norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " " + re.sub(r"\s+", " ", t).strip() + " "


INTENSITY = [((" um pouco", " levemente", " pouquinho", " leve ", " slightly", " a bit", " a little"), 0.5),
             ((" muito ", " bem mais", " bastante", " much ", " very ", " a lot", " bem "), 1.7)]
LESS = (" menos ", " diminu", " reduz", " baix", " less ", " decrease", " lower", " reduce", " tira ", " tire ", " remov")
PROPS = [
    # (palavras, parâmetro, passo, sentido natural)
    ((" clare", " claro", " clara ", " ilumin", " brilh", " lighter", " brighter", " bright"), "exposure", 0.35, 1),
    ((" escur", " darker", " dark "), "exposure", 0.35, -1),
    ((" contraste", " contrast"), "contrast", 20, 1),
    ((" saturac", " saturad", " saturat", " colorid", " cores vivas", " vivid"), "saturation", 20, 1),
    ((" vivacidade", " vibranc"), "vibrance", 25, 1),
    ((" quente", " aquec", " warm"), "temperature", 22, 1),
    ((" frio", " fria", " esfri", " cool", " cold"), "temperature", 22, -1),
    ((" nitid", " sharp", " foco"), "sharpen", 35, 1),
    ((" clareza", " clarity", " textura"), "clarity", 25, 1),
    ((" vinheta", " vignette"), "vignette", 30, 1),
    ((" sombra", " shadow"), "shadows", 25, 1),
    ((" realce", " luzes altas", " highlight"), "highlights", 25, 1),
    ((" granul", " grao", " grain", " filme"), "grain", 30, 1),
    ((" nevoa", " neblina", " haze", " nitidez do ceu"), "dehaze", 35, 1),
    ((" desbot", " fade", " lavad"), "fade", 25, 1),
]
COLOR_WORDS = {"vermelh": "red", " red": "red", "laranj": "orange", "orange": "orange", "amarel": "yellow",
               "yellow": "yellow", "verde": "green", "green": "green", "ciano": "cyan", "cyan": "cyan",
               "azul": "blue", "blue": "blue", " ceu": "blue", " sky": "blue", " mar ": "blue",
               "rox": "purple", "violet": "purple", "purple": "purple", "magenta": "magenta", "rosa": "magenta",
               "vegetac": "green", "folha": "green", "pele": "orange", "skin": "orange"}
TOOLS = [
    ((" remov", " tir", " apag", " remove", " delete", " limp"), (" texto", " letra", " escrit", " legenda", " logo", " marca", " text", " caption"), "remove_text"),
    ((" remov", " tir", " apag", " remove", " delete"), (" fundo", " background"), "remove_bg"),
    ((" selecion", " select"), (" objeto", " pessoa", " sujeito", " subject", " principal"), "select_subject"),
    ((" desfoc", " desfoq", " blur", " borr", " embac"), (" fundo", " background"), "blur_background"),
    ((" apag", " remov", " tir", " some", " erase", " remove"), (" selecao", " objeto selecionado", " isso", " selection", " mancha", " objeto"), "repair_selection"),
]
SIMPLE_TOOLS = [
    ((" aprimor", " melhor", " auto ", " automatic", " enhance", " corrij", " corrigir", " arrume", " ajuste automatico"), "enhance"),
    ((" ruido", " granulado demais", " denoise", " noise"), "denoise"),
    ((" endireit", " horizonte", " straighten", " nivel"), "straighten"),
    ((" desfaz", " desfac", " undo", " voltar"), "undo"),
    ((" refaz", " refac", " redo"), "redo"),
    ((" export", " salvar como", " save as"), "export"),
    ((" vetoriz", " vector", " svg"), "vectorize"),
]


def _intensity(t):
    for words, k in INTENSITY:
        if any(w in t for w in words):
            return k
    return 1.0


def _effect_ids():
    return {_norm(e[1]).strip(): e[0] for e in effects.EFFECTS}


def _look_names():
    return {_norm(n).strip(): n for n in all_presets()}


def parse_rules(text):
    """Intérprete offline. Retorna (ações, resposta)."""
    raw = text.strip()
    t = _norm(raw)
    acts = []
    said = []

    # gerar imagem / nota (pegam o resto do texto)
    m = re.search(r"\b(crie|cria|criar|gere|gera|gerar|desenhe|desenha|imagine|generate|create|draw)\b.*?\b(imagem|foto|ilustracao|desenho|image|picture|illustration)\b( de| do| da| com| of| with)?\s*(.+)", t)
    if m and m.group(4).strip():
        prompt = raw[len(raw) - len(m.group(4).strip()):] if len(raw) >= len(m.group(4).strip()) else m.group(4)
        style = "illustration"
        for sid, words in (("watercolor", "aquarela watercolor"), ("sketch", "esboco lapis sketch pencil"),
                           ("oil", "oleo oil"), ("pixel", "pixel"), ("neon", "neon"), ("animation", "animacao 3d cartoon animation"),
                           ("photo", "realista foto photo realistic")):
            if any((" " + w + " ") in t for w in words.split()):
                style = sid
        return [{"action": "generate", "prompt": m.group(4).strip(), "style": style}], "Criando: “%s”" % m.group(4).strip()
    m = re.search(r"\b(nota|anote|anota|lembrete|note)\b[: ]+(.+)", raw, re.I)
    if m:
        return [{"action": "note", "text": m.group(2).strip()}], "Nota adicionada ao Quadro"

    clauses = re.split(r",|;| e depois | depois | then |\.| and | e (?=\w+r\b)"
                       r"| e (?=(?:aument|diminu|reduz|deix|apliq|aplic|remov|tir|escur|clar|gir|espelh|ampli|desfo|apag|aprimor|melhor|realc|suaviz|coloq|ponh)\w*)", t)
    clauses = [c for c in clauses if c]
    for c in clauses:
        c = " " + c.strip() + " "
        if len(c.strip()) < 2:
            continue
        k = _intensity(c)
        sign = -1 if any(w in c for w in LESS) else 1
        done = False
        # ferramentas compostas (verbo + objeto)
        for verbs, objs, name in TOOLS:
            if any(v in c for v in verbs) and any(o in c for o in objs):
                acts.append({"action": "tool", "name": name})
                done = True
                break
        if done:
            continue
        mm = re.search(r"(amplia|aument\w* a resolu|super ?resolu|upscale|enlarge)", c)
        if mm or re.search(r"\b[24] ?x\b", c):
            f = 4 if re.search(r"\b4 ?x\b|quatro", c) else 2
            acts.append({"action": "tool", "name": "upscale", "factor": f})
            continue
        if re.search(r"\b(gir\w*|rotacion\w*|rotate)\b", c):
            deg = 180 if "180" in c else (-90 if re.search(r"esquerd|left|anti", c) else 90)
            acts.append({"action": "tool", "name": "rotate", "degrees": deg})
            continue
        if re.search(r"espelh|flip|invert\w* horizontal", c):
            acts.append({"action": "tool", "name": "flip", "direction": "v" if "vertical" in c else "h"})
            continue
        for words, name in SIMPLE_TOOLS:
            if any(w in c for w in words):
                acts.append({"action": "tool", "name": name})
                done = True
                break
        if done:
            continue
        if re.search(r"preto e branco|preto-e-branco|\bp ?& ?b\b|\bpb\b|black and white|monocrom|grayscale|tons de cinza", c):
            acts.append({"action": "adjust", "params": {"bw": 100}})
            continue
        if "sepia" in c:
            acts.append({"action": "adjust", "params": {"sepia": 70 * k}})
            continue
        # efeitos e looks pelo nome
        for name, eid in _effect_ids().items():
            key = name.split(" (")[0]
            if (" " + key + " ") in c or (len(key) > 5 and key in c):
                acts.append({"action": "effect", "id": eid, "params": {}})
                done = True
                break
        if done:
            continue
        for name, look in _look_names().items():
            if (" " + name + " ") in c and re.search(r"look|estilo|filtro|preset|style|filter", c):
                acts.append({"action": "look", "name": look})
                done = True
                break
        if done:
            continue
        # cor específica ("céu mais azul", "verde mais vivo")
        color = None
        for w, cname in COLOR_WORDS.items():
            if w in c:
                color = cname
                break
        adj = {}
        for words, param, step, nat in PROPS:
            if any(w in c for w in words):
                val = step * k * nat * sign
                adj[param] = adj.get(param, 0) + val
        if color and not adj or (color and re.search(r"mais |menos |viv|forte|intens|more |less ", c)):
            s = 25 * k * sign
            adj.pop("saturation", None)
            adj["hsl"] = {color: [0, s, -8 * k * sign if color == "blue" else 0]}
        if adj:
            acts.append({"action": "adjust", "params": adj})
            continue
        said.append(c.strip())
    if not acts:
        return [], ("Não entendi “%s”. Exemplos: “remova o fundo”, “deixe mais quente e com mais contraste”, "
                    "“céu mais azul”, “amplie 4x”, “aplique aquarela”, “crie uma imagem de pôr do sol na praia”." % raw)
    return acts, describe(acts)


def describe(acts):
    names = {"remove_text": "remover textos e logomarcas", "vectorize": "vetorizar", "remove_bg": "remover o fundo", "select_subject": "selecionar o objeto", "enhance": "aprimorar",
             "denoise": "reduzir ruído", "straighten": "endireitar", "blur_background": "desfocar o fundo",
             "repair_selection": "apagar a seleção", "undo": "desfazer", "redo": "refazer", "export": "exportar",
             "upscale": "ampliar", "rotate": "girar", "flip": "espelhar"}
    parts = []
    for a in acts:
        if a["action"] == "tool":
            n = names.get(a["name"], a["name"])
            if a["name"] == "upscale":
                n += " %d×" % a.get("factor", 2)
            parts.append(n)
        elif a["action"] == "adjust":
            from .adjustments import SLIDERS
            labels = {k: lab.lower() for k, lab, *_r in SLIDERS}
            labels["hsl"] = "cor seletiva"
            parts.append("ajustar " + ", ".join(labels.get(k, k) for k in a["params"]))
        elif a["action"] == "effect":
            parts.append("efeito “%s”" % effects.EFFECTS_BY_ID.get(a["id"], (0, a["id"]))[1])
        elif a["action"] == "look":
            parts.append("look “%s”" % a["name"])
    return "Feito: " + "; ".join(parts) if parts else ""


# ------------------------------------------------------------------ IA do sistema
CANDIDATES = [
    ("Ollama", "http://127.0.0.1:11434"),
    ("llama.cpp / LocalAI", "http://127.0.0.1:8080"),
    ("LM Studio", "http://127.0.0.1:1234"),
    ("Jan / OpenAI compatível", "http://127.0.0.1:1337"),
]


def _get_json(url, timeout=1.5, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def detect_services(timeout=1.0):
    """Procura modelos de linguagem locais. Retorna [(nome, url, [modelos])]."""
    found = []
    for name, base in CANDIDATES:
        models = []
        try:
            if "11434" in base:
                d = _get_json(base + "/api/tags", timeout)
                models = [m.get("name") for m in d.get("models", [])]
            else:
                d = _get_json(base + "/v1/models", timeout)
                models = [m.get("id") for m in d.get("data", [])]
        except Exception:
            continue
        found.append((name, base, [m for m in models if m]))
    return found


class LLM:
    def __init__(self, base_url, model, api_key=""):
        self.base = base_url.rstrip("/")
        self.model = model
        self.key = api_key

    def chat(self, messages, timeout=45, temperature=0.1):
        url = self.base + ("/chat/completions" if self.base.endswith("/v1") else "/v1/chat/completions")
        body = json.dumps({"model": self.model, "messages": messages, "temperature": temperature,
                           "stream": False}).encode("utf-8")
        h = {"Content-Type": "application/json"}
        if self.key:
            h["Authorization"] = "Bearer " + self.key
        req = urllib.request.Request(url, data=body, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
        return d["choices"][0]["message"]["content"]


def _validate(acts):
    ok = []
    eff = set(effects.EFFECTS_BY_ID)
    for a in acts if isinstance(acts, list) else []:
        if not isinstance(a, dict):
            continue
        kind = a.get("action")
        if kind == "adjust" and isinstance(a.get("params"), dict):
            ok.append(a)
        elif kind == "tool" and isinstance(a.get("name"), str):
            ok.append(a)
        elif kind == "effect" and a.get("id") in eff:
            a.setdefault("params", {})
            ok.append(a)
        elif kind in ("look", "generate", "note"):
            ok.append(a)
    return ok


def interpret(text, llm=None, mode="editor"):
    """Interpreta um pedido. Usa a IA do sistema quando configurada; senão, regras."""
    acts, reply = parse_rules(text)
    if llm is None:
        return acts, reply, "regras (offline)"
    if acts and len(text.split()) <= 6:
        return acts, reply, "regras (offline)"     # pedidos curtos: mais rápido e exato sem a IA
    system = ("Você controla o PixelLab, um editor de imagens. Modo atual: %s. Converta o pedido do usuário em ações. "
              % mode) + ACTIONS_DOC % (", ".join(effects.EFFECTS_BY_ID), ", ".join(all_presets()))
    try:
        out = llm.chat([{"role": "system", "content": system}, {"role": "user", "content": text}])
        m = re.search(r"\{.*\}", out, re.S)
        data = json.loads(m.group(0)) if m else {}
        lacts = _validate(data.get("actions", []))
        if lacts:
            return lacts, data.get("reply") or describe(lacts), "IA do sistema (%s)" % llm.model
    except Exception:
        pass
    return acts, reply, "regras (offline)"


def improve_prompt(text, llm):
    """Enriquece a descrição para o gerador de imagens (opcional, com IA do sistema)."""
    if llm is None:
        return text
    try:
        out = llm.chat([{"role": "system", "content": "Reescreva a descrição de imagem em uma frase rica em detalhes "
                                                      "visuais (cenário, luz, cores, composição). Responda só a frase."},
                        {"role": "user", "content": text}], timeout=30, temperature=0.6)
        out = out.strip().strip('"')
        return out if 5 < len(out) < 500 else text
    except Exception:
        return text


EXAMPLES = [
    "remova o fundo",
    "remova os textos e logomarcas",
    "vetorize a imagem",
    "deixe mais quente e com mais contraste",
    "céu mais azul",
    "aprimore a foto",
    "amplie 4x",
    "desfoque o fundo",
    "aplique aquarela",
    "preto e branco",
    "um pouco mais claro",
    "crie uma imagem de pôr do sol na praia em aquarela",
]
