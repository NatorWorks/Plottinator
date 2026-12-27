import sys,os,shutil,json;sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
H="/tmp/plsp";shutil.rmtree(H,ignore_errors=True);os.environ.update(XDG_DATA_HOME=H+"/d",XDG_CONFIG_HOME=H+"/c");os.makedirs(H+"/c/plottinator");json.dump({"lang":"de"},open(H+"/c/plottinator/einstellungen.json","w"))
import re
from PyQt6.QtTest import QTest
from PyQt6 import QtWidgets as W
from plottinator.main import *
from plottinator import effects as E,cutter as C
app=QApplication([]);app.setStyle("Fusion");ui_font(app);err=[]
def hook(t,v,tb): err.append(v);traceback.print_exception(t,v,tb)
sys.excepthook=hook
app.fenster=w=Window();w.show()
d=w.cv.doc
for k,b,c in (("Stern",(20,20,70,70),"#1d4ed8"),("Herz",(120,25,60,55),"#d62828"),("Zahnrad",(200,20,75,75),"#8a9593")): d.items.append(Item("path",E.flex_subs(k,{},b),name=k,stroke=c,fill={"t":"solid","c":c},data=dict(flex=k,p={},box=b)))
d.items.append(Item("text",data=dict(text="Größe Überall",size=80.,family="Strich: Handschrift"),name="Größe"));d.items[-1].transform(G.translate(20,160))
w.cv.set_sel([d.items[0]]);w.do("duplicate");w.show_panel("cut");c=w.panels["cut"];c.mode.setCurrentIndex(1);QTest.qWait(300)
c.mat.setCurrentText("Fotokarton 300 g");c.tool.setCurrentText("Tiefschnittmesser");job=json.dumps(d.job,sort_keys=True)
def texts(w):
    out=set()
    for x in w.findChildren(W.QWidget):
        for f in ("text","title","placeholderText","toolTip","windowTitle","accessibleName"):
            try: s=getattr(x,f)()
            except Exception: continue
            if isinstance(s,str): out.add(s)
        if isinstance(x,W.QComboBox): out|={x.itemText(i) for i in range(x.count())} if x.count()<80 else {x.itemText(i) for i in range(12)}
        if isinstance(x,W.QListWidget): out|={x.item(i).text() for i in range(x.count())}
        if x.property("tip"): out|={sprache.T(s) for s in x.property("tip")}
        for a in x.actions(): out.add(a.text())
    return out
DE=re.compile(r"[äöüßÄÖÜ„“]|\b(der|die|das|und|oder|nicht|mit|auf|für|Linie|Farbe|Form|Seite|Bild|Schneiden|Auswahl|Schrift|Ebene|Neu|Halter|Druck|Matte|Zoll|Keine?)\b")
def step(lang):
    n0=app.fenster;app.fenster.lang_btn.click();app.processEvents();QTest.qWait(100);n=app.fenster
    assert n is not n0 and n.lang==lang;return n
w=step("en");print("Titel",w.tabs.count(),w.tabs.tabText(0),"| Panel",w.stack.currentWidget() is w.panels["cut"],"| gespeichert",json.load(open(w.cfg_path))["lang"])
assert w.cv.doc is d and len(d._undo)>0
for k in w.panels: w.show_panel(k);w.cv.set_sel([d.items[0]]);QTest.qWait(120)
for n in ops.EFFECTS: w.open_effect(n);app.processEvents()
num=[x.text() for x in w.findChildren(W.QDoubleSpinBox)];print("Zahlen",len(num),num[:4]);assert num and not any("," in x for x in num)
rest=sorted(s for s in texts(w) if DE.search(s) and not s.startswith(("Größe","● Größe")))
print("deutsche Reste:",rest)
w.show_panel("cut");QTest.qWait(300);c=w.panels["cut"];print(c.info.text(),"|",c.L.item(0).text(),"|",c.mat.currentText(),"|",w.panels["cut"].mat.itemText(c.mat.currentIndex()))
assert json.dumps(d.job,sort_keys=True)==job,"Auftrag verändert"
w.panels["cut"].p.setValue(12);assert c.act()["material"]=="Fotokarton 300 g"
w.show_panel("text");w.cv.set_sel([d.items[3]]);app.processEvents();t=w.panels["text"];print("Schrift",t.fam.lineEdit().text(),"|",t.fam.currentText());assert t.fam.currentText()=="Strich: Handschrift"
w.undo();print("Status",w.statusBar().currentMessage())
P=C.check("Portrait 4",[(dict(C.default_action(),tool="Kraft-Messer",holder=2,pressure=40),[])],None,(304.8,304.8));print([sprache.T(x) for x in P])
print(sprache.T("Keine Bluetooth-Verbindung zum Plotter.\n\nBluetooth LE: Der Plotter ist nicht erreichbar.\nKlassisches Bluetooth: Der Plotter antwortet nicht."))
if len(sys.argv)>1:
    for i,k in enumerate(("cut","effects","modify")):
        w.show_panel(k);w.cv.set_sel([d.items[1]]);QTest.qWait(400);w.grab().save(f"/tmp/en_{i}.png")
w=step("de");assert all("," in x.text() for x in w.findChildren(W.QDoubleSpinBox) if x.decimals());assert "Neu" in texts(w) and w.panels["page"];print("zurück",w.tabs.tabText(0),sprache.T("Neu"),d.job["mode"]);w.grab().save("/tmp/de_0.png")
for _ in range(4): w=step("en" if w.lang=="de" else "de")
print("offene Fenster",sum(isinstance(x,Window) and x.isVisible() for x in app.topLevelWidgets()),"Fehler",err)
w.hints.stop();d.dirty=False;sys.excepthook=sys.__excepthook__
