import http.server, json, math, time, sys, urllib.parse
APP = sys.argv[1]
start = time.time()
inst = {"zon_start_kw":2.5,"zon_start_min":10,"zon_stop_kw":1,"ond_interval":12,"ref_bron":1.6,"ref_wp":1.8,"ref_afgifte":1.8,"ref_boiler":2,"druk_marge":0.3,"dt_bron_max":8,"dt_afg_max":9,"grens_aanvoer":43,"stel_soort":0,"stel_altijd":56,"stel_min_open":2,"stel_min_tijd":30,"regeling":1 if "--perkamer" in sys.argv else 0,"kamer_marge_onder":0.2,"kamer_marge_boven":0.2,"max_starts":3,"kamer_weg_min":15,"vocht_duur":30,"oefen_dag":1,"oefen_uur":10,"stil_van":0,"stil_tot":0,"testrun_dagen":1,"testrun_uur":10,"bord":0,"relais_laag":0,"pin_buzzer":23,"pin_led":2,"pin_knop":27,"pin_g1":16,"pin_g2":17,"pin_g3":18,"pin_g4":19,"pin_g5":21,"pin_g6":22,
        "vw_min_aan":15,"vw_min_uit":10,"vat_min_aan":20,"vat_min_uit":10,"ip_cmi":"192.168.1.153","ip_p1":"192.168.1.136","coe_node":32,"coe_poort":5441,
        "ruimte_min":15,"ruimte_max":24,"koel_min":18,"wacht_ha":5,"wacht_cmi":10,"zon_onder":48,"avond_tijd":17,"avond_grens":45,"nacht_van":2,"nacht_tot":3}
klus = {"nr":0,"fase":0,"stap":0,"rest_s":-1,"druk":None,"ok":False,"afgebroken":False,"uitslag":"","sein_comp":False,"sein_pomp":False,"pomp_over_s":0,"looptijd_s":0}
hand={"stand":[2,2,2,2,2,2],"rest":[0]*6,"bezig":False,"cmi_login":True,"fout":""}
TOK="a"*32
inst.update({"dat_ond":20500,"dat_f1":0,"dat_f2":20700})
coe = {"n":0,"t":0,"w":12.3,"d":False,"actief":False}
ond = [{"e":int(time.time())-86400*3,"s":3,"u":2,"d":[1.0,None,1.3,None],"t":""},{"e":int(time.time())-86400*40,"s":1,"u":1,"d":[1.6,None,None,None],"t":""},{"e":int(time.time())-86400*270,"s":4,"u":0,"d":[None]*4,"t":"Glycol bijgevuld door Kamil"}]
meld = [{"c":14,"sinds_s":95,"ack":False,"t":"Filter 1 schoonmaken"}] if "--storing" in sys.argv else [{"c":11,"sinds_s":420,"ack":False,"t":"Home Assistant weggevallen"}] if "--melding" in sys.argv else []
inr={"doel":[18.0,18.0,19.0,19.0,20.0,20.0],"rondes":[]}
log = [{"e":int(time.time())-i*400,"u":0,"s":"vrbyi"[i%5],"t":"Logregel nummer %d, met een tekst; en \"aanhalingstekens\"" % i} for i in range(60)]
snap={"t":0,"inst":dict(inst)}
def inst_snap():
    if time.time()-snap["t"]>=2: snap["t"]=time.time(); snap["inst"]=dict(inst)
    return snap["inst"]
PK=["pin_buzzer","pin_led","pin_knop","pin_g1","pin_g2","pin_g3","pin_g4","pin_g5","pin_g6"]
UIT=[4,13,16,17,18,19,21,22,23,25,26,27,32,33]
def pin_mag(r,p): return p==0 or p in UIT or (r==1 and p==2) or (r==2 and p in (34,35,36,39))
def pins():
    i=snap["inst"]
    return {"chip":"esp32","laag":bool(i["relais_laag"]),"knop":False,"actief":[int(i[k]) for k in PK],"mag":{"uit":UIT,"led":[2],"knop":[34,35,36,39]},"rgb":65280}
