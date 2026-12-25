"""Aceleração gráfica: detecta a placa de vídeo e decide se a tela usa OpenGL.

Funciona com Intel, AMD e NVIDIA (drivers Mesa ou do fabricante), em 32 e
64 bits, no Linux e no FreeBSD. Se não houver aceleração real (só desenho
por software, como o llvmpipe) ou se algo falhar, o PixelLab desenha pelo
processador, sem perder nenhuma função.
"""
import ctypes
import os

from PyQt5.QtWidgets import QWidget

_state = {"enabled": False, "info": None}
SOFTWARE = ("llvmpipe", "softpipe", "swrast", "software rasterizer", "lavapipe")


def _gl_strings():
    for name in ("libGL.so.1", "libGL.so", "libOpenGL.so.0"):
        try:
            gl = ctypes.CDLL(name)
            gl.glGetString.restype = ctypes.c_char_p
            gl.glGetString.argtypes = [ctypes.c_uint]
            r = gl.glGetString(0x1F01)
            v = gl.glGetString(0x1F02)
            ven = gl.glGetString(0x1F00)
            if r:
                return (ven or b"").decode("utf-8", "replace"), r.decode("utf-8", "replace"), (v or b"").decode("utf-8", "replace")
        except (OSError, AttributeError):
            continue
    return "", "", ""


def detect():
    """Cria um contexto OpenGL de teste e lê a placa de vídeo."""
    info = {"available": False, "renderer": "não detectada", "vendor": "", "version": "", "software": True}
    if os.environ.get("QT_QPA_PLATFORM", "") == "offscreen":
        return info
    try:
        from PyQt5.QtGui import QOpenGLContext, QOffscreenSurface
        ctx = QOpenGLContext()
        if not ctx.create():
            return info
        surf = QOffscreenSurface()
        surf.setFormat(ctx.format())
        surf.create()
        if not ctx.makeCurrent(surf):
            return info
        major, minor = ctx.format().version()
        vendor, renderer, version = _gl_strings()
        ctx.doneCurrent()
        info.update(available=major >= 2, vendor=vendor, renderer=renderer or "OpenGL %d.%d" % (major, minor),
                    version=version or "%d.%d" % (major, minor),
                    software=any(s in renderer.lower() for s in SOFTWARE))
    except Exception:
        pass
    return info


def init(settings=None):
    """Decide o uso de OpenGL. Preferência: auto (padrão) | on | off, ou PIXELLAB_GL=0/1."""
    mode = os.environ.get("PIXELLAB_GL") or (settings.value("perf/gpu", "auto") if settings is not None else "auto")
    mode = {"0": "off", "1": "on"}.get(str(mode), str(mode))
    info = detect()
    if mode == "off":
        enabled = False
    elif mode == "on":
        enabled = info["available"]
    else:
        enabled = info["available"] and not info["software"]
    info["enabled"] = enabled
    info["mode"] = mode
    _state["enabled"] = enabled
    _state["info"] = info
    try:
        from ..core.hw import profile
        profile().gl = info
    except Exception:
        pass
    if enabled:
        from PyQt5.QtGui import QSurfaceFormat
        fmt = QSurfaceFormat.defaultFormat()
        fmt.setSamples(4)
        fmt.setSwapInterval(1)
        QSurfaceFormat.setDefaultFormat(fmt)
    return info


def enabled():
    return _state["enabled"]


def info():
    return _state["info"] or {}


def surface_base():
    """Classe base para as superfícies de desenho (OpenGL quando ativo)."""
    if enabled():
        from PyQt5.QtWidgets import QOpenGLWidget
        return QOpenGLWidget
    return QWidget


def install_render(cls):
    """Liga o método render() ao ciclo de pintura correto (OpenGL ou processador)."""
    from PyQt5.QtWidgets import QOpenGLWidget
    if issubclass(cls, QOpenGLWidget):
        cls.paintGL = lambda self: self.render()
    else:
        cls.paintEvent = lambda self, e: self.render()
    return cls


def gl_viewport():
    """Viewport OpenGL para o Quadro (QGraphicsView), ou None."""
    if not enabled():
        return None
    from PyQt5.QtWidgets import QOpenGLWidget
    return QOpenGLWidget()
