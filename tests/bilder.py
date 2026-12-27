"""Bildschirmfotos für die Projektseite. Aufruf: bilder.py de|en Zielordner"""
import sys,os,shutil,json;sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
L,Z=sys.argv[1:3];H="/tmp/plbild";shutil.rmtree(H,ignore_errors=True);os.makedirs(H+"/plottinator");os.makedirs(Z,exist_ok=True);json.dump({"lang":L},open(H+"/plottinator/einstellungen.json","w"));os.environ.update(XDG_DATA_HOME=H,XDG_CONFIG_HOME=H)
from PyQt6.QtTest import QTest
from PIL import Image,ImageDraw
from plottinator.main import *
from plottinator import effects as E
app=QApplication([]);app.setStyle("Fusion");ui_font(app);app.fenster=w=Window();w.show()
S=lambda c:{"t":"solid","c":c}
def F(k,b,c,**p): i=Item("path",E.flex_subs(k,p,b),name=sprache.T(k),stroke=c,fill=S(c),data=dict(flex=k,p=p,box=b));w.cv.doc.items.append(i);return i
def T(s,x,y,size,c,**k): i=Item("text",data=dict(text=s,size=size,**k),name=s,stroke=c,fill=None if k.get("family","").startswith("Strich") else S(c));w.cv.doc.items.append(i);i.transform(G.translate(x,y));return i
def foto(n,sel=(),ms=900): w.cv.set_sel(list(sel));app.processEvents();QTest.qWait(ms);w.hints.hide();w.grab().save(f"{Z}/{n}.png")
def neu(): w.add_doc(Doc());i=w.tabs.count()-2;w.tabs.widget(i).doc.dirty=False;w.tabs.removeTab(i);app.processEvents();QTest.qWait(200)
# 1 Zeichnen
F("Schneeflocke",(25,25,75,75),"#2563eb");F("Stern",(115,28,70,70),"#f59e0b");h=F("Herz",(205,32,72,64),"#dc2626");F("Zahnrad",(25,200,75,75),"#64748b");F("Blume",(115,200,72,72),"#a855f7");F("Mond",(210,200,60,72),"#0d9488")
T("Plottinator",18,165,132.,"#1c1917",family="Strich: Handschrift");w.show_panel("style");foto("1-zeichnen",[h])
# 2 Schneiden
w.show_panel("cut");w.panels["cut"].mode.setCurrentIndex(1);foto("2-schneiden")
# 3 dunkles Aussehen
w.set_cfg("dark",True);w.apply_theme();w.show_panel("layers");foto("6-dunkel",[h]);w.set_cfg("dark",False);w.apply_theme()
# 4 Effekte
neu();t=T("Hallo" if L=="de" else "Hello",38,130,230.,"#be185d",family="DejaVu Serif",bold=True);F("Herz",(100,180,100,88),"#be185d").fill=S("#fce7f3")
w.open_effect("Strass");foto("3-effekte",w.cv.doc.items[1:],1500)
# 5 Drucken und Schneiden
neu();p=w.cv.doc.page;p.update(w=210,h=297,regmarks=3)
p["media"]="DIN A4"
for n,(k,c) in enumerate((("Stern","#f59e0b"),("Herz","#ef4444"),("Blume","#a855f7"),("Wolke","#0ea5e9"),("Tropfen","#14b8a6"),("Sprechblase","#84cc16"))): F(k,(45+(n%2)*65,50+(n//2)*65,50,50),c)
w.show_panel("page");w.cv.fit();foto("4-drucken-und-schneiden")
# 6 Nachzeichnen
im=Image.new("RGB",(900,700),"#fde68a");g=ImageDraw.Draw(im);g.ellipse((560,90,740,270),fill="#f97316");g.polygon([(0,520),(230,200),(420,470),(560,310),(900,620),(900,700),(0,700)],fill="#334155");g.polygon([(230,200),(165,290),(215,275),(245,310),(300,302)],fill="#f8fafc")
for x,y,s in ((90,640,1.),(200,670,1.3),(640,660,1.2),(770,680,1.5)): g.polygon([(x,y-150*s),(x-45*s,y),(x+45*s,y)],fill="#14532d")
im.save(H+"/berge.png");neu();w.cv.doc.items.extend(files.load(H+"/berge.png"));i=w.cv.doc.items[-1];b=i.bbox();k=230/(b[2]-b[0]);i.transform(G.translate(-b[0],-b[1]));i.transform((k,0,0,k,0,0));i.transform(G.translate(37,60))
w.show_panel("trace");w.cv.set_sel(w.cv.doc.items[-1:]);w.panels["trace"].mode.setCurrentIndex(1);foto("5-nachzeichnen",w.cv.doc.items[-1:],2500)
w.hints.stop()
for i in range(w.tabs.count()): w.tabs.widget(i).doc.dirty=False
