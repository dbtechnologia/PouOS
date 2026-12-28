import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()

def R(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)

# --- textes (fr, ptbr, pt, es, it, de, pl, ja, en)
ancre = ' "c_autre": ['
NOUV = r''' "comptes_txt2": ["Un compte ajouté ici apparaît tout seul dans Courrier, Agenda et Contacts ; son mot de passe va uniquement dans le trousseau (app Mots de passe). Le supprimer le retire partout.", "Uma conta adicionada aqui aparece sozinha no Correio, na Agenda e nos Contatos; a senha vai somente para o chaveiro (app Senhas). Removê-la tira a conta de todos.", "Uma conta adicionada aqui aparece sozinha no Correio, na Agenda e nos Contactos; a palavra-passe vai só para o porta-chaves (app Palavras-passe). Removê-la tira-a de todos.", "Una cuenta añadida aquí aparece sola en Correo, Calendario y Contactos; su contraseña va solo al llavero (app Contraseñas). Eliminarla la quita de todos.", "Un account aggiunto qui compare da solo in Posta, Calendario e Contatti; la password va solo nel portachiavi (app Password). Rimuoverlo lo toglie ovunque.", "Ein hier hinzugefügtes Konto erscheint automatisch in Mail, Kalender und Kontakte; das Passwort landet nur im Schlüsselbund (App Passwörter). Entfernen löscht es überall.", "Konto dodane tutaj pojawia się samo w Poczcie, Kalendarzu i Kontaktach; hasło trafia tylko do pęku kluczy (aplikacja Hasła). Usunięcie usuwa je wszędzie.", "ここで追加したアカウントはメール・カレンダー・連絡先に自動で表示され、パスワードはキーチェーン(パスワードアプリ)にのみ保存されます。削除するとすべてから消えます。", "An account added here shows up by itself in Mail, Calendar and Contacts; its password goes only to the keychain (Passwords app). Removing it removes it everywhere."],
 "c_connectes": ["Comptes de cet utilisateur", "Contas deste usuário", "Contas deste utilizador", "Cuentas de este usuario", "Account di questo utente", "Konten dieses Benutzers", "Konta tego użytkownika", "このユーザーのアカウント", "This user's accounts"],
 "c_aucun": ["Aucun compte pour l'instant.", "Nenhuma conta por enquanto.", "Nenhuma conta por agora.", "Ninguna cuenta por ahora.", "Nessun account per ora.", "Noch keine Konten.", "Na razie brak kont.", "アカウントはまだありません。", "No accounts yet."],
 "c_suppr": ["Supprimer", "Remover", "=", "Eliminar", "Rimuovi", "Entfernen", "Usuń", "削除", "Remove"],
 "c_suppr_q": ["Supprimer le compte %s ? Il disparaîtra du Courrier, de l'Agenda, des Contacts et du trousseau.", "Remover a conta %s? Ela sairá do Correio, da Agenda, dos Contatos e do chaveiro.", "Remover a conta %s? Sairá do Correio, da Agenda, dos Contactos e do porta-chaves.", "¿Eliminar la cuenta %s? Desaparecerá de Correo, Calendario, Contactos y del llavero.", "Rimuovere l'account %s? Sparirà da Posta, Calendario, Contatti e portachiavi.", "Konto %s entfernen? Es verschwindet aus Mail, Kalender, Kontakte und dem Schlüsselbund.", "Usunąć konto %s? Zniknie z Poczty, Kalendarza, Kontaktów i pęku kluczy.", "アカウント %s を削除しますか?メール・カレンダー・連絡先・キーチェーンから消えます。", "Remove the account %s? It will disappear from Mail, Calendar, Contacts and the keychain."],
 "c_services": ["Courrier · Agenda · Contacts", "Correio · Agenda · Contatos", "Correio · Agenda · Contactos", "Correo · Calendario · Contactos", "Posta · Calendario · Contatti", "Mail · Kalender · Kontakte", "Poczta · Kalendarz · Kontakty", "メール・カレンダー・連絡先", "Mail · Calendar · Contacts"],
 "c_courrier": ["Courrier", "Correio", "=", "Correo", "Posta", "Mail", "Poczta", "メール", "Mail"],
 "c_agenda": ["Agenda", "Agenda", "=", "Calendario", "Calendario", "Kalender", "Kalendarz", "カレンダー", "Calendar"],
 "c_contacts": ["Contacts", "Contatos", "Contactos", "Contactos", "Contatti", "Kontakte", "Kontakty", "連絡先", "Contacts"],
 "c_mdp": ["Mots de passe", "Senhas", "Palavras-passe", "Contraseñas", "Password", "Passwörter", "Hasła", "パスワード", "Passwords"],
 "c_adresse": ["Adresse e-mail", "Endereço de e-mail", "Endereço de e-mail", "Dirección de correo", "Indirizzo e-mail", "E-Mail-Adresse", "Adres e-mail", "メールアドレス", "Email address"],
 "c_nom": ["Votre nom", "Seu nome", "O seu nome", "Tu nombre", "Il tuo nome", "Ihr Name", "Twoje imię", "名前", "Your name"],
 "c_mdp_app": ["Mot de passe d'application", "Senha de app", "Palavra-passe de app", "Contraseña de aplicación", "Password per app", "App-Passwort", "Hasło aplikacji", "アプリ用パスワード", "App password"],
 "c_mdp_note": ["Créez-le dans les réglages de sécurité de votre compte. Il est enregistré seulement dans le trousseau.", "Crie nas configurações de segurança da sua conta. Ela fica salva somente no chaveiro.", "Crie-a nas definições de segurança da sua conta. Fica guardada só no porta-chaves.", "Créala en los ajustes de seguridad de tu cuenta. Se guarda solo en el llavero.", "Creala nelle impostazioni di sicurezza del tuo account. Viene salvata solo nel portachiavi.", "Erstellen Sie es in den Sicherheitseinstellungen Ihres Kontos. Es wird nur im Schlüsselbund gespeichert.", "Utwórz je w ustawieniach bezpieczeństwa konta. Zostanie zapisane tylko w pęku kluczy.", "アカウントのセキュリティ設定で作成してください。キーチェーンにのみ保存されます。", "Create it in your account's security settings. It is stored only in the keychain."],
 "c_oauth_note": ["La connexion se termine dans la fenêtre du fournisseur, qui s'ouvre ensuite (Internet requis).", "O login termina na janela do provedor, que abre em seguida (Internet necessária).", "O início de sessão termina na janela do fornecedor, que abre a seguir (Internet necessária).", "El inicio de sesión termina en la ventana del proveedor, que se abre a continuación (requiere Internet).", "L'accesso si completa nella finestra del provider, che si apre subito dopo (serve Internet).", "Die Anmeldung wird im Fenster des Anbieters abgeschlossen, das sich danach öffnet (Internet nötig).", "Logowanie kończy się w oknie dostawcy, które otworzy się zaraz potem (wymaga internetu).", "サインインはこの後に開くプロバイダーのウィンドウで完了します(インターネットが必要)。", "Sign-in finishes in the provider's window, which opens next (Internet needed)."],
 "c_imap": ["Serveur de réception (IMAP)", "Servidor de entrada (IMAP)", "=", "Servidor de entrada (IMAP)", "Server in entrata (IMAP)", "Posteingangsserver (IMAP)", "Serwer poczty przychodzącej (IMAP)", "受信サーバー(IMAP)", "Incoming server (IMAP)"],
 "c_smtp": ["Serveur d'envoi (SMTP)", "Servidor de saída (SMTP)", "=", "Servidor de salida (SMTP)", "Server in uscita (SMTP)", "Postausgangsserver (SMTP)", "Serwer poczty wychodzącej (SMTP)", "送信サーバー(SMTP)", "Outgoing server (SMTP)"],
 "c_caldav": ["Agenda (CalDAV, facultatif)", "Agenda (CalDAV, opcional)", "=", "Calendario (CalDAV, opcional)", "Calendario (CalDAV, facoltativo)", "Kalender (CalDAV, optional)", "Kalendarz (CalDAV, opcjonalnie)", "カレンダー(CalDAV、任意)", "Calendar (CalDAV, optional)"],
 "c_carddav": ["Contacts (CardDAV, facultatif)", "Contatos (CardDAV, opcional)", "Contactos (CardDAV, opcional)", "Contactos (CardDAV, opcional)", "Contatti (CardDAV, facoltativo)", "Kontakte (CardDAV, optional)", "Kontakty (CardDAV, opcjonalnie)", "連絡先(CardDAV、任意)", "Contacts (CardDAV, optional)"],
 "c_echec": ["Impossible d'ajouter le compte : %s", "Não foi possível adicionar a conta: %s", "Não foi possível adicionar a conta: %s", "No se pudo añadir la cuenta: %s", "Impossibile aggiungere l'account: %s", "Konto konnte nicht hinzugefügt werden: %s", "Nie udało się dodać konta: %s", "アカウントを追加できません:%s", "Couldn't add the account: %s"],
 "c_ajoute": ["Compte ajouté. Il apparaît dans Courrier, Agenda et Contacts.", "Conta adicionada. Ela aparece no Correio, na Agenda e nos Contatos.", "Conta adicionada. Aparece no Correio, na Agenda e nos Contactos.", "Cuenta añadida. Aparece en Correo, Calendario y Contactos.", "Account aggiunto. Compare in Posta, Calendario e Contatti.", "Konto hinzugefügt. Es erscheint in Mail, Kalender und Kontakte.", "Konto dodane. Pojawia się w Poczcie, Kalendarzu i Kontaktach.", "アカウントを追加しました。メール・カレンダー・連絡先に表示されます。", "Account added. It shows up in Mail, Calendar and Contacts."],
 "c_tb": ["Thunderbird (séparé)", "Thunderbird (separado)", "=", "Thunderbird (aparte)", "Thunderbird (separato)", "Thunderbird (separat)", "Thunderbird (osobno)", "Thunderbird(別アプリ)", "Thunderbird (separate)"],
'''
R(ancre, NOUV + ancre)

