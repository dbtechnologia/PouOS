"""Motor de IA: encontra os modelos instalados e os executa offline.

Ordem dos mecanismos: ONNX Runtime (se instalado) → OpenCV DNN (presente em
Debian, Ubuntu e FreeBSD, em todas as arquiteturas) → algoritmos clássicos.
Os modelos ficam em pastas do sistema ou do usuário; podem ser instalados
pelo pacote "pixellab-ia" (sem internet) ou baixados pelo próprio aplicativo.
"""
import hashlib
import os
import shutil
import tarfile
import threading
import urllib.request

import numpy as np

from ..paths import data_dir

MODELS = {
    "isnet": {
        "file": "isnet-general-use.onnx", "size": 178648008,
        "sha256": "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a",
        "url": "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx",
        "name": "Recorte de objetos — alta precisão (IS-Net)", "license": "Apache-2.0",
        "task": "segment", "input": 1024, "output": "1890", "backends": ("ort", "cv"),
    },
    "u2netp": {
        "file": "u2netp.onnx", "size": 4574861,
        "sha256": "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8",
        "url": "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx",
        "name": "Recorte de objetos — leve (U²-Net-p)", "license": "Apache-2.0",
        "task": "segment", "input": 320, "output": None, "backends": ("ort", "cv"),
    },
    "realesrgan": {
        "file": "realesrgan-general-x4v3.onnx", "size": 4999277,
        "sha256": "3adacc9fd12437f45927422d66742e4e58965aa63585f54d8047976d850ed31e",
        "url": "https://qaihub-public-assets.s3.us-west-2.amazonaws.com/qai-hub-models/models/real_esrgan_general_x4v3/releases/v0.68.0/real_esrgan_general_x4v3-onnx-float.zip",
        "name": "Super resolução 4× (Real-ESRGAN)", "license": "BSD-3-Clause",
        "task": "upscale", "input": 128, "output": None, "backends": ("ort", "cv"),
    },
    "textdet": {
        "file": "text_detection_ppocrv3.onnx", "size": 2423382,
        "sha256": "17ca46a5382e338997cb1828fdf9120aae4445792eb2b36b1c53065f9bdd81c7",
        "url": "https://huggingface.co/opencv/text_detection_ppocr/resolve/main/text_detection_en_ppocrv3_2023may.onnx",
        "name": "Detecção de textos (PP-OCRv3)", "license": "Apache-2.0",
        "task": "text", "input": 960, "output": None, "backends": ("ort", "cv"),
    },
    "lama": {
        "file": "lama_fp32.onnx", "size": 208044816,
        "sha256": "1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6",
        "url": "https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx",
        "name": "Remoção de objetos — máxima qualidade (LaMa)", "license": "Apache-2.0",
        "task": "inpaint", "input": 512, "output": None, "backends": ("ort",),
    },
}


def model_dirs():
    dirs = []
    env = os.environ.get("PIXELLAB_MODELS")
    if env:
        dirs.extend(env.split(os.pathsep))
    dirs.append(os.path.join(data_dir(), "models"))
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.normpath(os.path.join(here, "..", "..", ".."))   # .../share/pixellab
    dirs.append(os.path.join(root, "models"))
    for p in ("/usr/share/pixellab/models", "/usr/local/share/pixellab/models"):
        if p not in dirs:
            dirs.append(p)
    return dirs


def user_models_dir():
    p = os.path.join(data_dir(), "models")
    os.makedirs(p, exist_ok=True)
    return p


def find(model_id):
    m = MODELS[model_id]
    for d in model_dirs():
        p = os.path.join(d, m["file"])
        if os.path.isfile(p) and os.path.getsize(p) > 1000:
            return p
    return None


def backend_preference():
    """auto | opencv | ort — pode ser definido nas Preferências ou por PIXELLAB_AI_BACKEND."""
    return os.environ.get("PIXELLAB_AI_BACKEND", "auto").lower()


def have_ort():
    if backend_preference() == "opencv":
        return False
    try:
        import onnxruntime  # noqa
        return True
    except Exception:
        return False


def have_cv():
    try:
        import cv2  # noqa
        return True
    except Exception:
        return False


def available(model_id):
    m = MODELS[model_id]
    if not find(model_id):
        return False
    return ("ort" in m["backends"] and have_ort()) or ("cv" in m["backends"] and have_cv())


def status():
    """Lista (id, nome, instalado?, utilizável?, mecanismo, licença)."""
    out = []
    for mid, m in MODELS.items():
        path = find(mid)
        usable = available(mid)
        eng = ""
        if usable:
            eng = "ONNX Runtime" if ("ort" in m["backends"] and have_ort()) else "OpenCV"
        elif path and not usable:
            eng = "requer ONNX Runtime" if m["backends"] == ("ort",) else "requer OpenCV"
        out.append((mid, m["name"], bool(path), usable, eng, m["license"]))
    return out


