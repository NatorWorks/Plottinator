import sys
exec(open(__file__.replace("hinweise.py","shots.py")).read().split("def shot(n)")[0].replace("__file__",repr(__file__)))
from PyQt6.QtGui import QHelpEvent,QPainter
from PyQt6.QtCore import QPoint,QEvent
ui_font(app)
def shot(n):
    app.processEvents();QTest.qWait(420);px=w.grab()
    if w.hints.src is not None:
        c=w.hints.card;p=QPainter(px);p.drawPixmap(w.mapFromGlobal(c.pos()),c.grab());p.end()
    px.save(f"/tmp/s_{n}.png")
def hint(b,pos=None):
    q=pos or b.rect().center();app.sendEvent(b,QHelpEvent(QEvent.Type.ToolTip,q,b.mapToGlobal(q)));QTest.qWait(200)
cv.set_sel([d.items[1],d.items[2]]);w.show_panel("modify");hint(w.tool_btn["pen"]);shot(1);w.hints.hide()
cv.set_sel([t]);w.open_effect("Warp");v=w.panels["effects"].pick;hint(v.viewport(),v.visualRect(v.model().index(11,0)).center());shot(2);w.hints.hide()
w.show_panel("cut");w.panels["cut"].mode.setCurrentIndex(1);hint(w.rail_btn["trace"]);shot(3);w.hints.hide()
w.set_cfg("dark",True);w.apply_theme();w.show_panel("arrange");hint(w.bar_btn["import"]);shot(4);w.hints.hide()
w.set_cfg("dark",False);w.apply_theme()
w.shapes.popup(w.mapToGlobal(QPoint(100,200)));app.processEvents();QTest.qWait(200);w.shapes.grab().save("/tmp/shapes.png");w.shapes.close()
for k in("page","style","text","arrange","trace","layers","library"): cv.set_sel([t]);w.show_panel(k);QTest.qWait(250);w.stack.currentWidget().widget().grab().save(f"/tmp/p_{k}.png")
