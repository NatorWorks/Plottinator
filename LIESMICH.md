# Plottinator
Freies Gestaltungs- und Schneideprogramm für Schneideplotter unter Linux und Windows (GPL 3 oder neuer). © 2026 Sascha Pape

- Debian, Mint, Ubuntu: `sudo apt install ./plottinator_1.0.1_Debian-Mint_komplett.deb`
- Fedora: `sudo dnf install ./plottinator-1.0.1_Fedora_komplett.rpm`
- Andere Linux-Systeme: `chmod +x Plottinator-1.0.1-x86_64.AppImage`, dann doppelklicken
- Windows 10 und 11 (64 Bit): `Plottinator-1.0.1-Windows-Setup.exe`
- Aus dem Quelltext: `python3 -m plottinator`

Bauen: `paket/bauen_voll.sh`, danach `paket/bauen_appimage.sh`; Windows-Installer mit `paket/bauen_windows.sh`; schlanke Pakete mit `paket/bauen.sh`.
Tests: `python3 tests/t1.py`, `t2.py`, `t3.py`, `update.py`. Unabhängiges Projekt ohne Verbindung zu Silhouette America oder Graphtec.
Die Bedeutung der Gerätebefehle hat das Projekt inkscape-silhouette erforscht.

## Bausteine
Die Bauskripte erwarten Ordner mit Python, Qt und den Hilfsprogrammen. Welche Versionen und wie sie übersetzt wurden, steht in `BAUHINWEISE.txt`
im Archiv `Plottinator-Fremdquelltexte-1.tar`. Ändert sich ein Baustein, muss auch dieses Archiv erneuert werden.

## Updates über GitHub
Plottinator sieht beim Start höchstens einmal am Tag nach, ob unter „Releases“ eine neuere Version liegt, und über „Hilfe → Nach Updates suchen“.
1. Einmalig das Projekt in `plottinator/update.json` eintragen, zum Beispiel `{"github": "NAME/plottinator"}`, und die Pakete bauen.
2. Für jede Version auf GitHub „Releases → Draft a new release“ wählen, als Tag die Versionsnummer angeben (`v1.0`), im Text die Neuerungen beschreiben
   und die vier Pakete (.deb, .rpm, .AppImage, Setup.exe) mit ihren Namen aus `dist` anhängen. „Pre-release“ nicht ankreuzen.
GitHub berechnet zu jeder Datei eine Prüfsumme. Plottinator installiert nur, wenn sie stimmt.
