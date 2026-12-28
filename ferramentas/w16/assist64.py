#!/usr/local/bin/python3.12
"""Assistant pouOS : accueil du système Live et installation graphique.

    pouos-assistant              accueil : Essayer / Installer
    pouos-assistant --installer  directement l'installation

L'installation elle-même est faite par pou-install --auto (lancé via doas) ;
cet assistant ne fait que recueillir les choix et afficher la progression.
POUOS_SIMULATION=1 : disques fictifs et installation simulée (tests).
"""
import json
import os, re, shlex, subprocess, sys
from PyQt6.QtCore import Qt, QProcess, QSize, QTimer, QObject, QEvent
from PyQt6.QtGui import QFont, QPixmap, QPainter, QColor, QPen, QIcon, QShortcut, QKeySequence, QPalette
from PyQt6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QComboBox, QLineEdit, QCheckBox, QRadioButton,
    QButtonGroup, QProgressBar, QPlainTextEdit, QFrame, QSpinBox, QGridLayout,
    QListWidget, QListWidgetItem, QMessageBox, QSizePolicy, QScrollArea)

SIMULATION = os.environ.get("POUOS_SIMULATION") == "1"
INSTALL = "/usr/local/sbin/pou-install"
ACCENT = "#3B47C4"

# ---------------------------------------------------------------------------
# Traductions (français = langue source)
LANGUES = [("fr", "Français"), ("ptbr", "Português (Brasil)"), ("pt", "Português (Portugal)"),
           ("es", "Español"), ("it", "Italiano"), ("de", "Deutsch"), ("pl", "Polski"),
           ("ja", "日本語"), ("en", "English")]
FUSEAU_PAR_LANGUE = {"fr": "Europe/Paris", "ptbr": "America/Sao_Paulo", "pt": "Europe/Lisbon",
                     "es": "Europe/Madrid", "it": "Europe/Rome", "de": "Europe/Berlin",
                     "pl": "Europe/Warsaw", "ja": "Asia/Tokyo", "en": "America/New_York"}

T = {
 "titre":        {"fr": "Bienvenue dans pouOS", "ptbr": "Bem-vindo ao pouOS", "en": "Welcome to pouOS"},
 "sous_titre":   {"fr": "Essayez le système sans rien modifier, ou installez-le sur cet ordinateur.",
                  "ptbr": "Experimente o sistema sem alterar nada, ou instale-o neste computador.",
                  "en": "Try the system without changing anything, or install it on this computer."},
 "essayer":      {"fr": "Essayer pouOS", "ptbr": "Experimentar o pouOS", "en": "Try pouOS"},
 "essayer_d":    {"fr": "Tout fonctionne depuis la clé. Rien n'est écrit sur vos disques.",
                  "ptbr": "Tudo roda do pendrive. Nada é gravado nos seus discos.",
                  "en": "Everything runs from the USB stick. Nothing is written to your disks."},
 "installer":    {"fr": "Installer pouOS", "ptbr": "Instalar o pouOS", "en": "Install pouOS"},
 "installer_d":  {"fr": "Sur un SSD, un disque dur ou une carte SD, seul ou à côté de Windows.",
                  "ptbr": "Num SSD, HD ou cartão SD, sozinho ou ao lado do Windows.",
                  "en": "On an SSD, hard disk or SD card, alone or next to Windows."},
 "ne_plus":      {"fr": "Ne plus afficher au démarrage", "ptbr": "Não mostrar de novo ao iniciar", "en": "Don't show again at startup"},
 "langue":       {"fr": "Langue", "ptbr": "Idioma", "en": "Language"},
 "etapes":       {"fr": ["Langue", "Disque", "Méthode", "Compte", "Résumé", "Installation"],
                  "ptbr": ["Idioma", "Disco", "Método", "Conta", "Resumo", "Instalação"],
                  "en": ["Language", "Disk", "Method", "Account", "Summary", "Install"]},
 "p_langue":     {"fr": "Langue, clavier et fuseau horaire", "ptbr": "Idioma, teclado e fuso horário", "en": "Language, keyboard and time zone"},
 "fuseau":       {"fr": "Fuseau horaire", "ptbr": "Fuso horário", "en": "Time zone"},
 "clavier_note": {"fr": "Le clavier suit la langue choisie (modifiable ensuite dans Réglages).",
                  "ptbr": "O teclado segue o idioma escolhido (pode ser alterado depois em Ajustes).",
                  "en": "The keyboard follows the chosen language (can be changed later in Settings)."},
 "p_disque":     {"fr": "Où installer pouOS ?", "ptbr": "Onde instalar o pouOS?", "en": "Where should pouOS be installed?"},
 "rien_modifie": {"fr": "Rien n'est modifié avant l'écran Résumé.", "ptbr": "Nada é alterado antes da tela Resumo.", "en": "Nothing is changed before the Summary screen."},
 "actualiser":   {"fr": "Actualiser", "ptbr": "Atualizar", "en": "Refresh"},
 "aucun_disque": {"fr": "Aucun disque trouvé. Branchez un disque puis cliquez sur Actualiser.",
                  "ptbr": "Nenhum disco encontrado. Conecte um disco e clique em Atualizar.",
                  "en": "No disk found. Connect a disk, then click Refresh."},
 "libre":        {"fr": "libres", "ptbr": "livres", "en": "free"},
 "p_methode":    {"fr": "Comment installer ?", "ptbr": "Como instalar?", "en": "How to install?"},
 "effacer":      {"fr": "Effacer le disque et installer", "ptbr": "Apagar o disco e instalar", "en": "Erase the disk and install"},
 "effacer_d":    {"fr": "Tout le contenu du disque sera supprimé.", "ptbr": "Todo o conteúdo do disco será apagado.", "en": "Everything on the disk will be deleted."},
 "cote":         {"fr": "Installer à côté du système existant", "ptbr": "Instalar ao lado do sistema existente", "en": "Install next to the existing system"},
 "cote_d":       {"fr": "Utilise l'espace libre (20 Go minimum). Réduisez d'abord la partition dans Windows.",
                  "ptbr": "Usa o espaço livre (mínimo 20 GB). Reduza antes a partição no Windows.",
                  "en": "Uses free space (20 GB minimum). Shrink the partition in Windows first."},
 "cote_indispo": {"fr": "Indisponible : il faut 20 Go libres sur ce disque.",
                  "ptbr": "Indisponível: é preciso 20 GB livres neste disco.",
                  "en": "Unavailable: needs 20 GB of free space on this disk."},
 "manuel":       {"fr": "Partitionnement manuel (avancé)", "ptbr": "Particionamento manual (avançado)", "en": "Manual partitioning (advanced)"},
 "manuel_d":     {"fr": "Ouvre l'Utilitaire de disque de pouOS : choisissez, créez et formatez les partitions.",
                  "ptbr": "Abre o Utilitário de Disco do pouOS: escolha, crie e formate as partições.",
                  "en": "Opens the pouOS Disk Utility: choose, create and format the partitions."},
 "avance":       {"fr": "Options avancées", "ptbr": "Opções avançadas", "en": "Advanced options"},
 "fs":           {"fr": "Système de fichiers", "ptbr": "Sistema de arquivos", "en": "File system"},
 "fs_auto":      {"fr": "Automatique", "ptbr": "Automático", "en": "Automatic"},
 "fs_zfs":       {"fr": "ZFS (instantanés, retour arrière)", "ptbr": "ZFS (snapshots, voltar atrás)", "en": "ZFS (snapshots, rollback)"},
 "fs_ufs":       {"fr": "UFS (léger, peu de mémoire)", "ptbr": "UFS (leve, pouca memória)", "en": "UFS (light, low memory)"},
 "swap":         {"fr": "Mémoire d'échange (Go, 0 = automatique)", "ptbr": "Memória de troca (GB, 0 = automático)", "en": "Swap (GB, 0 = automatic)"},
 "p_compte":     {"fr": "Votre compte", "ptbr": "Sua conta", "en": "Your account"},
 "nom":          {"fr": "Nom complet", "ptbr": "Nome completo", "en": "Full name"},
 "login":        {"fr": "Nom d'utilisateur", "ptbr": "Nome de usuário", "en": "User name"},
 "mdp":          {"fr": "Mot de passe", "ptbr": "Senha", "en": "Password"},
 "mdp2":         {"fr": "Confirmez le mot de passe", "ptbr": "Confirme a senha", "en": "Confirm password"},
 "machine":      {"fr": "Nom de l'ordinateur", "ptbr": "Nome do computador", "en": "Computer name"},
 "auto_login":   {"fr": "Ouvrir la session sans mot de passe", "ptbr": "Entrar sem pedir senha", "en": "Log in without a password"},
 "admin_note":   {"fr": "Ce compte sera administrateur de l'ordinateur.", "ptbr": "Esta conta será administradora do computador.", "en": "This account will be the computer's administrator."},
 "p_resume":     {"fr": "Résumé", "ptbr": "Resumo", "en": "Summary"},
 "compris":      {"fr": "J'ai compris que le disque sera entièrement effacé.", "ptbr": "Entendi que o disco será totalmente apagado.", "en": "I understand the disk will be completely erased."},
 "p_install":    {"fr": "Installation de pouOS", "ptbr": "Instalando o pouOS", "en": "Installing pouOS"},
 "p_fin":        {"fr": "pouOS est installé", "ptbr": "O pouOS está instalado", "en": "pouOS is installed"},
 "fin_d":        {"fr": "Retirez la clé ou le DVD, puis redémarrez.", "ptbr": "Retire o pendrive ou o DVD e reinicie.", "en": "Remove the USB stick or DVD, then restart."},
 "redemarrer":   {"fr": "Redémarrer", "ptbr": "Reiniciar", "en": "Restart"},
 "plus_tard":    {"fr": "Plus tard", "ptbr": "Mais tarde", "en": "Later"},
 "retour":       {"fr": "Retour", "ptbr": "Voltar", "en": "Back"},
 "continuer":    {"fr": "Continuer", "ptbr": "Continuar", "en": "Continue"},
 "lancer":       {"fr": "Installer", "ptbr": "Instalar", "en": "Install"},
 "annuler":      {"fr": "Annuler", "ptbr": "Cancelar", "en": "Cancel"},
 "erreur":       {"fr": "L'installation a échoué", "ptbr": "A instalação falhou", "en": "Installation failed"},
 "err_mdp":      {"fr": "Les mots de passe sont vides ou différents.", "ptbr": "As senhas estão vazias ou diferentes.", "en": "Passwords are empty or do not match."},
 "err_login":    {"fr": "Nom d'utilisateur : minuscules, chiffres, - ou _ (32 caractères max).",
                  "ptbr": "Nome de usuário: minúsculas, números, - ou _ (máx. 32 caracteres).",
                  "en": "User name: lowercase letters, digits, - or _ (32 characters max)."},
 "r_disque":     {"fr": "Disque", "ptbr": "Disco", "en": "Disk"},
 "r_methode":    {"fr": "Méthode", "ptbr": "Método", "en": "Method"},
 "r_compte":     {"fr": "Compte", "ptbr": "Conta", "en": "Account"},
 "r_demarrage":  {"fr": "Démarrage", "ptbr": "Inicialização", "en": "Boot"},
}


