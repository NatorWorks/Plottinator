"""Dezente Hinweise beim Überfahren: kleine Karte mit Name, kurzer Erklärung und Tastenkürzel."""
from PyQt6.QtCore import QEasingCurve, QEvent, QObject, QPoint, QPropertyAnimation, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QAbstractItemView, QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .sprache import T

TOOLS = {
    "select": ("Auswählen", "Objekte anklicken, verschieben, vergrößern und drehen.", "V"),
    "nodes": ("Punkte bearbeiten", "Einzelne Punkte und Kurvengriffe einer Form verschieben.", "N"),
    "lasso": ("Lasso", "Objekte mit einer frei gezogenen Schlinge auswählen.", "Q"),
    "line": ("Linie", "Gerade Linie ziehen. Umschalt rastet in 15°-Schritten ein.", "L"),
    "pen": ("Kurven", "Klicken setzt Ecken, Ziehen biegt die Linie. Enter beendet.", "P"),
    "free": ("Freihand", "Zeichnen wie mit einem Stift.", "F"),
    "smooth": ("Freihand geglättet", "Zeichnen, und zittrige Linien werden automatisch weich.", ""),
    "rect": ("Rechteck", "Rechteck aufziehen. Umschalt ergibt ein Quadrat.", "R"),
    "ellipse": ("Ellipse", "Ellipse aufziehen. Umschalt ergibt einen Kreis.", "E"),
    "flex": ("Formen", "Sterne, Herzen, Zahnräder und mehr. Form wählen, dann aufziehen.", "X"),
    "text": ("Text", "Klicken und schreiben. Klick auf eine Linie: Der Text folgt ihr.", "T"),
    "eraser": ("Radierer", "Teile von Formen wegradieren. Die Breite steht rechts unter „Formen“.", "D"),
    "knife": ("Messer", "Formen mit einem geraden Schnitt teilen.", "K"),
    "knife_free": ("Freies Messer", "Formen entlang einer freien Linie teilen.", ""),
    "magnet": ("Magnetspur", "Eine Kante im Bild grob nachfahren, die Linie schnappt darauf ein.", ""),
    "stone": ("Strassstein", "Einzelne Steine per Klick setzen.", ""),
    "pipette": ("Aussehen übernehmen", "Farbe und Linie eines angeklickten Objekts auf die Auswahl übertragen.", "I"),
    "grid": ("Frei verzerren", "Auswahl über ein Netz in Form ziehen. Enter übernimmt.", "G"),
    "measure": ("Messen", "Abstand und Winkel zwischen zwei Stellen ablesen.", "M"),
    "hand": ("Ansicht schieben", "Den sichtbaren Ausschnitt bewegen. Geht auch mit der Leertaste.", "H"),
}
RAIL = {
    "page": ("Seite", "Plotter, Matte, Materialgröße, Passermarken und Raster."),
    "style": ("Farbe", "Füllung, Verlauf, Muster und Linienart."),
    "text": ("Text", "Schrift, Größe, Abstände und Text auf Pfad."),
    "arrange": ("Anordnen", "Größe, Lage, Ausrichtung und platzsparendes Verschachteln."),
    "modify": ("Formen", "Formen verschweißen, abziehen, zerteilen und Punkte bearbeiten."),
    "effects": ("Effekte", "Versatz, Schatten, Warp, Strass, Puzzle und mehr."),
    "trace": ("Bild", "Fotos und Grafiken in Schnittlinien umwandeln."),
    "layers": ("Ebenen", "Objekte ordnen, ausblenden und sperren."),
    "library": ("Bibliothek", "Eigene Entwürfe ablegen und wiederverwenden."),
    "cut": ("Schneiden", "Material wählen, Testschnitt machen und schneiden."),
}
BAR = {
    "new": ("Neu", "Leeren Entwurf in einem neuen Reiter beginnen.", "Strg+N"),
    "open": ("Öffnen", "Entwurf oder Grafikdatei öffnen.", "Strg+O"),
    "save": ("Speichern", "Entwurf auf dem Rechner sichern.", "Strg+S"),
    "import": ("Importieren", "SVG, DXF, PDF, Bild oder Stickdatei in diesen Entwurf holen.", "Strg+I"),
    "export": ("Exportieren", "Als SVG, PDF, PNG, JPEG, DXF oder HPGL ausgeben.", "Strg+E"),
    "print": ("Drucken", "In Originalgröße drucken, auf Wunsch mit Passermarken.", "Strg+P"),
    "undo": ("Rückgängig", "Den letzten Schritt zurücknehmen.", "Strg+Z"),
    "redo": ("Wiederholen", "Den zurückgenommenen Schritt wiederherstellen.", "Strg+Umschalt+Z"),
    "copy": ("Kopieren", "Auswahl in die Zwischenablage legen.", "Strg+C"),
    "paste": ("Einfügen", "Inhalt der Zwischenablage einsetzen, auch Bilder und Text.", "Strg+V"),
    "duplicate": ("Duplizieren", "Eine Kopie der Auswahl daneben setzen.", "Strg+D"),
    "delete": ("Löschen", "Ausgewählte Objekte entfernen.", "Entf"),
    "group": ("Gruppieren", "Mehrere Objekte zu einem zusammenfassen.", "Strg+G"),
    "ungroup": ("Gruppe auflösen", "Eine Gruppe wieder in Einzelobjekte trennen.", "Strg+Umschalt+G"),
    "front": ("Nach vorn", "Auswahl vor alle anderen Objekte legen.", ""),
    "back": ("Nach hinten", "Auswahl hinter alle anderen Objekte legen.", ""),
    "fit": ("Einpassen", "Die ganze Seite im Fenster zeigen.", "Strg+0"),
}
# Schaltflächen in den Bedienfeldern: Beschriftung -> (Symbol, Erklärung)
BUTTONS = {
    "Auf der Seite zentrieren": ("al_page", "Setzt die Auswahl genau in die Mitte der Seite."),
    "Platz sparend anordnen": ("nest", "Dreht und schiebt Objekte so, dass wenig Material übrig bleibt."),
    "In Pfad umwandeln": ("topath", "Macht aus Text eine Form mit bearbeitbaren Punkten."),
    "Getrennte Teile auseinandernehmen": ("split", "Macht jeden Buchstaben oder jedes Einzelteil zu einem eigenen Objekt."),
    "Linienstärke in Fläche umwandeln": ("stroke2path", "Aus einer dicken Linie wird eine schneidbare Fläche."),
    "Offene Linien verbinden": ("join", "Verbindet Linienenden, die nah beieinanderliegen."),
    "Bild mit Form freistellen": ("cropimage", "Schneidet ein Bild auf die Form zu. Vorher Bild und Form auswählen."),
    "Pfad öffnen oder schließen": ("n_close", "Verbindet Anfang und Ende der Linie oder trennt sie."),
    "Gleiche Linienfarbe auswählen": ("same", "Wählt alle Objekte mit derselben Linienfarbe."),
    "Gleiche Füllung auswählen": ("same", "Wählt alle Objekte mit derselben Füllung."),
    "Als Vorgabe für neue Formen": ("star", "Neue Formen bekommen künftig dieses Aussehen."),
    "Hilfslinien löschen": ("delete", "Entfernt alle aus den Linealen gezogenen Hilfslinien."),
    "Zeichentabelle …": ("table", "Zeigt alle Zeichen der Schrift, auch Zierformen."),
    "Schriftdatei laden …": ("font", "Nutzt eine TTF- oder OTF-Datei, ohne sie im System zu installieren."),
    "An gewählten Pfad binden": ("textpath", "Text und Linie zusammen auswählen, dann folgt der Text der Linie."),
    "Vom Pfad lösen": ("text", "Der Text steht wieder gerade."),
    "Zuweisen": ("plus", "Die gewählte Form wird das eingetragene Zeichen deiner Schrift."),
    "Als TTF speichern …": ("save", "Speichert die zugewiesenen Zeichen als Schriftdatei."),
    "Nachzeichnen": ("trace", "Wandelt das Bild in Schnittlinien um. Das Bild bleibt erhalten."),
    "Nachzeichnen und freistellen": ("cropimage", "Zeichnet nach und entfernt gleichzeitig den Bildhintergrund."),
    "Auf Bild anwenden": ("style", "Übernimmt Helligkeit, Kontrast, Sättigung und Filter."),
    "Mattenfoto laden …": ("camera", "Zeigt dein aufgelegtes Material als Hintergrund, um Formen genau zu platzieren."),
    "Neu": ("plus", "Legt eine neue Ebene an."), "Löschen": ("delete", "Entfernt den gewählten Eintrag."),
    "Sperren": ("lock", "Schützt die Ebene vor Änderungen. Noch einmal klicken hebt den Schutz auf."),
    "Auswahl hierher": ("import", "Verschiebt die Auswahl auf diese Ebene."),
    "Objekt sperren": ("lock", "Das Objekt lässt sich nicht mehr anklicken oder verschieben."),
    "Alles entsperren": ("unlock", "Gibt alle gesperrten Objekte wieder frei."),
    "Neuer Ordner": ("folder", "Legt einen Ordner für deine Entwürfe an."),
    "Auswahl in Bibliothek legen": ("library", "Speichert die Auswahl zum Wiederverwenden."),
    "Eintrag löschen": ("delete", "Entfernt den Entwurf dauerhaft aus der Bibliothek."),
    "Suchen": ("search", "Sucht Plotter an USB und Bluetooth."),
    "Bluetooth-Adresse …": ("bt", "Trägt einen gekoppelten Plotter von Hand ein."),
    "Zweite Aktion": ("plus", "Dieselben Linien noch einmal, etwa erst Stift, dann Messer."),
    "Entfernen": ("delete", "Löscht die zusätzliche Aktion."),
    "Als eigenes Material speichern …": ("save", "Merkt sich Druck, Tempo, Tiefe und Durchgänge unter einem Namen."),
    "Testschnitt": ("test", "Schneidet ein kleines Quadrat mit Dreieck, um die Einstellung zu prüfen."),
    "Simulation": ("play", "Zeigt den Schneidweg am Bildschirm. Der Plotter bleibt aus."),
    "Schneiden": ("cut", "Prüft den Auftrag mit dir und schickt ihn dann an den Plotter."),
    "Als Datei speichern (HPGL, GPGL) …": ("export", "Speichert den Schneidauftrag als Datei."),
    "Anwenden": ("effects", "Übernimmt die Vorschau in den Entwurf."),
}
# Eingabefelder: Beschriftung -> Erklärung
FIELDS = {
    "Druck": "Wie fest das Messer aufdrückt. Lieber niedrig beginnen und steigern.", "Tempo": "Langsamer schneidet feine Details sauberer.",
    "Messertiefe": "Wie weit das Messer herausschaut. Wirkt nur beim Autoblade.", "Durchgänge": "So oft wird jede Linie geschnitten. Hilft bei dickem Material.",
    "Überschnitt (mm)": "Schneidet etwas über den Startpunkt hinaus, damit sich Ecken sauber lösen.", "Position": "In welchem Werkzeughalter das Werkzeug steckt.",
    "Werkzeug": "Welches Messer oder welcher Stift eingesetzt ist.", "Material": "Setzt passende Startwerte. Immer mit einem Testschnitt prüfen.",
    "Passermarken": "Druckt Marken, an denen der Plotter das Motiv erkennt.", "Randlinie (mm)": "Zeigt eine Hilfslinie mit diesem Abstand zum Seitenrand.",
    "Matte": "Größe der Schneidematte.", "Plotter": "Bestimmt die Schneidbreite.", "Strichart": "Gestrichelte Linien werden auch gestrichelt geschnitten.",
    "Schwelle": "Ab welcher Helligkeit etwas als Motiv gilt.", "Beleuchtung ausgleichen": "Hilft bei Fotos mit Schatten oder ungleichem Licht.",
    "Rauschen glätten": "Beruhigt körnige oder stark verkleinerte Bilder.", "Flecken bis (px)": "Kleinere Punkte werden ignoriert.", "Kurvenglätte": "Höher ergibt rundere Linien.",
    "Farbtoleranz": "Wie stark eine Farbe abweichen darf.", "Verfahren": "Schwarz-Weiß für Logos, Farben für mehrfarbige Motive.", "Farben": "Anzahl oder Auswahl der Farben.",
    "Zeichenabstand (mm)": "Abstand zwischen den Buchstaben.", "Zeilenabstand (%)": "Abstand zwischen den Zeilen.", "Drehung": "In welchen Schritten Objekte gedreht werden dürfen.",
    "Rasterweite (mm)": "Abstand der Rasterlinien.", "Deckkraft": "Niedriger macht das Objekt durchsichtiger.",
}