class Net:
    """Sessão de inferência independente do mecanismo."""

    def __init__(self, model_id):
        self.id = model_id
        self.meta = MODELS[model_id]
        path = find(model_id)
        if not path:
            raise RuntimeError("Modelo “%s” não instalado." % self.meta["name"])
        self.lock = threading.Lock()
        self.kind = None
        if "ort" in self.meta["backends"] and have_ort():
            import onnxruntime as ort
            so = ort.SessionOptions()
            from ..hw import profile
            so.intra_op_num_threads = profile().threads
            so.log_severity_level = 3
            prov = [p for p in ("DmlExecutionProvider", "CUDAExecutionProvider", "ROCMExecutionProvider",
                                "OpenVINOExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
            self.sess = ort.InferenceSession(path, so, providers=prov or None)
            self.inputs = [i.name for i in self.sess.get_inputs()]
            self.kind = "ort"
        elif "cv" in self.meta["backends"] and have_cv():
            import cv2
            self.sess = cv2.dnn.readNetFromONNX(path)
            try:
                if cv2.ocl.useOpenCL():
                    self.sess.setPreferableTarget(cv2.dnn.DNN_TARGET_OPENCL)
            except Exception:
                pass
            self.kind = "cv"
        else:
            raise RuntimeError("Nenhum mecanismo de IA disponível (instale python3-opencv).")

    def run(self, feeds):
        """feeds: lista de arrays (na ordem das entradas). Retorna a primeira saída."""
        with self.lock:
            if self.kind == "ort":
                names = self.inputs
                return self.sess.run(None, dict(zip(names, feeds)))[0]
            net = self.sess
            if len(feeds) == 1:
                net.setInput(feeds[0])
            out = self.meta.get("output")
            return net.forward(out) if out else net.forward()


_cache = {}
_cache_lock = threading.Lock()


def net(model_id):
    with _cache_lock:
        n = _cache.get(model_id)
        if n is None:
            n = Net(model_id)
            _cache[model_id] = n
        return n


def release_all():
    with _cache_lock:
        _cache.clear()


# ----------------------------------------------------------------- instalação
def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(model_id, progress=None, cancelled=None):
    """Baixa um modelo da internet para a pasta do usuário (opcional: tudo funciona offline)."""
    m = MODELS[model_id]
    dst = os.path.join(user_models_dir(), m["file"])
    tmp = dst + ".part"
    req = urllib.request.Request(m["url"], headers={"User-Agent": "PixelLab"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            if cancelled and cancelled():
                f.close()
                os.remove(tmp)
                raise RuntimeError("cancelado")
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            if progress:
                progress(got, total)
    if m["url"].endswith(".zip"):
        _extract_onnx_from_zip(tmp, dst)
        os.remove(tmp)
    else:
        if m.get("sha256") and model_id != "textdet" and _sha256(tmp) != m["sha256"]:
            os.remove(tmp)
            raise RuntimeError("O arquivo baixado não confere (soma de verificação).")
        os.replace(tmp, dst)
    release_all()
    return dst


def _extract_onnx_from_zip(zpath, dst):
    """Pacotes que trazem o ONNX com pesos externos são unidos em um único arquivo."""
    import zipfile
    import tempfile
    d = tempfile.mkdtemp()
    try:
        with zipfile.ZipFile(zpath) as z:
            for n in z.namelist():
                if n.endswith((".onnx", ".data")) and ".." not in n and not n.startswith("/"):
                    target = os.path.join(d, os.path.basename(n))
                    with z.open(n) as src, open(target, "wb") as out:
                        shutil.copyfileobj(src, out)
        onnx_files = [f for f in os.listdir(d) if f.endswith(".onnx")]
        if not onnx_files:
            raise RuntimeError("Pacote sem modelo ONNX.")
        src = os.path.join(d, onnx_files[0])
        if any(f.endswith(".data") for f in os.listdir(d)):
            try:
                import onnx
                m = onnx.load(src)
                onnx.save(m, dst)
                return
            except ImportError:
                raise RuntimeError("Este modelo precisa ser instalado pelo pacote pixellab-ia.")
        shutil.copy(src, dst)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def import_models(path, progress=None):
    """Instala modelos sem internet a partir de: um arquivo .onnx, uma pasta,
    o pacote pixellab-ia (.deb, lido sem precisar do dpkg) ou um .tar(.xz/.gz)."""
    dst = user_models_dir()
    known = {m["file"] for m in MODELS.values()}
    copied = []

    def take(name, fileobj):
        base = os.path.basename(name)
        if base in known:
            with open(os.path.join(dst, base), "wb") as out:
                shutil.copyfileobj(fileobj, out, 1 << 20)
            copied.append(base)
            if progress:
                progress(len(copied), len(known))

    if os.path.isdir(path):
        for root, _d, files in os.walk(path):
            for f in files:
                if f in known:
                    with open(os.path.join(root, f), "rb") as fo:
                        take(f, fo)
    elif path.endswith(".onnx"):
        with open(path, "rb") as fo:
            take(path, fo)
    elif path.endswith(".deb"):
        for name, data in _ar_members(path):
            if name.startswith("data.tar"):
                _from_tar(data, take)
    else:
        with open(path, "rb") as fo:
            _from_tar(fo, take)
    release_all()
    return copied


def _from_tar(fileobj, take):
    # modo de fluxo ("r|*"): não exige carregar nem reposicionar o arquivo inteiro
    with tarfile.open(fileobj=fileobj, mode="r|*") as t:
        for m in t:
            if m.isfile() and m.name.endswith(".onnx"):
                take(m.name, t.extractfile(m))


class _SubFile:
    """Janela de leitura sobre parte de um arquivo (sem copiar para a memória)."""

    def __init__(self, f, size):
        self.f, self.left = f, size

    def read(self, n=-1):
        if self.left <= 0:
            return b""
        if n is None or n < 0 or n > self.left:
            n = self.left
        data = self.f.read(n)
        self.left -= len(data)
        return data


def _ar_members(path):
    """Lê um arquivo 'ar' (formato do .deb) sem ferramentas externas."""
    with open(path, "rb") as f:
        if f.read(8) != b"!<arch>\n":
            raise RuntimeError("Arquivo .deb inválido.")
        while True:
            hdr = f.read(60)
            if len(hdr) < 60:
                break
            name = hdr[:16].decode("ascii", "replace").strip().rstrip("/")
            size = int(hdr[48:58].decode().strip())
            start = f.tell()
            if name.startswith("data.tar"):
                yield name, _SubFile(f, size)
            f.seek(start + size + (size % 2))