# Langues complémentaires de l'écran de bienvenue et de l'installateur (es, it, de, pl, ja)
EXTRA = {
 "titre": ("Bienvenido a pouOS", "Benvenuto in pouOS", "Willkommen bei pouOS", "Witamy w pouOS", "pouOS へようこそ"),
 "sous_titre": ("Pruebe el sistema sin cambiar nada, o instálelo en este ordenador.", "Provi il sistema senza modificare nulla, oppure lo installi su questo computer.", "Testen Sie das System, ohne etwas zu ändern, oder installieren Sie es auf diesem Computer.", "Wypróbuj system bez żadnych zmian lub zainstaluj go na tym komputerze.", "何も変更せずに試すか、このコンピュータにインストールします。"),
 "essayer": ("Probar pouOS", "Prova pouOS", "pouOS ausprobieren", "Wypróbuj pouOS", "pouOS を試す"),
 "essayer_d": ("Todo funciona desde la memoria USB. No se escribe nada en sus discos.", "Tutto funziona dalla chiavetta. Nulla viene scritto sui dischi.", "Alles läuft vom USB-Stick. Auf Ihre Festplatten wird nichts geschrieben.", "Wszystko działa z pendrive'a. Na dyskach nic nie jest zapisywane.", "すべてUSBメモリから動作します。ディスクには何も書き込まれません。"),
 "installer": ("Instalar pouOS", "Installa pouOS", "pouOS installieren", "Zainstaluj pouOS", "pouOS をインストール"),
 "installer_d": ("En un SSD, disco duro o tarjeta SD, solo o junto a Windows.", "Su SSD, disco fisso o scheda SD, da solo o accanto a Windows.", "Auf SSD, Festplatte oder SD-Karte, allein oder neben Windows.", "Na dysku SSD, HDD lub karcie SD, samodzielnie lub obok Windows.", "SSD、HDD、SDカードに単独またはWindowsと並べてインストールします。"),
 "ne_plus": ("No mostrar de nuevo al iniciar", "Non mostrare più all'avvio", "Beim Start nicht mehr anzeigen", "Nie pokazuj ponownie przy uruchomieniu", "起動時に表示しない"),
 "langue": ("Idioma", "Lingua", "Sprache", "Język", "言語"),
 "etapes": (["Idioma", "Disco", "Método", "Cuenta", "Resumen", "Instalación"], ["Lingua", "Disco", "Metodo", "Account", "Riepilogo", "Installazione"], ["Sprache", "Laufwerk", "Methode", "Konto", "Übersicht", "Installation"], ["Język", "Dysk", "Metoda", "Konto", "Podsumowanie", "Instalacja"], ["言語", "ディスク", "方法", "アカウント", "概要", "インストール"]),
 "p_langue": ("Idioma, teclado y zona horaria", "Lingua, tastiera e fuso orario", "Sprache, Tastatur und Zeitzone", "Język, klawiatura i strefa czasowa", "言語、キーボード、タイムゾーン"),
 "fuseau": ("Zona horaria", "Fuso orario", "Zeitzone", "Strefa czasowa", "タイムゾーン"),
 "clavier_note": ("El teclado sigue el idioma elegido (se puede cambiar luego en Ajustes).", "La tastiera segue la lingua scelta (modificabile poi in Impostazioni).", "Die Tastatur folgt der gewählten Sprache (später in den Einstellungen änderbar).", "Klawiatura odpowiada wybranemu językowi (można to zmienić później w Ustawieniach).", "キーボードは選択した言語に合わせます(あとで設定から変更できます)。"),
 "p_disque": ("¿Dónde instalar pouOS?", "Dove installare pouOS?", "Wo soll pouOS installiert werden?", "Gdzie zainstalować pouOS?", "pouOS をどこにインストールしますか?"),
 "rien_modifie": ("No se modifica nada antes de la pantalla Resumen.", "Nulla viene modificato prima della schermata Riepilogo.", "Vor der Übersicht wird nichts verändert.", "Nic nie jest zmieniane przed ekranem podsumowania.", "概要画面の前には何も変更されません。"),
 "actualiser": ("Actualizar", "Aggiorna", "Aktualisieren", "Odśwież", "更新"),
 "aucun_disque": ("No se encontró ningún disco. Conecte uno y pulse Actualizar.", "Nessun disco trovato. Collega un disco e premi Aggiorna.", "Kein Laufwerk gefunden. Schließen Sie eines an und klicken Sie auf Aktualisieren.", "Nie znaleziono dysku. Podłącz dysk i kliknij Odśwież.", "ディスクが見つかりません。接続して「更新」を押してください。"),
 "libre": ("libres", "liberi", "frei", "wolne", "空き"),
 "p_methode": ("¿Cómo instalar?", "Come installare?", "Wie installieren?", "Jak zainstalować?", "インストール方法"),
 "effacer": ("Borrar el disco e instalar", "Cancella il disco e installa", "Laufwerk löschen und installieren", "Wyczyść dysk i zainstaluj", "ディスクを消去してインストール"),
 "effacer_d": ("Se borrará todo el contenido del disco.", "Tutto il contenuto del disco verrà eliminato.", "Der gesamte Inhalt des Laufwerks wird gelöscht.", "Cała zawartość dysku zostanie usunięta.", "ディスクの内容はすべて削除されます。"),
 "cote": ("Instalar junto al sistema existente", "Installa accanto al sistema esistente", "Neben dem vorhandenen System installieren", "Zainstaluj obok istniejącego systemu", "既存のシステムと並べてインストール"),
 "cote_d": ("Usa el espacio libre (mínimo 20 GB). Reduzca antes la partición en Windows.", "Usa lo spazio libero (minimo 20 GB). Riduci prima la partizione in Windows.", "Nutzt freien Platz (mind. 20 GB). Verkleinern Sie zuerst die Partition in Windows.", "Używa wolnego miejsca (min. 20 GB). Najpierw zmniejsz partycję w Windows.", "空き領域(最低20GB)を使用します。先にWindowsでパーティションを縮小してください。"),
 "cote_indispo": ("No disponible: hacen falta 20 GB libres en este disco.", "Non disponibile: servono 20 GB liberi su questo disco.", "Nicht verfügbar: 20 GB freier Platz auf diesem Laufwerk nötig.", "Niedostępne: potrzeba 20 GB wolnego miejsca na tym dysku.", "利用不可:このディスクには20GBの空きが必要です。"),
 "manuel": ("Particionado manual (avanzado)", "Partizionamento manuale (avanzato)", "Manuelle Partitionierung (erweitert)", "Ręczne partycjonowanie (zaawansowane)", "手動パーティション設定(上級)"),
 "manuel_d": ("Abre la Utilidad de Discos de pouOS: elija, cree y formatee las particiones.", "Apre l'Utility Disco di pouOS: scegli, crea e formatta le partizioni.", "Öffnet das Festplattendienstprogramm von pouOS: Partitionen wählen, anlegen und formatieren.", "Otwiera Narzędzie dyskowe pouOS: wybierz, utwórz i sformatuj partycje.", "pouOS のディスクユーティリティを開きます:パーティションを選択・作成・フォーマットします。"),
 "avance": ("Opciones avanzadas", "Opzioni avanzate", "Erweiterte Optionen", "Opcje zaawansowane", "詳細オプション"),
 "fs": ("Sistema de archivos", "File system", "Dateisystem", "System plików", "ファイルシステム"),
 "fs_auto": ("Automático", "Automatico", "Automatisch", "Automatyczny", "自動"),
 "fs_zfs": ("ZFS (instantáneas, retroceso)", "ZFS (snapshot, ripristino)", "ZFS (Schnappschüsse, Zurücksetzen)", "ZFS (migawki, cofanie)", "ZFS(スナップショット、ロールバック)"),
 "fs_ufs": ("UFS (ligero, poca memoria)", "UFS (leggero, poca memoria)", "UFS (leicht, wenig Speicher)", "UFS (lekki, mało pamięci)", "UFS(軽量、少メモリ)"),
 "swap": ("Memoria de intercambio (GB, 0 = automático)", "Memoria di swap (GB, 0 = automatico)", "Auslagerungsspeicher (GB, 0 = automatisch)", "Pamięć wymiany (GB, 0 = automatycznie)", "スワップ(GB、0 = 自動)"),
 "p_compte": ("Su cuenta", "Il suo account", "Ihr Konto", "Twoje konto", "アカウント"),
 "nom": ("Nombre completo", "Nome completo", "Vollständiger Name", "Imię i nazwisko", "氏名"),
 "login": ("Nombre de usuario", "Nome utente", "Benutzername", "Nazwa użytkownika", "ユーザー名"),
 "mdp": ("Contraseña", "Password", "Passwort", "Hasło", "パスワード"),
 "mdp2": ("Confirme la contraseña", "Conferma la password", "Passwort bestätigen", "Potwierdź hasło", "パスワード(確認)"),
 "machine": ("Nombre del ordenador", "Nome del computer", "Computername", "Nazwa komputera", "コンピュータ名"),
 "auto_login": ("Iniciar sesión sin contraseña", "Accedi senza password", "Ohne Passwort anmelden", "Zaloguj bez hasła", "パスワードなしでログイン"),
 "admin_note": ("Esta cuenta será la administradora del ordenador.", "Questo account sarà l'amministratore del computer.", "Dieses Konto wird der Administrator des Computers.", "To konto będzie administratorem komputera.", "このアカウントがコンピュータの管理者になります。"),
 "p_resume": ("Resumen", "Riepilogo", "Übersicht", "Podsumowanie", "概要"),
 "compris": ("Entiendo que el disco se borrará por completo.", "Ho capito che il disco verrà cancellato completamente.", "Ich verstehe, dass das Laufwerk vollständig gelöscht wird.", "Rozumiem, że dysk zostanie całkowicie wyczyszczony.", "ディスクが完全に消去されることを理解しました。"),
 "p_install": ("Instalando pouOS", "Installazione di pouOS", "pouOS wird installiert", "Instalowanie pouOS", "pouOS をインストール中"),
 "p_fin": ("pouOS está instalado", "pouOS è installato", "pouOS ist installiert", "pouOS został zainstalowany", "pouOS をインストールしました"),
 "fin_d": ("Retire la memoria USB o el DVD y reinicie.", "Rimuovi la chiavetta o il DVD e riavvia.", "Entfernen Sie den Stick oder die DVD und starten Sie neu.", "Wyjmij pendrive lub płytę DVD i uruchom ponownie.", "USBメモリまたはDVDを取り出して再起動してください。"),
 "redemarrer": ("Reiniciar", "Riavvia", "Neu starten", "Uruchom ponownie", "再起動"),
 "plus_tard": ("Más tarde", "Più tardi", "Später", "Później", "あとで"),
 "retour": ("Atrás", "Indietro", "Zurück", "Wstecz", "戻る"),
 "continuer": ("Continuar", "Continua", "Weiter", "Dalej", "続ける"),
 "lancer": ("Instalar", "Installa", "Installieren", "Zainstaluj", "インストール"),
 "annuler": ("Cancelar", "Annulla", "Abbrechen", "Anuluj", "キャンセル"),
 "erreur": ("La instalación falló", "Installazione non riuscita", "Installation fehlgeschlagen", "Instalacja nie powiodła się", "インストールに失敗しました"),
 "err_mdp": ("Las contraseñas están vacías o no coinciden.", "Le password sono vuote o diverse.", "Die Passwörter sind leer oder stimmen nicht überein.", "Hasła są puste lub różne.", "パスワードが空か、一致しません。"),
 "err_login": ("Usuario: minúsculas, números, - o _ (máx. 32 caracteres).", "Nome utente: minuscole, numeri, - o _ (max 32 caratteri).", "Benutzername: Kleinbuchstaben, Ziffern, - oder _ (max. 32 Zeichen).", "Nazwa użytkownika: małe litery, cyfry, - lub _ (maks. 32 znaki).", "ユーザー名:小文字、数字、- または _(最大32文字)。"),
 "r_disque": ("Disco", "Disco", "Laufwerk", "Dysk", "ディスク"),
 "r_methode": ("Método", "Metodo", "Methode", "Metoda", "方法"),
 "r_compte": ("Cuenta", "Account", "Konto", "Konto", "アカウント"),
 "r_demarrage": ("Arranque", "Avvio", "Start", "Uruchamianie", "起動"),
}
ATOUTS = {
 "fr": "Canivete (Linux, Windows) · Eau (graphisme Vulkan/OpenGL) · IA locale hors ligne · performance en temps réel · sauvegarde automatique",
 "ptbr": "Canivete (Linux, Windows) · Eau (gráficos Vulkan/OpenGL) · IA local offline · desempenho em tempo real · backup automático",
 "en": "Canivete (Linux, Windows) · Eau (Vulkan/OpenGL graphics) · offline local AI · real-time performance · automatic backup",
 "es": "Canivete (Linux, Windows) · Eau (gráficos Vulkan/OpenGL) · IA local sin conexión · rendimiento en tiempo real · copia automática",
 "it": "Canivete (Linux, Windows) · Eau (grafica Vulkan/OpenGL) · IA locale offline · prestazioni in tempo reale · backup automatico",
 "de": "Canivete (Linux, Windows) · Eau (Vulkan/OpenGL-Grafik) · lokale KI offline · Echtzeit-Leistung · automatische Sicherung",
 "pl": "Canivete (Linux, Windows) · Eau (grafika Vulkan/OpenGL) · lokalna AI offline · wydajność w czasie rzeczywistym · automatyczna kopia",
 "ja": "Canivete(Linux・Windows)・Eau(Vulkan/OpenGL)・オフラインのローカルAI・リアルタイム性能・自動バックアップ",
 "pt": "Canivete (Linux, Windows) · Eau (gráficos Vulkan/OpenGL) · IA local offline · desempenho em tempo real · cópia automática",
}

