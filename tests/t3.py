import sys,os,shutil;sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
H="/tmp/plhome";shutil.rmtree(H,ignore_errors=True);os.environ.update(XDG_DATA_HOME=H+"/d",XDG_CONFIG_HOME=H+"/c")
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PyQt6.QtWidgets import QApplication,QMessageBox
from PyQt6.QtCore import Qt,QPointF,QPoint
from PyQt6.QtTest import QTest
app=QApplication([]);app.setStyle("Fusion")
import plottinator
from plottinator.main import *
from plottinator import cutter as C
errs=[]
def hook(t,v,tb): errs.append(v);traceback.print_exception(t,v,tb)
sys.excepthook=hook
w=Window();w.show();app.processEvents();cv=w.cv;d=cv.doc
L=Qt.MouseButton.LeftButton;N=Qt.KeyboardModifier.NoModifier
def pt(x,y): return cv.to_scr(x,y).toPoint()
def drag(*p,mod=N):
    QTest.mousePress(cv,L,mod,pt(*p[0]))
    for a,b in zip(p,p[1:]):
        for k in range(1,6): QTest.mouseMove(cv,pt(a[0]+(b[0]-a[0])*k/5,a[1]+(b[1]-a[1])*k/5));app.processEvents()
    QTest.mouseRelease(cv,L,mod,pt(*p[-1]));app.processEvents()
def bb(): return [round(v,1) for v in cv.sel_box()]
w.pick_tool("rect");drag((20,20),(80,60));print("rect",bb(),len(d.items))
w.pick_tool("select");drag((50,40),(70,50));print("move",bb())
drag((90,70),(130,90));print("move?/handle",bb())
w.undo();print("undo",bb());w.redo();w.undo()
w.set_flex("Stern");drag((120,30),(180,90));print("star",bb(),len(d.items))
w.show_panel("modify");w.panels["modify"].on_flex("n",8);print("flex n",len(cv.sel[0].subs()[0].n))
w.pick_tool("ellipse");drag((150,60),(210,110))
w.pick_tool("free");drag((20,120),(60,140),(100,120),(120,150));print("free",len(cv.sel[0].subs()[0].n))
w.pick_tool("pen")
for p in((30,200),(60,180),(90,200)): QTest.mouseClick(cv,L,N,pt(*p))
QTest.mouseClick(cv,L,N,pt(30,200));print("pen",cv.sel[0].subs()[0].closed,len(cv.sel[0].subs()[0].n))
w.pick_tool("text");QTest.mouseClick(cv,L,N,pt(150,200));w.panels["text"].t.setPlainText("Hallö");app.processEvents();print("text",cv.sel[0].data["text"],bb())
w.do("all");print("all",len(cv.sel));w.do("group");print("group",len(d.items));w.do("ungroup");print(len(d.items))
cv.set_sel([d.items[1],d.items[2]]);w.do("weld");print("weld",len(d.items),bb());w.undo()
cv.set_sel(d.items[:1]);w.do("copy");w.do("paste");print("paste",len(d.items));w.do("delete");print(len(d.items))
cv.set_sel(d.items[:1]);w.pick_tool("knife");drag((60,20),(60,90));print("knife",len(d.items));w.undo()
cv.set_sel(d.items[:1]);w.pick_tool("eraser");drag((60,20),(60,90));print("erase",len(d.items),len(cv.sel[0].subs()));w.undo()
cv.set_sel(d.items[:1]);w.pick_tool("nodes");n=cv.sel[0].subs()[0].n[0,:2];drag(tuple(n),(n[0]-10,n[1]-10));print("node",bb());cv.node_op("add");w.undo()
cv.set_sel(d.items[:1]);w.pick_tool("grid");drag((40,30),(30,20));cv.grid_apply();print("grid",bb());w.undo();w.pick_tool("select")
for k in w.panels: w.show_panel(k);app.processEvents()
for n in ops.EFFECTS:
    cv.set_sel(d.items[:1]);w.open_effect(n);QTest.qWait(230);print(n,len(cv.preview),w.panels["effects"].info.text());k=len(d._undo);w.panels["effects"].apply()
    if len(d._undo)>k:w.undo()
w.import_file("/tmp/b.png");im=cv.sel[0]
w.show_panel("trace");p=w.panels["trace"];p.th.setValue(200);QTest.qWait(400);print("trace",p.info.text());p.apply(True);print(len(d.items))
for m in range(4):
    cv.set_sel([i for i in d.items if i.kind=="image"][:1]);p.mode.setCurrentIndex(m);QTest.qWait(350);print(" ",p.info.text())
