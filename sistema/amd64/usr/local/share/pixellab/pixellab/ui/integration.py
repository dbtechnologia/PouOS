"""Integração com gerenciadores de arquivos (Nautilus/Files, Nemo, Caja, Dolphin, Thunar)."""
import os
import shutil

ACTIONS = [
    ("remover-fundo", "Remover fundo com PixelLab", "remover-fundo"),
    ("remover-texto", "Remover textos e logomarcas com PixelLab", "remover-texto"),
    ("aprimorar", "Aprimorar com PixelLab", "aprimorar"),
    ("ampliar", "Ampliar 2× com PixelLab", "ampliar --fator 2"),
    ("vetorizar", "Vetorizar (SVG) com PixelLab", "vetorizar"),
]
MIMES = "image/png;image/jpeg;image/webp;image/tiff;image/bmp;"


def _launcher():
    return shutil.which("pixellab") or "pixellab"


def install_user_actions():
    home = os.path.expanduser("~")
    xdg = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    exe = _launcher()
    done = []
    # Nautilus / Files (GNOME) e Caja (MATE): scripts
    for d in (os.path.join(xdg, "nautilus", "scripts"), os.path.join(home, ".config", "caja", "scripts")):
        os.makedirs(d, exist_ok=True)
        for _id, title, cmd in ACTIONS:
            p = os.path.join(d, title)
            with open(p, "w", encoding="utf-8") as f:
                f.write('#!/bin/sh\nexport PIXELLAB_NOTIFY=1\nIFS="\n"\n%s --cli %s $NAUTILUS_SCRIPT_SELECTED_FILE_PATHS $CAJA_SCRIPT_SELECTED_FILE_PATHS\n'
                        % (exe, cmd))
            os.chmod(p, 0o755)
        done.append(d)
    # Nemo (Cinnamon)
    d = os.path.join(xdg, "nemo", "actions")
    os.makedirs(d, exist_ok=True)
    for _id, title, cmd in ACTIONS:
        with open(os.path.join(d, "pixellab-%s.nemo_action" % _id), "w", encoding="utf-8") as f:
            f.write("[Nemo Action]\nName=%s\nComment=%s\nExec=env PIXELLAB_NOTIFY=1 %s --cli %s %%F\n"
                    "Icon-Name=pixellab\nSelection=notnone\nMimetypes=%s\n" % (title, title, exe, cmd, MIMES))
    done.append(d)
    # Dolphin (KDE 5 e 6)
    for d in (os.path.join(xdg, "kio", "servicemenus"), os.path.join(xdg, "kservices5", "ServiceMenus")):
        os.makedirs(d, exist_ok=True)
        lines = ["[Desktop Entry]", "Type=Service", "MimeType=%s" % MIMES, "X-KDE-ServiceTypes=KonqPopupMenu/Plugin",
                 "Actions=" + ";".join(a[0] for a in ACTIONS) + ";", "X-KDE-Submenu=PixelLab", ""]
        for _id, title, cmd in ACTIONS:
            lines += ["[Desktop Action %s]" % _id, "Name=%s" % title.replace(" com PixelLab", ""), "Icon=pixellab",
                      "Exec=env PIXELLAB_NOTIFY=1 %s --cli %s %%F" % (exe, cmd), ""]
        p = os.path.join(d, "pixellab.desktop")
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        os.chmod(p, 0o755)
        done.append(d)
    # Thunar (XFCE): acrescenta ações personalizadas sem apagar as existentes
    uca = os.path.join(home, ".config", "Thunar", "uca.xml")
    if os.path.exists(uca):
        with open(uca, "r", encoding="utf-8") as f:
            xml = f.read()
        if "pixellab --cli" not in xml and "</actions>" in xml:
            items = "".join(
                "<action><icon>pixellab</icon><name>%s</name><unique-id>pixellab-%s</unique-id>"
                "<command>env PIXELLAB_NOTIFY=1 %s --cli %s %%F</command><description>%s</description>"
                "<patterns>*.png;*.jpg;*.jpeg;*.webp;*.tif;*.tiff;*.bmp</patterns><image-files/></action>\n"
                % (title, _id, exe, cmd, title) for _id, title, cmd in ACTIONS)
            with open(uca, "w", encoding="utf-8") as f:
                f.write(xml.replace("</actions>", items + "</actions>"))
            done.append(uca)
    return done
