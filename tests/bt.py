import os,sys,shutil,socket,threading,asyncio,time;sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) if not sys.flags.no_user_site else None
import plottinator
from plottinator import cutter as C
# 1. Adressaufbau und Fehlermeldung am echten Kernel
assert C.rfcomm_addr("C0:11:22:33:44:55",1).hex()=="1f00"+"5544332211c0"+"0100",C.rfcomm_addr("C0:11:22:33:44:55",1).hex()
try: C.Bluetooth("00:1B:41:00:00:01")
except C.CutError as e: print("ohne Adapter:",e)
# 2. Klassisch: Datenweg über ein Socketpaar
def serve(rx,tx,le=False):
    got=b"";wait=0
    while True:
        b=rx()
        if not b: return
        got+=b
        while got:
            if got[:2]==b"\x1b\x04": got=got[2:]
            elif got[:2]==b"\x1b\x05": tx(b"1\x03" if wait else b"0\x03");wait=max(0,wait-1);got=got[2:]
            elif got[:2]==b"\x1b\x15": tx(b"1,0\x03");got=got[2:]
            elif got==b"\x1b": break
            elif b"\x03" in got:
                c,got=got.split(b"\x03",1);wait=2
                if c==b"FG": tx(b"CAMEO 4 V1.10    \x03");wait=0
                else: log.append(c.decode())
            else: break
a,b=socket.socketpair();log=[]
threading.Thread(target=serve,args=(lambda:b.recv(100),b.sendall),daemon=True).start()
C.rfcomm=lambda addr:a
cmds,_=C.gpgl([(C.default_action(),[__import__("numpy").array([(i%90+5,(i*7)%80+5) for i in range(600)],float)])],"Cameo 4")
l=C.Bluetooth("00:1B:41:00:00:01");print(C.Session(l).identify("Cameo 4"));log.clear()
C.Session(l).run(cmds);assert log==cmds;print("klassisch ok",len(cmds))
# 3. LE gegen einen nachgebildeten bleak-Client
import bleak
class Dev: pass
class Client:
    seen=[]
    def __init__(s,dev,timeout=0,disconnected_callback=None): s.dev=dev;s.n={};s.q=asyncio.Queue();s.buf=[];Client.last=s;s.p=0
    async def connect(s):
        class Sv: get_service=staticmethod(lambda u:1 if u==C.BluetoothLE.SERVICE else None)
        s.services=Sv;s.r,s.w=socket.socketpair();loop=asyncio.get_running_loop()
        tx=lambda d:[loop.call_soon_threadsafe(s.n[C.BluetoothLE.RX],None,bytearray(d[i:i+3])) for i in range(0,len(d),3)]
        threading.Thread(target=serve,args=(lambda:s.r.recv(100),tx),daemon=True).start()
    async def start_notify(s,u,f): s.n[u]=f
    async def pair(s): s.p=1
    async def write_gatt_char(s,u,d,response=True):
        assert len(d)<=20
        if need_pair and not s.p: raise Exception("NotPermitted: Not paired")
        if u==C.BluetoothLE.TX: s.w.sendall(bytes(d))
    async def disconnect(s): s.w.close()
class Scan:
    @staticmethod
    async def find_device_by_address(a,timeout=0): return Dev() if visible else None
bleak.BleakClient,bleak.BleakScanner=Client,Scan
for need_pair,visible in ((0,1),(1,1)):
    log.clear();l=C.connect_bluetooth("C0:11:22:33:44:55");assert isinstance(l,C.BluetoothLE)
    print(C.Session(l).identify("Cameo 4"));log.clear();C.Session(l).run(cmds);assert log==cmds,(len(log),len(cmds));print("LE ok, Kopplung nötig:",need_pair)
C.bt_info=lambda a:"Device C0:11:22:33:44:55 (random)\n\tConnected: yes\n";import glob;glob.glob=lambda p:["/sys/class/bluetooth/hci0","/sys/class/bluetooth/hci0:12"]
visible=0;l=C.connect_bluetooth("C0:11:22:33:44:55");print("schon verbunden:",Client.last.dev.details["path"]);l.close()
R=lambda a,i:[(c.__name__,x) for c,x in C.bt_routes(a,i)]
print(R("C0:11:22:33:44:55",""),R("00:11:22:33:44:55","Device 00:11:22:33:44:55 (public)\n UUID: Serial Port (00001101-0000)"),R("AC:3F:A4:00:00:01","Device x (public)\n UUID: "+C.BluetoothLE.SERVICE))
C.bt_info=lambda a:"";C.Bluetooth.__init__=lambda s,a:(_ for _ in ()).throw(C.CutError("Der Plotter ist nicht erreichbar."))
try: C.connect_bluetooth("C0:11:22:33:44:55")
except C.CutError as e: print(e)
