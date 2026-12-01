/* ---------- C9b: bord en pinnen, stelmotoren op het schema ---------- */
const PIN_ROLLEN=[["pin_buzzer","Buzzer"],["pin_led","Led"],["pin_knop","Knop"],
  ["pin_g1","Groep 1 bad"],["pin_g2","Groep 2 slaapkamer"],["pin_g3","Groep 3 hobby"],
  ["pin_g4","Groep 4 kinderkamer"],["pin_g5","Groep 5 woonkamer"],["pin_g6","Groep 6 keuken"]];
const PIN_KORT=["buzzer","led","knop","groep 1","groep 2","groep 3","groep 4","groep 5","groep 6"];
/* De opdruk zoals hij op het bord staat (van de foto's van 30 november).
   kol: de rijen pootjes van boven naar beneden; null = het bord zelf. */
const BORDEN=[
  {n:"ESP32 D1 Mini (MINI32)",chip:"esp32",pre:"IO",
   kant:"Gezien van de achterkant, waar de opdruk staat, met de USB-poort onder.",
   naam:{1:"TXD",3:"RXD",6:"CLK",7:"SDO",8:"SD1",9:"SD2",10:"SD3",11:"CMD",12:"TDI",13:"TCK",14:"TMS",15:"TDO",36:"SVP",39:"SVN"},
   kol:[["GND","IO27","IO25","IO32","TDI","IO4","IO0","IO2","SD1","CLK"],
        ["TXD","RXD","IO22","IO21","IO17","IO16","GND","VCC","TDO","SDO"],
        null,
        ["RST","SVP","IO26","IO18","IO19","IO23","IO5","3.3V","TCK","SD3"],
        ["GND","NC","SVN","IO35","IO33","IO34","TMS","NC","SD2","CMD"]]},
  {n:"ESP32 DevKit (38 pinnen)",chip:"esp32",pre:"G",
   kant:"Gezien van de bovenkant, met de chip, en de USB-poort boven.",
   naam:{1:"TXD",3:"RXD",6:"CLK",7:"SD0",8:"SD1",9:"SD2",10:"SD3",11:"CMD",36:"SP",39:"SN"},
   kol:[["CLK","SD0","SD1","G15","G2","G0","G4","G16","G17","G5","G18","G19","GND","G21","RXD","TXD","G22","G23","GND"],
        null,
        ["V5","CMD","SD3","SD2","G13","GND","G12","G14","G27","G26","G25","G33","G32","G35","G34","SN","SP","EN","3V3"]]},
  {n:"ESP32-S3 DevKit (N16R8)",chip:"esp32s3",pre:"",
   kant:"Gezien van de bovenkant, met de chip, en de USB-poorten boven.",
   naam:{43:"TX",44:"RX"},
   kol:[["GND","GND","19","20","21","47","48","45","0","35","36","37","38","39","40","41","42","2","1","RX","TX","GND"],
        null,
        ["GND","5Vin","14","13","12","11","10","9","46","3","8","18","17","16","15","7","6","5","4","RST","3V3","3V3"]]}
];
function bordNr(s){const b=Math.round(+(((s||S||{}).inst||{}).bord)||0);return BORDEN[b]?b:0}
function pinLabel(b,p){const B=BORDEN[b]||BORDEN[0];return B.naam[p]||(B.pre+p)}
function pinTekst(b,p){p=+p||0;if(!p)return "geen";const l=pinLabel(b,p);if(/^\d+$/.test(l))return "GPIO"+l;return /^\D*\d+$/.test(l)&&l.replace(/\D/g,"")===String(p)?l:l+" (GPIO"+p+")"}
function labelGpio(b,l){const B=BORDEN[b];for(const k in B.naam)if(B.naam[k]===l)return +k;
  const m=B.pre?l.startsWith(B.pre)&&/^\d+$/.test(l.slice(B.pre.length))?+l.slice(B.pre.length):null:/^\d+$/.test(l)?+l:null;return m}
function pinMag(r,p,s){const m=((s||S||{}).pins||{}).mag||{uit:[],led:[],knop:[]};
  return m.uit.includes(p)||(r===1&&m.led.includes(p))||(r===2&&m.knop.includes(p))}
function pinOpties(r,s){const m=((s||S||{}).pins||{}).mag||{uit:[],led:[],knop:[]};
  return [...new Set([...m.uit,...(r===1?m.led:[]),...(r===2?m.knop:[])])].sort((a,b)=>a-b)}

