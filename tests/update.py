"""Update-Funktion gegen einen nachgebildeten GitHub-Server auf diesem Rechner."""
import os,sys,json,hashlib,threading,http.server,shutil,time
if "PLOTT_PAKET" not in os.environ: sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
H="/tmp/upt";shutil.rmtree(H,ignore_errors=True);os.environ.update(XDG_CONFIG_HOME=H+"/c",XDG_DATA_HOME=H+"/d",XDG_CACHE_HOME=H+"/k");os.makedirs(H+"/c/plottinator");json.dump({"lang":"de"},open(H+"/c/plottinator/einstellungen.json","w"))
from plottinator.main import *;from plottinator import update as U;from PyQt6.QtTest import QTest
D=os.urandom(3_000_000);rel={};mode={"kaputt":False,"code":200};hits=[]
class S(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        hits.append((self.path,self.headers["User-Agent"]))
        if self.path=="/weiter": self.send_response(302);self.send_header("Location","ftp://boese/x");self.end_headers();return
        if mode["code"]!=200: self.send_response(mode["code"]);self.end_headers();return
        b=json.dumps(rel).encode() if self.path.endswith("latest") else (D[:-1]+b"x" if mode["kaputt"] else D)
        self.send_response(200);self.send_header("Content-Length",str(len(b)));self.end_headers()
        try: self.wfile.write(b)
        except OSError: pass
s=http.server.ThreadingHTTPServer(("127.0.0.1",0),S);threading.Thread(target=s.serve_forever,daemon=True).start()
B=f"http://127.0.0.1:{s.server_port}";U.API=B;U.SAFE=("https://",B)
sha="sha256:"+hashlib.sha256(D).hexdigest()
def neu(tag,sha=sha): rel.clear();rel.update(tag_name=tag,body="## Neu\n- Schöne **Dinge**",assets=[dict(name=n,browser_download_url=B+"/"+n,size=len(D),digest=sha,state="uploaded") for n in ("Plottinator-9.0-x86_64.AppImage","plottinator_9.0_Debian-Mint.deb","plottinator_9.0_Debian-Mint_komplett.deb","plottinator-9.0_Fedora_komplett.rpm","Plottinator-9.0-Windows-Setup.exe","quelltext.tar.gz")])
# Bausteine
assert [U.clean(x) for x in ("https://github.com/Abc/plott/","Abc/p.git","github.com/a/b/releases/latest","https://boese.de/a/b","a","../x/y","a/..","a/b c")]==["Abc/plott","Abc/p","a/b","","","","",""]
assert U.version("v0.10")>U.version("0.9.9") and U.version("1.0")==U.version("v1") and U.version("neu") is None
neu("v9.0")
for k,e in (("deb","komplett.deb"),("rpm",".rpm"),("exe",".exe"),("appimage",".AppImage")): assert U.latest("a/b",k)["url"].endswith(e)
i=U.latest("a/b","deb");st=threading.Event();p=U.download(i,"deb",lambda a,b:None,st);assert open(p,"rb").read()==D
def fehler(f):
    try: f()
    except Exception as e: return U._message(e)
    raise AssertionError("kein Fehler")
mode["kaputt"]=True;print(fehler(lambda:U.download(i,"deb",lambda a,b:None,st)));assert not os.path.exists(p);mode["kaputt"]=False
print(fehler(lambda:U.download({**i,"sha":""},"deb",lambda a,b:None,st)));print(fehler(lambda:U._open(B+"/weiter")));print(fehler(lambda:U._open("http://github.com/x")))
st.set();print(fehler(lambda:U.download(i,"deb",lambda a,b:None,st)));st.clear()
for c in (404,403,500): mode["code"]=c;print(c,fehler(lambda:U.latest("a/b","deb")))
mode["code"]=200;U.API="http://127.0.0.1:1";U.SAFE+=(U.API,);print(fehler(lambda:U.latest("a/b","deb")));U.API=B
# Oberfläche
app=QApplication([]);app.setStyle("Fusion");ui_font(app);err=[];sys.excepthook=lambda t,v,b:(err.append(v),traceback.print_exception(t,v,b))
app.fenster=w=Window();w.show();app.setQuitOnLastWindowClosed(False)
def warte(f,ms=5000):
    t=time.time()
    while not f() and time.time()-t<ms/1000: QTest.qWait(30)
    assert f()
n=len(hits);assert U.auto(w,w.update_found) is None and len(hits)==n          # ohne Projekt keine Anfrage
U.kind=lambda:"deb";w.set_cfg("update_repo","a/b");U.auto(w,w.update_found);warte(w.upd_btn.isVisible);print(w.upd_btn.text(),"| Kennung",hits[-1][1])
n=len(hits);assert U.auto(w,w.update_found) is None and len(hits)==n          # nur einmal am Tag
w.grab().save("/tmp/up_haupt.png")
inst=[];U.install=lambda *a:(inst.append(a),True)[1]
d=U.UpdateDialog(w,w.upd);d.show();QTest.qWait(200);d.grab().save("/tmp/up_neu.png");assert d.go.text()=="Jetzt aktualisieren"
d.go.click();warte(lambda:d.fertig);print(d.t.text(),"|",d.go.text(),"|",inst[0][1:]);d.reject()
U.install=lambda *a:False;d=U.UpdateDialog(w,w.upd);d.go.click();warte(d.go.isEnabled);print(d.t.text());d.reject()
d=U.UpdateDialog(w);warte(d.go.isEnabled);d.adr.setText("quatsch");d.go.setText("x");d.info=None;d.go.click();print(d.t.text());d.reject()
neu("v"+U.__version__);d=U.UpdateDialog(w);warte(d.go.isEnabled);print(d.t.text())
w.set_language("en");w=app.fenster;assert w.upd_btn.isVisible();print(w.upd_btn.text());neu("v9.0");d=U.UpdateDialog(w);warte(d.go.isEnabled);d.show();QTest.qWait(100);d.grab().save("/tmp/up_en.png");print(d.t.text());d.reject()
w.hints.stop();print("Fehler",err)
