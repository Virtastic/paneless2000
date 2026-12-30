"""The other side of a call, as somebody hostile would write it (from the independent review of w2k/nm). NM: folder of the code (default: the installed one).
Everything stays on 127.0.0.0/8 and in folders of its own; needs no window and no real device."""
import sys, os, tempfile, queue, time, socket, re, threading, json, struct, secrets, asyncio, subprocess, shutil, atexit
S = os.environ.get("NM", "/usr/lib/paneless-accessories/w2k/nm")
sys.dont_write_bytecode = True
W = tempfile.mkdtemp(prefix="nmreview"); atexit.register(shutil.rmtree, W, True)
os.environ["XDG_CONFIG_HOME"] = W + "/cfg"
if "nm" not in sys.modules:
    import importlib.util
    spec=importlib.util.spec_from_file_location("nm",S+"/__init__.py",submodule_search_locations=[S]); nm=importlib.util.module_from_spec(spec); sys.modules["nm"]=nm; spec.loader.exec_module(nm)
from nm import store, net, phone, link, sip
bad = 0
def ok(w, v, more=""):
    global bad; bad += not v; print("PASS" if v else "FAIL", w, more, flush=True)
def done(): print("failed:", bad, flush=True); os._exit(bool(bad))
def new_cert():
    """another certificate: a computer that was set up anew, or somebody in between"""
    p = store.folder() + "/privacy.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "3000", "-subj", "/CN=NetMeeting", "-keyout", W + "/k", "-out", W + "/c"], check=True, stderr=subprocess.DEVNULL)
    open(p, "w").write(open(W + "/k").read() + open(W + "/c").read()); os.chmod(p, 0o600)
new_cert()
P=(15060,15061,11503)
class Media:
    def __init__(s): s.log=[]
    def start(s,*a): s.log.append("start")
    def stop(s): s.log.append("stop")
    def move(s,*a): s.log.append("move")
    def keyframe(s): pass
class Pc:
    def __init__(self,ip,cls=None,auto=True,**k):
        self.q,self.ev,self.auto=queue.Queue(),[],auto
        self.set=store.Settings(); self.set.update(first="V",**k); self.media=Media(); self.ip=ip
        phone.Net=lambda post,ui,me,name="":net.Net(post,ui,me,name,bind=ip,ports=P)
        def socks():
            s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind((ip,0)); return s,s.getsockname()[1]
        phone.sockets=socks
        self.ph=(cls or phone.Phone)(lambda f,*a:self.q.put((f,a)),self.set,self,self.media)
        assert self.ph.start(), self.ph.net.failed
    def __getattr__(self,n):
        if n.startswith("__"): raise AttributeError(n)
        return lambda *a:self.ev.append((n,)+a)
    def ring(self,c,j):
        self.ev.append(("ring",c,j))
        if self.auto: self.ph.accept(c)
    def log(self,c,what):
        self.ev.append(("log",c,what))
    def on_message(self,who,h,b): self.ev.append(("msg",who,h,b))
    def pump(self,t=.4,until=None):
        e=time.time()+t
        while time.time()<e:
            try:
                f,a=self.q.get(timeout=.02); f(*a)
            except queue.Empty: pass
            if until and until(): return True
        return bool(until and until())
class Raw:
    """a hostile or plain SIP caller with a raw data line, from its own loopback address"""
    def __init__(self,ip,vip,cid=None):
        self.ip,self.vip,self.cid=ip,vip,cid or secrets.token_hex(6)
        self.u=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); self.u.bind((ip,0)); self.u.settimeout(3); self.port=self.u.getsockname()[1]; self.seq=1; self.to="<sip:v@%s>"%vip; self.t=None; self.id=secrets.token_hex(6)
    def msg(self,m,body=b"",extra=""):
        h="%s sip:v@%s SIP/2.0\r\nVia: SIP/2.0/UDP %s:%d;branch=z9hG4bK%s\r\nFrom: \"M\" <sip:m@%s>;tag=1\r\nTo: %s\r\nCall-ID: %s\r\nCSeq: %d %s\r\nContact: <sip:m@%s:%d>\r\n%sContent-Type: application/sdp\r\nContent-Length: %d\r\n\r\n"%(m,self.vip,self.ip,self.port,secrets.token_hex(5),self.ip,self.to,self.cid,self.seq,m,self.ip,self.port,extra,len(body))
        self.u.sendto(h.encode()+body,(self.vip,P[0]))
    def invite(self,sdp=None,extra=""):
        sdp=sdp if sdp is not None else "v=0\r\nc=IN IP4 %s\r\nm=application 9 TCP/NETMEETING *\r\na=setup:active\r\n"%self.ip
        self.msg("INVITE",sdp.encode(),"X-NetMeeting: 3;meeting=0\r\n"+extra)
    def final(self):
        while 1:
            r=self.u.recv(65000).decode()
            if r.startswith("SIP/2.0") and int(r[8:11])>=200: break
        self.resp=r; self.code=int(r[8:11]); self.to=re.search(r"(?m)^To: (.*?)\r",r)[1]; return self.code
    def ack(self): self.msg("ACK")
    def bye(self): self.seq+=1; self.msg("BYE")
    def data(self):
        port=int(re.search(r"m=application (\d+)",self.resp)[1]); key=re.search(r"nm-key:(\w+)",self.resp)[1]
        self.t=socket.create_connection((self.vip,port),3,(self.ip,0)); self.t.settimeout(2); self.t.sendall(b"NM1 "+key.encode()+b"\n")
    def fr(self,h,b=b""): self.t.sendall(link.frame(h,b))
    def hello(self,**k): self.fr(dict({"t":"hello","id":self.id,"me":{"name":"M"},"room":"","people":[]},**k))
    def frames(self,t=.6):
        out=[]; self.t.settimeout(t)
        self.buf=getattr(self,"buf",b"")
        try:
            while 1:
                d=self.t.recv(1<<20)
                if not d: out.append("EOF"); break
                self.buf+=d
        except TimeoutError: pass
        except OSError as e: out.append(repr(e))
        res=[]
        while len(self.buf)>=6:
            n,j=struct.unpack(">IH",self.buf[:6])
            if len(self.buf)<n+4: break
            res.append((json.loads(self.buf[6:6+j]),self.buf[6+j:n+4])); self.buf=self.buf[n+4:]
        return res+out
def call(v,r,hello=True):
    r.invite(); v.pump(.3); r.final(); r.ack(); v.pump(.2); r.data(); v.pump(.3)
    if hello: r.hello(); v.pump(.3); r.frames(.2)
