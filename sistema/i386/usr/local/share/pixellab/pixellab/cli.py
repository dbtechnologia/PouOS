"""Linha de comando do PixelLab: deixa a IA disponível para o sistema,
scripts, gerenciadores de arquivos e outros programas.

    pixellab --cli remover-fundo foto.jpg            -> foto-sem-fundo.png
    pixellab --cli aprimorar *.jpg -o pasta/
    pixellab --cli ampliar --fator 4 foto.jpg
    pixellab --cli reparar foto.jpg --mascara mancha.png
    pixellab --cli remover-texto foto.jpg [--sensibilidade 70] [--sem-logos]
    pixellab --cli vetorizar foto.jpg [--modo color|poster|bw] [--cores 24] [--detalhe 60]  -> foto.svg
    pixellab --cli efeito aquarela foto.jpg
    pixellab --cli look Cinema foto.jpg
    pixellab --cli comando "deixe mais quente e com mais contraste" foto.jpg
    pixellab --cli gerar "pôr do sol na praia" --estilo watercolor -o praia.png
    pixellab --cli info | modelos | importar-modelos pixellab-ia_2.0.0_all.deb | baixar-modelos
"""
import argparse
import os
import sys


def _out_path(src, out, suffix, ext):
    base = os.path.splitext(os.path.basename(src))[0] + suffix + "." + ext
    if out and (os.path.isdir(out) or out.endswith(os.sep)):
        os.makedirs(out, exist_ok=True)
        return os.path.join(out, base)
    if out:
        return out
    return os.path.join(os.path.dirname(os.path.abspath(src)), base)


def _notify(msg):
    if os.environ.get("PIXELLAB_NOTIFY"):
        import subprocess
        try:
            subprocess.Popen(["notify-send", "-i", "pixellab", "PixelLab", msg])
        except OSError:
            pass


