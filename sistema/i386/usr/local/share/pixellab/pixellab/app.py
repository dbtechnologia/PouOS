"""Janela principal do PixelLab."""
import os
import sys

from . import __version__, APP_NAME


def _check_deps():
    missing = []
    for mod, pkg in (("PyQt5", "PyQt5"), ("numpy", "numpy"), ("PIL", "Pillow")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        msg = ("PixelLab: faltam dependências: %s\n\n"
               "Debian/Ubuntu: sudo apt install python3-pyqt5 python3-numpy python3-pil\n"
               "FreeBSD:       sudo pkg install py311-qt5-pyqt py311-numpy py311-pillow\n" % ", ".join(missing))
        sys.stderr.write(msg)
        return False
    return True


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    if "--version" in argv:
        print("%s %s" % (APP_NAME, __version__))
        return 0
    if len(argv) > 1 and argv[1] == "--cli":
        from .cli import main as cli_main
        return cli_main(argv[2:])
    if len(argv) > 1 and argv[1] in ("--servico", "--serviço", "--service"):
        from .service import main as svc
        return svc(argv[2:])
    if len(argv) > 1 and argv[1] == "--thumbnail":
        from .cli import thumbnail
        return thumbnail(argv[2:])
    if "--help" in argv or "-h" in argv:
        print("Uso: pixellab [arquivo...]\n"
              "     pixellab --cli <comando> [opções] arquivos   (IA e edição sem janela)\n\n"
              "  arquivo     imagem (.png .jpg .webp .tif ...), projeto .plab ou quadro .plboard\n"
              "  --cli       comandos: remover-fundo, aprimorar, ampliar, ruido, reparar, efeito, look,\n"
              "              comando \"<pedido em português>\", gerar, info, modelos, importar-modelos, baixar-modelos\n"
              "  --version   mostra a versão\n")
        return 0
    if not _check_deps():
        return 1
    from PyQt5.QtCore import Qt, QCoreApplication, QSettings
    st = QSettings("PixelLab", "PixelLab")
    try:
        scale = float(st.value("ui/scale", 1.0))
    except (TypeError, ValueError):
        scale = 1.0
    if abs(scale - 1.0) > 0.01 and "QT_SCALE_FACTOR" not in os.environ:
        os.environ["QT_SCALE_FACTOR"] = "%.2f" % scale
    os.environ.setdefault("PIXELLAB_AI_BACKEND", str(st.value("ai/backend", "auto")))
    QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    from PyQt5.QtWidgets import QApplication
    app = QApplication(argv)
    from .ui import accel
    accel.init(st)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("PixelLab")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("pixellab")
    try:   # botões e diálogos padrão do Qt no idioma do sistema (pacote qttranslations5-l10n)
        from PyQt5.QtCore import QTranslator, QLibraryInfo, QLocale
        app._qt_tr = QTranslator()
        if app._qt_tr.load(QLocale.system(), "qtbase", "_", QLibraryInfo.location(QLibraryInfo.TranslationsPath)):
            app.installTranslator(app._qt_tr)
    except Exception:
        pass
    from .ui.mainwindow import MainWindow
    from .ui import theme
    win = MainWindow()
    app.setWindowIcon(theme.app_icon())
    win.show()
    for a in argv[1:]:
        if not a.startswith("-") and os.path.exists(a):
            win.open_any(a)
    return app.exec_()