for _k, _v in EXTRA.items():
    for _code, _val in zip(("es", "it", "de", "pl", "ja"), _v):
        T[_k][_code] = _val
T["atouts"] = ATOUTS


T["mac_titre"] = {"fr": "Ce PC est un Mac (%s)", "ptbr": "Este computador é um Mac (%s)", "es": "Este equipo es un Mac (%s)", "it": "Questo computer è un Mac (%s)", "de": "Dieser Rechner ist ein Mac (%s)", "pl": "Ten komputer to Mac (%s)", "ja": "このコンピュータは Mac です(%s)", "en": "This computer is a Mac (%s)"}
T["mac_compris"] = {"fr": "J'ai compris : je continue quand même", "ptbr": "Entendi: continuar mesmo assim", "es": "Lo entiendo: continuar de todos modos", "it": "Ho capito: continua comunque", "de": "Verstanden: trotzdem fortfahren", "pl": "Rozumiem: kontynuuj mimo to", "ja": "理解しました。それでも続行します", "en": "I understand: continue anyway"}


def verif_mac(langue):
    """Avis de pou-mac (vide si ce n'est pas un Mac)."""
    try:
        r = subprocess.run(["/usr/local/bin/pou-mac", "--lang", langue], capture_output=True, text=True, timeout=8)
        d = json.loads(r.stdout or "{}")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}
    return d if d.get("mac") else {}