def main(argv):
    from .core import imaging, smart, effects, adjustments, presets, hw, assistant, generate
    from .core.ai import engine, segment, upscale, inpaint

    ap = argparse.ArgumentParser(prog="pixellab --cli", description="IA e edição do PixelLab pela linha de comando.")
    ap.add_argument("comando")
    ap.add_argument("args", nargs="*")
    ap.add_argument("-o", "--saida", default=None, help="arquivo ou pasta de saída")
    ap.add_argument("--formato", default=None, help="png, jpg, webp, tif, psd, ora, avif, pdf, svg… (veja: formatos)")
    ap.add_argument("--bits", type=int, default=8, choices=(8, 16), help="16 bits por canal (PNG/TIFF)")
    ap.add_argument("--qualidade", type=int, default=92)
    ap.add_argument("--fator", type=int, default=2, choices=(2, 4))
    ap.add_argument("--forca", type=int, default=50)
    ap.add_argument("--precisao", default="auto", choices=("auto", "fast", "max"))
    ap.add_argument("--mascara", default=None)
    ap.add_argument("--estilo", default="illustration")
    ap.add_argument("--tamanho", default="768x512")
    ap.add_argument("--sensibilidade", type=int, default=50)
    ap.add_argument("--sem-logos", action="store_true")
    ap.add_argument("--modo", default="color", choices=("color", "poster", "bw"))
    ap.add_argument("--cores", type=int, default=24)
    ap.add_argument("--detalhe", type=int, default=60)
    a = ap.parse_intermixed_args(argv) if hasattr(ap, "parse_intermixed_args") else ap.parse_args(argv)
    cmd = a.comando.lower()
    alias = {"convert": "converter", "formats": "formatos", "remove-text": "remover-texto", "vectorize": "vetorizar", "remove-bg": "remover-fundo", "enhance": "aprimorar", "upscale": "ampliar", "denoise": "ruido",
             "repair": "reparar", "effect": "efeito", "generate": "gerar", "command": "comando", "models": "modelos"}
    cmd = alias.get(cmd, cmd)

    if cmd == "info":
        p = hw.profile()
        for k, v in p.summary():
            print("%-32s %s" % (k + ":", v))
        print("%-32s %s" % ("Recorte:", segment.model_in_use()))
        print("%-32s %s" % ("Super resolução:", upscale.model_in_use()))
        print("%-32s %s" % ("Remoção de objetos:", inpaint.method_label()))
        svc = assistant.detect_services()
        print("%-32s %s" % ("IA do sistema (LLM):", ", ".join("%s (%s)" % (n, ", ".join(m[:3])) for n, u, m in svc) or "nenhuma encontrada"))
        return 0
    if cmd == "modelos":
        for mid, name, inst, usable, eng, lic in engine.status():
            print("%-11s %-50s %-12s %s" % (mid, name, ("pronto" if usable else ("instalado" if inst else "ausente")), eng))
        print("Pastas procuradas:", os.pathsep.join(engine.model_dirs()))
        return 0
    if cmd == "importar-modelos":
        for p in a.args:
            print("instalados:", ", ".join(engine.import_models(p)) or "nenhum modelo encontrado em " + p)
        return 0
    if cmd == "baixar-modelos":
        ids = a.args or list(engine.MODELS)
        for mid in ids:
            print("baixando", mid, "…", flush=True)
            engine.download(mid, lambda g, t: sys.stdout.write("\r  %d / %d MB" % (g >> 20, t >> 20)) and sys.stdout.flush())
            print()
        return 0
    if cmd == "formatos":
        from .core import formats
        print("Abre:")
        for desc, exts in formats.import_formats():
            print("  %-40s %s" % (desc, " ".join(exts)))
        print("Salva:")
        for fid, desc, ext, b16, alpha in formats.export_formats():
            print("  %-6s %s%s" % (ext, desc, " · 16 bits" if b16 else ""))
        return 0
    if cmd == "gerar":
        w, h = [int(x) for x in a.tamanho.lower().split("x")]
        img = generate.generate_local(" ".join(a.args), a.estilo, (w, h))
        out = a.saida or "criacao.png"
        imaging.save_image(img, out, a.qualidade)
        print(out)
        return 0

    if not a.args:
        ap.error("informe o(s) arquivo(s) de imagem")
    files = a.args
    extra = None
    if cmd in ("efeito", "look", "comando"):
        extra, files = files[0], files[1:]
    outs = []
    from .core import formats
    writable = set(e[2] for e in formats.export_formats()) | {"jpeg", "tiff"}
    for src in files:
        pil = imaging.load_image(src)
        exif = pil.info.get("exif")
        arr = imaging.pil_to_np(pil)
        ext = (a.formato or ("png" if cmd == "remover-fundo" else (os.path.splitext(src)[1][1:].lower() or "png"))).lower().lstrip(".")
        if ext not in writable:            # RAW, HEIC sem codificador, PDF, SVG de origem… → formato aberto
            ext = "png" if arr[..., 3].min() < 1 else "jpg"
        if cmd == "converter":
            if src.lower().endswith((".psd", ".ora")) and ext in ("psd", "ora"):
                W, H, layers = formats.load_layers(src)
                out = _out_path(src, a.saida if len(files) == 1 or not a.saida else a.saida.rstrip(os.sep) + os.sep, "", ext)
                formats.save(None, out, layers=[t[:5] for t in layers])
            else:
                out = _out_path(src, a.saida if len(files) == 1 or not a.saida else a.saida.rstrip(os.sep) + os.sep, "", ext)
                if os.path.abspath(out) == os.path.abspath(src):
                    out = _out_path(src, None, "-convertida", ext)
                imaging.save_image(arr, out, a.qualidade, a.bits, exif)
            outs.append(out)
            print(out)
            continue
        if cmd == "vetorizar":
            from .core import vectorize
            out = _out_path(src, a.saida if len(files) == 1 or not a.saida else a.saida.rstrip(os.sep) + os.sep, "", "svg")
            with open(out, "w", encoding="utf-8") as fh:
                fh.write(vectorize.svg_of(arr, mode=a.modo, colors=a.cores, detail=a.detalhe))
            outs.append(out)
            print(out)
            continue
        if cmd == "remover-texto":
            from .core.ai import textremove
            res, _m, info = textremove.remove(arr, sensitivity=a.sensibilidade, logos=not a.sem_logos)
            print("tipo: %s · textos: %d" % (info.get("kind_name", "?"), info.get("texts", 0)))
            suffix = "-sem-texto"
        elif cmd == "remover-fundo":
            res = smart.remove_background(arr, a.precisao)
            suffix = "-sem-fundo"
            if ext in ("jpg", "jpeg"):
                ext = "png"
        elif cmd == "aprimorar":
            res = adjustments.apply(arr, smart.auto_enhance(arr), with_geometry=False)
            suffix = "-aprimorada"
        elif cmd == "ampliar":
            res = smart.super_resolution(arr, a.fator)
            suffix = "-%dx" % a.fator
        elif cmd == "ruido":
            res = smart.denoise(arr, a.forca)
            suffix = "-sem-ruido"
        elif cmd == "reparar":
            if not a.mascara:
                ap.error("--mascara é obrigatória (branco = remover)")
            m = imaging.pil_to_np(imaging.load_image(a.mascara))
            res = smart.repair(arr, imaging.luminance(m[..., :3]) * m[..., 3])
            suffix = "-reparada"
        elif cmd == "efeito":
            eid = extra
            names = {assistant._norm(e[1]).strip(): e[0] for e in effects.EFFECTS}
            eid = effects.EFFECTS_BY_ID.get(eid, (None,))[0] or names.get(assistant._norm(extra).strip()) or \
                next((v for k, v in names.items() if assistant._norm(extra).strip() in k), None)
            if not eid:
                ap.error("efeito desconhecido. Opções: " + ", ".join(effects.EFFECTS_BY_ID))
            res = effects.run(eid, arr)
            suffix = "-" + eid
        elif cmd == "look":
            res = adjustments.apply(arr, presets.preset_params(extra), with_geometry=False)
            suffix = "-" + extra.lower().replace(" ", "-")
        elif cmd == "comando":
            acts, reply = assistant.parse_rules(extra)
            res = arr
            for act in acts:
                res = apply_action(res, act)
            print(reply)
            suffix = "-editada"
        else:
            ap.error("comando desconhecido: " + cmd)
        out = _out_path(src, a.saida if len(files) == 1 or not a.saida else a.saida.rstrip(os.sep) + os.sep, suffix, ext)
        imaging.save_image(res, out, a.qualidade, a.bits, exif)
        outs.append(out)
        print(out)
    _notify("%d arquivo(s) pronto(s)" % len(outs))
    return 0


