import sys,os,shutil;sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
H="/tmp/plhome";shutil.rmtree(H,ignore_errors=True);os.environ.update(XDG_DATA_HOME=H+"/d",XDG_CONFIG_HOME=H+"/c")
from PyQt6.QtTest import QTest
from plottinator.main import *
from plottinator import effects as E
app=QApplication([]);app.setStyle("Fusion")
from PyQt6.QtCore import QLocale;QLocale.setDefault(QLocale(QLocale.Language.German))
w=Window();w.show();cv=w.cv;d=cv.doc
S=lambda c:{"t":"solid","c":c}
def F(k,bx,c,**p): 
    i=Item("path",E.flex_subs(k,p,bx),name=k,stroke=c,fill=S(c),data=dict(flex=k,p=p,box=bx));d.items.append(i);return i
F("Schneeflocke",(20,20,70,70),"#1d4ed8");F("Herz",(110,25,60,55),"#d62828");F("Zahnrad",(190,20,75,75),"#8a9593");F("Blume",(200,110,70,70),"#e0008a").fill={"t":"rad","c":"#fcbf49","c2":"#e0008a"}
t=Item("text",data=dict(text="Fröhlich",family="DejaVu Serif",size=110.,bold=True),stroke="#0b7a75",fill=S("#0b7a75"));t.transform(G.translate(20,160));d.items.append(t)
i=F("Tortenstück",(30,190,80,80),"#f77f00",winkel=300);i.fill={"t":"pat","name":"Streifen","c":"#f77f00","c2":"#ffffff","s":8}
F("Wolke",(140,200,100,60),"#2a9d5c").fill=None
def shot(n): app.processEvents();QTest.qWait(420);w.grab().save(f"/tmp/s_{n}.png")
cv.set_sel([d.items[1]]);w.show_panel("style");shot(1)
cv.set_sel([t]);w.open_effect("Warp");shot(2)
w.show_panel("cut");w.panels["cut"].mode.setCurrentIndex(1);shot(3)
cv.set_sel([d.items[2]]);w.pick_tool("nodes");w.set_cfg("dark",True);w.apply_theme();shot(4)
w.set_cfg("dark",False);w.apply_theme();w.pick_tool("select")
for k in("page","text","arrange","trace","layers","library"): cv.set_sel([t]);w.show_panel(k);QTest.qWait(250);w.stack.currentWidget().widget().grab().save(f"/tmp/p_{k}.png")
