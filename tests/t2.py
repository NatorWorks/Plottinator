import sys,os;sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PyQt6.QtWidgets import QApplication;app=QApplication([])
from plottinator import ops,geom as G,effects as E
from plottinator.model import *
d=Doc()
t=Item("text",data=dict(text="AO {nr}",size=60));t.transform(G.translate(50,100));r=Item("path",E.flex_subs("Ellipse",{},(80,60,60,60)))
def dflt(spec):
    o={}
    for k,v in spec.items(): o[k]=v[2][v[3] if len(v)>3 else 0] if v[0]=="c" else v[2]
    return o
for n,(de,sp,fn) in ops.EFFECTS.items():
    out,rep=fn(d,[t.clone(),r.clone()],dflt(sp));print(f"{n:18}",len(out),rep,[round(x) for x in G.bbox([s for i in out for s in i.subs()])])
R=[G.region(i.subs()).area for i in(t,r)]
for f in(ops.weld,ops.subtract,lambda i:ops.subtract(i,True),ops.intersect,ops.crop,ops.divide,ops.compound,ops.release,ops.split_parts):
    o=f([t,r]);print(getattr(f,'__name__',''),len(o),round(sum(G.region(i.subs()).area for i in o),1))
print(R)