/* ---------- het venster ---------- */
let pinGewijzigd=false;
function pinVenster(){
  let d=$("#pin-venster");if(d)return d;
  d=document.createElement("dialog");d.className="kaart pinvenster";d.id="pin-venster";
  d.innerHTML="<button class='knop licht sluit' type='button' aria-label='Sluiten' data-pin-sluit>✕</button>"+
    "<h2>Bord en pinnen</h2><p class='klein'>Kies je bord en waar buzzer, led, knop en de zes stelmotoren op zitten. Na Opslaan werkt het meteen; herstarten hoeft niet.</p>"+
    "<div class='pin-twee'><div class='pin-links'>"+
      "<div class='pin-veld breed'><label for='pk-bord'>Bord</label><select id='pk-bord' data-pk='bord'></select></div>"+
      "<div class='pin-veld breed'><label for='pk-relais'>Stelmotoren: de uitgang schakelt aan bij</label><select id='pk-relais' data-pk='relais_laag'><option value='0'>Hoog (3,3 V = aan)</option><option value='1'>Laag (0 V = aan, veel relaisborden)</option></select></div>"+
      PIN_ROLLEN.map(([k,n],r)=>"<div class='pin-veld'><label for='pk-"+k+"'>"+esc(n)+"</label><select id='pk-"+k+"' data-pk='"+k+"' data-rol='"+r+"'></select></div>").join("")+
      "<p class='pin-fout' id='pin-fout' aria-live='polite'></p>"+
      "<p class='klein zacht' id='pin-admin'>Log in als admin om iets te wijzigen.</p>"+
      "<div class='knoppen'><button class='knop' type='button' id='pin-opslaan' disabled>Opslaan</button><button class='knop licht' type='button' data-pin-sluit>Sluiten</button></div>"+
      "<p class='klein' id='pin-uit' aria-live='polite'></p>"+
    "</div><div class='pin-rechts'><h3>Op je bord</h3><p class='klein zacht' id='pin-kant'></p><div class='bordtekening' id='pin-bord'></div>"+
      "<p class='klein zacht'>Gekleurd: in gebruik. Grijs: kan hier niet (voeding, flashgeheugen, opstartpinnen of alleen-lezen).</p></div></div>";
  document.body.appendChild(d);
  d.addEventListener("click",e=>{if(e.target===d||e.target.closest("[data-pin-sluit]"))d.close()});
  d.addEventListener("change",e=>{if(e.target.matches("[data-pk]")){pinGewijzigd=true;if(e.target.dataset.pk==="bord")pinVulOpties();pinControle()}});
  $("#pin-opslaan",d).addEventListener("click",pinOpslaan);
  return d;
}
function pinWaarde(k){const el=$("[data-pk='"+k+"']",pinVenster());return el?+el.value:0}
function pinVulOpties(){
  const d=pinVenster(), s=S||{}, chip=(s.pins||{}).chip||"esp32", b=+$("#pk-bord",d).value||0;
  PIN_ROLLEN.forEach(([k],r)=>{const sel=$("#pk-"+k,d), oud=sel.value;
    sel.innerHTML="<option value='0'>Geen</option>"+pinOpties(r,s).map(p=>"<option value='"+p+"'>"+esc(pinTekst(b,p))+"</option>").join("");
    sel.value=oud;if(sel.value!==oud)sel.value="0";});
  $("#pin-kant",d).textContent=BORDEN[b].kant+(BORDEN[b].chip!==chip?" Dit bord past niet bij de chip van de controller.":"");
}
function pinVullen(){
  const d=pinVenster(), s=S||{}, ins=s.inst||{}, chip=(s.pins||{}).chip||"esp32";
  const bs=$("#pk-bord",d);
  bs.innerHTML=BORDEN.map((B,i)=>B.chip===chip?"<option value='"+i+"'>"+esc(B.n)+"</option>":"").join("");
  bs.value=String(bordNr(s));if(!bs.value)bs.value=String(BORDEN.findIndex(B=>B.chip===chip));
  $("#pk-relais",d).value=String(Math.round(+ins.relais_laag||0));
  PIN_ROLLEN.forEach(([k])=>{$("#pk-"+k,d).value=String(Math.round(+ins[k]||0))});
  pinVulOpties();
  PIN_ROLLEN.forEach(([k])=>{$("#pk-"+k,d).value=String(Math.round(+ins[k]||0))});
  pinGewijzigd=false;pinSigVorig=pinSig(s);pinControle();
}
function pinControle(){
  const d=pinVenster(), adm=isAdmin(), w=PIN_ROLLEN.map(([k])=>pinWaarde(k)), fout=[];
  PIN_ROLLEN.forEach(([k],r)=>{const p=w[r], dub=p&&w.some((q,i)=>i!==r&&q===p);
    $("#pk-"+k,d).classList.toggle("fout",!!dub);
    if(dub){const i=w.findIndex((q,j)=>j!==r&&q===p);if(i>r)fout.push(pinTekst(+$("#pk-bord",d).value,p)+" staat bij "+PIN_KORT[r]+" en "+PIN_KORT[i]+".")}});
  $("#pin-fout",d).textContent=fout.join(" ");
  $$("[data-pk]",d).forEach(x=>x.disabled=!adm);
  $("#pin-admin",d).hidden=adm;
  const ins=(S||{}).inst||{}, anders=[...$$("[data-pk]",d)].some(x=>Number(x.value)!==Math.round(+ins[x.dataset.pk]||0));
  $("#pin-opslaan",d).disabled=!adm||fout.length>0||!anders;
  pinTekenBord();
}
function pinTekenBord(){
  const d=pinVenster(), b=+$("#pk-bord",d).value||0, B=BORDEN[b], gebruik={};
  PIN_ROLLEN.forEach(([k],r)=>{const p=pinWaarde(k);if(p)gebruik[p]=(gebruik[p]?gebruik[p]+", ":"")+PIN_KORT[r]});
  const rijen=Math.max(...B.kol.filter(Boolean).map(k=>k.length));
  let h="<div class='bord' style='grid-template-columns:"+B.kol.map(k=>k?"minmax(58px,1fr)":"26px").join(" ")+";grid-template-rows:repeat("+rijen+",auto)'>";
  B.kol.forEach((kol,c)=>{
    if(!kol){h+="<div class='bord-lijf' style='grid-column:"+(c+1)+";grid-row:1 / span "+rijen+"'></div>";return}
    kol.forEach((l,r)=>{const g=labelGpio(b,l), rol=g!=null&&gebruik[g], mag=g!=null&&PIN_ROLLEN.some((_,i)=>pinMag(i,g));
      const kl=rol?"pin gebruikt "+(/groep/.test(rol)?"rol-g":rol.split(",")[0]==="buzzer"?"rol-b":rol.split(",")[0]==="led"?"rol-l":"rol-k"):mag?"pin":"pin grijs";
      h+="<div class='"+kl+"' style='grid-column:"+(c+1)+";grid-row:"+(r+1)+"' title='"+(g!=null?"GPIO"+g:esc(l))+"'><span class='lab'>"+esc(l)+"</span>"+(rol?"<span class='rol'>"+esc(rol)+"</span>":"")+"</div>"});
  });
  $("#pin-bord",d).innerHTML=h+"</div>";
}
async function pinOpslaan(){
  const d=pinVenster(), ins=(S||{}).inst||{}, w={};
  $$("[data-pk]",d).forEach(x=>{if(Number(x.value)!==Math.round(+ins[x.dataset.pk]||0))w[x.dataset.pk]=x.value});
  const keys=Object.keys(w);if(!keys.length)return;
  const knop=$("#pin-opslaan",d), uit=$("#pin-uit",d);knop.disabled=true;knop.textContent="Opslaan…";uit.textContent="";
  try{
    // Ruilen kan: een rol die zijn pin afgeeft aan een andere rol eerst op "geen" zetten.
    const PK=PIN_ROLLEN.map(([k])=>k), oud=k=>Math.round(+ins[k]||0);
    const eerstNul=keys.filter(k=>PK.includes(k)&&oud(k)&&keys.some(k2=>k2!==k&&PK.includes(k2)&&+w[k2]===oud(k)));
    for(const k of eerstNul)await post("/api/set",{k,v:"0"});
    for(const k of keys)await post("/api/set",{k,v:w[k]});
    let ok=false;
    for(let p=0;p<12&&!ok;p++){await new Promise(r=>setTimeout(r,500));await haalStatus();
      ok=keys.every(k=>Math.round(+((S||{}).inst||{})[k]||0)===+w[k])}
    const mis=keys.filter(k=>Math.round(+((S||{}).inst||{})[k]||0)!==+w[k]);
    uit.textContent=ok?"Opgeslagen.":"Niet alles is opgeslagen: "+mis.map(k=>(PIN_ROLLEN.find(x=>x[0]===k)||[k,k])[1]).join(", ")+". Kijk in het logboek waarom.";
    pinVullen();
  }catch(e){uit.textContent="Niet opgeslagen: geen verbinding of niet ingelogd."}
  knop.textContent="Opslaan";pinControle();
}
let pinSigVorig="";
function pinSig(s){const i=s.inst||{}, p=s.pins||{};return JSON.stringify([isAdmin(),p.chip,p.mag,i.bord,i.relais_laag,...PIN_ROLLEN.map(([k])=>i[k])])}
function pinOpenen(){const d=pinVenster();pinVullen();$("#pin-uit",d).textContent="";if(!d.open)d.showModal()}

