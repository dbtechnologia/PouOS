"""Perfil do computador e otimização automática.

Detecta sistema, arquitetura (i386, x86_64, ARM, RISC-V), 32/64 bits, núcleos,
memória, OpenCV/OpenCL, ONNX Runtime e (pela interface) a placa de vídeo, e
escolhe sozinho os parâmetros de desempenho: tamanho da pré-visualização,
blocos de processamento, threads e qual modelo de IA usar.
"""
import os
import platform
import struct
import subprocess


def _read(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def os_release():
    d = {}
    for line in _read("/etc/os-release").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip().strip('"')
    return d


def total_ram_mb():
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and size > 0:
            return int(pages * size / 1048576)
    except (ValueError, OSError, AttributeError):
        pass
    try:  # FreeBSD
        out = subprocess.check_output(["sysctl", "-n", "hw.physmem"], stderr=subprocess.DEVNULL, timeout=3)
        return int(int(out.strip()) / 1048576)
    except Exception:
        return 2048


def arch_name(machine):
    m = machine.lower()
    if m in ("i386", "i486", "i586", "i686", "x86"):
        return "i386"
    if m in ("x86_64", "amd64"):
        return "x86_64"
    if m in ("aarch64", "arm64"):
        return "arm64"
    if m.startswith("arm"):
        return "armhf"
    if m.startswith("riscv64"):
        return "riscv64"
    return m or "desconhecida"


def cpu_vendor():
    txt = _read("/proc/cpuinfo")
    if "GenuineIntel" in txt:
        return "Intel"
    if "AuthenticAMD" in txt:
        return "AMD"
    try:
        out = subprocess.check_output(["sysctl", "-n", "hw.model"], stderr=subprocess.DEVNULL, timeout=3).decode()
        if "Intel" in out:
            return "Intel"
        if "AMD" in out:
            return "AMD"
        return out.strip()[:40]
    except Exception:
        pass
    return platform.processor() or ""


class Profile:
    def __init__(self):
        osr = os_release()
        self.system = platform.system()            # Linux / FreeBSD
        self.distro = osr.get("PRETTY_NAME") or (self.system + " " + platform.release())
        self.distro_id = osr.get("ID", self.system.lower())
        self.is_pouos = "pouos" in (osr.get("ID", "") + " " + osr.get("ID_LIKE", "") + " " + osr.get("NAME", "")).lower()
        self.machine = platform.machine()
        self.arch = arch_name(self.machine)
        self.bits = struct.calcsize("P") * 8        # bits do próprio Python (o que limita a memória)
        self.cpus = os.cpu_count() or 1
        self.vendor = cpu_vendor()
        self.ram_mb = total_ram_mb()
        self.gl = None                               # preenchido pela interface (accel.py)
        self.cv = None
        self.cv_version = None
        self.cv_contrib = False
        self.opencl = False
        self.opencl_device = ""
        self.ort = False
        self.ort_providers = []
        self._probe_libs()
        self.choose()

    def _probe_libs(self):
        try:
            import cv2
            self.cv = cv2
            self.cv_version = cv2.__version__
            self.cv_contrib = hasattr(cv2, "xphoto") and hasattr(cv2, "ximgproc")
            try:
                self.opencl = bool(cv2.ocl.haveOpenCL())
                if self.opencl:
                    dev = cv2.ocl.Device.getDefault()
                    self.opencl_device = "%s (%s)" % (dev.name(), dev.vendorName())
            except Exception:
                self.opencl = False
        except Exception:
            self.cv = None
        try:
            import onnxruntime
            self.ort = True
            self.ort_providers = list(onnxruntime.get_available_providers())
        except Exception:
            self.ort = False

    def choose(self):
        """Escolhe os parâmetros de desempenho conforme o hardware."""
        low = self.bits == 32 or self.ram_mb < 3000
        mid = not low and (self.ram_mb < 7000 or self.cpus < 4)
        self.tier = "econômico" if low else ("equilibrado" if mid else "máximo")
        self.preview_side = 1200 if low else (1800 if mid else 2600)
        self.tile = 256 if low else 512
        self.threads = max(1, min(self.cpus, 4 if low else 16))
        self.max_pixels = 40e6 if self.bits == 32 else 200e6    # limite seguro de imagem
        self.undo_steps = 15 if low else 40
        self.segment_model = "u2netp" if low else "isnet"
        self.use_lama = self.ort and not low
        if self.cv is not None:
            try:
                self.cv.setNumThreads(self.threads)
                self.cv.ocl.setUseOpenCL(self.opencl)
            except Exception:
                pass

    def summary(self):
        lines = [
            ("Sistema", self.distro + ("  (pouOS detectado)" if self.is_pouos else "")),
            ("Arquitetura", "%s · %d bits · %s" % (self.arch, self.bits, self.vendor or self.machine)),
            ("Processador", "%d núcleo(s)" % self.cpus),
            ("Memória", "%.1f GB" % (self.ram_mb / 1024.0)),
            ("Placa de vídeo", self.gl.get("renderer", "?") + " — OpenGL " + self.gl.get("version", "?")
             if self.gl else "não verificada"),
            ("Aceleração da tela", ("ativa (OpenGL)" if self.gl and self.gl.get("enabled") else "desligada (desenho pelo processador)")),
            ("OpenCV", ("%s%s" % (self.cv_version, " + módulos extras" if self.cv_contrib else "")) if self.cv else "não instalado (usando alternativas)"),
            ("OpenCL (GPU no processamento)", self.opencl_device if self.opencl else "indisponível"),
            ("ONNX Runtime", ", ".join(self.ort_providers) if self.ort else "não instalado (IA via OpenCV)"),
            ("Perfil automático", "%s — prévia %d px, blocos %d px, %d threads" % (self.tier, self.preview_side, self.tile, self.threads)),
        ]
        return lines


_profile = None


def profile():
    global _profile
    if _profile is None:
        _profile = Profile()
    return _profile
