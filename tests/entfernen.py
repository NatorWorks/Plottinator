import os,sys,json,shutil
H="/tmp/weg";shutil.rmtree(H,ignore_errors=True)
os.environ.update(XDG_CONFIG_HOME=H+"/c",XDG_DATA_HOME=H+"/d",XDG_CACHE_HOME=H+"/k",PATH="/tmp/fake:"+os.environ["PATH"])
os.makedirs(H+"/c/plottinator");json.dump({"lang":"de"},open(H+"/c/plottinator/einstellungen.json","w"));open(H+"/meins.plott","w").write("x")
from plottinator.main import *;from plottinator import entfernen as R;from PyQt6.QtTest import QTest
app=QApplication([]);app.setStyle("Fusion");ui_font(app);app.setQuitOnLastWindowClosed(False)
app.fenster=w=Window();w.show()
def fake(s): open("/tmp/fake/pkexec","w").write("#!/bin/sh\n"+s);os.chmod("/tmp/fake/pkexec",0o755)
def warte(d):
    while d.proc.state()!=d.proc.ProcessState.NotRunning: QTest.qWait(50)
    QTest.qWait(50)
d=R.Remove(w);print(d.cmd);d.show();QTest.qWait(200);d.grab().save("/tmp/weg0.png")
fake("exit 126\n");d.go.click();warte(d);print(1,d.t.text(),os.path.exists(R.START),w.isVisible())
fake("echo Sperre belegt;exit 100\n");d.go.click();warte(d);print(2,d.t.text(),d.n.text())
d.data.setChecked(True);fake('exec "$@"\n');d.go.click();print("beschäftigt",d.t.text());warte(d);d.grab().save("/tmp/weg1.png")
print(3,d.t.text(),repr(d.n.text()),os.path.exists(R.START));print("übrig:",[os.path.join(r,x) for r,a,f in os.walk(H) for x in f+a]);d.no.click();w.hints.stop()
