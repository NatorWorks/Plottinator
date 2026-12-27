# Plottinator

**Freies Gestaltungs- und Schneideprogramm für Schneideplotter unter Linux und Windows.**
[English version below](#english)

![Zeichnen und Gestalten](bilder/de/1-zeichnen.png)

## Was es kann
- Zeichnen: Formen, Kurven, Text, Text auf Pfad, einlinige Schriften für Stifte
- Effekte: Versatz, Schatten, Verzerren, Strass, Puzzle, Klappkarten, Skizzenfüllung und mehr
- Bilder in Schnittlinien umwandeln, Drucken und Schneiden mit Passermarken
- Öffnet SVG, DXF, PDF, EPS, Bilder, HPGL und Stickdateien
- Steuert Hobby-Schneideplotter wie Silhouette Cameo, Portrait und Curio direkt über USB oder Bluetooth
- Oberfläche auf Deutsch und Englisch, umschaltbar im laufenden Betrieb

## Bilder
| | |
|---|---|
| ![Schneiden: je Farbe eigene Einstellungen](bilder/de/2-schneiden.png)<br>Schneiden: je Farbe eigene Einstellungen | ![Effekte, hier Strass](bilder/de/3-effekte.png)<br>Effekte, hier Strass |
| ![Drucken und Schneiden mit Passermarken](bilder/de/4-drucken-und-schneiden.png)<br>Drucken und Schneiden mit Passermarken | ![Bilder nachzeichnen](bilder/de/5-nachzeichnen.png)<br>Bilder nachzeichnen |
| ![Dunkles Aussehen](bilder/de/6-dunkel.png)<br>Dunkles Aussehen | |

## Herunterladen
Die Pakete liegen unter [Releases](../../releases/latest). Es muss nichts nachgeladen werden.

| System | Datei | Installieren |
|---|---|---|
| Linux Mint, Debian, Ubuntu | `…_Debian-Mint_komplett.deb` | Doppelklick oder `sudo apt install ./DATEI.deb` |
| Fedora | `…_Fedora_komplett.rpm` | Doppelklick oder `sudo dnf install ./DATEI.rpm` |
| Andere Linux-Systeme | `…-x86_64.AppImage` | In den Eigenschaften ausführbar machen, dann Doppelklick |
| Windows 10 und 11 (64 Bit) | `…-Windows-Setup.exe` | Doppelklick. Der Installer ist nicht signiert, deshalb warnt Windows: „Weitere Informationen“, dann „Trotzdem ausführen“ |

Neue Versionen meldet Plottinator selbst (abschaltbar). Entfernen: „Hilfe → Plottinator deinstallieren“.

## Bitte beachten
Am echten Gerät erprobt ist bisher die Verbindung über USB und Bluetooth unter Linux. Die Werte für Druck und Tempo sind Startwerte:
Mach bei jedem neuen Material zuerst einen Testschnitt. Fehler und Erfahrungen mit deinem Plotter gerne unter [Issues](../../issues) melden.

## Unterstützen
Plottinator ist kostenlos. Wenn es dir hilft, freut sich Sascha Pape über einen Kaffee: Knopf „Buy me a Coffee“ im Programm.

## Lizenz
© 2026 Sascha Pape. [GNU GPL 3](LICENSE) oder neuer, ohne jede Gewährleistung. Teile von Code und Texten entstanden mit KI-Unterstützung (Claude).
Die fertigen Pakete enthalten fremde Bestandteile, siehe [Lizenzliste](paket/QUELLEN.txt). Deren Quelltexte: [Release „quelltexte-1“](../../releases/tag/quelltexte-1).

Unabhängiges Projekt ohne Verbindung zu Silhouette America, Inc. oder Graphtec. Gerätenamen gehören ihren Eigentümern und stehen hier nur, um die
Verträglichkeit anzugeben. Dank an [inkscape-silhouette](https://github.com/fablabnbg/inkscape-silhouette), das die Gerätebefehle erforscht hat.

Selbst bauen und Versionen veröffentlichen: [LIESMICH.md](LIESMICH.md). Änderungen: [AENDERUNGEN.txt](AENDERUNGEN.txt).

---

## English

**Free design and cutting software for vinyl cutters on Linux and Windows.**

![Drawing and designing](bilder/en/1-zeichnen.png)

- Draw shapes, curves, text, text on a path and single-line fonts for pens
- Effects: offset, shadow, warp, rhinestones, puzzle, pop-up cards, sketch fills and more
- Trace images into cut lines, print and cut with registration marks
- Opens SVG, DXF, PDF, EPS, images, HPGL and embroidery files
- Controls hobby cutters such as Silhouette Cameo, Portrait and Curio directly via USB or Bluetooth
- German and English interface, switchable at any time

| | |
|---|---|
| ![Cutting: separate settings per colour](bilder/en/2-schneiden.png)<br>Cutting: separate settings per colour | ![Effects, here rhinestones](bilder/en/3-effekte.png)<br>Effects, here rhinestones |
| ![Print and cut with registration marks](bilder/en/4-drucken-und-schneiden.png)<br>Print and cut with registration marks | ![Tracing images](bilder/en/5-nachzeichnen.png)<br>Tracing images |
| ![Dark appearance](bilder/en/6-dunkel.png)<br>Dark appearance | |

**Download:** all packages are under [Releases](../../releases/latest) and need no further downloads. Use the `.deb` for Mint, Debian and Ubuntu, the
`.rpm` for Fedora, the `.AppImage` for other Linux systems, and `Windows-Setup.exe` for Windows 10 and 11 (64-bit). The Windows installer is not signed:
choose "More info", then "Run anyway".

**Please note:** so far, USB and Bluetooth have been tried with a real device on Linux only. Force and speed values are starting points, so make a test cut
for every new material. Please report problems under [Issues](../../issues).

**License:** © 2026 Sascha Pape. [GNU GPL 3](LICENSE) or later, without any warranty. Parts of the code and texts were created with AI assistance (Claude).
The packages contain [third-party components](paket/QUELLEN.txt); their source code is in the [release "quelltexte-1"](../../releases/tag/quelltexte-1).
Independent project, not affiliated with Silhouette America, Inc. or Graphtec. Device names belong to their owners and only indicate compatibility.