w.show_panel("layers");w.panels["layers"].new();w.panels["layers"].put();w.panels["layers"].move(-1)
w.nest(2,4);w.align("page")
w.show_panel("cut");c=w.panels["cut"]
for m in range(4): c.mode.setCurrentIndex(m);QTest.qWait(250);print("cut",c.L.count(),c.info.text())
c.mat.setCurrentText("Fotokarton 300 g");c.add_action();QTest.qWait(250);print([ (a["tool"],len(p)) for a,p in c.steps()])
c.simulate();QTest.qWait(200);c.stop_sim()
for e in("svg","pdf","png","jpg","dxf","plt"): w.export_to("/tmp/ex."+e);print(e,os.path.getsize("/tmp/ex."+e))
d.save("/tmp/ex.plott");w.open_path("/tmp/ex.plott");w.close_tab(1);w.import_file("/tmp/ex.pdf");print("pdf ok",len(w.cv.doc.items))
w.autosave();print("autosave",len(os.listdir(w.auto_dir)))
w.cfg["dark"]=True;w.apply_theme();app.processEvents()
# Schneidsitzung gegen ein nachgebildetes Gerät
class Fake:
    """Nachgebildetes Gerät: verschluckt nichts, antwortet zerstückelt, ist zeitweise beschäftigt."""
    err=OSError
    def __init__(s,fw=b"CAMEO 4 V1.10    \x03",tools=b"2,4\x03",reg=b"    0\x03"): s.b=b"";s.q=[];s.n=0;s.fw,s.tools,s.reg=fw,tools,reg;s.over=0;s.wait=0;s.since=0;s.closed=0
    def write(s,b,ms=0):
        s.over=max(s.over,len(b));b=b[:300]
        if b==b"\x1b\x05":
            s.n+=1;s.wait=max(0,s.wait-1);s.q+=[b"1" if s.wait else b"0",b"\x03"];s.since=0;return 2
        if b==b"\x1b\x15": s.q.append(s.tools);return 2
        if b==b"FG\x03": s.q.append(s.fw);return 3
        if b==b"\x1b\x04": return 2
        s.since+=len(b);s.big=max(getattr(s,"big",0),s.since)
        s.b+=b;s.wait=3
        if b"TB123" in s.b[-60:] or b"TB124" in s.b[-60:]: s.q.append(s.reg)
        return len(b)
    def read(s,ms=0):
        if s.q: return s.q.pop(0)
        raise OSError("timed out")
    def close(s): s.closed=1
import time as _t;_t.sleep=lambda x:None
w.tabs.setCurrentIndex(0)
for m in C.MODELS:
    for reg in (0,3,4):
        d.page["regmarks"]=reg;cm,lost=c.commands(m,c.steps());f=Fake();C.Session(f).run(cm)
        assert f.b==C.encode([x for x in cm if isinstance(x,str)]),m
        assert f.closed and f.over<=1024 and f.big<=1024,(m,f.over,f.big)
        nums=[x for x in cm if isinstance(x,str)]
        P=C.PROFILE[m];W=min(P["width"],d.size()[0])*20+1
        for x in nums:
            if x[0] in "MD" and x[1].isdigit(): a,b=map(int,x[1:].split(","));assert 0<=b<=W,(m,x)
            if x.startswith("J") and P["holders"]==1 and P["gen"]>=3: assert x=="J0",(m,x)
print("alle",len(C.MODELS),"Modelle übertragen, Blockgröße ok")
i=C.Session(Fake()).identify("Cameo 4");print(i,C.check("Cameo 4",[(dict(C.default_action()),[])],i["tools"],(304.8,304.8)))
print(C.check("Portrait 4",[(dict(C.default_action(),tool="Kraft-Messer",holder=2,pressure=40,speed=25),[])],None,(304.8,304.8)))
for t,e in (("CAMEO5ALPHA-1234","Cameo 5 Alpha"),("CAMEO5ALPHAPLUS-9","Cameo 5 Alpha Plus"),("CAMEOPROMARK2-1","Cameo Pro MK-II"),("CAMEO4-77","Cameo 4"),("CAMEO 4 PLUS V1.2","Cameo 4 Plus"),("CAMEO V1.10","Cameo"),("PORTRAIT4-3","Portrait 4"),("CAMEO 7 V1",None),("Silhouette V1.10",None),("CURIO2-1","Curio 2"),("Silhouette CAMEO 5","Cameo 5")):
    assert C.model_from_name(t)==e,(t,C.model_from_name(t))
for bad,txt in ((Fake(reg=b"    1\x03"),"Passermarken"),):
    try: C.Session(bad).run(cm);print("FEHLT")
    except C.CutError as x: assert txt in str(x)
class Kaputt(Fake):
    def write(s,b,ms=0):
        if len(s.b)>1500: raise OSError("timed out")
        return super().write(b,ms)
k=Kaputt()
try: C.Session(k).run(cm);print("FEHLT")
except C.CutError as x: print("Abbruch bei Störung:",str(x)[:40],k.closed)
from plottinator.model import MACHINES
print("ohne Seite:",set(C.MODELS)-set(MACHINES),"ohne Plotter:",set(MACHINES)-set(C.MODELS))
print("FEHLER:",errs)
w.hints.stop();sys.excepthook=sys.__excepthook__;sys.stdout.flush()
for i in range(w.tabs.count()): w.tabs.widget(i).doc.dirty=False
w.close();app.processEvents();del cv,c,p,w;app.processEvents()
