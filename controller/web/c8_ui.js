/* ===================== C8: admin, info, grafieken, tabellen ===================== */

/* ---------- admin ---------- */
const ADM_SLEUTEL="wp-admin";
function adminSleutel(){try{return localStorage.getItem(ADM_SLEUTEL)||""}catch(_){return ""}}
function zetAdmin(t){try{if(t)localStorage.setItem(ADM_SLEUTEL,t);else localStorage.removeItem(ADM_SLEUTEL)}catch(_){}toonAdmin()}
function isAdmin(){return !!adminSleutel()}
function toonAdmin(){
  const a=isAdmin();document.body.classList.toggle("admin",a);
  const k=$("#adm-knop");k.textContent=a?"Admin: uitloggen":"Inloggen";k.setAttribute("aria-haspopup",a?"false":"dialog");
  $$("[data-actie='log_wissen'],[data-actie='standaard'],[data-actie='herstart'],#coe-test-knop,#coe-stop-knop").forEach(b=>b.classList.add("alleen-admin"));
}
function adminWeg(msg){zetAdmin("");if(msg)loginOpenen(msg)}
function loginOpenen(msg){
  let d=$("#login-kaart");
  if(!d){
    d=document.createElement("dialog");d.className="kaart";d.id="login-kaart";d.setAttribute("aria-labelledby","login-kop");
    d.innerHTML="<form id='login-form'><h2 id='login-kop'>Inloggen als admin</h2><p class='klein zacht' id='login-uit'>Als admin kun je instellingen wijzigen.</p>"+
      "<label class='klein' for='login-ww'>Wachtwoord</label><input id='login-ww' type='password' autocomplete='current-password' required>"+
      "<div class='knoppen' style='margin-top:14px'><button class='knop' type='submit'>Inloggen</button><button class='knop licht' type='button' id='login-nee'>Annuleren</button></div></form>";
    document.body.appendChild(d);
    $("#login-nee").addEventListener("click",()=>d.close());
    $("#login-form").addEventListener("submit",async e=>{
      e.preventDefault();const uit=$("#login-uit");uit.className="klein zacht";uit.textContent="Bezig…";
      try{
        const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded","X-WP":"1"},body:new URLSearchParams({w:$("#login-ww").value})});
        if(r.ok){const j=await r.json();zetAdmin(j.t);$("#login-ww").value="";d.close();c8Status(S);if(S)verwerkStatus();return}
        uit.className="klein meld-fout";
        uit.textContent=r.status===409?"Er is nog geen adminwachtwoord ingesteld. Zet warmtepomp_admin in secrets.yaml en installeer opnieuw.":
          r.status===401?"Dat wachtwoord klopt niet. Na 5 keer fout wacht de controller een minuut.":"Inloggen lukte niet ("+r.status+").";
      }catch(_){uit.className="klein meld-fout";uit.textContent="Geen verbinding met de controller."}
    });
  }
  const uit=$("#login-uit");uit.className=msg?"klein meld-fout":"klein zacht";uit.textContent=msg||"Als admin kun je instellingen wijzigen.";
  if(!d.open)d.showModal();
  setTimeout(()=>$("#login-ww").focus(),30);
}
async function uitloggen(){
  const t=adminSleutel();zetAdmin("");
  try{await fetch("/api/uitloggen",{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded","X-WP":"1"},body:new URLSearchParams({t})})}catch(_){}
  if(S)verwerkStatus();
}

/* ---------- uitgangen en info ---------- */
const INFO={
  a1:{t:"Bronpomp A1",u:"Pompt glycol door de bronnen naar de warmtepomp. Loopt mee met de compressor en loopt 1 min 50 s na.",nr:1,s:[["s2","Van de bron (S2)"],["s1","Naar de bron (S1)"]]},
  a2:{t:"Cv-pomp A2",u:"Pompt het water van de warmtepomp naar de vloer of de boiler. Loopt 1 min 50 s na.",nr:2,s:[["s4","Aanvoer (S4)"],["s3","Retour (S3)"]]},
  a3:{t:"Warmtepomp (compressor A3)",u:"A3 geeft de warmtepomp vrij. De warmtepomp start 1 minuut later en regelt zelf zijn compressor.",nr:3,s:[["s4","Aanvoer (S4)"],["s3","Retour (S3)"]]},
  a6:{t:"3-wegklep A6",u:"Aan: het warme water gaat naar de boiler. Uit: naar de vloer. De boiler gaat voor.",nr:6,s:[["s6","Boiler (S6)"]]},
  f1:{t:"Filter 1 (bron)",u:"Zit bij pomp A1 in het glycolcircuit, tussen twee ISO-T-kranen.",filter:1},
  f2:{t:"Filter 2 (afgifte)",u:"Een Y-filter bij pomp A2 in het cv-water, met een kraan erboven en eronder.",filter:2},
  vloer:{t:"Vloerverwarming",u:"Verdeler met 6 groepen. De UVR regelt op de kamertemperatuur en de stooklijn."},
  boiler:{t:"Boiler 300 l",u:"Wordt geladen op zon en, na de avondcheck, 's nachts. De UVR laadt tot de ingestelde temperatuur."}
};
let infoOpen="";
function infoKaart(){
  let d=$("#info-kaart");
  if(!d){d=document.createElement("dialog");d.className="kaart";d.id="info-kaart";document.body.appendChild(d);
    d.addEventListener("click",e=>{if(e.target===d)d.close()});
    d.addEventListener("close",()=>{infoOpen=""});}
  return d;
}
function infoOpenen(k){infoOpen=k;vulInfo();const d=infoKaart();if(!d.open)d.showModal()}
function datumTekst(dag){if(!dag)return "nog niet vastgelegd";const d=new Date(dag*86400000);return d.toLocaleDateString("nl-NL",{day:"numeric",month:"long",year:"numeric"})}
function vulInfo(){
  const d=infoKaart(), k=infoOpen, i=INFO[k];if(!i)return;
  const s=S||{}, u=s.uvr||{}, x=s.uvrx||{}, ins=s.inst||{};
  let h="<button class='knop licht sluit' type='button' aria-label='Sluiten' data-sluit>✕</button><h2>"+esc(i.t)+"</h2><p class='klein'>"+esc(i.u)+"</p>";
  const w=[];
  if(i.nr)w.push([u["a"+i.nr]==null?"—":(u["a"+i.nr]?"aan":"uit"),"Nu"]);
  (i.s||[]).forEach(([kk,n])=>w.push([u[kk]==null?"—":nl(u[kk],1)+"<small>°C</small>",n]));
  if(k==="vloer"){
    const c=s.coe||{};
    w.push([x.km!=null?nl(x.km,1)+"<small>°C</small>":c.a5!=null?nl(c.a5,1)+"<small>°C</small>":"—","Kamer"]);
    w.push([x.gk!=null?nl(x.gk,1)+"<small>°C</small>":c.a1!=null?nl(c.a1,1)+"<small>°C</small>":"—","Kamer gewenst"]);
    w.push([x.ga!=null?nl(x.ga,1)+"<small>°C</small>":"—","Aanvoer gewenst"]);
    w.push([u.s4==null?"—":nl(u.s4,1)+"<small>°C</small>","Aanvoer (S4)"]);
  }
  if(k==="boiler"){
    const b=s.boil||{};
    w.push([u.s6==null?"—":nl(u.s6,1)+"<small>°C</small>","Nu (S6)"]);
    w.push([nl(x.f4!=null?x.f4:52,0)+"<small>°C</small>","Laadt tot"]);
    w.push([b.echt?"ja":"nee","Laadt nu"]);
  }
  let c9t="";if(i.g){const r=c9InfoWaarden(i,s);w.push(...r.w);c9t=r.t}
  if(w.length)h+="<div class='waarden'>"+w.map(([v,n])=>"<div class='waarde'><div class='getal num' style='font-size:22px'>"+v+"</div><div class='wat'>"+esc(n)+"</div></div>").join("")+"</div>";
  if(c9t)h+="<p class='klein'>"+esc(c9t)+"</p><div class='knoppen'><button class='knop licht' type='button' data-info-pin>Pin wijzigen…</button></div>";
  if(i.filter){
    h+="<p class='klein'>Laatst schoongemaakt: <b>"+esc(datumTekst(ins["dat_f"+i.filter]))+"</b>.</p>";
    const kl=s.klus||{};
    h+="<div class='knoppen'><button class='knop' type='button' data-info-klus='"+i.filter+"'"+(kl.fase===1||kl.fase===2?" disabled":"")+">Klus starten</button></div>";
  }
  if(k==="boiler")h+="<div class='knoppen'><button class='knop' type='button' data-info-boiler"+((s.boil||{}).hand?" disabled":"")+">"+((s.boil||{}).hand?"Laadt één keer…":"Boiler één keer laden")+"</button></div>";
  d.innerHTML=h;
  d.querySelector("[data-sluit]").addEventListener("click",()=>d.close());
}
async function c8Post(a){try{await post("/api/actie",{a});setTimeout(haalStatus,400);return true}catch(_){return false}}

/* ---------- klus: stilzetten ---------- */
function toonKlusStil(s){
  const el=$("#klus-stil");if(!el)return;
  const k=s.klus||{}, u=s.uvr||{}, nr=k.nr===1?1:2, pomp=nr===1?"Bronpomp A1":"Cv-pomp A2";
  const comp=u.a3, pa=u["a"+nr];
  const r=[
    ["Compressor",k.sein_comp?(comp===0?"ok":"let"):"",k.sein_comp?(comp===0?"Staat stil":"Signaal is gestuurd, wacht op de UVR"):"Nog niet"],
    [pomp,k.sein_pomp?(pa===0?"ok":"let"):"",k.sein_pomp?(pa===0?"Staat stil":"Signaal is gestuurd, wacht op de UVR"):"Gaat over "+duur(k.pomp_over_s||0)+" uit"]
  ];
  el.innerHTML=r.map(([n,st,t])=>"<li><span class='stip "+st+"'></span><span class='naam'>"+n+"</span><span class='uitleg'>"+t+"</span></li>").join("")+
    (k.sein_pomp&&pa!==0&&k.looptijd_s>300?"<li><span class='stip fout'></span><span class='uitleg'>De pomp draait nog. Luistert de UVR al naar de controller (TAPPS2-stap C8)? Zet hem anders op de C.M.I. of de UVR met de hand stil.</span></li>":"");
}

/* ---------- tabellen: labels voor de kaartjes op een smal scherm ---------- */
function labelTabellen(){
  $$(".tabel table").forEach(t=>{
    const kop=$$("thead th",t).map(th=>th.textContent.trim());if(!kop.length)return;
    $$("tbody tr",t).forEach(tr=>{let i=0;[...tr.children].forEach(td=>{if(td.hasAttribute("colspan")){i+=+td.getAttribute("colspan");return}if(!td.dataset.label&&kop[i])td.dataset.label=kop[i];i++})});
  });
}
let labelGepland=false;
const labelWacht=new MutationObserver(()=>{if(labelGepland)return;labelGepland=true;requestAnimationFrame(()=>{labelGepland=false;labelTabellen()})});

/* ---------- legenda bij het schema ---------- */
function bouwLegenda(){
  const ik=(p)=>"<svg viewBox='-14 -14 28 28' aria-hidden='true'>"+p+"</svg>";
  $$("[data-schema]").forEach(el=>{
    if(el.querySelector(".legenda"))return;
    const l=document.createElement("div");l.className="legenda";
    l.innerHTML="<span><i style='background:var(--bron)'></i>glycol (bron)</span><span><i style='background:var(--aanvoer)'></i>warm</span><span><i style='background:var(--retour)'></i>retour</span>"+
      "<span>"+ik("<circle r='11' fill='none' stroke='currentColor' stroke-width='2.5'/><path d='M0 0 L7 -4 M0 0 L-7 -4 M0 0 L0 8' stroke='currentColor' stroke-width='2.5'/>")+"pomp</span>"+
      "<span>"+ik("<rect x='-11' y='-11' width='22' height='22' rx='5' fill='none' stroke='currentColor' stroke-width='2.5'/><path d='M-6 -1 L1 6 M-2 -6 L6 2' stroke='currentColor' stroke-width='2'/>")+"filter</span>"+
      "<span>"+ik("<path d='M-11 -8 L0 0 L-11 8Z M11 -8 L0 0 L11 8Z' fill='currentColor'/>")+"kraan</span>"+
      "<span>tik op een onderdeel voor info</span>";
    el.querySelector(".doek").after(l);
  });
}

/* ---------- grafieken ---------- */
function kleur(v){return getComputedStyle(document.documentElement).getPropertyValue(v.slice(4,-1)).trim()||v}
const GR={d:null,per:24,uit:{}};
try{GR.per=+localStorage.getItem("wp-g-per")||24;GR.uit=JSON.parse(localStorage.getItem("wp-g-uit")||"{}")||{}}catch(_){}
const TEMP=[["s4","Aanvoer (S4)","#FF4D6D"],["s3","Retour (S3)","#4F8CFF"],["s6","Boiler (S6)","#FFB224"],["s2","Van de bron (S2)","#B6F36B"],["s1","Naar de bron (S1)","#1FE0B0"],["s5","Buiten (S5)","#A9B4CC"]];
async function haalHistorie(){try{const r=await fetch("/api/historie",{cache:"no-store"});GR.d=await r.json();tekenGrafieken()}catch(_){}
  if(typeof haalKamerHist==="function")haalKamerHist()}
function tijdVan(i,n){const d=GR.d;if(!d||!d.laatste||d.laatste<1700000000)return null;return new Date((d.laatste-(n-1-i)*d.stap)*1000)}
function uurMin(t){return String(t.getHours()).padStart(2,"0")+":"+String(t.getMinutes()).padStart(2,"0")}
function tekenGrafieken(){
  const d=GR.d;if(!d)return;
  const n=d.aantal||0, m=Math.max(1,Math.min(n,Math.round(GR.per*3600/d.stap)+1)), van=n-m;
  const knip=a=>a?a.slice(van):null;
  const v={aantal:m,stap:d.stap};Object.keys(d).forEach(k=>{if(Array.isArray(d[k]))v[k]=knip(d[k])});
  $$("[data-per]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.per===GR.per));
  const t0=tijdVan(0,n);
  $("#g-sinds").textContent=n?"In het geheugen: "+duur((n-1)*d.stap)+(t0?", sinds "+t0.toLocaleDateString("nl-NL",{weekday:"short"})+" "+uurMin(t0):""):"Nog geen gegevens";
  // legenda met de laatste waarde
  const heeft=TEMP.filter(([k])=>d[k]);
  $("#g-temp-leg").innerHTML=heeft.map(([k,naam,kl])=>{const a=d[k];let w=null;for(let i=a.length-1;i>=0;i--)if(a[i]!==null){w=a[i]/10;break}
    return "<button type='button' data-lijn='"+k+"' aria-pressed='"+!GR.uit[k]+"'><i style='background:"+kl+"'></i>"+naam+" <b>"+(w==null?"—":nl(w,1)+"°")+"</b></button>"}).join("");
  $("#g-temp-leeg").hidden=!!heeft.length;
  grafiek("#g-p1",v,[["p1","Net","var(--ink)","W"]],true,van,n);
  grafiek("#g-temp",v,heeft.filter(([k])=>!GR.uit[k]).map(([k,naam,kl])=>[k,naam,kl,"°C"]),false,van,n);
  if(typeof tekenKamerGrafiek==="function")tekenKamerGrafiek();
}
const GSTAAT={};
function grafiek(sel,d,reeksen,nullijn,van,ntot){
  const cv=$(sel), leeg=$(sel+"-leeg");
  const heeft=reeksen.some(([k])=>d[k]&&d[k].some(v=>v!==null));
  if(leeg)leeg.hidden=heeft||sel==="#g-temp";
  const dpr=window.devicePixelRatio||1, W=cv.clientWidth, H=240;
  cv.width=W*dpr;cv.height=H*dpr;const c=cv.getContext("2d");c.scale(dpr,dpr);c.clearRect(0,0,W,H);
  GSTAAT[sel]=null;
  if(!heeft||!W)return;
  const schaal=reeksen[0][3]==="W"?1000:10, eenheid=schaal===1000?"kW":"°C";
  const data=reeksen.map(([k,naam,kl,,stip])=>[(d[k]||[]).map(v=>v===null?null:v/schaal),kl,naam,stip]);
  let min=Infinity,max=-Infinity;
  data.forEach(([a])=>a.forEach(v=>{if(v!==null){min=Math.min(min,v);max=Math.max(max,v)}}));
  if(nullijn){min=Math.min(min,0);max=Math.max(max,0)}
  if(min===max){min-=1;max+=1}
  const ruw=(max-min)/4, mag=Math.pow(10,Math.floor(Math.log10(ruw))), stap=[1,2,2.5,5,10].map(f=>f*mag).find(f=>f>=ruw);
  min=Math.floor(min/stap)*stap;max=Math.ceil(max/stap)*stap;
  const dec=stap<1?(stap<0.1?2:1):0;
  const L=52,R=8,T=10,B=34, n=d.aantal, x=i=>L+(W-L-R)*(n<=1?1:i/(n-1)), y=v=>T+(H-T-B)*(1-(v-min)/(max-min));
  c.font="12px system-ui";c.lineWidth=1;
  for(let w=min;w<=max+stap/2;w+=stap){const yy=y(w);c.strokeStyle=kleur("var(--line)");c.beginPath();c.moveTo(L,yy);c.lineTo(W-R,yy);c.stroke();
    c.fillStyle=kleur("var(--sub)");c.textAlign="left";c.fillText(nl(w,dec)+(eenheid==="kW"?" kW":"°"),4,yy+4)}
  // tijdas: hele uren
  const uren=(n-1)*d.stap/3600, pxUur=(W-L-R)/Math.max(1,uren), elk=Math.max(uren>30?6:uren>13?3:uren>6?2:1,[1,2,3,6,12,24].find(e=>e*pxUur>=46)||24);
  c.textAlign="center";c.fillStyle=kleur("var(--sub)");
  for(let i=0;i<n;i++){const t=tijdVan(van+i,ntot);if(!t)break;
    if(t.getMinutes()<5&&t.getHours()%elk===0){const xx=x(i);c.strokeStyle=kleur("var(--line)");c.globalAlpha=.5;c.beginPath();c.moveTo(xx,T);c.lineTo(xx,H-B);c.stroke();c.globalAlpha=1;
      c.fillText(t.getHours()===0?t.toLocaleDateString("nl-NL",{weekday:"short"}):String(t.getHours()).padStart(2,"0")+":00",xx,H-B+14)}}
  if(!tijdVan(0,ntot)){c.textAlign="right";c.fillText("nu",W-R,H-B+14)}
  // balkjes: compressor en boiler
  const bw=Math.max(1,(W-L-R)/Math.max(1,n-1));
  [["comp","rgba(155,140,255,.55)",H-B+20],["boil","rgba(255,178,36,.75)",H-B+20],["klep","rgba(62,224,143,.55)",H-B+20]].forEach(([k,kl,yy])=>{
    const a=d[k];if(!a)return;c.fillStyle=kl;a.forEach((v,i)=>{if(v)c.fillRect(x(i)-bw/2,yy,bw,7)})});
  c.textAlign="left";
  data.forEach(([a,kl,,stip])=>{
    const pad=new Path2D();let pen=false,eerste=null,laatste=null;
    a.forEach((v,i)=>{if(v===null){pen=false;return}if(!pen){pad.moveTo(x(i),y(v));pen=true;if(eerste===null)eerste=i}else pad.lineTo(x(i),y(v));laatste=i});
    if(nullijn&&eerste!==null){
      const vlak=new Path2D();let open=false;
      a.forEach((v,i)=>{if(v===null){if(open){vlak.lineTo(x(i-1),y(0));vlak.closePath();open=false}return}
        if(!open){vlak.moveTo(x(i),y(0));open=true}vlak.lineTo(x(i),y(v))});
      if(open){vlak.lineTo(x(laatste),y(0));vlak.closePath()}
      [[T,y(0)-T,"var(--aanvoer)"],[y(0),H-B-y(0),"var(--bron)"]].forEach(([top,h,kk])=>{
        c.save();c.beginPath();c.rect(L,top,W-L-R,h);c.clip();c.globalAlpha=.22;c.fillStyle=kleur(kk);c.fill(vlak);c.restore()});
      c.strokeStyle=kleur("var(--ink)");c.beginPath();c.moveTo(L,y(0));c.lineTo(W-R,y(0));c.stroke();
    }
    c.strokeStyle=kl.startsWith("var")?kleur(kl):kl;c.lineWidth=1.6;if(stip)c.setLineDash([5,4]);c.stroke(pad);c.setLineDash([]);
  });
  GSTAAT[sel]={d,data,x,y,n,L,R,W,H,T,B,van,ntot,nullijn,eenheid,beeld:c.getImageData(0,0,cv.width,cv.height),dpr};
}
function grafiekWijs(sel,e){
  const g=GSTAAT[sel], tip=$(sel+"-tip");if(!g){tip.hidden=true;return}
  const cv=$(sel), r=cv.getBoundingClientRect(), px=e.clientX-r.left;
  const i=Math.round((px-g.L)/(g.W-g.L-g.R)*(g.n-1));if(i<0||i>=g.n){tip.hidden=true;return}
  const c=cv.getContext("2d");c.save();c.setTransform(1,0,0,1,0,0);c.putImageData(g.beeld,0,0);c.restore();
  const xx=g.x(i);c.strokeStyle=kleur("var(--ink)");c.globalAlpha=.6;c.beginPath();c.moveTo(xx,g.T);c.lineTo(xx,g.H-g.B);c.stroke();c.globalAlpha=1;
  const t=tijdVan(g.van+i,g.ntot);
  let h="<b>"+(t?t.toLocaleDateString("nl-NL",{weekday:"short"})+" "+uurMin(t):"−"+duur((g.n-1-i)*g.d.stap))+"</b>";
  g.data.forEach(([a,kl,naam])=>{const v=a[i];h+="<br><i style='background:"+(kl.startsWith("var")?kleur(kl):kl)+"'></i>"+esc(naam)+": "+(v==null?"—":g.eenheid==="kW"?(v<0?"terug "+nl(-v,2):nl(v,2))+" kW":nl(v,1)+" °C")});
  if(g.d.comp&&g.d.comp[i])h+="<br>compressor liep"+(g.d.boil&&g.d.boil[i]?", boiler laden":"");
  if(g.d.klep)h+="<br>klep "+(g.d.klep[i]?"open":"dicht")+(g.d.zou?" (zou)":"");
  tip.innerHTML=h;tip.hidden=false;
  const tw=tip.offsetWidth;tip.style.left=Math.min(Math.max(0,xx+12),r.width-tw-4)+"px";
}

/* ---------- start en status ---------- */
function c8Start(){
  toonAdmin();bouwLegenda();
  $("#adm-knop").addEventListener("click",()=>{isAdmin()?uitloggen():loginOpenen()});
  document.addEventListener("click",e=>{
    const l=e.target.closest("[data-login]");if(l){e.preventDefault();loginOpenen();return}
    const inf=e.target.closest("[data-info]");if(inf&&inf.closest("[data-schema]")){infoOpenen(inf.dataset.info);return}
    const ik=e.target.closest("[data-info-klus]");if(ik){infoKaart().close();location.hash="#onderhoud";
      setTimeout(()=>{const b=$("[data-klus-start='"+ik.dataset.infoKlus+"']");if(b){b.scrollIntoView({block:"center"});b.focus()}},250);return}
    if(e.target.closest("[data-info-boiler]")){c8Post("boiler_een");return}
    if(e.target.closest("[data-info-pin]")){infoKaart().close();pinOpenen();return}
  });
  $$("[data-schema] [data-info]").forEach(el=>{el.setAttribute("tabindex","0");el.setAttribute("role","button");
    el.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();infoOpenen(el.dataset.info)}})});
  $$("[data-per]").forEach(b=>b.addEventListener("click",()=>{GR.per=+b.dataset.per;try{localStorage.setItem("wp-g-per",GR.per)}catch(_){}tekenGrafieken()}));
  $("#g-temp-leg").addEventListener("click",e=>{const b=e.target.closest("[data-lijn]");if(!b)return;GR.uit[b.dataset.lijn]=!GR.uit[b.dataset.lijn];try{localStorage.setItem("wp-g-uit",JSON.stringify(GR.uit))}catch(_){}tekenGrafieken()});
  ["#g-p1","#g-temp","#g-kamer"].forEach(sel=>{const cv=$(sel);
    cv.addEventListener("pointermove",e=>grafiekWijs(sel,e));cv.addEventListener("pointerdown",e=>grafiekWijs(sel,e));
    cv.addEventListener("pointerleave",()=>{$(sel+"-tip").hidden=true;const g=GSTAAT[sel];if(g){const c=cv.getContext("2d");c.save();c.setTransform(1,0,0,1,0,0);c.putImageData(g.beeld,0,0);c.restore()}})});
  labelWacht.observe(document.body,{childList:true,subtree:true});labelTabellen();
  if(isAdmin())post("/api/actie",{a:"adm_check"}).catch(()=>{});
  c9Start();
}
function c8Status(s){
  if(!s)return;
  toonKlusStil(s);
  c9Status(s);
  const ik=$("#info-kaart");if(infoOpen&&ik&&ik.open)vulInfo();
}
