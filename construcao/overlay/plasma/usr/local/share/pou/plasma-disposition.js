// pouOS — disposition du bureau, comme sur Mac et sans menus en double :
// barre de menus fine en haut (menus de l'application, état du système,
// horloge) et Dock en bas (Launchpad, applications, corbeille).
// Exécuté une fois par pou-session-setup via org.kde.PlasmaShell.evaluateScript.

// Fond d'écran pouOS
desktops().forEach(function (d) {
  d.wallpaperPlugin = "org.kde.image";
  d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
  d.writeConfig("Image", "file:///usr/local/share/pou/fonds-dynamiques/Montagnes/jour.jpg");
  d.writeConfig("FillMode", 2);
  // Icônes du bureau à droite, en colonnes, comme sur Mac
  d.currentConfigGroup = ["General"];
  d.writeConfig("alignment", 1);       // 1 = à droite
  d.writeConfig("arrangement", 1);     // 1 = colonnes (de haut en bas)
  d.writeConfig("sortMode", -1);
  d.writeConfig("positions", "");
  d.reloadConfig();
});

// Retire les panneaux existants
panels().forEach(function (p) { p.remove(); });

// Barre de menus (haut)
var barre = new Panel();
barre.location = "top";
barre.height = Math.round(gridUnit * 1.6);
barre.floating = false;               // pleine largeur, collée en haut, comme sur Mac
barre.opacity = "translucent";
// Menu du pou (comme le menu Pomme) : À propos, Réglages, Forcer à quitter,
// Canivete, et en bas Suspendre / Hiberner / Redémarrer / Éteindre / Verrouiller / Changer d'utilisateur / Fermer la session
var pou = barre.addWidget("org.kde.plasma.kickoff");
pou.currentConfigGroup = ["General"];
pou.writeConfig("icon", "pou-louse-symbolic");   // suit automatiquement le thème clair/sombre
pou.writeConfig("favorites", ["applications:pou-apropos.desktop", "applications:pou-reglages.desktop",
                              "applications:pou-reglages-reseau.desktop", "applications:pou-reglages-bluetooth.desktop",
                              "applications:pou-boutique.desktop", "applications:pou-mise-a-jour.desktop",
                              "applications:pou-forcer.desktop", "applications:pou-canivete-choisir.desktop"]);
pou.writeConfig("systemFavorites", ["suspend", "hibernate", "reboot", "shutdown", "lock-screen", "switch-user", "logout"]);
pou.writeConfig("primaryActions", 3);            // boutons d'alimentation et de session
pou.writeConfig("showActionButtonCaptions", true);
pou.writeConfig("favoritesDisplay", 1);          // liste, comme un menu
pou.writeConfig("compactMode", true);
pou.writeConfig("favoritesPortedToKAstats", false); // favoris ci-dessus repris au démarrage suivant
barre.addWidget("org.kde.plasma.appmenu");      // menu global de l'application active
barre.addWidget("org.kde.plasma.panelspacer");
barre.addWidget("org.kde.plasma.systemtray");
var horloge = barre.addWidget("org.kde.plasma.digitalclock");
horloge.currentConfigGroup = ["Appearance"];
horloge.writeConfig("showDate", true);
horloge.writeConfig("dateFormat", "shortDate");

// Dock (bas, flottant, centré). Longueur fixe : le mode « fit » écrase les
// icônes tant que la liste des applications n'est pas chargée.
var dock = new Panel();
dock.location = "bottom";
dock.height = 72;
dock.alignment = "center";
dock.lengthMode = "custom";
dock.minimumLength = 680;
dock.maximumLength = 680;
dock.floating = true;
dock.hiding = "none";
// Launchpad : grille plein écran de toutes les applications (seul menu d'apps)
var lp = dock.addWidget("org.kde.plasma.kickerdash");
lp.currentConfigGroup = ["General"];
lp.writeConfig("icon", "/usr/local/share/pou/launchpad.png");
lp.writeConfig("useCustomButtonImage", true);
lp.writeConfig("customButtonImage", "/usr/local/share/pou/launchpad.png");
// Launchpad : boutons de session et d'alimentation (verrouiller, changer d'utilisateur, fermer la session,
// veille, hibernation, redémarrer, éteindre)
lp.writeConfig("systemFavorites", ["lock-screen", "switch-user", "logout", "suspend", "hibernate", "reboot", "shutdown"]);
var taches = dock.addWidget("org.kde.plasma.icontasks");
taches.currentConfigGroup = ["General"];
taches.writeConfig("launchers", [
  "applications:org.kde.dolphin.desktop",
  "applications:firefox.desktop",
  "applications:thunderbird.desktop",
  "applications:pou-boutique.desktop",
  "applications:org.kde.gwenview.desktop",
  "applications:org.kde.elisa.desktop",
  "applications:libreoffice-startcenter.desktop",
  "applications:pou-reglages.desktop",
  "applications:org.kde.konsole.desktop",
  "applications:pou-sessao.desktop"
].join(","));
taches.writeConfig("iconSpacing", 2);
dock.addWidget("org.kde.plasma.trash");

// Boutons de fenêtre à gauche, comme sur Mac
var kwin = ConfigFile("kwinrc");
kwin.group = "org.kde.kdecoration2";
kwin.writeEntry("ButtonsOnLeft", "XIA");
kwin.writeEntry("ButtonsOnRight", "");