KN=["Badkamer","Slaapkamer","Hobbykamer","Flinn","Woonkamer","Keuken"]
KT=[(21.3,22.0,62,1),(17.9,17.0,55,1),(23.4,19.0,48,2),(18.6,19.0,51,1),(20.1,20.5,49,1),(20.1,20.5,49,1)]
def kam():
    i=snap["inst"]; reg=int(i["regeling"]); so=int(i["stel_soort"]); pk=reg==1 and "--geenha" not in sys.argv
    g=[]
    for k,(t,d,h,st) in enumerate(KT):
        tt=None if ("--sensorweg" in sys.argv and k==3) else t
        dp=round(t-(100-h)/5,1)
        doel=d if st==1 else 16.0
        if tt is None: zo,zr=True,"x"
        elif st==2: zo,zr=(tt<16.0),("b" if tt<16 else "u")
        else: zo,zr=(tt<doel-0.2),("k" if tt<doel-0.2 else "w")
        if k==0 and "--vocht" in sys.argv: zo,zr=True,"v"
        g.append({"n":KN[k],"st":st,"t":tt,"h":h,"dp":dp,"d":doel,"tk":round(doel-(tt or doel),1),"zo":zo,"zr":zr,"bo":False,"vh":k==0 and "--vocht" in sys.argv,"kf":False})
    return {"reg":reg,"pk":pk,"uvr":pk and so>0,"leid":4 if pk and so>0 else 0,"extra":1 if "--starts" in sys.argv else 0,"starts":4 if "--starts" in sys.argv else 1,"vers":12,"g":g}
