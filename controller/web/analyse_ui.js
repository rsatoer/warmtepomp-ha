/* ---------- analyse: pagina ---------- */
const ANS={cmi:[],ha:[],bestanden:[],inregel:null,nacht:false,dag:null,res:null};
function anGetal(v,d){return Number.isFinite(v)?nl(v,d):"–"}
function anDag(k,lang){const [y,m,d]=k.split("-").map(Number);return new Date(y,m-1,d).toLocaleDateString("nl-NL",lang?{weekday:"long",day:"numeric",month:"long"}:{weekday:"short",day:"numeric",month:"short"})}
function anTijd(t){return new Date(t).toLocaleString("nl-NL",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"})}
function anUur(t){return new Date(t).toLocaleTimeString("nl-NL",{hour:"2-digit",minute:"2-digit"})}
function anMin(m){return Number.isFinite(m)?(m>=60?Math.floor(m/60)+" u "+String(Math.round(m%60)).padStart(2,"0"):Math.round(m)+" min"):"–"}
function anLokaal(t){const d=new Date(t);return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")}
function anInvoerTijd(id,eind){const v=$(id).value;if(!v)return NaN;const [y,m,d]=v.split("-").map(Number);return new Date(y,m-1,d+(eind?1:0)).getTime()}

async function anLees(files){
  anGrensUitInstelling();
  const fouten=[];
  for(const f of files){
    try{
      const buf=await f.arrayBuffer(), kop=new Uint8Array(buf.slice(0,40));
      const tekst=new TextDecoder().decode(kop);
      if(tekst.startsWith("entity_id,state,last_changed")){
        const m=AN.leesHaCsv(new TextDecoder().decode(buf));const ents=Object.keys(m);
        const soort=ents.some(e=>/klimaat_.*_temperature/.test(e))?"Kamertemperaturen (HA)":ents.some(e=>/warmtepomp_(power|energy)$/.test(e))?"Energie warmtepomp (HA)":"Home Assistant";
        const alle=Object.values(m).flat();if(!alle.length)throw new Error("geen meetwaarden");
        ANS.ha.push(m);ANS.bestanden.push({naam:f.name,soort,van:Math.min(...alle.map(p=>p[0])),tot:Math.max(...alle.map(p=>p[0])),n:alle.length});
      }else if(kop[8]===13&&kop[9]===10){
        const l=AN.leesCmi(buf);if(!l.rij.length)throw new Error("geen meetpunten");
        ANS.cmi.push(l);ANS.bestanden.push({naam:f.name,soort:"C.M.I.-log (UVR)",van:l.rij[0].t,tot:l.rij[l.rij.length-1].t,n:l.rij.length});
      }else throw new Error("onbekend soort bestand");
    }catch(e){fouten.push(f.name+": "+e.message)}
  }
  $("#an-fout").textContent=fouten.length?"Niet gelezen: "+fouten.join("; ")+". Een C.M.I.-log is een .log-bestand van de C.M.I., een export van Home Assistant een .csv uit Geschiedenis.":"";
  anStandaardPeriode();anReken();
}
function anStandaardPeriode(){
  if(!ANS.bestanden.length)return;
  const van=Math.min(...ANS.bestanden.map(b=>b.van)),tot=Math.max(...ANS.bestanden.map(b=>b.tot));
  $("#an-van").value=anLokaal(van);$("#an-tot").value=anLokaal(tot);
  if(!$("#an-moment").value){const m=new Date(2026,10,15,0,15).getTime();if(m>van&&m<tot)$("#an-moment").value="2026-11-15T00:15"}
}
function anWis(){ANS.cmi=[];ANS.ha=[];ANS.bestanden=[];ANS.res=null;$("#an-bestand").value="";$("#an-fout").textContent="";$("#an-van").value="";$("#an-tot").value="";anReken()}

function anReken(){
  $("#an-lijst").innerHTML=ANS.bestanden.map(b=>"<li><b>"+esc(b.soort)+"</b> <span class='zacht'>"+esc(b.naam)+", "+anTijd(b.van)+" tot "+anTijd(b.tot)+", "+b.n.toLocaleString("nl-NL")+" meetpunten</span></li>").join("");
  const heeft=ANS.bestanden.length>0;$("#an-uit").hidden=!heeft;$("#an-wis").disabled=!heeft;
  if(!heeft){anInregel();return}
  const van=anInvoerTijd("#an-van",false)||-Infinity, tot=anInvoerTijd("#an-tot",true)||Infinity;
  const grens=parseFloat(String($("#an-grens").value).replace(",","."))||39;
  const flow=anFlowTotaal();
  const cAlles=AN.voegCmi(ANS.cmi), haAlles=AN.voegHa(ANS.ha);
  const c=cAlles?{...cAlles,rij:cAlles.rij.filter(r=>r.t>=van&&r.t<tot)}:null;
  const ha={};Object.entries(haAlles).forEach(([e,l])=>{ha[e]=l.filter(p=>p[0]>=van-86400e3&&p[0]<tot)});
  const runs=c&&c.rij.length?AN.runs(c,grens):[];
  const pw=(ha["sensor.energymeter_warmtepomp_power"]||[]);
  const pruns=AN.powerRuns(pw).filter(r=>r.start>=van&&r.start<tot);
  const dagen=c&&c.rij.length?AN.perDag(c,runs,ha,flow.l):[];
  const kamers=AN.kamerReeks(ha);
  const eindData=Math.min(tot,Math.max(...ANS.bestanden.map(b=>b.tot)));
  ANS.res={c,ha,runs,pruns,dagen,kamers,van:Number.isFinite(van)?van:Math.min(...ANS.bestanden.map(b=>b.van)),tot:eindData,grens,flow};
  const isC=!!(c&&c.rij.length), isP=pw.length>0, isK=Object.keys(kamers).length>0;
  $$("[data-nodig]").forEach(el=>{const n=el.dataset.nodig.split(" ");el.hidden=!n.some(x=>(x==="cmi"&&isC)||(x==="stroom"&&isP)||(x==="kamers"&&isK))});
  $$("[data-mist]").forEach(el=>{const n=el.dataset.mist;el.hidden=(n==="cmi"&&isC)||(n==="kamers"&&isK)||(n==="stroom"&&isP)});
  $("#an-rapport-kop").textContent="Rapport warmtepomp, "+anTijd(ANS.res.van)+" tot "+anTijd(ANS.res.tot)+(ANS.nacht?". Kamertemperaturen alleen 's nachts (0–6 u)":"")+". Gemaakt op "+new Date().toLocaleString("nl-NL",{day:"numeric",month:"long",year:"numeric",hour:"2-digit",minute:"2-digit"})+".";
  if(isC)anDagen();
  if(isP)anStroom();
  if(isC)anDagKeuze();
  anVoorNa();
  if(isC)anBuiten();
  if(isC)anCop();
  if(isC)anBronBoiler();
  if(isK)anKamers();
  anInregel();
  vensters();
}

function anDagen(){
  const {dagen,grens}=ANS.res;
  $("#an-grens-uitleg").textContent=nl(grens,1).replace(",0","");
  $("#an-dagen").innerHTML=dagen.map(d=>"<tr><td>"+anDag(d.dag)+"</td><td class='num'>"+d.starts+"</td><td class='num'>"+anMin(d.draai)+"</td><td class='num'>"+anGetal(d.gemRun,1)+" min</td><td class='num'>"+anGetal(d.langste,0)+" min</td><td class='num'>"+(Number.isFinite(d.opGrens)?Math.round(d.opGrens*100)+" %":"–")+"</td><td class='num'>"+anGetal(d.s3max,1)+" °C</td><td class='num'>"+anGetal(d.dtAfg,1)+" K</td><td class='num'>"+anGetal(d.dtBron,1)+" K</td><td class='num'>"+d.boilerRuns+"</td><td class='num'>"+anGetal(d.buiten,1)+" °C</td></tr>").join("")||"<tr><td colspan='11' class='zacht'>Geen dagen in deze periode.</td></tr>";
}
function anStroom(){
  const per=AN.perDagStroom(ANS.res.pruns,ANS.res.ha);
  $("#an-stroom").innerHTML=per.map(d=>"<tr><td>"+anDag(d.dag)+"</td><td class='num'>"+d.starts+"</td><td class='num'>"+d.boiler+"</td><td class='num'>"+anMin(d.draai)+"</td><td class='num'>"+(d.starts?nl(d.draai/(d.starts+d.boiler),1)+" min":"–")+"</td><td class='num'>"+anGetal(d.kwh,1)+" kWh</td></tr>").join("")||"<tr><td colspan='6' class='zacht'>Geen starts in deze periode.</td></tr>";
}

/* grafiek van één dag (SVG, zodat hij ook in het rapport goed print) */
function anDagKeuze(){
  const dagen=ANS.res.dagen.map(d=>d.dag), sel=$("#an-dag");
  if(!dagen.includes(ANS.dag))ANS.dag=dagen[dagen.length-1];
  sel.innerHTML=dagen.map(k=>"<option value='"+k+"'"+(k===ANS.dag?" selected":"")+">"+anDag(k,true)+"</option>").join("");
  anGrafiek();
}
function anGrafiek(){
  const {c,runs,grens}=ANS.res, k=ANS.dag;
  const rij=c.rij.filter(r=>AN.dagSleutel(r.t)===k);if(!rij.length){$("#an-grafiek").innerHTML="";return}
  const [y,m,d]=k.split("-").map(Number), t0=new Date(y,m-1,d).getTime(), t1=t0+86400e3;
  const W=1000,H=320,L=44,R=10,T=12,B=58, x=t=>L+(W-L-R)*(t-t0)/(t1-t0);
  let lo=Infinity,hi=-Infinity;rij.forEach(r=>[2,3,4].forEach(i=>{const v=r.S[i];if(Number.isFinite(v)){lo=Math.min(lo,v);hi=Math.max(hi,v)}}));
  hi=Math.max(hi,grens+1);lo=Math.floor(Math.min(lo,0)/5)*5;hi=Math.ceil(hi/5)*5;
  const yy=v=>T+(H-T-B)*(1-(v-lo)/(hi-lo));
  let s="<svg viewBox='0 0 "+W+" "+H+"' role='img' aria-label='Temperaturen en runs op "+esc(anDag(k,true))+"'>";
  for(let v=lo;v<=hi;v+=5)s+="<line x1='"+L+"' x2='"+(W-R)+"' y1='"+yy(v)+"' y2='"+yy(v)+"' class='an-rooster'/><text x='"+(L-6)+"' y='"+(yy(v)+4)+"' class='an-as' text-anchor='end'>"+v+"</text>";
  for(let h=0;h<=24;h+=3)s+="<text x='"+x(t0+h*3600e3)+"' y='"+(H-B+16)+"' class='an-as' text-anchor='middle'>"+String(h).padStart(2,"0")+":00</text>";
  s+="<line x1='"+L+"' x2='"+(W-R)+"' y1='"+yy(grens)+"' y2='"+yy(grens)+"' class='an-grens'/><text x='"+(W-R-4)+"' y='"+(yy(grens)-5)+"' class='an-as' text-anchor='end'>grens "+nl(grens,0)+" °C</text>";
  const lijn=(i,kl)=>{let p="",pen=false;rij.forEach((r,j)=>{const v=r.S[i];if(!Number.isFinite(v)||(j&&r.t-rij[j-1].t>3*c.stap*1000)){pen=false;if(!Number.isFinite(v))return}p+=(pen?"L":"M")+x(r.t).toFixed(1)+" "+yy(v).toFixed(1);pen=true});return "<path d='"+p+"' class='"+kl+"'/>"};
  s+=lijn(4,"an-l-buiten")+lijn(2,"an-l-retour")+lijn(3,"an-l-aanvoer");
  const ry=H-B+26;
  s+="<text x='"+(L-6)+"' y='"+(ry+11)+"' class='an-as' text-anchor='end'>runs</text>";
  runs.filter(r=>r.eind>t0&&r.start<t1).forEach(r=>{s+="<rect x='"+x(Math.max(r.start,t0)).toFixed(1)+"' y='"+ry+"' width='"+Math.max(1.5,x(Math.min(r.eind,t1))-x(Math.max(r.start,t0))).toFixed(1)+"' height='14' rx='2' class='"+(r.boiler?"an-r-boiler":r.opGrens?"an-r-grens":"an-r")+"'><title>"+anUur(r.start)+", "+anMin(r.min)+(r.boiler?", boiler":r.opGrens?", stop op de grens":"")+"</title></rect>"});
  $("#an-grafiek").innerHTML=s+"</svg>";
  const dd=ANS.res.dagen.find(z=>z.dag===k);
  $("#an-dag-tekst").textContent=dd?dd.starts+" runs voor de vloer en "+dd.boilerRuns+" voor de boiler. Hoogste retour "+anGetal(dd.s3max,1)+" °C, verschil aanvoer − retour aan het eind van de runs "+anGetal(dd.dtAfg,1)+" K.":"";
}

/* voor en na een moment */
function anVoorNa(){
  const mStr=$("#an-moment").value, el=$("#an-voorna");
  if(!mStr){el.innerHTML="<tr><td colspan='3' class='zacht'>Kies hierboven een moment om twee periodes te vergelijken.</td></tr>";return}
  const m=new Date(mStr).getTime(), {c,runs,pruns,kamers,van,tot}=ANS.res;
  const deel=(a,b)=>{
    const o={bron:"–"};
    const rij=c&&c.rij.length?c.rij.filter(r=>r.t>=a&&r.t<b):[];
    if(rij.length*(c?c.stap:0)>=3600){
      const uren=rij.length*c.stap/3600, rr=runs.filter(r=>!r.boiler&&r.start>=a&&r.start<b), lang=rr.filter(r=>r.min>=4);
      o.bron="C.M.I.-log";o.uren=uren;o.starts=rr.length/uren*24;o.gem=AN.gem(rr.map(r=>r.min));o.grens=rr.length?rr.filter(r=>r.opGrens).length/rr.length:NaN;
      o.dtA=AN.mediaan((lang.length?lang:rr).map(r=>r.dtAfg));o.buiten=AN.gem(rij.map(r=>r.S[4]));
    }else{
      // geen C.M.I.-log in dit deel: starts uit de stroommeting
      const pw=ANS.res.ha["sensor.energymeter_warmtepomp_power"]||[], pin=pw.filter(p=>p[0]>=a&&p[0]<b);
      const uren=pin.length>1?(pin[pin.length-1][0]-pin[0][0])/3600e3:0, rr=pruns.filter(r=>!r.boiler&&r.start>=a&&r.start<b);
      if(uren>=1){o.bron="stroommeting";o.uren=uren;o.starts=rr.length/uren*24;o.gem=AN.gem(rr.map(r=>r.min))}else o.uren=0;
    }
    o.kamers={};Object.entries(kamers).forEach(([n,l])=>{o.kamers[n]=AN.tijdGem(l,a,b,ANS.nacht)});
    return o;
  };
  const v=deel(van,m), n=deel(m,tot);
  const rij=(naam,f,d,e)=>"<tr><td>"+naam+"</td><td class='num'>"+anGetal(f(v),d)+e+"</td><td class='num'>"+anGetal(f(n),d)+e+"</td></tr>";
  let h="<tr><td>Gemeten met</td><td>"+v.bron+"</td><td>"+n.bron+"</td></tr>"+rij("Uren met gegevens",o=>o.uren,0,"")+rij("Starts per 24 uur",o=>o.starts,0,"")+rij("Gemiddelde run",o=>o.gem,1," min");
  if(c&&c.rij.length)h+=rij("Runs die stoppen op de grens",o=>o.grens*100,0," %")+rij("Aanvoer − retour",o=>o.dtA,1," K")+rij("Buiten gemiddeld",o=>o.buiten,1," °C");
  Object.keys(kamers).sort().forEach(k=>{h+=rij(esc(AN.KAMERS[k]||k)+(ANS.nacht?" ('s nachts)":""),o=>o.kamers[k],1," °C")});
  el.innerHTML=h;
  $("#an-voorna-kop").innerHTML="<tr><th>Wat</th><th>Voor "+esc(anTijd(m))+"</th><th>Vanaf "+esc(anTijd(m))+"</th></tr>";
}

function anBuiten(){
  const b=AN.pendelBuiten(ANS.res.c,ANS.res.runs), max=Math.max(1,...b.map(x=>x.perUur));
  $("#an-buiten").innerHTML=b.map(x=>"<tr><td class='num'>"+x.buiten+" °C</td><td class='num'>"+x.uren+"</td><td class='num'>"+nl(x.perUur,1)+"</td><td><span class='an-balk' style='width:"+(x.perUur/max*100).toFixed(0)+"%'></span></td><td class='num'>"+anGetal(x.gemRun,1)+" min</td></tr>").join("")||"<tr><td colspan='5' class='zacht'>Te weinig gegevens.</td></tr>";
}
function anCop(){
  const {dagen,flow}=ANS.res;
  $("#an-flow-tekst").textContent=flow.bron==="invoer"?"Doorstroming "+nl(flow.l,1)+" l/min: het totaal van de flowmeters bij Groepen inregelen.":"Doorstroming aangenomen op "+nl(flow.l,1)+" l/min. Vul bij Groepen inregelen de standen van de flowmeters in voor een betere schatting.";
  const heeftStroom=dagen.some(d=>d.stroomRun>0);
  $("#an-cop-mist").hidden=heeftStroom;
  let tw=0,ts=0;
  $("#an-cop").innerHTML=dagen.map(d=>{if(d.stroomRun>0.05){tw+=d.warmte;ts+=d.stroomRun}
    return "<tr><td>"+anDag(d.dag)+"</td><td class='num'>"+anGetal(d.warmte,1)+" kWh</td><td class='num'>"+(d.stroomRun>0?nl(d.stroomRun,1)+" kWh":"–")+"</td><td class='num'><b>"+anGetal(d.cop,1)+"</b></td><td class='num'>"+anGetal(d.stroom,1)+" kWh</td><td class='num'>"+anGetal(d.buiten,1)+" °C</td></tr>"}).join("")+
    (ts>0?"<tr class='an-totaal'><td>Hele periode</td><td class='num'>"+nl(tw,0)+" kWh</td><td class='num'>"+nl(ts,0)+" kWh</td><td class='num'><b>"+nl(tw/ts,1)+"</b></td><td></td><td></td></tr>":"");
}
function anBronBoiler(){
  const {dagen,runs}=ANS.res;
  $("#an-bron").innerHTML=dagen.map(d=>"<tr><td>"+anDag(d.dag)+"</td><td class='num'>"+anGetal(d.s1min,1)+" °C</td><td class='num'>"+anGetal(d.s2min,1)+" °C</td><td class='num"+(d.s1min-(-6)<3?" laag":"")+"'>"+anGetal(d.s1min+6,1)+" K</td><td class='num'>"+anGetal(d.dtBron,1)+" K</td></tr>").join("");
  const br=runs.filter(r=>r.boiler);
  $("#an-boiler").innerHTML=br.map(r=>"<tr><td>"+anTijd(r.start)+"</td><td class='num'>"+anMin(r.min)+"</td><td class='num'>"+anGetal(r.s6start,1)+" → "+anGetal(r.s6max,1)+" °C</td><td class='num'>"+anGetal(r.s4max,1)+" °C</td></tr>").join("")||"<tr><td colspan='4' class='zacht'>Geen boilerruns in deze periode.</td></tr>";
  $("#an-boiler-zak").innerHTML=dagen.map(d=>"<tr><td>"+anDag(d.dag)+"</td><td class='num'>"+d.boilerRuns+"</td><td class='num'>"+anGetal(d.s6max,1)+" °C</td><td class='num'>"+anGetal(d.s6zak,1)+" K</td></tr>").join("");
}
function anKamers(){
  const {kamers,van,tot}=ANS.res, namen=Object.keys(kamers).sort((a,b)=>(AN.KAMERS[a]||a).localeCompare(AN.KAMERS[b]||b));
  const dagen=[];for(let t=new Date(new Date(van).setHours(0,0,0,0)).getTime();t<tot;t=new Date(new Date(t).setDate(new Date(t).getDate()+1)).getTime())dagen.push(t);
  $("#an-kamers-kop").innerHTML="<tr><th>Dag</th>"+namen.map(n=>"<th>"+esc(AN.KAMERS[n]||n)+"</th>").join("")+"</tr>";
  $("#an-kamers").innerHTML=dagen.map(t=>{const e=new Date(t);e.setDate(e.getDate()+1);
    return "<tr><td>"+anDag(AN.dagSleutel(t))+"</td>"+namen.map(n=>"<td class='num'>"+anGetal(AN.tijdGem(kamers[n],Math.max(t,van),Math.min(e.getTime(),tot),ANS.nacht),1)+"</td>").join("")+"</tr>"}).join("")+
    "<tr class='an-totaal'><td>Hele periode</td>"+namen.map(n=>"<td class='num'>"+anGetal(AN.tijdGem(kamers[n],van,tot,ANS.nacht),1)+"</td>").join("")+"</tr>";
  const stil=namen.filter(n=>!AN.sensorLeeft(kamers[n],tot));
  $("#an-kamers-stil").textContent=stil.length?"Let op: "+stil.map(n=>AN.KAMERS[n]||n).join(" en ")+" "+(stil.length>1?"geven":"geeft")+" aan het eind van de periode al meer dan 12 uur niets door. Controleer de batterij; deze kamer telt niet mee in het inregeladvies.":"";
}

/* groepen inregelen */
function anFlowTotaal(){
  const v=$$("[data-an-nu]").map(i=>parseFloat(String(i.value).replace(",",".")));
  return v.length&&v.every(Number.isFinite)?{l:v.reduce((s,x)=>s+x,0),bron:"invoer"}:{l:9,bron:"aanname"};
}
/* C5f: de grens begint met de instelling "Grens aanvoer UVR" (Geavanceerd).
   Pas je hem hier aan, dan blijft jouw waarde staan tot de pagina herlaadt. */
function anGrensUitInstelling(){
  const i=$("#an-grens");
  if(i.dataset.handmatig||!S||!S.inst||!Number.isFinite(S.inst.grens_aanvoer))return false;
  const v=nl(S.inst.grens_aanvoer,1).replace(",0","");
  if(i.value===v)return false;
  i.value=v;return true;
}
async function anHaalInregel(){
  if(anGrensUitInstelling()&&ANS.res)anReken();
  try{const r=await fetch("/api/inregel",{cache:"no-store"});ANS.inregel=await r.json()}catch(_){ANS.inregel=null}
  anInregel(true);
}
function anInregel(vul){
  const tb=$("#an-inregel");
  if(!tb.children.length||vul){
    const laatste=ANS.inregel&&ANS.inregel.rondes&&ANS.inregel.rondes[0];
    const oudeNu=$$("[data-an-nu]").map(i=>i.value), oudeDoel=$$("[data-an-doel]").map(i=>i.value);
    tb.innerHTML=AN.GROEPEN.map((g,i)=>"<tr><td><b>"+(i+1)+"</b> "+esc(g.n)+"</td><td class='zacht'>"+esc(AN.KAMERS[g.s]||g.s)+"</td><td class='num' data-an-gem='"+i+"'>–</td>"+
      "<td><span class='invoer'><input class='num an-klein' data-an-doel='"+i+"' inputmode='decimal' autocomplete='off' aria-label='Doel "+esc(g.n)+"'><span class='eenheid'>°C</span></span></td>"+
      "<td class='num' data-an-afw='"+i+"'>–</td>"+
      "<td><span class='invoer'><input class='num an-klein' data-an-nu='"+i+"' inputmode='decimal' autocomplete='off' aria-label='Stand nu "+esc(g.n)+"'><span class='eenheid'>l/min</span></span></td>"+
      "<td class='num' data-an-adv='"+i+"'>–</td></tr>").join("");
    $$("[data-an-doel]").forEach((el,i)=>{el.value=(vul&&ANS.inregel)?nl(ANS.inregel.doel[i],1):(oudeDoel[i]||(ANS.inregel?nl(ANS.inregel.doel[i],1):nl([18,18,19,19,20,20][i],1)))});
    $$("[data-an-nu]").forEach((el,i)=>{el.value=oudeNu[i]||(laatste?nl(laatste.nieuw[i],1):"")});
    $$("[data-an-doel],[data-an-nu]").forEach(el=>el.addEventListener("input",()=>{anInregelReken();if(el.dataset.anNu!==undefined&&ANS.res&&ANS.res.c)anCopOpnieuw()}));
  }
  anInregelReken();anRondes();
}
function anCopOpnieuw(){clearTimeout(anCopOpnieuw.t);anCopOpnieuw.t=setTimeout(anReken,600)}
function anInregelReken(){
  const getal=el=>parseFloat(String(el.value).replace(",","."));
  const doel=$$("[data-an-doel]").map(getal), nu=$$("[data-an-nu]").map(getal);
  const r=ANS.res, kamers=r?r.kamers:{};
  const gem=AN.GROEPEN.map(g=>{const l=kamers[g.s];return l&&AN.sensorLeeft(l,r.tot)?AN.tijdGem(l,r.van,r.tot,ANS.nacht):NaN});
  AN.GROEPEN.forEach((g,i)=>{
    $("[data-an-gem='"+i+"']").textContent=Number.isFinite(gem[i])?nl(gem[i],1)+" °C":"geen meting";
    const a=gem[i]-doel[i];$("[data-an-afw='"+i+"']").innerHTML=Number.isFinite(a)?(a>0?"+":"")+nl(a,1)+" K <span class='zacht'>"+(Math.abs(a)<0.3?"goed":a>0?"te warm":"te koud")+"</span>":"–";
  });
  const laatste=ANS.inregel&&ANS.inregel.rondes&&ANS.inregel.rondes[0];
  const oud=!!(laatste&&r&&laatste.e*1000>=r.tot);  // na de laatste ronde nog geen nieuwe metingen
  const klaar=!oud&&nu.every(x=>Number.isFinite(x)&&x>=0&&x<=2.5)&&doel.every(Number.isFinite)&&gem.some(Number.isFinite);
  const adv=klaar?AN.advies(nu,gem,doel):null;
  ANS.advies=adv;
  AN.GROEPEN.forEach((g,i)=>{
    const el=$("[data-an-adv='"+i+"']");
    if(!adv){el.textContent="–";return}
    const d=Math.round((adv[i]-nu[i])*10)/10;
    el.innerHTML="<b>"+nl(adv[i],1)+"</b> l/min <span class='"+(d>0?"an-op":d<0?"an-neer":"zacht")+"'>"+(d>0?"▲ +"+nl(d,1):d<0?"▼ "+nl(d,1):"gelijk")+"</span>";
  });
  $("#an-ronde").disabled=!adv;
  $("#an-inregel-tekst").textContent=oud?"De laatste ronde is opgeslagen op "+new Date(laatste.e*1000).toLocaleString("nl-NL",{day:"numeric",month:"long",hour:"2-digit",minute:"2-digit"})+". Daarna zijn er nog geen metingen ingelezen. Lees over een paar dagen een nieuwe export van de kamertemperaturen in; dan volgt het volgende advies.":
    !r||!Object.keys(kamers).length?"Lees een export van de kamertemperaturen in om het advies te berekenen.":!nu.every(Number.isFinite)?"Vul bij Nu de stand van elke flowmeter in (rode ring, l/min).":
    "Totaal "+nl(nu.reduce((s,x)=>s+x,0),1)+" l/min; dat blijft gelijk, want de pomp draait op zijn maximum. Gemeten over "+anTijd(r.van)+" tot "+anTijd(r.tot)+(ANS.nacht?", alleen 's nachts":"")+".";
}
function anRondes(){
  const r=ANS.inregel&&ANS.inregel.rondes||[];
  $("#an-rondes").innerHTML=r.length?r.map(x=>"<tr><td>"+new Date(x.e*1000).toLocaleString("nl-NL",{day:"numeric",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit"})+"</td>"+x.nieuw.map((v,i)=>"<td class='num'>"+nl(x.oud[i],1)+" → <b>"+nl(v,1)+"</b></td>").join("")+"</tr>").join(""):
    "<tr><td colspan='7' class='zacht'>"+(ANS.inregel?"Nog geen rondes opgeslagen.":"De opgeslagen rondes staan op de controller; die is nu niet bereikbaar.")+"</td></tr>";
  $("#an-rondes-wis").disabled=!r.length;
}
async function anDoelOpslaan(){
  const d=$$("[data-an-doel]").map(el=>Math.round(parseFloat(String(el.value).replace(",","."))*10));
  if(!d.every(x=>Number.isFinite(x)&&x>=100&&x<=260)){$("#an-inregel-uit").textContent="Een doel moet tussen 10 en 26 °C liggen.";return}
  try{await post("/api/actie",{a:"inregel_doel:"+d.join(",")});$("#an-inregel-uit").textContent="Doelen opgeslagen op de controller.";setTimeout(anHaalInregel,600)}
  catch(_){$("#an-inregel-uit").textContent="Opslaan lukte niet. Controleer de verbinding met de controller."}
}
async function anRondeOpslaan(){
  const nu=$$("[data-an-nu]").map(el=>Math.round(parseFloat(String(el.value).replace(",","."))*10)), adv=ANS.advies;
  if(!adv)return;
  try{await post("/api/actie",{a:"inregel:"+Math.floor(Date.now()/1000)+";"+nu.join(",")+";"+adv.map(x=>Math.round(x*10)).join(",")});
    $$("[data-an-nu]").forEach((el,i)=>{el.value=nl(adv[i],1)});
    $("#an-inregel-uit").textContent="Ronde opgeslagen. Zet de flowmeters nu op het advies; bij Nu staan die standen al ingevuld. Kijk over een paar dagen opnieuw.";
    setTimeout(anHaalInregel,600)}
  catch(_){$("#an-inregel-uit").textContent="Opslaan lukte niet. Controleer de verbinding met de controller."}
}
async function anRondesWis(b){
  if(!b.classList.contains("zeker")){b.classList.add("zeker");b.dataset.tekst=b.textContent;b.textContent="Klik nog een keer";setTimeout(()=>{b.classList.remove("zeker");b.textContent=b.dataset.tekst},4000);return}
  b.classList.remove("zeker");b.textContent=b.dataset.tekst;
  try{await post("/api/actie",{a:"inregel_wis"});setTimeout(anHaalInregel,600)}catch(_){$("#an-inregel-uit").textContent="Wissen lukte niet."}
}

/* rapport en CSV */
function anCsv(){
  const r=ANS.res;if(!r||!r.runs.length)return;
  const g=(v,d)=>Number.isFinite(v)?v.toFixed(d).replace(".",","):"";
  const regels=["start;minuten;soort;S4 max;S3 max;S3 eind;S4 eind;aanvoer-retour;bron;buiten;stop op de grens"].concat(r.runs.map(x=>
    [new Date(x.start).toLocaleString("nl-NL"),g(x.min,0),x.boiler?"boiler":"vloer",g(x.s4max,1),g(x.s3max,1),g(x.s3eind,1),g(x.s4eind,1),g(x.dtAfg,1),g(x.dtBron,1),g(x.buiten,1),x.opGrens?"ja":"nee"].join(";")));
  const a=document.createElement("a");a.href=URL.createObjectURL(new Blob(["﻿"+regels.join("\r\n")],{type:"text/csv"}));
  a.download="runs_warmtepomp_"+anLokaal(r.van)+"_"+anLokaal(r.tot)+".csv";document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1000);
}
function bouwAnalyse(){
  const inp=$("#an-bestand"), drop=$("#an-drop");
  $("#an-kies").addEventListener("click",()=>inp.click());
  inp.addEventListener("change",()=>{if(inp.files.length)anLees([...inp.files]);inp.value=""});
  ["dragenter","dragover"].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.add("boven")}));
  ["dragleave","drop"].forEach(t=>drop.addEventListener(t,e=>{e.preventDefault();drop.classList.remove("boven")}));
  drop.addEventListener("drop",e=>{const f=[...e.dataTransfer.files];if(f.length)anLees(f)});
  $("#an-wis").addEventListener("click",anWis);
  ["#an-van","#an-tot","#an-moment","#an-grens"].forEach(s=>$(s).addEventListener("change",anReken));
  $("#an-grens").addEventListener("input",e=>{e.target.dataset.handmatig="1"});
  $("#an-dag").addEventListener("change",e=>{ANS.dag=e.target.value;anGrafiek()});
  $$("#an-nacht button").forEach(b=>b.addEventListener("click",()=>{ANS.nacht=b.dataset.nacht==="1";$$("#an-nacht button").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));anReken()}));
  $("#an-doel-opslaan").addEventListener("click",anDoelOpslaan);
  $("#an-ronde").addEventListener("click",anRondeOpslaan);
  $("#an-rondes-wis").addEventListener("click",e=>anRondesWis(e.currentTarget));
  $("#an-print").addEventListener("click",()=>window.print());
  $("#an-csv").addEventListener("click",anCsv);
  anInregel();
}
