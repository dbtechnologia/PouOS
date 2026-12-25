"""Pastas de dados e configuração (padrão XDG, válido no Linux e no FreeBSD)."""
import os


def _xdg(var, fallback):
    base = os.environ.get(var) or os.path.join(os.path.expanduser("~"), fallback)
    path = os.path.join(base, "pixellab")
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass
    return path


def data_dir():
    return _xdg("XDG_DATA_HOME", os.path.join(".local", "share"))


def config_dir():
    return _xdg("XDG_CONFIG_HOME", ".config")


def edits_dir():
    p = os.path.join(data_dir(), "edits")
    os.makedirs(p, exist_ok=True)
    return p