# --- page
debut = s.index("class PageComptes(Page):")
fin = s.index("\nENTREES = [", debut)
PAGE = r'''class PageComptes(Page):
    """Comptes Internet intégrés : Courrier, Agenda, Contacts (evolution-data-server) et trousseau, par utilisateur."""
    CMD = ["/usr/local/bin/pou-comptes"]

    def __init__(self, fenetre):
        super().__init__(t("comptes"))
        self.f = fenetre
        txt = QLabel(t("comptes_txt2")); txt.setObjectName("note"); txt.setWordWrap(True); self.corps.addWidget(txt)
        c = Carte(); self.corps.addWidget(c)
        fournisseurs = [("Google (Gmail)", "#EA4335", "https://mail.google.com", "mail-message", "google"),
                        ("Microsoft (Outlook, Hotmail)", "#0A84FF", "https://outlook.live.com", "mail-message", "microsoft"),
                        ("Apple (iCloud)", "#8E8E93", "https://www.icloud.com/mail", "mail-message", "icloud"),
                        ("Yahoo", "#5E5CE6", "https://mail.yahoo.com", "mail-message", "yahoo"),
                        ("Fastmail", "#2E6FD8", "https://app.fastmail.com", "mail-message", "fastmail"),
                        ("Proton Mail", "#6D4AFF", "https://mail.proton.me", "mail-message", "")]
        for nom, col, url, ic, f in fournisseurs:
            ajout = QPushButton(t("ajouter_compte")); ajout.clicked.connect(lambda _=False, f=f, n=nom: self.ajouter(f, n))
            web = QPushButton(t("ouvrir_web")); web.clicked.connect(lambda _=False, u=url: lancer(["xdg-open", u]))
            droite = [web] if not f else [ajout, web]
            c.ajouter(ligne(nom, t("proton_note") if not f else "", badge([ic, "internet-mail"], col), droite))
        autre = QPushButton(t("ajouter_compte")); autre.clicked.connect(lambda: self.ajouter("autre", t("c_autre")))
        c.ajouter(ligne(t("c_autre"), "", badge(["mail-message-new", "internet-mail"], "#8E8E93"), [autre]))
        tl = QLabel(t("c_connectes")); tl.setObjectName("section"); self.corps.addWidget(tl)
        self.carte = Carte(); self.corps.addWidget(self.carte)
        c3 = Carte(); self.corps.addWidget(c3)
        apps = []
        for cle, cmd in (("c_courrier", ["evolution", "-c", "mail"]), ("c_agenda", ["evolution", "-c", "calendar"]),
                         ("c_contacts", ["evolution", "-c", "contacts"]), ("c_mdp", self.app_mdp())):
            b = QPushButton(t(cle)); b.clicked.connect(lambda _=False, c_=cmd: lancer(c_)); apps.append(b)
        c3.ajouter(ligne(t("c_services"), "", badge(["evolution", "x-office-calendar", "office-calendar"], "#FF9500"), apps))
        if os.path.exists("/usr/local/bin/thunderbird"):
            tb = QPushButton(t("ajouter_compte")); tb.clicked.connect(lambda: lancer(["thunderbird", "-mail"]))
            c3.ajouter(ligne(t("c_tb"), "", badge(["thunderbird", "internet-mail"], "#0A84FF"), [tb]))
        self.statut = QLabel(""); self.statut.setObjectName("note"); self.statut.setWordWrap(True); self.corps.addWidget(self.statut)
        self.corps.addStretch(1)

    @staticmethod
    def app_mdp():
        for cmd in (["kwalletmanager5"], ["seahorse"], ["kwalletmanager"]):
            if any(os.path.exists(os.path.join(d, cmd[0])) for d in ("/usr/local/bin", "/usr/bin")):
                return cmd
        return ["seahorse"]

    def afficher(self):
        Tache(lambda: run(self.CMD + ["liste"], 30), self.remplir)

    def remplir(self, r):
        self.carte.vider()
        try:
            comptes = json.loads(r or "[]")
        except ValueError:
            comptes = []
        if not comptes:
            self.carte.ajouter(ligne("", t("c_aucun"))); return
        for c in comptes:
            b = QPushButton(t("c_suppr")); b.clicked.connect(lambda _=False, c_=c: self.supprimer(c_))
            serv = [t(k) for k, on in (("c_courrier", c.get("courrier")), ("c_agenda", c.get("agenda")), ("c_contacts", c.get("contacts"))) if on]
            self.carte.ajouter(ligne(c.get("adresse") or c.get("nom"), " · ".join(serv),
                                     badge(["user-identity", "internet-mail"], "#007AFF"), [b]))

    def supprimer(self, c):
        q = QMessageBox.question(self, t("comptes"), t("c_suppr_q") % (c.get("adresse") or c.get("nom")))
        if q != QMessageBox.StandardButton.Yes:
            return
        Tache(lambda: run(self.CMD + ["supprimer", c["uid"]], 60), lambda _r: self.afficher())

    def ajouter(self, fournisseur, titre):
        d = QDialog(self); d.setWindowTitle(titre); v = QVBoxLayout(d)
        champs = {}
        def champ(cle, mdp=False, texte=""):
            l = QLabel(t(cle)); v.addWidget(l)
            e = QLineEdit(texte); v.addWidget(e)
            if mdp:
                e.setEchoMode(QLineEdit.EchoMode.Password)
            champs[cle] = e
        champ("c_nom", texte=os.environ.get("USER", ""))
        champ("c_adresse")
        oauth = fournisseur in ("google", "microsoft", "yahoo")
        if not oauth:
            champ("c_mdp_app", mdp=True)
        if fournisseur == "autre":
            for k in ("c_imap", "c_smtp", "c_caldav", "c_carddav"):
                champ(k)
        n = QLabel(t("c_oauth_note") if oauth else t("c_mdp_note")); n.setObjectName("note"); n.setWordWrap(True); v.addWidget(n)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(d.accept); bb.rejected.connect(d.reject); v.addWidget(bb)
        d.resize(440, 0)
        if d.exec() != QDialog.DialogCode.Accepted:
            return
        adr = champs["c_adresse"].text().strip()
        env = dict(os.environ)
        if fournisseur == "autre":
            env.update({"POU_IMAP": champs["c_imap"].text().strip(), "POU_SMTP": champs["c_smtp"].text().strip(),
                        "POU_CALDAV": champs["c_caldav"].text().strip(), "POU_CARDDAV": champs["c_carddav"].text().strip()})
        secret = champs["c_mdp_app"].text() if "c_mdp_app" in champs else ""
        cmd = self.CMD + ["ajouter", fournisseur, adr, champs["c_nom"].text().strip()]

        def faire():
            try:
                p = subprocess.run(cmd, input=secret, capture_output=True, text=True, timeout=120, env=env)
                return p.returncode, (p.stdout + p.stderr).strip()
            except (OSError, subprocess.TimeoutExpired) as e:
                return 1, str(e)

        def fini(r):
            code, sortie = r
            if code != 0:
                self.statut.setText(t("c_echec") % sortie.replace("ERREUR ", ""))
            else:
                self.statut.setText(t("c_ajoute"))
                if oauth:   # la fenêtre du fournisseur (connexion) s'ouvre dans le Courrier
                    lancer(["evolution", "-c", "mail"])
            self.afficher()
        Tache(faire, fini)
'''
s = s[:debut] + PAGE + s[fin:]
open(p, "w", encoding="utf-8").write(s)
print("ok", p)
