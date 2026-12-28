import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, (a[:70], s.count(a)); s = s.replace(a, b)
rep('''def ligne(titre="", sous="", gauche=None, droite=(), clic=None):
    w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(12, 8, 12, 8); h.setSpacing(10)
    if isinstance(gauche, QIcon):
        ic = QLabel(); ic.setPixmap(gauche.pixmap(QSize(26, 26))); gauche = ic
    if gauche is not None:
        h.addWidget(gauche)
    c = QVBoxLayout(); c.setSpacing(0)
    a = QLabel(titre); a.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
    c.addWidget(a)
    if sous:
        b = QLabel(sous); b.setObjectName("secondaire"); b.setWordWrap(True); c.addWidget(b)
    h.addLayout(c, 1)
    for d in droite:
        h.addWidget(d)
    return w''', '''class LigneAdaptative(QWidget):
    """Ligne de réglage qui suit la largeur de la fenêtre : textes à la ligne, et les contrôles de droite passent sous le
    texte quand la place manque. Jamais de barre de défilement horizontale."""
    def __init__(self, gauche, textes, droite):
        super().__init__()
        from PyQt6.QtWidgets import QGridLayout
        self.g = QGridLayout(self); self.g.setContentsMargins(12, 8, 12, 8)
        self.g.setHorizontalSpacing(10); self.g.setVerticalSpacing(6)
        self.col = 0
        if gauche is not None:
            self.g.addWidget(gauche, 0, 0, 2, 1, Qt.AlignmentFlag.AlignTop if False else Qt.AlignmentFlag.AlignVCenter); self.col = 1
        self.textes = QWidget(); self.textes.setLayout(textes)
        self.g.addWidget(self.textes, 0, self.col); self.g.setColumnStretch(self.col, 1)
        self.droite = QWidget(); hd = QHBoxLayout(self.droite); hd.setContentsMargins(0, 0, 0, 0); hd.setSpacing(10)
        for d in droite:
            hd.addWidget(d)
        self.a_droite = bool(droite); self.empile = None
        if self.a_droite:
            self.disposer(False)
        else:
            self.droite.hide()

    def disposer(self, empile):
        if empile == self.empile:
            return
        self.empile = empile
        self.g.removeWidget(self.droite)
        if empile:
            self.g.addWidget(self.droite, 1, self.col, 1, 1, Qt.AlignmentFlag.AlignRight)
        else:
            self.g.addWidget(self.droite, 0, self.col + 1)

    def largeur_min_textes(self):
        return 160

    def minimumSizeHint(self):
        s = super().minimumSizeHint()
        if not self.a_droite:
            return QSize(min(s.width(), 200), s.height())
        m = self.g.contentsMargins()
        g = (self.g.itemAtPosition(0, 0).widget().sizeHint().width() + 10) if self.col else 0
        return QSize(min(s.width(), m.left() + m.right() + g + max(self.largeur_min_textes(), self.droite.minimumSizeHint().width())), s.height())

    def resizeEvent(self, e):
        if self.a_droite:
            m = self.g.contentsMargins()
            g = (self.g.itemAtPosition(0, 0).widget().sizeHint().width() + 10) if self.col else 0
            besoin = m.left() + m.right() + g + self.largeur_min_textes() + 10 + self.droite.sizeHint().width()
            self.disposer(e.size().width() < besoin)
        super().resizeEvent(e)


def ligne(titre="", sous="", gauche=None, droite=(), clic=None):
    if isinstance(gauche, QIcon):
        ic = QLabel(); ic.setPixmap(gauche.pixmap(QSize(26, 26))); gauche = ic
    c = QVBoxLayout(); c.setSpacing(0); c.setContentsMargins(0, 0, 0, 0)
    a = QLabel(titre); a.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction); a.setWordWrap(True)
    c.addWidget(a)
    if sous:
        b = QLabel(sous); b.setObjectName("secondaire"); b.setWordWrap(True); c.addWidget(b)
    return LigneAdaptative(gauche, c, list(droite))''')
rep('''        zone = QScrollArea(); zone.setWidgetResizable(True)''',
'''        zone = QScrollArea(); zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)   # le contenu suit la largeur (défilement vertical seulement)''')
open(p, "w").write(s); print("ok", p)
