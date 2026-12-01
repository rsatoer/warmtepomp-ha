const { chromium } = require('playwright');
const W=ms=>new Promise(r=>setTimeout(r,ms));
const URL='http://127.0.0.1:8742/';
const IMG='/home/claude/handboek2/img/';
const fase=process.argv[2]||'a';
(async()=>{
 const b=await chromium.launch(); const f=[];
 const ctx=await b.newContext({viewport:{width:1280,height:900},deviceScaleFactor:2});
 const p=await ctx.newPage(); p.on('pageerror',e=>f.push(String(e)));
 const shot=async(el,naam,opt={})=>{const h=typeof el==='string'?await p.$(el):el; if(!h){console.log('MIST',naam);return}
   await h.screenshot(Object.assign({path:IMG+naam,type:naam.endsWith('.png')?'png':'jpeg'},naam.endsWith('.png')?{}:{quality:86},opt)); console.log('ok',naam)};
 const clip=async(naam,van,tot,pad=0)=>{const r=await p.evaluate(([a,z,pad])=>{const A=document.querySelector(a).getBoundingClientRect(),Z=document.querySelector(z).getBoundingClientRect();
     return {x:Math.max(0,Math.min(A.left,Z.left)-pad),y:A.top+scrollY-pad,width:Math.max(A.right,Z.right)-Math.min(A.left,Z.left)+2*pad,height:Z.bottom-A.top+2*pad}},[van,tot,pad]);
   await p.screenshot({path:IMG+naam,type:'jpeg',quality:86,clip:r,fullPage:true}); console.log('ok',naam)};
 const login=async()=>{await p.click('#adm-knop'); await p.fill('#login-ww','geheim'); await p.click('#login-form button[type=submit]'); await W(700)};
 const ga=async(h,ms=1600)=>{await p.goto(URL+'#'+h); await W(ms); await p.addStyleTag({content:'nav{position:static!important}'})};
 if(fase==='a'){
  await ga('overzicht',2600);
  await clip('kop.jpg','header','nav');
  await clip('overzicht-boven.jpg','#p-overzicht h1','#p-overzicht [data-schema]',0);
  await clip('overzicht-onder.jpg','#p-overzicht h2','#p-overzicht > .vlak:last-child',0);
  await ga('schema',2200);
  await shot('[data-schema][data-groot]','schema.jpg');
  await clip('schema-tabellen.jpg','#p-schema h2','#p-schema .tabel:last-child');
  await p.dispatchEvent('[data-schema][data-groot] [data-info="vloer"]','click'); await W(400); await shot('#info-kaart','info-vloer.png'); await p.keyboard.press('Escape'); await W(200);
  await p.dispatchEvent('[data-schema][data-groot] [data-info="f1"]','click'); await W(400); await shot('#info-kaart','info-f1.png'); await p.keyboard.press('Escape'); await W(200);
  await p.dispatchEvent('[data-schema][data-groot] [data-stelm="5"]','click'); await W(400); await shot('#info-kaart','info-g5-geen.png'); await p.keyboard.press('Escape'); await W(200);
  await p.selectOption('[data-schema][data-groot] [data-simfout]','2'); await W(800); await shot('[data-schema][data-groot]','schema-storing2.jpg');
  await p.selectOption('[data-schema][data-groot] [data-simfout]','0'); await p.dispatchEvent('[data-schema][data-groot] [data-sim="boiler"]','click'); await W(900); await shot('[data-schema][data-groot]','schema-boiler.jpg');
  await p.dispatchEvent('[data-schema][data-groot] [data-sim="live"]','click'); await W(300);
  await ga('bediening',2200); await shot('#p-bediening .raster','bediening.jpg');
  await ga('grafieken',2500); await clip('grafieken.jpg','#p-grafieken h1','#g-temp',0);
  await ga('storingen',2600);
  await clip('runs.jpg','#p-storingen .kopregel:has(#runs-download)','#p-storingen .tabel.lang:has(#runs-tabel)');
  await clip('logboek.jpg','#p-storingen .kopregel:has(#log-download)','#p-storingen .tabel.lang:has(.log)');
  await ga('onderhoud',2000);
  await clip('onderhoud-boven.jpg','#p-onderhoud h1','#klussen');
  await clip('onderhoud-onder.jpg','#p-onderhoud .kopregel','#drukken');
  await p.click('[data-klus-start="1"]'); await W(2600); await shot('#klus-actief','klus.jpg');
  await p.evaluate(()=>fetch('/api/actie',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded','X-WP':'1'},body:'a=klus_annuleer'}));
  await ga('instellingen',1800);
  await p.click('#adm-knop'); await W(400); await shot('#login-dialoog, dialog[open]','login.png'); 
  await p.fill('#login-ww','geheim'); await p.click('#login-form button[type=submit]'); await W(900);
  await clip('inst-basis.jpg','#p-instellingen h1','#basis > .groep:nth-child(1)');
  await clip('inst-onderhoud.jpg','#basis > .groep:nth-child(2)','#basis > .groep:nth-child(2)');
  await clip('inst-testen.jpg','#p-instellingen > h2','#p-instellingen > .vlak:has(.coetest)');
  await p.click('#geavanceerd summary'); await W(600);
  await shot('#geavanceerd','geav.jpg');
  const grp=await p.$('[data-k="stel_soort"]'); await shot(await grp.evaluateHandle(e=>e.closest('.vlak')||e.closest('fieldset')),'geav-verdeler.jpg');
  await clip('geav-bord.jpg','#geavanceerd .binnen > h3','#geavanceerd .knoppen:has(#pin-open)');
  await p.click('#pin-open'); await W(500); await shot('#pin-venster','pinnen-d1.jpg');
  await p.selectOption('#pk-bord','1'); await W(300); await shot('#pin-venster .pin-rechts','pinnen-devkit.png');
  await p.click('#pin-venster [data-pin-sluit]'); await W(200);
  // stelmotoren NC
  await p.selectOption('[data-k="stel_soort"]','2'); await p.click('#geavanceerd [data-opslaan]'); await W(6000);
  await ga('bediening',2600); const v=await p.$('#zones'); await shot(await v.evaluateHandle(e=>e.closest('.vlak')),'verdeler-nc.png');
  await ga('schema',2400);
  await p.evaluate(()=>{const s=document.querySelector('[data-schema][data-groot] svg');return s&&s.scrollIntoView()});
  await p.dispatchEvent('[data-schema][data-groot] [data-stelm="2"]','click'); await W(400); await shot('#info-kaart','info-g2.png'); await p.keyboard.press('Escape'); await W(300);
  await shot('[data-schema][data-groot]','schema-stelm.jpg');
 }
 if(fase==='an'){
  // analyse
  await ga('analyse',1500);
  const dir='/home/claude/analyse2/in/cmi/';
  await p.setInputFiles('#an-bestand',[dir+'data_2026_11_24_00_01_57.log',dir+'data_2026_11_25_00_01_57.log',dir+'data_2026_11_26_00_01_57.log',dir+'data_2026_11_27_00_01_57.log','/home/claude/analyse2/in/ha.csv']);
  await W(5000);
  await clip('analyse-boven.jpg','#p-analyse h1','#an-dagen');
  await clip('analyse-dag.jpg','#an-dag','#an-dag-tekst');
  await clip('analyse-inregel.jpg','.an-inregel','#an-rondes');
 }
 if(fase==='melding'){
  await ga('storingen',2600);
  await clip('melding.jpg','#melding-balk','#actief',0);
  await ga('overzicht',1500); await clip('kop-melding.jpg','header','#melding-balk');
 }
 if(fase==='s3'){
  await ga('instellingen',1500); await login(); await p.click('#geavanceerd summary'); await W(300);
  await p.click('#pin-open'); await W(500); await shot('#pin-venster .pin-rechts','pinnen-s3.png');
 }
 if(fase==='mobiel'){
  const m=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:2});
  await m.goto(URL+'#overzicht'); await W(2200); await m.screenshot({path:IMG+'mobiel-overzicht.jpg',type:'jpeg',quality:86});
  await m.goto(URL+'#bediening'); await W(2200); await m.screenshot({path:IMG+'mobiel-bediening.jpg',type:'jpeg',quality:86});
 }
 console.log('fouten',f); await b.close();
})();