def apply_action(arr, act):
    """Aplica uma ação do assistente a uma imagem (sem interface)."""
    from .core import adjustments, smart, effects, presets
    import numpy as np
    k = act.get("action")
    if k == "adjust":
        p = dict(act["params"])
        return adjustments.apply(arr, p, with_geometry=False)
    if k == "effect":
        return effects.run(act["id"], arr, act.get("params"))
    if k == "look":
        return adjustments.apply(arr, presets.preset_params(act["name"]), with_geometry=False)
    if k == "tool":
        n = act["name"]
        if n == "remove_bg":
            return smart.remove_background(arr)
        if n == "remove_text":
            from .core.ai import textremove
            return textremove.remove(arr)[0]
        if n == "enhance":
            return adjustments.apply(arr, smart.auto_enhance(arr), with_geometry=False)
        if n == "denoise":
            return smart.denoise(arr, 50)
        if n == "upscale":
            return smart.super_resolution(arr, act.get("factor", 2))
        if n == "blur_background":
            m = smart.subject_mask(arr)[..., None]
            bl = effects.blur_lens(arr, max(4, int(max(arr.shape[:2]) / 80)), 40)
            return arr * m + bl * (1 - m)
        if n == "rotate":
            return np.ascontiguousarray(np.rot90(arr, {90: -1, -90: 1, 180: 2}.get(act.get("degrees", 90), -1)))
        if n == "flip":
            return np.ascontiguousarray(arr[:, ::-1] if act.get("direction", "h") == "h" else arr[::-1])
        if n == "straighten":
            ang = smart.auto_straighten_angle(arr)
            return adjustments.geometry(arr, {"rotate": ang})
    return arr


def thumbnail(argv):
    """Gerador de miniaturas para gerenciadores de arquivos: --thumbnail ENTRADA SAÍDA [TAMANHO]."""
    import io
    import json
    import zipfile
    from PIL import Image
    src, dst = argv[0], argv[1]
    size = int(argv[2]) if len(argv) > 2 else 256
    if src.lower().endswith(".plab"):
        with zipfile.ZipFile(src) as z:
            img = Image.open(io.BytesIO(z.read("preview.png"))).convert("RGBA")
    elif src.lower().endswith(".plboard"):
        with open(src, "r", encoding="utf-8") as f:
            data = json.load(f)
        img = Image.new("RGBA", (size, size), (250, 250, 252, 255))
        from PIL import ImageDraw
        d = ImageDraw.Draw(img)
        items = data.get("items", [])
        xs = [i.get("x", 0) for i in items] or [0]
        ys = [i.get("y", 0) for i in items] or [0]
        x0, y0 = min(xs), min(ys)
        span = max(max(xs) - x0 + 220, max(ys) - y0 + 220, 1)
        k = (size - 16) / float(span)
        for it in items:
            x, y = 8 + (it.get("x", 0) - x0) * k, 8 + (it.get("y", 0) - y0) * k
            w, h = max(4, it.get("w", 160) * k), max(4, it.get("h", 60) * k)
            col = it.get("fill", "#b39dff")
            col = "#" + col[-6:] if col.startswith("#") else "#b39dff"
            d.rounded_rectangle([x, y, x + w, y + h], radius=3, fill=col)
    else:
        from .core import formats
        img = formats.load(src)
    img.thumbnail((size, size))
    img.save(dst, "PNG")
    return 0
