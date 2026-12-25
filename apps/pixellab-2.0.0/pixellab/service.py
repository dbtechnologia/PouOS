"""Serviço local do PixelLab para a IA do sistema (pouOS ou qualquer agente).

    pixellab --servico [--porta 7433]

Expõe as ferramentas do PixelLab em JSON, só no próprio computador
(127.0.0.1), protegido por uma chave guardada em ~/.config/pixellab/service-token
(permissão 0600). Um agente de IA lê o manifesto em GET /tools (formato de
"function calling" compatível com OpenAI/Ollama) e chama POST /run.

POST /run  {"tool": "remove_background", "args": {...}, "image": "<base64>" | "path": "/caminho",
            "output": "base64" | "/caminho/saida.png"}
Cabeçalhos: Content-Type: application/json  e  X-PixelLab-Token: <chave>
(o tipo JSON obrigatório impede que páginas da web chamem o serviço.)
"""
import base64
import io
import json
import os
import secrets
import sys
import threading

TOOLS = [
    {"name": "remove_background", "description": "Remove o fundo da imagem deixando só o objeto principal (PNG transparente).",
     "parameters": {"type": "object", "properties": {"quality": {"type": "string", "enum": ["auto", "fast", "max"]}}}},
    {"name": "remove_text", "description": "Remove textos e logomarcas da imagem e preenche o espaço de forma natural.",
     "parameters": {"type": "object", "properties": {"sensitivity": {"type": "integer", "minimum": 0, "maximum": 100},
                                                     "logos": {"type": "boolean"}}}},
    {"name": "enhance", "description": "Aprimora automaticamente luz, cor e nitidez.", "parameters": {"type": "object", "properties": {}}},
    {"name": "upscale", "description": "Amplia a imagem com super resolução por IA.",
     "parameters": {"type": "object", "properties": {"factor": {"type": "integer", "enum": [2, 4]}}}},
    {"name": "denoise", "description": "Reduz ruído/granulado.",
     "parameters": {"type": "object", "properties": {"strength": {"type": "integer", "minimum": 1, "maximum": 100}}}},
    {"name": "effect", "description": "Aplica um efeito (ex.: watercolor, sketch, oil, blur, lens, cartoon, neon).",
     "parameters": {"type": "object", "properties": {"id": {"type": "string"}, "params": {"type": "object"}}, "required": ["id"]}},
    {"name": "look", "description": "Aplica um look de cor (ex.: Cinema, Vívido, P&B clássico, Vintage).",
     "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}},
    {"name": "vectorize", "description": "Converte a imagem em vetor SVG.",
     "parameters": {"type": "object", "properties": {"mode": {"type": "string", "enum": ["color", "poster", "bw"]},
                                                     "colors": {"type": "integer"}, "detail": {"type": "integer"}}}},
    {"name": "command", "description": "Executa um pedido em linguagem natural (ex.: 'deixe mais quente e com mais contraste').",
     "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}},
    {"name": "generate", "description": "Cria uma imagem a partir de uma descrição (motor local offline).",
     "parameters": {"type": "object", "properties": {"prompt": {"type": "string"}, "style": {"type": "string"},
                                                     "width": {"type": "integer"}, "height": {"type": "integer"}},
                    "required": ["prompt"]}},
]


def token_path():
    from .core.paths import config_dir
    return os.path.join(config_dir(), "service-token")


def get_token():
    p = token_path()
    if os.path.exists(p):
        with open(p, "r") as f:
            t = f.read().strip()
        if t:
            return t
    t = secrets.token_urlsafe(24)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(t)
    return t


def manifest():
    return {"name": "PixelLab", "version": __import__("pixellab").__version__,
            "description": "Ferramentas de imagem do PixelLab (offline).",
            "tools": [{"type": "function", "function": t} for t in TOOLS],
            "cli": "pixellab --cli <comando> arquivo"}


def run_tool(tool, args, arr):
    """Executa uma ferramenta. Retorna ('image', arr) ou ('svg', texto) ou ('text', msg)."""
    from .core import imaging, smart, effects, adjustments, presets, assistant, generate, vectorize
    from .core.ai import textremove
    from .cli import apply_action
    a = args or {}
    if tool == "generate":
        w, h = int(a.get("width", 768)), int(a.get("height", 512))
        return "image", generate.generate_local(a.get("prompt", ""), a.get("style", "illustration"), (w, h))
    if arr is None:
        raise ValueError("Envie a imagem em 'image' (base64) ou 'path'.")
    if tool == "remove_background":
        return "image", smart.remove_background(arr, a.get("quality", "auto"))
    if tool == "remove_text":
        out, _m, info = textremove.remove(arr, sensitivity=int(a.get("sensitivity", 50)), logos=bool(a.get("logos", True)))
        return "image", out
    if tool == "enhance":
        return "image", adjustments.apply(arr, smart.auto_enhance(arr), with_geometry=False)
    if tool == "upscale":
        return "image", smart.super_resolution(arr, int(a.get("factor", 2)))
    if tool == "denoise":
        return "image", smart.denoise(arr, int(a.get("strength", 50)))
    if tool == "effect":
        return "image", effects.run(a["id"], arr, a.get("params"))
    if tool == "look":
        return "image", adjustments.apply(arr, presets.preset_params(a["name"]), with_geometry=False)
    if tool == "vectorize":
        return "svg", vectorize.svg_of(arr, mode=a.get("mode", "color"), colors=int(a.get("colors", 24)),
                                       detail=int(a.get("detail", 60)))
    if tool == "command":
        acts, reply = assistant.parse_rules(a.get("text", ""))
        out = arr
        for act in acts:
            if act.get("action") == "tool" and act.get("name") == "remove_text":
                out, _m, _i = textremove.remove(out)
            else:
                out = apply_action(out, act)
        return "image", out
    raise ValueError("Ferramenta desconhecida: %s" % tool)


def serve(port=7433, host="127.0.0.1"):
    try:
        from http.server import ThreadingHTTPServer as Server, BaseHTTPRequestHandler
    except ImportError:   # Python 3.6
        from http.server import HTTPServer as Server, BaseHTTPRequestHandler
    from .core import imaging
    token = get_token()
    lock = threading.Lock()

    class H(BaseHTTPRequestHandler):
        server_version = "PixelLab"

        def _send(self, code, obj, ctype="application/json"):
            body = obj if isinstance(obj, (bytes, bytearray)) else json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _auth(self):
            if not secrets.compare_digest(self.headers.get("X-PixelLab-Token", ""), token):
                self._send(401, {"error": "chave inválida (veja %s)" % token_path()})
                return False
            return True

        def log_message(self, fmt, *args):
            sys.stderr.write("[pixellab-serviço] " + fmt % args + "\n")

        def do_GET(self):
            if self.path == "/tools":
                return self._send(200, manifest())
            if not self._auth():
                return
            if self.path == "/status":
                from .core import hw
                from .core.ai import engine
                return self._send(200, {"hardware": dict(hw.profile().summary()),
                                        "models": [{"id": s[0], "name": s[1], "ready": s[3], "engine": s[4]} for s in engine.status()]})
            self._send(404, {"error": "não encontrado"})

        def do_POST(self):
            if self.path != "/run":
                return self._send(404, {"error": "não encontrado"})
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                return self._send(415, {"error": "use Content-Type: application/json"})
            if not self._auth():
                return
            try:
                n = int(self.headers.get("Content-Length", 0))
                if n > 256 * 1024 * 1024:
                    return self._send(413, {"error": "imagem grande demais"})
                req = json.loads(self.rfile.read(n).decode("utf-8"))
                arr = None
                if req.get("image"):
                    from PIL import Image
                    arr = imaging.pil_to_np(Image.open(io.BytesIO(base64.b64decode(req["image"]))))
                elif req.get("path"):
                    arr = imaging.pil_to_np(imaging.load_image(req["path"]))
                with lock:
                    kind, res = run_tool(req.get("tool"), req.get("args"), arr)
                out = req.get("output", "base64")
                if kind == "svg":
                    if out != "base64":
                        with open(out, "w", encoding="utf-8") as f:
                            f.write(res)
                        return self._send(200, {"ok": True, "path": out})
                    return self._send(200, {"ok": True, "svg": res})
                if out != "base64":
                    imaging.save_image(res, out)
                    return self._send(200, {"ok": True, "path": out})
                buf = io.BytesIO()
                imaging.np_to_pil(res).save(buf, "PNG")
                return self._send(200, {"ok": True, "image": base64.b64encode(buf.getvalue()).decode("ascii")})
            except Exception as e:
                return self._send(400, {"ok": False, "error": str(e)})

    httpd = Server((host, port), H)
    sys.stderr.write("PixelLab: serviço em http://%s:%d  (manifesto: /tools; chave em %s)\n" % (host, port, token_path()))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


def main(argv):
    port = 7433
    if "--porta" in argv:
        port = int(argv[argv.index("--porta") + 1])
    if "--manifesto" in argv:
        print(json.dumps(manifest(), ensure_ascii=False, indent=1))
        return 0
    return serve(port)
