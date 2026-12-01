const { chromium } = require('playwright');
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async () => { const b=await chromium.launch(); const f=[];
 const p=await b.newPage({viewport:{width:1280,height:900}});
 p.on('pageerror',e=>f.push(String(e))); p.on('console',m=>{if(m.type()==='error')f.push(m.text())});
 const st=async()=>{await W(2100);return p.evaluate(async()=>(await (await fetch('/api/status')).json()))};
 await p.goto('http://127.0.0.1:8742/#instellingen'); await W(1500);
 await p.click('#geavanceerd summary'); await p.click('#pin-open'); await W(300);
 console.log('uitgelogd: selects uit', await p.$eval('#pk-pin_g1',e=>e.disabled), '| melding', await p.$eval('#pin-admin',e=>!e.hidden), '| opslaan uit', await p.$eval('#pin-opslaan',e=>e.disabled));
 await p.click('#pin-venster [data-pin-sluit]'); await p.click('#geavanceerd summary');
 await p.click('#adm-knop'); await p.fill('#login-ww','geheim'); await p.click('#login-form button[type=submit]'); await W(800);
 await p.click('#geavanceerd summary'); await W(400);
 console.log('samenvatting:', await p.$eval('#pin-samenvatting',e=>e.innerText));
 console.log('stel_soort is', await p.$eval('[data-k="stel_soort"]',e=>e.tagName), '| testrun vinkjes', await p.$$eval('[data-vink]',e=>e.length));
 await p.click('#pin-open'); await W(400);
 console.log('borden:', await p.$$eval('#pk-bord option',o=>o.map(x=>x.textContent).join(' / ')));
 console.log('opties groep 1:', await p.$$eval('#pk-pin_g1 option',o=>o.map(x=>x.textContent).join(',')));
 console.log('opties knop:', await p.$$eval('#pk-pin_knop option',o=>o.map(x=>x.textContent).join(',')));
 console.log('opties led:', await p.$$eval('#pk-pin_led option',o=>o.map(x=>x.textContent).join(',')));
 await p.$eval('#pk-pin_g4 option[value="19"]',o=>o.dataset.merk='x'); await W(4500);
 console.log('opties blijven staan (geen herbouw):', await p.$eval('#pk-pin_g4',e=>!!e.querySelector('option[data-merk]')));
 console.log('opslaan uit zonder wijziging:', await p.$eval('#pin-opslaan',e=>e.disabled));
 await p.locator('#pin-venster').screenshot({path:'c9b-pinnen-d1.png'});
 // dubbel
 await p.selectOption('#pk-pin_g3','23'); await W(200);
 console.log('dubbel:', await p.$eval('#pin-fout',e=>e.innerText), '| opslaan uit:', await p.$eval('#pin-opslaan',e=>e.disabled));
 await p.selectOption('#pk-pin_g3','18');
 // ruilen 16 <-> 17 en groep 6 naar 25
 await p.selectOption('#pk-pin_g1','17'); await p.selectOption('#pk-pin_g2','16'); await p.selectOption('#pk-pin_g6','25'); await W(200);
 console.log('na ruil fout?', JSON.stringify(await p.$eval('#pin-fout',e=>e.innerText)), 'opslaan aan:', !(await p.$eval('#pin-opslaan',e=>e.disabled)));
 await p.click('#pin-opslaan'); let m='';
 for(let i=0;i<40;i++){await W(250); m=await p.$eval('#pin-uit',e=>e.innerText); if(m)break}
 console.log('melding ruil:', m);
 let s=await st(); console.log('inst na ruil g1/g2/g6:', s.inst.pin_g1, s.inst.pin_g2, s.inst.pin_g6, 'actief', s.pins.actief.join(','));
 // ander bord + relais laag
 await p.selectOption('#pk-bord','1'); await p.selectOption('#pk-relais','1'); await W(200);
 console.log('opties groep 1 DevKit:', await p.$$eval('#pk-pin_g1 option',o=>o.slice(0,6).map(x=>x.textContent).join(',')));
 await p.locator('#pin-venster').screenshot({path:'c9b-pinnen-devkit.png'});
 await p.click('#pin-opslaan'); m='';
 for(let i=0;i<40;i++){await W(250); m=await p.$eval('#pin-uit',e=>e.innerText); if(m)break}
 console.log('melding bord:', m); s=await st(); console.log('bord', s.inst.bord, 'relais_laag', s.inst.relais_laag);
 await p.click('#pin-venster [data-pin-sluit]'); await W(300);
 console.log('samenvatting:', await p.$eval('#pin-samenvatting',e=>e.innerText));
 // stelmotoren NC aan
 await p.selectOption('[data-k="stel_soort"]','2'); await p.click('#geavanceerd [data-opslaan]'); await W(6500);
 await p.goto('http://127.0.0.1:8742/#bediening'); await W(2500);
 console.log('verdeler:', (await p.$eval('#zones',e=>e.innerText)).replace(/\n/g,' | '));
 await (await (await p.$('#zones')).evaluateHandle(e=>e.closest('.vlak'))).asElement().screenshot({path:'c9b-verdeler.png'});
 await p.goto('http://127.0.0.1:8742/#schema'); await W(2500);
 console.log('stelm klassen:', await p.$$eval('[data-schema] [data-stelm]',e=>e.slice(0,6).map(x=>x.dataset.stelm+':'+x.getAttribute('class')).join(' ')));
 console.log('lus dicht:', await p.$$eval('[data-schema] [data-lus].dicht',e=>e.map(x=>x.dataset.lus).join(',')));
 const sch=await p.$('[data-schema][data-groot]'); await sch.screenshot({path:'c9b-schema.png'});
 await p.click('[data-schema][data-groot] [data-stelm="2"]'); await W(400);
 console.log('info g2:', (await p.$eval('#info-kaart',e=>e.innerText)).replace(/\n/g,' | '));
 await p.locator('#info-kaart').screenshot({path:'c9b-info.png'});
 await p.click('[data-info-pin]'); await W(400); console.log('pinvenster open via info:', await p.$eval('#pin-venster',e=>e.open));
 for (const [w,h] of [[390,844],[820,1180]]) { const q=await b.newPage({viewport:{width:w,height:h}}); q.on('pageerror',e=>f.push(w+String(e)));
   const r=[]; for (const pg of ['bediening','instellingen','schema']) { await q.goto('http://127.0.0.1:8742/#'+pg); await q.waitForTimeout(900);
     const sw=await q.evaluate(()=>document.documentElement.scrollWidth); if(sw>w) r.push(pg+':'+sw); }
   await q.goto('http://127.0.0.1:8742/#instellingen'); await q.waitForTimeout(900); await q.click('#geavanceerd summary'); await q.click('#pin-open'); await q.waitForTimeout(400);
   const dw=await q.$eval('#pin-venster',e=>[e.scrollWidth,e.clientWidth]); if(dw[0]>dw[1]+1) r.push('venster:'+dw.join('>'));
   if(w===390) await q.screenshot({path:'c9b-pinnen-390.png',fullPage:false});
   console.log(w, r.length?r.join(','):'geen zijwaarts scrollen'); await q.close(); }
 console.log('fouten', f); await b.close(); })();