def verd():
    so=int(snap["inst"]["stel_soort"])
    if not so: return {"soort":0,"oef":0,"g":[{"o":True,"w":True,"r":"","s":False}]*6}
    km=kam()
    if km["pk"]:
        g=[{"o":x["zo"],"w":True,"r":x["zr"]} for x in km["g"]]
        for x in g: x["s"]=(x["o"] if so==2 else not x["o"])
        return {"soort":so,"oef":0,"g":g}
    g=[{"o":True,"w":True,"r":"h"},{"o":False,"w":False,"r":"h"},{"o":True,"w":False,"r":"t"},{"o":True,"w":True,"r":"h"},{"o":True,"w":False,"r":"a"},{"o":True,"w":True,"r":"h"}]
    for x in g: x["s"]=(x["o"] if so==2 else not x["o"])
    return {"soort":so,"oef":0,"g":g}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def j(self,d):
        b=json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Type","application/json"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u=urllib.parse.urlparse(self.path).path
        if u=="/":
            b=open(APP,"rb").read(); self.send_response(200); self.send_header("Content-Type","text/html"); self.end_headers(); self.wfile.write(b)
        elif u=="/api/status":
            up=int(time.time()-start)+93780
            self.j({"versie":"C10 2026-12-01","up":up,"tijd":int(time.time()),"wifi":True,"ip":"192.168.1.192","rssi":-64,"ssid":"bontebeers",
                "ha":{"ok":True,"weg_s":420 if meld else 0},"cmi":({"ingesteld":True,"getest":False,"ok":False,"leeftijd_s":-1,"via":"web"} if "--vers" in sys.argv else {"ingesteld":True,"getest":True,"ok":True,"leeftijd_s":12,"via":"web"}),
                "p1":({"ingesteld":True,"getest":False,"ok":False,"w":None,"leeftijd_s":-1} if "--vers" in sys.argv else {"ingesteld":True,"getest":True,"ok":True,"w":-1385,"leeftijd_s":3}),
                "coe":{"node":int(inst["coe_node"]),"poort":5441,"dig":15,"a1":21.0,"a2":18.0,"a5":19.6,"pakketten":coe["n"],"leeftijd_s":int(time.time()-coe["t"]) if coe["n"] else -1,"reden":None if inst["coe_node"] else "nodenummer niet ingesteld",
                       "test":{"w":coe["w"],"d":coe["d"],"a_nr":32,"d_nr":16,"leeftijd_s":int(time.time()-coe["t"]) if coe["actief"] else -1}},"uvr":{"via":"coe","vers":True,"leeftijd_s":40,"node":1,"pakketten":5,"storingen":0,"s1":3.1,"s2":12.4,"s3":29.8,"s4":34.6,"s5":5.5,"s6":49.7,"a1":1,"a2":1,"a3":1,"a4":0,"a5":1,"a6":0},"door":{"bron":9.3,"afgifte":4.8,"taak_bron":9.3,"taak_afgifte":None,"grens_bron":8,"grens_afgifte":9,"meet":True,"f1":True,"f2":False},"bed":{"verwarmen":True,"boiler":False,"laadt":True,"koelen":False,"vakantie":False},"boil":{"regie":True,"schakelaar":True,"klok":1020,"reden":"z","zon":True,"nacht":False,"gekeken":True,"nodig":False,"avond_s6":47.3,"hand":False,"onderbr":True,"echt":False},"klus":klus,"hand":hand,"admin_ingesteld":True,"uvrx":{"vers":True,"f4":52.0,"gk":19.0,"ga":27.4,"km":19.6},"meldingen":meld,"buzzer":False,"inst":inst_snap(),"verd":verd(),"kam":kam(),"pins":pins()})
        elif u=="/api/log": self.j({"up":100,"regels":log})
        elif u=="/api/onderhoud": self.j({"max":30,"regels":ond})
        elif u=="/api/inregel": self.j(inr)
        elif u=="/api/runs":
            import random; random.seed(3); nu=int(time.time()); rr=[]; t=nu-60
            for i in range(60):
                s=2 if i%25==7 else (1 if i>20 else 0)
                d=random.randint(120,360) if i>20 else random.randint(900,1800)
                rr.append({"e":t-d,"d":d,"m":round(40.6+random.random()*0.4,1) if s==1 else (52.0 if s==2 else round(37+random.random()*2,1)),"r":round(25+random.random()*2,1),"a":40.5,"s":s})
                t-=d+random.randint(240,1500)
            self.j({"grens":41.0,"tijd":nu,"bezig":True,"runs":rr})
        elif u=="/api/historie":
            n=576; p1=[]
            for i in range(n):
                h=(i*5/60+6)%24
                sun=max(0,math.sin((h-8)/9*math.pi))*4200 if 8<h<17 else 0
                hp=2200 if (i%7)<2 else 0
                p1.append(int(450+hp-sun+ (150 if 17<h<22 else 0)))
            temps={k:[int((b+3*math.sin(i/40+o))*10) for i in range(n)] for k,b,o in [("s1",3,0),("s2",7,1),("s3",28,2),("s4",34,3),("s5",6,4),("s6",48,5)]}
            comp=[1 if (i%7)<2 else 0 for i in range(n)]; boil=[1 if (i%70)<3 else 0 for i in range(n)]
            self.j(dict({"stap":300,"aantal":n,"laatste":int(time.time()),"p1":p1,"comp":comp,"boil":boil},**temps))
        elif u=="/api/kamerhist":
            g=int((urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("g",["0"])[0]) or 0)
            if not 1<=g<=6: self.j({"fout":"groep 1-6"}); return
            n=576; t=[];d=[];k=[]; nu=time.time(); kl=False
            base=KT[g-1][1]
            for i in range(n):
                h=((nu-(n-1-i)*300)/3600+1)%24
                doel=base-(1.5 if (h<6.5 or h>22) else 0)
                x=base-0.6+0.9*math.sin(i/22+g)+0.2*math.sin(i/5)
                if x<doel-0.2: kl=True
                elif x>doel+0.2: kl=False
                t.append(None if (g==4 and "--sensorweg" in sys.argv and i>n-20) else int(x*10)); d.append(int(doel*10)); k.append(1 if kl else 0)
            self.j({"stap":300,"aantal":n,"laatste":int(nu),"g":g,"t":t,"d":d,"k":k})
        else: self.send_response(404); self.end_headers()
    def do_POST(self):
        n=int(self.headers.get("Content-Length",0)); q=urllib.parse.parse_qs(self.rfile.read(n).decode())
        t=q.get("t",[""])[0]
        if self.path=="/api/login":
            if q.get("w",[""])[0]=="geheim": return self.j({"t":TOK})
            self.send_response(401); self.end_headers(); return
        a0=q.get("a",[""])[0]
        if (self.path=="/api/set" or a0.startswith("hand") or a0 in ("adm_check","log_wissen","standaard","herstart")) and t!=TOK:
            self.send_response(401); self.end_headers(); return
        if a0.startswith("hand:"):
            nr,m=a0[5:].split(":"); hand["stand"][int(nr)-1]=int(m); hand["rest"][int(nr)-1]=1800 if int(m)!=2 else 0
        if self.path=="/api/set":
            k=q["k"][0]; v=q["v"][0]
            if k in PK:
                r=PK.index(k); p=round(float(v))
                if not pin_mag(r,p) or (p and any(inst[k2]==p for k2 in PK if k2!=k)):
                    print("GEWEIGERD",k,p,flush=True); self.j({"ok":True}); return
                print("PIN",k,p,flush=True)
            inst[k]=v if k.startswith("ip_") else float(v)
            if k=="stel_soort": inst[k]=max(0,min(2,round(inst[k])))
        a=q.get("a",[""])[0]
        if self.path=="/api/actie" and a.startswith("coe_test") and inst["coe_node"]:
            coe["n"]+=2; coe["t"]=time.time(); coe["d"]=not coe["d"]; coe["actief"]=True
            if ":" in a: coe["w"]=float(a.split(":")[1])
        if a=="coe_stop": coe["actief"]=False
        if a.startswith("inregel_doel:"): inr["doel"]=[int(x)/10 for x in a.split(":")[1].split(",")]
        elif a=="inregel_wis": inr["rondes"]=[]
        elif a.startswith("inregel:"):
            e,o,n=a.split(":")[1].split(";"); inr["rondes"].insert(0,{"e":int(e),"oud":[int(x)/10 for x in o.split(",")],"nieuw":[int(x)/10 for x in n.split(",")]})
        if a.startswith("druk_log"):
            d=[float(x) if x else None for x in a.split(":",1)[1].split(";")]; ond.insert(0,{"e":int(time.time()),"s":3,"u":2 if (d[0] or 9)<1.3 else 1,"d":d,"t":""})
        if a.startswith("ond_gedaan"):
            ond.insert(0,{"e":int(time.time()),"s":4,"u":0,"d":[None]*4,"t":a.split(":",1)[1] if ":" in a else ""}); inst["dat_ond"]=int(time.time()//86400)
        if a.startswith("klus_start"): klus.update(nr=int(a.split(":")[1]),fase=1,stap=0,sein_comp=True,sein_pomp=False,pomp_over_s=95,looptijd_s=25)
        if a.startswith("klus_stap"): klus["stap"]=int(a.split(":")[1])
        if a.startswith("klus_klaar"): klus.update(fase=2,rest_s=840,druk=float(a.split(":")[1]))
        if a=="klus_annuleer": klus.update(fase=0,afgebroken=True)
        if a=="klus_sluit": klus.update(fase=0,afgebroken=False)
        if self.path=="/api/actie" and q.get("a",[""])[0]=="ack":
            for m in meld: m["ack"]=True
        self.send_response(200); self.end_headers()
http.server.ThreadingHTTPServer(("127.0.0.1",int(sys.argv[2])),H).serve_forever()