def set_tip(w, title, text="", key=""):
    w.setProperty("tip", [title, text, key])
    w.setAccessibleName(title)
    w.setAccessibleDescription(text)
    w.setToolTip(title)         # löst das Ereignis aus; angezeigt wird die eigene Karte


class Card(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        v = QVBoxLayout(self)
        v.setContentsMargins(17, 13, 17, 15)
        v.setSpacing(3)
        h = QHBoxLayout()
        h.setSpacing(12)
        self.a, self.k, self.b = QLabel(), QLabel(), QLabel()
        h.addWidget(self.a, 1)
        h.addWidget(self.k)
        v.addLayout(h)
        v.addWidget(self.b)
        self.dark = False
        self.fade = QPropertyAnimation(self, b"windowOpacity")
        self.fade.setDuration(130)
        self.fade.setEasingCurve(QEasingCurve.Type.OutCubic)

    def fill(self, title, text, key):
        tx, mu, ch = ("#f1f5f9", "#aeb9c5", "#3b444e") if self.dark else ("#1f2933", "#5b6875", "#eef2f6")
        title, text, key = T(title), T(text), T(key)
        self.a.setText(title)
        self.a.setStyleSheet(f"color:{tx};font-size:12px;font-weight:600;background:transparent")
        self.b.setText(text)
        self.b.setStyleSheet(f"color:{mu};font-size:12px;background:transparent")
        self.k.setText(key)
        self.k.setStyleSheet(f"color:{mu};background:{ch};border-radius:4px;padding:1px 6px;font-size:11px")
        self.k.setVisible(bool(key))
        self.b.setVisible(bool(text))
        fm = self.b.fontMetrics()
        self.b.setWordWrap(False)
        wide = fm.horizontalAdvance(text) > 235
        self.b.setWordWrap(wide)
        self.b.setFixedWidth(235) if wide else (self.b.setMinimumWidth(0), self.b.setMaximumWidth(400))
        self.layout().activate()
        self.resize(self.layout().sizeHint())
        if wide:
            self.resize(self.width(), self.layout().heightForWidth(self.width()) if self.layout().hasHeightForWidth() else self.height())

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(6, 4, -6, -8)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(5, 0, -1):           # weicher Schatten
            p.setBrush(QColor(15, 23, 42, 9))
            p.drawRoundedRect(r.adjusted(-i, -i + 2, i, i + 2), 8 + i, 8 + i)
        p.setBrush(QColor("#272e36" if self.dark else "#ffffff"))
        p.setPen(QPen(QColor("#424c57" if self.dark else "#dde3e9"), 1))
        p.drawRoundedRect(r, 8, 8)


class Hints(QObject):
    """Fängt alle Hinweis-Ereignisse der Anwendung ab und zeigt die Karte."""

    def __init__(self, app, cfg):
        super().__init__(app)
        self.cfg, self.card, self.src = cfg, Card(), None
        self.off = QTimer(self, singleShot=True, interval=9000, timeout=self.hide)
        app.installEventFilter(self)

    def stop(self):
        """Beim Beenden abmelden, solange Qt noch vollständig ist."""
        QApplication.instance().removeEventFilter(self)
        self.off.stop()
        self.card.close()

    def hide(self):
        if self.src is not None:
            self.src = None
            self.card.hide()

    def eventFilter(self, o, e):
        t = e.type()
        if t == QEvent.Type.ToolTip and isinstance(o, QWidget):
            d, box = self.find(o, e)
            if d and self.cfg.get("hints", True):
                self.show(o, d, box)
            return True
        if self.src is not None and (t in (QEvent.Type.MouseButtonPress, QEvent.Type.Wheel, QEvent.Type.KeyPress, QEvent.Type.WindowDeactivate) or (t in (QEvent.Type.Leave, QEvent.Type.Hide) and o is self.src)):
            self.hide()
        return False

    def find(self, o, e):
        """Text und Bereich (global) zum Element unter der Maus."""
        v = o.parent()
        if isinstance(v, QAbstractItemView) and o is v.viewport():
            i = v.indexAt(e.pos())
            d = i.data(Qt.ItemDataRole.UserRole + 9) or ([i.data(Qt.ItemDataRole.ToolTipRole), "", ""] if i.isValid() and i.data(Qt.ItemDataRole.ToolTipRole) else None)
            r = v.visualRect(i)
            return d, r.translated(o.mapToGlobal(QPoint(0, 0)))
        w = o
        while w is not None and not w.isWindow():
            if w.property("tip") or w.toolTip():
                r = w.rect().translated(w.mapToGlobal(QPoint(0, 0)))
                return w.property("tip") or [w.toolTip(), "", ""], r
            w = w.parentWidget()
        return None, None

    def show(self, o, d, box):
        c = self.card
        c.dark = bool(self.cfg.get("dark"))
        c.fill(*(list(d) + ["", ""])[:3])
        scr = (o.screen() or QApplication.primaryScreen()).availableGeometry()
        win = o.window().frameGeometry()
        w, h = c.width(), c.height()
        if box.center().x() < win.left() + 120:                         # Werkzeugleiste links
            x, y = box.right() + 2, box.center().y() - h // 2
        elif box.width() < 130 and box.right() > win.right() - 100 and box.top() > win.top() + 90:     # Leiste rechts
            x, y = box.left() - w - 2, box.center().y() - h // 2
        else:
            x, y = box.center().x() - w // 2, box.bottom() + 1
            if y + h > scr.bottom():
                y = box.top() - h - 1
        c.move(max(scr.left() + 2, min(x, scr.right() - w - 2)), max(scr.top() + 2, min(y, scr.bottom() - h - 2)))
        new = self.src is None
        self.src = o
        c.winId()
        c.windowHandle().setTransientParent(o.window().windowHandle())      # nötig unter Wayland
        if new:
            c.setWindowOpacity(0)
            c.fade.setStartValue(0.0)
            c.fade.setEndValue(1.0)
            c.show()
            c.fade.start()
        c.update()
        self.off.start()