/* ---------- stelmotoren op het schema ---------- */
Object.assign(INFO,{
  g1:{t:"Groep 1 bad",u:"Stelmotor op de verdeler.",g:1},g2:{t:"Groep 2 slaapkamer",u:"Stelmotor op de verdeler.",g:2},
  g3:{t:"Groep 3 hobby",u:"Stelmotor op de verdeler.",g:3},g4:{t:"Groep 4 kinderkamer",u:"Stelmotor op de verdeler.",g:4},
  g5:{t:"Groep 5 woonkamer",u:"Stelmotor op de verdeler.",g:5},g6:{t:"Groep 6 keuken",u:"Stelmotor op de verdeler.",g:6}});
function c9InfoWaarden(i,s){
  const vd=s.verd||{}, g=(vd.g||[])[i.g-1]||{}, p=((s.pins||{}).actief||[])[2+i.g], b=bordNr(s);
  if(!vd.soort)return c10Info(i,s,{w:[["Open","Stand"],[esc(pinTekst(b,p)),"Pin"]],t:"Geen stelmotoren ingesteld: de groep staat open."});
  return c10Info(i,s,{w:[[g.o?"Open":"Dicht","Stand"],[g.s?"aan":"uit","Stroom"],[esc(pinTekst(b,p)),"Pin"]],
    t:"Reden: "+(VERD_REDEN[g.r]||"—")+". Home Assistant vraagt: "+(g.w?"open":"dicht")+"."});
}
function c9Status(s){
  const vd=s.verd||{soort:0,g:[]};
  c10Status(s);
  $$("[data-schema]").forEach(el=>{
    el.classList.toggle("met-stelm",!!vd.soort);
    for(let i=0;i<6;i++){const g=vd.g[i]||{}, m=el.querySelector("[data-stelm='"+(i+1)+"']"), lus=el.querySelector("[data-lus='"+(i+1)+"']");
      if(m){m.classList.toggle("st-open",!vd.soort||!!g.o);m.classList.toggle("st-dicht",!!vd.soort&&!g.o);m.classList.toggle("st-aan",!!vd.soort&&!!g.s)}
      if(lus)lus.classList.toggle("dicht",!!vd.soort&&!g.o)}
  });
  // Alleen opnieuw vullen als er echt iets veranderd is: anders klapt een open keuzelijst steeds dicht.
  const d=$("#pin-venster"), sig=pinSig(s);
  if(d&&d.open&&!pinGewijzigd&&sig!==pinSigVorig)pinVullen();
  const sam=$("#pin-samenvatting");
  if(sam){const a=(s.pins||{}).actief||[], b=bordNr(s);
    sam.textContent=BORDEN[b].n+". Buzzer "+pinTekst(b,a[0])+", led "+pinTekst(b,a[1])+", knop "+pinTekst(b,a[2])+", groepen "+[3,4,5,6,7,8].map(i=>pinTekst(b,a[i])).join(", ")+"."+((s.pins||{}).laag?" Relaisbord aan bij laag.":"")}
}
function c9Start(){
  const k=$("#pin-open");if(k)k.addEventListener("click",pinOpenen);
  c10Start();
  $$(".legenda").forEach(l=>{const t=l.lastElementChild, sp=document.createElement("span");
    sp.innerHTML="<svg viewBox='-14 -14 28 28' aria-hidden='true'><rect x='-11' y='-8' width='22' height='16' rx='4' fill='none' stroke='var(--ok)' stroke-width='2.5'/><circle r='3.5' fill='var(--let)'/></svg>stelmotor (groen open, gele stip stroom)";
    l.insertBefore(sp,t)});
}
