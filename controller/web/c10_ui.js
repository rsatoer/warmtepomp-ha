/* ---------- C10: regeling per kamer ----------
   Home Assistant stuurt per groep de kamer: temperatuur, vocht, doel, stand
   (0 geen regeling, 1 regelen, 2 uit), bodem, vochtgrens en naam.
   De controller rekent; deze pagina laat zien wat hij doet of zou doen. */
function kamKoelt(s){const b=s.bed||{};return !!b.koelen&&!b.verwarmen}
function kamG(s,k){return (((s||{}).kam||{}).g||[])[k]||{}}
function kamNaam(s,k){return kamG(s,k).n||VERD_NAAM[k]}
function kamHeeft(s,k){const km=(s||{}).kam||{}, r=kamG(s,k);return km.vers>=0&&(r.t!=null||r.st>0||!!r.n)}
function redenTekst(r,koel){if(r==="k"&&koel)return "kamer vraagt koeling";if(r==="w"&&koel)return "kamer koel genoeg";return VERD_REDEN[r]||"—"}
function kamGraad(v){return v==null?"—":nl(v,1)+" °C"}
function kamWaarden(r){
  const d=[];
  d.push(r.t==null?"geen temperatuur":kamGraad(r.t));
  if(r.st===1&&r.d!=null)d.push("doel "+kamGraad(r.d));
  if(r.st===2)d.push(r.d!=null?"uit, bodem "+kamGraad(r.d):"uit");
  if(r.st===0)d.push("geen regeling");
  if(r.h!=null)d.push("vocht "+nl(r.h,0)+" %");
  if(r.dp!=null)d.push("dauwpunt "+kamGraad(r.dp));
  return d.join(", ");
}
function kamLet(r,reden){
  const l=[];
  if(r.st>0&&r.t==null&&reden!=="x")l.push("Kamersensor weg: de klep gaat open.");
  if(r.vh&&reden!=="v")l.push("Vocht te hoog: de klep gaat open om te drogen.");
  if(r.kf)l.push("Klep reageert niet: de kamer wordt niet warmer.");
  if(r.bo&&reden!=="b")l.push("Onder de bodemtemperatuur: de klep is open.");
  return l.length?"<span class='kamlet'>"+esc(l.join(" "))+"</span>":"";
}
function kamRegelTekst(s){
  const km=s.kam;if(!km)return "";
  const vd=s.verd||{}, oud=km.vers>=0?" (laatste gegevens "+duur(km.vers)+" geleden)":"";
  if(!km.reg)return "Regeling: woonkamer, zoals nu."+(km.vers>=0?" Kamergegevens komen binnen; ze worden alleen getoond.":"");
  if(!km.pk)return "Regeling per kamer gekozen, maar "+(!(s.ha||{}).ok?"Home Assistant is weg":km.vers<0?"er zijn nog geen kamergegevens":"de kamergegevens zijn te oud"+oud)+". De woonkamer regelt.";
  if(!vd.soort)return "Regeling per kamer, alleen tonen: er zijn geen stelmotoren ingesteld, dus alle groepen staan open en de woonkamer regelt de warmtepomp. Hieronder zie je wat elke klep zou doen.";
  return "Regeling per kamer. De UVR volgt "+(km.uvr&&km.leid?esc(kamNaam(s,km.leid-1)):"de woonkamer")+"."+
    (km.extra?" "+km.extra+" groep"+(km.extra>1?"en":"")+" extra open door te veel starts ("+km.starts+" in het laatste uur).":"");
}
function c10Zones(s){
  const vd=s.verd||{soort:0,oef:0,g:[]}, km=s.kam||{g:[]}, pk=!!km.pk, koel=kamKoelt(s);
  const rt=$("#kam-regeling");if(rt){rt.textContent=kamRegelTekst(s);rt.hidden=!rt.textContent}
  $("#zones").innerHTML=VERD_NAAM.map((n0,k)=>{
    const g=vd.g[k]||{}, r=kamG(s,k), heeft=kamHeeft(s,k);
    const naam="<span class='naam'>"+(k+1)+" "+esc(kamNaam(s,k))+"</span>";
    const pt=pinTekst(bordNr(s),((s.pins||{}).actief||[])[3+k]);
    const pl="<span class='pinlab'>"+esc(pt==="geen"?"Geen pin":"Pin "+pt)+(vd.soort?(g.s?", stroom aan":", stroom uit"):"")+"</span>";
    let stip="uit", stand="Open", reden="";
    if(vd.soort){stip=g.o?"ok":"uit";const toon=pk||g.o!==g.w||g.r==="o";reden=toon?g.r:"";stand=(g.o?"Open":"Dicht")+(toon?" ("+redenTekst(g.r,koel)+")":"")}
    else if(pk){reden=r.zr;stand="Open. Zou "+(r.zo?"open":"dicht")+" ("+redenTekst(r.zr,koel)+")"}
    return "<li><span class='stip "+stip+"'></span>"+naam+"<span class='uitleg'>"+(heeft?"<span class='kamw'>"+esc(kamWaarden(r))+"</span>":"")+
      stand+(heeft?kamLet(r,reden):"")+pl+"</span></li>";
  }).join("");
}
/* Infokaart van een groep op het schema */
function c10Info(i,s,r){
  const k=i.g-1, g=kamG(s,k);
  if(!kamHeeft(s,k))return r;
  const km=s.kam||{}, vd=s.verd||{}, koel=kamKoelt(s);
  const w=[[kamGraad(g.t).replace(" °C","<small>°C</small>"),"Kamer"]];
  if(g.d!=null)w.push([kamGraad(g.d).replace(" °C","<small>°C</small>"),g.st===2?"Bodem":"Doel"]);
  if(g.h!=null)w.push([nl(g.h,0)+"<small>%</small>","Vocht"]);
  if(g.dp!=null)w.push([kamGraad(g.dp).replace(" °C","<small>°C</small>"),"Dauwpunt"]);
  let t="Kamer "+kamNaam(s,k)+": "+(g.st===1?"regelen":g.st===2?"uit":"geen regeling")+". ";
  if(km.pk&&!vd.soort)t+="De klep zou "+(g.zo?"open":"dicht")+" ("+redenTekst(g.zr,koel)+"). ";
  if(km.pk&&vd.soort)t="Kamer "+kamNaam(s,k)+": "+(g.st===1?"regelen":g.st===2?"uit":"geen regeling")+". Reden: "+redenTekst((vd.g[k]||{}).r,koel)+". ";
  if(km.uvr&&km.leid===i.g)t+="De UVR volgt deze kamer. ";
  const rd=km.pk?(vd.soort?(vd.g[k]||{}).r:g.zr):"";
  if(g.vh&&rd!=="v")t+="Vocht te hoog. ";if(g.kf)t+="Klep reageert niet. ";if(g.st>0&&g.t==null&&rd!=="x")t+="Kamersensor weg. ";
  return {w:[...w,...r.w],t:t+(km.pk&&vd.soort?"":r.t)};
}
/* Temperaturen onder de stelmotoren op het schema */
function c10Schema(s){
  const koel=kamKoelt(s), vd=s.verd||{}, km=s.kam||{};
  $$("[data-schema] svg").forEach(svg=>{
    if(!svg.querySelector("[data-stelm]"))return;
    for(let k=0;k<6;k++){
      let t=svg.querySelector("[data-kamt='"+(k+1)+"']");
      if(!t){t=document.createElementNS("http://www.w3.org/2000/svg","text");t.setAttribute("class","kamert");t.dataset.kamt=k+1;
        t.setAttribute("x",991+28*k);t.setAttribute("y",607);svg.appendChild(t)}
      const g=kamG(s,k), heeft=kamHeeft(s,k);
      t.textContent=!heeft?"":g.t==null?"?":nl(g.t,1);
      const r=vd.soort?(vd.g[k]||{}).r:g.zr;
      t.classList.toggle("vraagt",heeft&&!!km.pk&&r==="k"&&!koel);
      t.classList.toggle("weg",heeft&&g.st>0&&g.t==null);
    }
  });
}
/* Grafiek per kamer: temperatuur, doel en klep open (48 uur) */
const KG={d:null,g:5,sig:""};
try{KG.g=+localStorage.getItem("wp-g-kamer")||5}catch(_){}
async function haalKamerHist(){
  const g=KG.g;
  try{const r=await fetch("/api/kamerhist?g="+g,{cache:"no-store"});const d=await r.json();if(g===KG.g&&d&&d.g===g){KG.d=d;tekenKamerGrafiek()}}catch(_){}
}
function kamKeuze(s){
  const el=$("#g-kamer-keuze");if(!el)return;
  const sig=JSON.stringify([KG.g,VERD_NAAM.map((_,k)=>kamNaam(s,k))]);if(sig===KG.sig)return;KG.sig=sig;
  el.innerHTML=VERD_NAAM.map((_,k)=>"<button type='button' data-kg='"+(k+1)+"' aria-pressed='"+(KG.g===k+1)+"'>"+(k+1)+" "+esc(kamNaam(s,k))+"</button>").join("");
}
function tekenKamerGrafiek(){
  const s=S||{};kamKeuze(s);
  const zou=$("#g-kamer-zou");if(zou)zou.textContent=(s.verd||{}).soort?"":" (zonder stelmotoren: zou open)";
  const d=KG.d;if(!d||d.fout||!$("#g-kamer"))return;
  const n=d.aantal||0, m=Math.max(1,Math.min(n,Math.round(GR.per*3600/d.stap)+1)), van=n-m;
  const v={aantal:m,stap:d.stap,t:(d.t||[]).slice(van),d:(d.d||[]).slice(van),klep:(d.k||[]).slice(van),zou:!(s.verd||{}).soort};
  if(!v.t.some(x=>x!==null))v.klep=[];
  grafiek("#g-kamer",v,[["t","Temperatuur","#FF4D6D","°C"],["d","Doel","#A9B4CC","°C",1]],false,van,n);
}
function c10Status(s){
  c10Schema(s);
  if(!$("#p-grafieken").hidden)kamKeuze(s);
}
function c10Start(){
  const el=$("#g-kamer-keuze");
  if(el)el.addEventListener("click",e=>{const b=e.target.closest("[data-kg]");if(!b)return;
    KG.g=+b.dataset.kg;KG.d=null;try{localStorage.setItem("wp-g-kamer",KG.g)}catch(_){}
    kamKeuze(S||{});const c=$("#g-kamer");if(c){c.getContext("2d").clearRect(0,0,c.width,c.height);GSTAAT["#g-kamer"]=null}haalKamerHist()});
}