def tr(cle, langue):
    d = T[cle]
    if langue in d:
        return d[langue]
    if langue == "pt" and "ptbr" in d:
        return d["ptbr"]
    return d.get("en") if langue != "fr" and "en" in d else d["fr"]


def taille_lisible(octets, langue="fr"):
    unites = ("o", "Ko", "Mo", "Go", "To") if langue == "fr" else ("B", "KB", "MB", "GB", "TB")
    o = float(octets)
    for unite in unites:
        if o < 1000 or unite == unites[-1]:
            texte = f"{o:.1f}" if o < 10 else f"{o:.0f}"
            if langue != "en":
                texte = texte.replace(".", ",")
            return f"{texte} {unite}"
        o /= 1000


def kenv(nom):
    try:
        return subprocess.run(["kenv", "-q", nom], capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def langue_initiale():
    l = kenv("pou.lang")
    if l in dict(LANGUES):
        return l
    lang = os.environ.get("LANG", "fr_FR")
    for code, pref in (("ptbr", "pt_BR"), ("pt", "pt_PT"), ("es", "es"), ("it", "it"), ("de", "de"),
                       ("pl", "pl"), ("ja", "ja"), ("en", "en"), ("fr", "fr")):
        if lang.startswith(pref):
            return code
    return "fr"


def lister_disques():
    if SIMULATION:
        return [("nvd0", "Samsung SSD 980 PRO", 512_110_190_592, 0, 1),
                ("ada0", "ST1000DM010-2EP102", 1_000_204_886_016, 120_000_000_000, 1),
                ("da1", "SanDisk Ultra", 64_023_257_088, 0, 0)]
    out = subprocess.run([INSTALL, "--lister-disques"], capture_output=True, text=True).stdout
    disques = []
    for ligne in out.splitlines():
        p = ligne.split("|")
        if len(p) == 5:
            disques.append((p[0], p[1], int(p[2]), int(p[3]), int(p[4])))
    return disques


def logo_pou(taille=72, couleur=None):
    """Le pou de pouOS, dessiné en trait continu (même tracé que le logotype)."""
    couleur = couleur or couleurs()["accent"]
    pm = QPixmap(taille, taille)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    k = taille / 24
    pen = QPen(QColor(couleur), 1.6 * k, cap=Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawEllipse(int((12 - 4.2) * k), int((14.5 - 5.5) * k), int(8.4 * k), int(11 * k))
    p.drawEllipse(int((12 - 2.1) * k), int((6.6 - 2.1) * k), int(4.2 * k), int(4.2 * k))
    for (a, b, c, d) in [(8.2, 12.6, 15.8, 12.6), (8, 15.4, 16, 15.4), (8.7, 18.2, 15.3, 18.2),
                         (8, 12, 4.5, 10.4), (7.8, 14.6, 4, 14.6), (8.3, 17, 4.8, 19),
                         (16, 12, 19.5, 10.4), (16.2, 14.6, 20, 14.6), (15.7, 17, 19.2, 19),
                         (11, 4.7, 9.6, 2.6), (13, 4.7, 14.4, 2.6)]:
        p.drawLine(int(a * k), int(b * k), int(c * k), int(d * k))
    p.end()
    return pm


def sombre():
    """Vrai si le thème du système est sombre (suit le thème en direct)."""
    return QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128


def couleurs():
    if sombre():
        return dict(txt="#ECEEF5", fond="#1C1E26", barre="#252833", carte="#2A2D3A", bord="#3A3E50", sous="#B6BACB", petit="#9AA0B4",
                    bouton="#343849", bouton_h="#42475C", champ="#232632", bord_champ="#454A60", chunk_bg="#343849", danger="#FF8A80",
                    actif="#AEB6FF", fait="#ECEEF5", todo="#8E94A8", prim_h="#4C58D8", prim_off="#4A4F7A", accent="#7C88F0")
    return dict(txt="#1A1C24", fond="#F4F6FB", barre="#E9ECF5", carte="white", bord="#DADDE7", sous="#4A4F60", petit="#5F6475",
                bouton="#E3E6EF", bouton_h="#D6DAE6", champ="white", bord_champ="#CDD1DD", chunk_bg="#E3E6EF", danger="#B42318",
                actif="#2A3394", fait="#1A1C24", todo="#6B7183", prim_h="#2F3AA8", prim_off="#A9AED8", accent=ACCENT)


def style():
    C = couleurs()
    return f"""
QWidget {{ font-family: Inter, 'Noto Sans', sans-serif; font-size: 14px; color: {C['txt']}; }}
#fond {{ background: {C['fond']}; }}
#barre {{ background: {C['barre']}; }}
QFrame#carte {{ background: {C['carte']}; border: 1px solid {C['bord']}; border-radius: 16px; }}
QFrame#carte:hover {{ border: 2px solid {C['accent']}; }}
QLabel#titre {{ font-size: 26px; font-weight: 700; }}
QLabel#sous {{ color: {C['sous']}; }}
QLabel#petit {{ color: {C['petit']}; font-size: 12.5px; }}
QLabel#danger {{ color: {C['danger']}; font-weight: 600; }}
QLabel#resume {{ background: {C['carte']}; border: 1px solid {C['bord']}; border-radius: 12px; padding: 16px; }}
QPushButton {{ border: 0; border-radius: 10px; padding: 11px 22px; background: {C['bouton']}; min-height: 22px; }}
QPushButton:hover {{ background: {C['bouton_h']}; }}
QPushButton#primaire {{ background: {C['accent']}; color: white; font-weight: 600; }}
QPushButton#primaire:hover {{ background: {C['prim_h']}; }}
QPushButton#primaire:disabled {{ background: {C['prim_off']}; }}
QLineEdit, QComboBox, QSpinBox {{ background: {C['champ']}; border: 1px solid {C['bord_champ']}; border-radius: 8px; padding: 8px 10px; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {C['accent']}; }}
QListWidget {{ background: transparent; border: 0; outline: 0; }}
QListWidget::item {{ background: {C['carte']}; border: 1px solid {C['bord']}; border-radius: 12px; padding: 10px 14px; margin-bottom: 8px; }}
QListWidget::item:selected {{ border: 2px solid {C['accent']}; color: {C['txt']}; background: {C['carte']}; }}
QProgressBar {{ border: 0; border-radius: 6px; background: {C['chunk_bg']}; height: 12px; text-align: center; }}
QProgressBar::chunk {{ border-radius: 6px; background: {C['accent']}; }}
QRadioButton, QCheckBox {{ spacing: 10px; }}
QPlainTextEdit {{ background: #1A1C24; color: #D7DAE5; border-radius: 10px; font-family: monospace; font-size: 12px; }}
"""




class Carte(QFrame):
    """Carte cliquable de l'écran d'accueil."""
    def __init__(self, titre, texte, action, principal=False):
        super().__init__()
        self.action = action
        self.setObjectName("carte")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        t = QLabel(titre)
        t.setStyleSheet(f"font-size: 19px; font-weight: 700; color: {couleurs()['accent'] if principal else couleurs()['txt']}; border: 0;")
        d = QLabel(texte)
        d.setWordWrap(True)
        d.setStyleSheet("color: %s; border: 0;" % couleurs()["sous"])
        lay.addWidget(t)
        lay.addSpacing(6)
        lay.addWidget(d)
        lay.addStretch()

    def mouseReleaseEvent(self, ev):
        self.action()


class PileCourante(QStackedWidget):
    """Pile dont la hauteur suit la page affichée (petits écrans : pas de défilement inutile)."""
    def heightForWidth(self, largeur):
        w = self.currentWidget()
        return w.heightForWidth(largeur) if w is not None and w.hasHeightForWidth() else -1

    def minimumSizeHint(self):
        w = self.currentWidget()
        return w.minimumSizeHint() if w is not None else super().minimumSizeHint()


class Assistant(QWidget):
    def __init__(self, direct_installer):
        super().__init__()
        self.direct_installer = direct_installer
        self.langue = langue_initiale()
        self.disques = []
        self.process = None
        self.setObjectName("fond")
        self.setWindowTitle("pouOS")
        self.setWindowIcon(QIcon(logo_pou(64)))
        self.resize(*(lambda _g: (min(960, _g.width() - 16), min(640, _g.height() - 40)))(__import__("PyQt6.QtWidgets", fromlist=["QApplication"]).QApplication.primaryScreen().availableGeometry()))
        self.racine = PileCourante(self)
        self.racine.currentChanged.connect(self.taille_page)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        # Petits écrans (640×480, netbooks) : défilement seulement si le contenu ne tient pas ; sinon rien ne change.
        from PyQt6.QtWidgets import QScrollArea, QFrame
        defil = QScrollArea(self); defil.setWidgetResizable(True); defil.setFrameShape(QFrame.Shape.NoFrame)
        defil.setObjectName("fond"); defil.viewport().setObjectName("fond"); defil.viewport().setAutoFillBackground(False)
        defil.setWidget(self.racine)
        lay.addWidget(defil)
        self.construire()
        self.racine.setCurrentIndex(1 if direct_installer else 0)
        # Clavier : Entrée = continuer, Échap = retour
        for touche in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            QShortcut(QKeySequence(touche), self, activated=self.raccourci_suivant)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self.raccourci_retour)
        if direct_installer:
            self.aller(0)

    # -- construction (refaite à chaque changement de langue) ---------------
    def construire(self):
        while self.racine.count():
            w = self.racine.widget(0)
            self.racine.removeWidget(w)
            w.deleteLater()
        self.racine.addWidget(self.page_accueil())
        self.racine.addWidget(self.page_installation())
        self.taille_page()
        if QApplication.primaryScreen().availableGeometry().height() < 620:   # 640×480, 800×600 : marges resserrées
            from PyQt6.QtWidgets import QLayout
            for lo in self.racine.findChildren(QLayout):
                m = lo.contentsMargins()
                lo.setContentsMargins(m.left() // 2, m.top() // 2, m.right() // 2, m.bottom() // 2)
                if lo.spacing() > 6:
                    lo.setSpacing(6)

    def taille_page(self, *_):
        # La hauteur minimale suit la page affichée (accueil ou installation), pas la plus grande des deux.
        from PyQt6.QtWidgets import QSizePolicy
        for i in range(self.racine.count()):
            p = QSizePolicy.Policy.Preferred if i == self.racine.currentIndex() else QSizePolicy.Policy.Ignored
            self.racine.widget(i).setSizePolicy(p, p)
        self.racine.updateGeometry()

    def t(self, cle):
        return tr(cle, self.langue)

    def selecteur_langue(self):
        cb = QComboBox()
        for code, nom in LANGUES:
            cb.addItem(nom, code)
        cb.setCurrentIndex([c for c, _ in LANGUES].index(self.langue))
        cb.currentIndexChanged.connect(lambda i: self.changer_langue(cb.itemData(i)))
        return cb

    def changer_langue(self, code):
        if code == self.langue:
            return
        live = os.path.exists("/etc/diskless") and not SIMULATION
        # Installation en cours : on ne touche à rien (rouvrir la session la tuerait)
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            self.construire()
            self.racine.setCurrentIndex(1)
            self.aller(getattr(self, "etape", 5))
            return
        idx_racine = self.racine.currentIndex()
        idx_etape = getattr(self, "etape", 0)
        # Système Live (accueil OU installateur) : la langue choisie devient celle de TOUT le système,
        # comme dans le menu de démarrage (session, clavier, monnaie et formats, fuseau). La session se
        # rouvre ; si l'on était dans l'installateur, il revient à la première étape dans la nouvelle langue.
        if live:
            if idx_racine == 1 or self.direct_installer:
                try:
                    os.makedirs(os.path.expanduser("~/.config/pou"), exist_ok=True)
                    open(os.path.expanduser("~/.config/pou/reprise-installateur"), "w").close()
                except OSError:
                    pass
            self.langue = code
            self.appliquer_au_systeme(code)
            return
        self.langue = code
        self.construire()
        self.racine.setCurrentIndex(idx_racine)
        if idx_racine == 1:
            self.aller(idx_etape)

    def appliquer_au_systeme(self, code):
        """Même effet que le choix du menu de démarrage : langue de TOUT le système (session, clavier,
        monnaie et formats, fuseau), puis la session se rouvre toute seule et l'assistant revient dans la
        nouvelle langue."""
        self.setEnabled(False)
        self.setWindowTitle(dict(LANGUES).get(code, code) + " …")
        try:
            subprocess.Popen(["/usr/local/bin/pou-langue", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.setEnabled(True)
            self.construire()

    # -- accueil ------------------------------------------------------------
    def page_accueil(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(56, 36, 56, 36)
        haut = QHBoxLayout()
        haut.addStretch()
        haut.addWidget(QLabel(self.t("langue")))
        haut.addWidget(self.selecteur_langue())
        v.addLayout(haut)
        v.addStretch(1)
        logo = QLabel()
        logo.setPixmap(logo_pou(96))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(logo)
        titre = QLabel(self.t("titre"))
        titre.setObjectName("titre")
        titre.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(titre)
        sous = QLabel(self.t("sous_titre"))
        sous.setObjectName("sous")
        sous.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sous.setWordWrap(True)
        v.addWidget(sous)
        v.addSpacing(28)
        cartes = QHBoxLayout()
        cartes.setSpacing(20)
        cartes.addWidget(self.carte(self.t("essayer"), self.t("essayer_d"), self.essayer))
        cartes.addWidget(self.carte(self.t("installer"), self.t("installer_d"),
                                    lambda: (self.racine.setCurrentIndex(1), self.aller(0)), principal=True))
        v.addLayout(cartes)
        self.atouts = QLabel(self.t("atouts"))
        self.atouts.setObjectName("sous"); self.atouts.setAlignment(Qt.AlignmentFlag.AlignCenter); self.atouts.setWordWrap(True)
        v.addSpacing(18); v.addWidget(self.atouts)
        try:
            import json as _j
            _lg = _j.load(open("/usr/local/share/pou/lignee.json"))["court"]
            self.lignee = QLabel(_lg.get(self.langue, _lg.get("pt" if self.langue == "pt" else "en", _lg["en"])))
            self.lignee.setObjectName("sous"); self.lignee.setAlignment(Qt.AlignmentFlag.AlignCenter); self.lignee.setWordWrap(True)
            v.addWidget(self.lignee)
        except (OSError, ValueError, KeyError):
            pass
        v.addStretch(2)
        self.chk_ne_plus = QCheckBox(self.t("ne_plus"))
        v.addWidget(self.chk_ne_plus, alignment=Qt.AlignmentFlag.AlignCenter)
        return w

    def carte(self, titre, texte, action, principal=False):
        return Carte(titre, texte, action, principal)

    def essayer(self):
        if self.chk_ne_plus.isChecked():
            d = os.path.expanduser("~/.config/pou")
            os.makedirs(d, exist_ok=True)
            open(os.path.join(d, "accueil-vu"), "w").close()
        self.close()

    # -- installation ---------------------------------------------------------
    def page_installation(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        barre = QFrame()
        barre.setObjectName("barre")
        barre.setFixedWidth(230 if QApplication.primaryScreen().availableGeometry().width() >= 900 else 170)
        bv = QVBoxLayout(barre)
        bv.setContentsMargins(22, 26, 22, 22)
        tete = QHBoxLayout()
        lg = QLabel()
        lg.setPixmap(logo_pou(30))
        tete.addWidget(lg)
        nom = QLabel(self.t("installer"))
        nom.setStyleSheet("font-size: 16px; font-weight: 700;")
        tete.addWidget(nom)
        tete.addStretch()
        bv.addLayout(tete)
        bv.addSpacing(18)
        self.lbl_etapes = []
        for i, e in enumerate(self.t("etapes")):
            l = QLabel(f"  {i + 1}   {e}")
            l.setMinimumHeight(36 if QApplication.primaryScreen().availableGeometry().height() >= 620 else 28)
            self.lbl_etapes.append(l)
            bv.addWidget(l)
        bv.addStretch()
        bv.addWidget(self.selecteur_langue())
        h.addWidget(barre)

        droite = QVBoxLayout()
        droite.setContentsMargins(40, 30, 40, 26)
        self.pages = QStackedWidget()
        for f in (self.p_langue, self.p_disque, self.p_methode, self.p_compte, self.p_resume,
                  self.p_install, self.p_fin):
            self.pages.addWidget(f())
        for lab in self.pages.findChildren(QLabel):     # petits écrans : les textes passent à la ligne au lieu de déborder
            if lab.pixmap() is None or lab.pixmap().isNull():
                lab.setWordWrap(True)
        droite.addWidget(self.pages, 1)
        bas = QHBoxLayout()
        self.btn_retour = QPushButton(self.t("retour"))
        self.btn_retour.clicked.connect(lambda: self.aller(self.etape - 1))
        self.btn_suivant = QPushButton(self.t("continuer"))
        self.btn_suivant.setObjectName("primaire")
        self.btn_suivant.clicked.connect(self.suivant)
        bas.addWidget(self.btn_retour)
        bas.addStretch()
        bas.addWidget(self.btn_suivant)
        droite.addLayout(bas)
        h.addLayout(droite, 1)
        return w

    def entete(self, v, titre, sous=None):
        t = QLabel(titre)
        t.setObjectName("titre")
        v.addWidget(t)
        if sous:
            s = QLabel(sous)
            s.setObjectName("sous")
            s.setWordWrap(True)
            v.addWidget(s)
        v.addSpacing(14)

    def p_langue(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.entete(v, self.t("p_langue"))
        g = QGridLayout()
        g.setVerticalSpacing(12)
        g.addWidget(QLabel(self.t("langue")), 0, 0)
        g.addWidget(self.selecteur_langue(), 0, 1)
        g.addWidget(QLabel(self.t("fuseau")), 1, 0)
        self.cb_fuseau = QComboBox()
        self.cb_fuseau.setEditable(True)
        zones = self.fuseaux()
        self.cb_fuseau.addItems(zones)
        defaut = getattr(self, "fuseau_choisi", FUSEAU_PAR_LANGUE.get(self.langue, "Europe/Paris"))
        if defaut in zones:
            self.cb_fuseau.setCurrentText(defaut)
        self.cb_fuseau.currentTextChanged.connect(lambda z: setattr(self, "fuseau_choisi", z))
        g.addWidget(self.cb_fuseau, 1, 1)
        g.setColumnStretch(1, 1)
        v.addLayout(g)
        n = QLabel(self.t("clavier_note"))
        n.setObjectName("petit")
        v.addWidget(n)
        v.addStretch()
        return w

    def fuseaux(self):
        base = "/usr/share/zoneinfo"
        zones = []
        if os.path.isdir(base):
            for reg in ("Africa", "America", "Antarctica", "Asia", "Atlantic", "Australia", "Europe", "Indian", "Pacific"):
                d = os.path.join(base, reg)
                if os.path.isdir(d):
                    for racine, _, fichiers in os.walk(d):
                        for f in fichiers:
                            zones.append(os.path.relpath(os.path.join(racine, f), base))
        if not zones:
            zones = sorted(set(FUSEAU_PAR_LANGUE.values()))
        return sorted(zones)

    def p_disque(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.entete(v, self.t("p_disque"), self.t("rien_modifie"))
        self.liste_disques = QListWidget()
        self.liste_disques.currentRowChanged.connect(lambda _: self.maj_boutons())
        v.addWidget(self.liste_disques, 1)
        b = QPushButton(self.t("actualiser"))
        b.clicked.connect(self.charger_disques)
        v.addWidget(b, alignment=Qt.AlignmentFlag.AlignLeft)
        self.avis_mac = QLabel(); self.avis_mac.setWordWrap(True); self.avis_mac.setTextFormat(Qt.TextFormat.RichText); self.avis_mac.hide()
        self.chk_mac = QCheckBox(self.t("mac_compris")); self.chk_mac.hide()
        self.chk_mac.toggled.connect(lambda _: self.maj_boutons())
        self.zone_mac = QScrollArea(); self.zone_mac.setWidgetResizable(True); self.zone_mac.setWidget(self.avis_mac)
        self.zone_mac.setFrameShape(QFrame.Shape.NoFrame); self.zone_mac.setMaximumHeight(190); self.zone_mac.hide()
        v.addWidget(self.zone_mac); v.addWidget(self.chk_mac)
        self.mac = verif_mac(self.langue)
        if self.mac:
            coul = {"attention": "#B25E00", "bloque": "#C0262D", "info": "#555555"}
            html = "<b>%s</b><br>" % (self.t("mac_titre") % self.mac["modele"])
            html += "".join("<p style='margin:3px 0; color:%s'>• %s</p>" % (coul[m["gravite"]], m["texte"]) for m in self.mac["messages"])
            self.avis_mac.setText(html); self.avis_mac.show(); self.zone_mac.show()
            self.chk_mac.setVisible(self.mac["niveau"] == "bloque")
        return w

    def charger_disques(self):
        self.disques = lister_disques()
        self.liste_disques.clear()
        if not self.disques:
            it = QListWidgetItem(self.t("aucun_disque"))
            it.setFlags(Qt.ItemFlag.NoItemFlags)
            self.liste_disques.addItem(it)
        for dev, descr, octets, libre, efi in self.disques:
            texte = f"{descr}   ·   {taille_lisible(octets, self.langue)}\n{dev}"
            if libre > 0:
                texte += f"   ·   {taille_lisible(libre, self.langue)} {self.t('libre')}"
            it = QListWidgetItem(texte)
            it.setSizeHint(QSize(0, 72))
            self.liste_disques.addItem(it)
        if self.disques:
            self.liste_disques.setCurrentRow(0)

    def p_methode(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.entete(v, self.t("p_methode"))
        self.grp_methode = QButtonGroup(w)
        self.radios = {}
        for cle in ("effacer", "cote", "manuel"):
            r = QRadioButton(self.t(cle))
            r.setStyleSheet("font-weight: 600;")
            d = QLabel(self.t(cle + "_d"))
            d.setObjectName("petit")
            d.setWordWrap(True)
            d.setContentsMargins(30, 0, 0, 10)
            self.grp_methode.addButton(r)
            self.radios[cle] = (r, d)
            v.addWidget(r)
            v.addWidget(d)
        self.radios["effacer"][0].setChecked(True)
        v.addSpacing(10)
        av = QLabel(self.t("avance"))
        av.setStyleSheet("font-weight: 700;")
        v.addWidget(av)
        g = QGridLayout()
        g.addWidget(QLabel(self.t("fs")), 0, 0)
        self.cb_fs = QComboBox()
        for cle, val in (("fs_auto", ""), ("fs_zfs", "zfs"), ("fs_ufs", "ufs")):
            self.cb_fs.addItem(self.t(cle), val)
        g.addWidget(self.cb_fs, 0, 1)
        g.addWidget(QLabel(self.t("swap")), 1, 0)
        self.sp_swap = QSpinBox()
        self.sp_swap.setRange(0, 64)
        g.addWidget(self.sp_swap, 1, 1)
        g.setColumnStretch(1, 1)
        v.addLayout(g)
        v.addStretch()
        return w

    def maj_methode(self):
        i = self.liste_disques.currentRow()
        ok_cote = False
        if 0 <= i < len(self.disques):
            _, _, _, libre, efi = self.disques[i]
            ok_cote = libre >= 20_000_000_000          # GPT (UEFI ou BIOS) et MBR (BIOS) : pou-install gère les deux
        r, d = self.radios["cote"]
        r.setEnabled(ok_cote)
        d.setText(self.t("cote_d") if ok_cote else self.t("cote_indispo"))
        if not ok_cote and r.isChecked():
            self.radios["effacer"][0].setChecked(True)

    def p_compte(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.entete(v, self.t("p_compte"), self.t("admin_note"))
        g = QGridLayout()
        g.setVerticalSpacing(10)
        self.ed_nom, self.ed_login = QLineEdit(), QLineEdit()
        self.ed_mdp, self.ed_mdp2 = QLineEdit(), QLineEdit()
        self.ed_machine = QLineEdit("pouos")
        for e in (self.ed_mdp, self.ed_mdp2):
            e.setEchoMode(QLineEdit.EchoMode.Password)
        self.ed_nom.textChanged.connect(self.proposer_login)
        for row, (cle, ed) in enumerate((("nom", self.ed_nom), ("login", self.ed_login), ("mdp", self.ed_mdp),
                                        ("mdp2", self.ed_mdp2), ("machine", self.ed_machine))):
            g.addWidget(QLabel(self.t(cle)), row, 0)
            g.addWidget(ed, row, 1)
            ed.textChanged.connect(lambda _: self.maj_boutons())
        g.setColumnStretch(1, 1)
        v.addLayout(g)
        self.chk_auto = QCheckBox(self.t("auto_login"))
        v.addSpacing(6)
        v.addWidget(self.chk_auto)
        self.lbl_err_compte = QLabel("")
        self.lbl_err_compte.setObjectName("danger")
        v.addWidget(self.lbl_err_compte)
        v.addStretch()
        return w

    def proposer_login(self, nom):
        base = re.sub(r"[^a-z0-9]", "", (nom.split() or [""])[0].lower()
                      .translate(str.maketrans("àáâãäçèéêëìíîïñòóôõöùúûüý", "aaaaaceeeeiiiinooooouuuuy")))
        self.ed_login.setText(base[:32])
        if base:
            self.ed_machine.setText(f"pouos-{base}"[:40])

    def p_resume(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.entete(v, self.t("p_resume"), self.t("rien_modifie"))
        self.lbl_resume = QLabel()
        self.lbl_resume.setWordWrap(True)
        self.lbl_resume.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_resume.setObjectName("resume")
        v.addWidget(self.lbl_resume)
        self.chk_compris = QCheckBox(self.t("compris"))
        self.chk_compris.setObjectName("danger")
        self.chk_compris.toggled.connect(lambda _: self.maj_boutons())
        v.addSpacing(8)
        v.addWidget(self.chk_compris)
        v.addStretch()
        return w

    def methode(self):
        for cle, (r, _) in self.radios.items():
            if r.isChecked():
                return cle
        return "effacer"

    def remplir_resume(self):
        i = self.liste_disques.currentRow()
        dev, descr, octets, _, _ = self.disques[i]
        m = self.methode()
        lignes = [
            (self.t("r_disque"), f"{descr} ({dev}, {taille_lisible(octets, self.langue)})"),
            (self.t("r_methode"), self.t(m)),
            (self.t("fs"), self.cb_fs.currentText()),
            (self.t("r_compte"), f"{self.ed_nom.text() or self.ed_login.text()} ({self.ed_login.text()})"),
            (self.t("machine"), self.ed_machine.text()),
            (self.t("langue"), dict(LANGUES)[self.langue]),
            (self.t("fuseau"), self.cb_fuseau.currentText()),
            (self.t("r_demarrage"), "UEFI + BIOS"),
        ]
        sep = " : " if self.langue == "fr" else ": "
        html = "".join(f"<p><b>{k}</b>{sep}{v}</p>" for k, v in lignes)
        if m == "effacer":
            html += f"<p style='color:{couleurs()['danger']}'><b>{self.t('effacer_d')}</b></p>"
        self.lbl_resume.setText(html)
        self.chk_compris.setVisible(m == "effacer")
        self.chk_compris.setChecked(False)

    def p_install(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.entete(v, self.t("p_install"))
        self.barre_prog = QProgressBar()
        self.barre_prog.setRange(0, 100)
        self.barre_prog.setTextVisible(False)
        v.addWidget(self.barre_prog)
        self.lbl_prog = QLabel("")
        self.lbl_prog.setObjectName("sous")
        v.addWidget(self.lbl_prog)
        v.addSpacing(10)
        self.journal = QPlainTextEdit()
        self.journal.setReadOnly(True)
        v.addWidget(self.journal, 1)
        return w

    def p_fin(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addStretch()
        lg = QLabel()
        lg.setPixmap(logo_pou(88))
        v.addWidget(lg, alignment=Qt.AlignmentFlag.AlignCenter)
        t = QLabel(self.t("p_fin"))
        t.setObjectName("titre")
        v.addWidget(t, alignment=Qt.AlignmentFlag.AlignCenter)
        d = QLabel(self.t("fin_d"))
        d.setObjectName("sous")
        v.addWidget(d, alignment=Qt.AlignmentFlag.AlignCenter)
        v.addSpacing(20)
        h = QHBoxLayout()
        h.addStretch()
        b1 = QPushButton(self.t("plus_tard"))
        b1.clicked.connect(self.close)
        b2 = QPushButton(self.t("redemarrer"))
        b2.setObjectName("primaire")
        b2.clicked.connect(lambda: subprocess.Popen(["doas", "shutdown", "-r", "now"]) if not SIMULATION else self.close())
        h.addWidget(b1)
        h.addWidget(b2)
        h.addStretch()
        v.addLayout(h)
        v.addStretch()
        return w

    # -- navigation -----------------------------------------------------------
    def aller(self, n):
        n = max(0, min(n, self.pages.count() - 1))
        self.etape = n
        if n == 1 and not self.disques:
            self.charger_disques()
        if n == 2:
            self.maj_methode()
        if n == 4:
            self.remplir_resume()
        self.pages.setCurrentIndex(n)
        for i, l in enumerate(self.lbl_etapes):
            actif = i == min(n, 5)
            fait = i < min(n, 5)
            l.setStyleSheet(
                f"border-radius: 10px; padding-left: 4px; "
                f"background: {'rgba(59,71,196,0.12)' if actif else 'transparent'}; "
                f"color: {couleurs()['actif'] if actif else (couleurs()['fait'] if fait else couleurs()['todo'])}; "
                f"font-weight: {'700' if actif else '400'};")
        self.btn_retour.setVisible(0 < n < 5)
        self.btn_suivant.setVisible(n < 5)
        self.btn_suivant.setText(self.t("lancer") if n == 4 else self.t("continuer"))
        self.maj_boutons()

    def raccourci_suivant(self):
        if self.racine.currentIndex() == 1 and self.btn_suivant.isVisible() and self.btn_suivant.isEnabled():
            self.suivant()

    def raccourci_retour(self):
        if self.racine.currentIndex() == 1 and self.btn_retour.isVisible():
            self.aller(self.etape - 1)

    def maj_boutons(self):
        if not hasattr(self, "btn_suivant"):
            return
        n = getattr(self, "etape", 0)
        ok = True
        if n == 1:
            ok = 0 <= self.liste_disques.currentRow() < len(self.disques)
            if getattr(self, "mac", None) and self.mac.get("niveau") == "bloque":
                ok = ok and self.chk_mac.isChecked()
        elif n == 3:
            err = ""
            if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", self.ed_login.text()):
                err = self.t("err_login") if self.ed_login.text() else ""
                ok = False
            elif not self.ed_mdp.text() or self.ed_mdp.text() != self.ed_mdp2.text():
                err = self.t("err_mdp") if self.ed_mdp2.text() else ""
                ok = False
            ok = ok and bool(self.ed_machine.text().strip())
            self.lbl_err_compte.setText(err)
        elif n == 4:
            ok = self.methode() != "effacer" or self.chk_compris.isChecked()
        self.btn_suivant.setEnabled(ok)

    def suivant(self):
        n = self.etape
        if n == 2 and self.methode() == "manuel":
            if os.path.exists("/usr/local/bin/pou-disques"):
                self.ouvrir_utilitaire()
            else:
                self.lancer_texte()
            return
        if n == 4:
            self.aller(5)
            self.lancer_installation()
            return
        self.aller(n + 1)

    # -- partitionnement manuel : Utilitaire de disque de pouOS (même langue que l'installateur) ---------
    def ouvrir_utilitaire(self):
        try:
            os.remove("/tmp/pou-disques-pret")
        except OSError:
            pass
        i = self.liste_disques.currentRow()
        disque = self.disques[i][0] if 0 <= i < len(self.disques) else ""
        self.util = QProcess(self)
        self.util.readyReadStandardOutput.connect(self.lire_utilitaire)
        self.util.finished.connect(self.utilitaire_fini)
        self.setEnabled(False)
        self.util.start("/usr/local/bin/pou-disques", ["--installation", "--langue", self.langue, "--disque", disque])

    def lire_utilitaire(self):
        for ligne in bytes(self.util.readAllStandardOutput()).decode(errors="replace").splitlines():
            if ligne.startswith("LANGUE "):
                self.langue_installateur(ligne.split()[1])

    def langue_installateur(self, code):
        """Langue changée dans l'Utilitaire de disque : tout l'installateur passe dans cette langue, tout de suite
        (sans rouvrir la session), en restant à la même étape avec les mêmes choix."""
        if code == self.langue or code not in dict(LANGUES):
            return
        rang = self.liste_disques.currentRow()
        self.langue = code
        self.construire()
        self.racine.setCurrentIndex(1)
        self.charger_disques()
        if 0 <= rang < self.liste_disques.count():
            self.liste_disques.setCurrentRow(rang)
        self.aller(2)
        self.radios["manuel"][0].setChecked(True)
        self.setEnabled(False)                       # l'Utilitaire de disque est encore ouvert

    def utilitaire_fini(self, code, _statut):
        self.setEnabled(True)
        if code == 0 and os.path.exists("/tmp/pou-disques-pret"):
            self.aller(3)

    def lancer_texte(self):
        cmd = ["konsole", "-e", "doas", INSTALL]
        try:
            subprocess.Popen(cmd)
        except OSError:
            subprocess.Popen(["xterm", "-e", "doas", INSTALL])
        self.close()

    def lancer_installation(self):
        i = self.liste_disques.currentRow()
        valeurs = {
            "DISQUE": self.disques[i][0],
            "METHODE": self.methode(),
            "NOM": self.ed_nom.text() or self.ed_login.text(),
            "LOGIN": self.ed_login.text(),
            "MOTDEPASSE": self.ed_mdp.text(),
            "LANGUE": self.langue,
            "MACHINE": self.ed_machine.text().strip(),
            "FUSEAU": self.cb_fuseau.currentText(),
            "CONNEXION_AUTO": "oui" if self.chk_auto.isChecked() else "non",
        }
        if self.cb_fs.currentData():
            valeurs["SYSTEME_FICHIERS"] = self.cb_fs.currentData()
        if self.sp_swap.value() > 0:
            valeurs["SWAP_GO"] = str(self.sp_swap.value())
        conf = "/tmp/pouos-installation.conf"
        fd = os.open(conf, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            for k, val in valeurs.items():
                f.write(f"{k}={shlex.quote(val)}\n")
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.lire_sortie)
        self.process.readyReadStandardError.connect(self.lire_sortie)
        self.process.finished.connect(self.installation_finie)
        if SIMULATION:
            script = "for p in 5 10 30 55 80 87 93 97 100; do echo \"POURCENT $p étape $p\"; sleep 0.4; done"
            self.process.start("sh", ["-c", script])
        else:
            self.process.start("doas", [INSTALL, "--auto", conf])

    def lire_sortie(self):
        data = bytes(self.process.readAllStandardOutput()).decode(errors="replace")
        data += bytes(self.process.readAllStandardError()).decode(errors="replace")
        for ligne in data.splitlines():
            m = re.match(r"POURCENT (\d+) (.*)", ligne)
            if ligne.startswith("ERREUR "):
                self.derniere_erreur = ligne[7:]
            if m:
                self.barre_prog.setValue(int(m.group(1)))
                self.lbl_prog.setText(m.group(2))
            elif ligne.strip():
                self.journal.appendPlainText(ligne)

    def installation_finie(self, code, _statut):
        if code == 0:
            self.aller(6)
            return
        try:
            fin = open("/tmp/pou-install.log").read().splitlines()[-15:]
        except OSError:
            fin = []
        msg = getattr(self, "derniere_erreur", "")
        QMessageBox.critical(self, self.t("erreur"), (msg + "\n\n" if msg else "") + "\n".join(fin))
        self.aller(4)

    def closeEvent(self, ev):
        if self.process and self.process.state() != QProcess.ProcessState.NotRunning:
            ev.ignore()
            return
        ev.accept()


class SuivreTheme(QObject):
    """Quand le thème du système change (clair <-> sombre), la fenêtre déjà ouverte suit tout de suite."""
    def __init__(self, app, fenetre):
        super().__init__(app)
        self.app, self.f, self.attente = app, fenetre, False

    def eventFilter(self, o, e):
        if e.type() == QEvent.Type.ApplicationPaletteChange and not self.attente:
            self.attente = True
            QTimer.singleShot(150, self.refaire)
        return False

    def refaire(self):
        self.attente = False
        self.app.setStyleSheet(style())
        f = self.f
        if f.process and f.process.state() != QProcess.ProcessState.NotRunning:
            return                                   # installation en cours : on ne reconstruit pas la fenêtre
        idx, etape = f.racine.currentIndex(), getattr(f, "etape", 0)
        f.construire()
        f.racine.setCurrentIndex(idx)
        if idx == 1:
            f.aller(etape)


def main():
    app = QApplication(sys.argv)
    app.setDesktopFileName("pouos-installer")
    app.setWindowIcon(QIcon("/usr/local/share/pou/pou-logo-couleur.png") if "pouos-installer" == "pou-apropos" else QIcon.fromTheme("pouos-installer", QIcon("/usr/local/share/pou/pou-logo-couleur.png")))
    app.setApplicationName("pouOS")
    app.setStyleSheet(style())
    app.setFont(QFont("Inter", 10))
    w = Assistant(direct_installer="--installer" in sys.argv)
    app.installEventFilter(SuivreTheme(app, w))
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
