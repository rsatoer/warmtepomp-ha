/* ---------- analyse: rekenkern (geen DOM; ook los te testen met node) ---------- */
const AN={
  // Vloergroepen op de verdeler, met de sensor van Home Assistant die erbij hoort.
  GROEPEN:[
    {n:"Bad",s:"badkamer"},{n:"Slaapkamer",s:"slaapkamer"},{n:"Hobby",s:"hobbyhok"},
    {n:"Kinderkamer",s:"flinn_beneden"},{n:"Woonkamer",s:"woonkamer"},{n:"Keuken",s:"woonkamer"}],
  KAMERS:{badkamer:"Badkamer",slaapkamer:"Slaapkamer",hobbyhok:"Hobbyhok",flinn_beneden:"Flinn beneden",flinn_boven:"Flinn boven",woonkamer:"Woonkamer"},
  WATER_KJ:4.186,   // kJ per kg per K
  dagSleutel(t){const d=new Date(t);return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")},
  mediaan(a){if(!a.length)return NaN;const b=[...a].sort((x,y)=>x-y),m=b.length>>1;return b.length%2?b[m]:(b[m-1]+b[m])/2},
  gem(a){return a.length?a.reduce((x,y)=>x+y,0)/a.length:NaN},

  /* C.M.I.-log (binair). Kop: 8 tekens + CRLF, aantal analoog en digitaal (16 bit),
     per kanaal 80 bytes met de naam (UTF-16) vanaf byte 18, dan CRLF CRLF.
     Elke regel: dag, maand, jaar, sec, min, uur, 2 bytes, analoog als int32 (x0,1),
     digitaal 1 byte per kanaal, 4 bytes controle, CRLF. */
  leesCmi(buf){
    const d=new Uint8Array(buf), dv=new DataView(buf);
    if(d.length<20||d[8]!==13||d[9]!==10)throw new Error("Geen C.M.I.-log");
    const na=dv.getUint16(10,true), nd=dv.getUint16(12,true);
    if(!na||na>64||nd>64)throw new Error("Onbekende kop");
    const namen=[];let p=14;
    for(let i=0;i<na+nd;i++){
      let s="";for(let k=18;k+1<80;k+=2){const c=d[p+k]|(d[p+k+1]<<8);if(!c)break;s+=String.fromCharCode(c)}
      namen.push(s.trim());p+=80;
    }
    if(d[p]!==13||d[p+1]!==10||d[p+2]!==13||d[p+3]!==10)throw new Error("Kop niet compleet");
    p+=4;
    const RL=8+4*na+nd+4, rij=[];
    const geldig=q=>q+RL<=d.length&&d[q]>=1&&d[q]<=31&&d[q+1]>=1&&d[q+1]<=12&&d[q+3]<60&&d[q+4]<60&&d[q+5]<24;
    while(p+RL<=d.length){
      if(!geldig(p)){ // opnieuw in de pas: zoek de volgende CRLF met een geldige datum erachter
        let q=p+1;while(q+2+RL<=d.length&&!(d[q]===13&&d[q+1]===10&&geldig(q+2)))q++;
        if(q+2+RL>d.length)break;p=q+2;continue;
      }
      const t=new Date(2000+d[p+2],d[p+1]-1,d[p],d[p+5],d[p+4],d[p+3]).getTime();
      const a=new Array(na),dg=new Array(nd);
      for(let k=0;k<na;k++)a[k]=dv.getInt32(p+8+4*k,true)/10;
      for(let k=0;k<nd;k++)dg[k]=d[p+8+4*na+k]?1:0;
      rij.push({t,a,d:dg});
      p+=RL;if(d[p]===13&&d[p+1]===10)p+=2;
    }
    // S1-S6 en A1-A6 op naam ("3: ..."), anders op volgorde
    const zoek=(lijst,nr)=>{const i=lijst.findIndex(n=>new RegExp("^"+nr+"\\s*:").test(n));return i};
    const an=namen.slice(0,na), dn=namen.slice(na);
    const iS=[1,2,3,4,5,6].map(n=>{const i=zoek(an,n);return i>=0?i:(n-1<na?n-1:-1)});
    const iA=[1,2,3,4,5,6].map(n=>{const i=zoek(dn,n);return i>=0?i:(n-1<nd?n-1:-1)});
    return {namen:{a:an,d:dn},iS,iA,rij};
  },

  // Samenvoegen van meerdere logs: op tijd sorteren, dubbele tijden eruit.
  voegCmi(lijst){
    if(!lijst.length)return null;
    const basis=lijst[0];const alle=[];
    lijst.forEach(l=>l.rij.forEach(r=>alle.push({t:r.t,S:l.iS.map(i=>i>=0?r.a[i]:NaN),A:l.iA.map(i=>i>=0?r.d[i]:0)})));
    alle.sort((x,y)=>x.t-y.t);
    const rij=alle.filter((r,i)=>!i||r.t!==alle[i-1].t);
    const st=[];for(let i=1;i<rij.length;i++){const s=(rij[i].t-rij[i-1].t)/1000;if(s>0&&s<3600)st.push(s)}
    return {namen:basis.namen,rij,stap:this.mediaan(st)||120};
  },

  // HA-geschiedenis (CSV: entity_id,state,last_changed) -> {entiteit: [[t,v],...]}
  leesHaCsv(tekst){
    const regels=tekst.split(/\r?\n/);
    if(!/^entity_id,state,last_changed/.test(regels[0]))throw new Error("Geen export van Home Assistant");
    const uit={};
    for(let i=1;i<regels.length;i++){
      const r=regels[i];if(!r)continue;
      const a=r.indexOf(","),b=r.lastIndexOf(",");if(a<0||b<=a)continue;
      const v=parseFloat(r.slice(a+1,b));if(!Number.isFinite(v))continue;
      const t=Date.parse(r.slice(b+1));if(!Number.isFinite(t))continue;
      const e=r.slice(0,a);(uit[e]||(uit[e]=[])).push([t,v]);
    }
    Object.values(uit).forEach(l=>l.sort((x,y)=>x[0]-y[0]));
    return uit;
  },
  voegHa(lijst){
    const uit={};
    lijst.forEach(m=>Object.entries(m).forEach(([e,l])=>{(uit[e]||(uit[e]=[])).push(...l)}));
    Object.keys(uit).forEach(e=>{const l=uit[e].sort((x,y)=>x[0]-y[0]);uit[e]=l.filter((p,i)=>!i||p[0]!==l[i-1][0])});
    return uit;
  },

  /* Runs uit de C.M.I.-log: aaneengesloten regels met A3 (vrijgave warmtepomp) aan.
     duur = aantal regels x stap (meetpunten liggen 'stap' seconden uit elkaar). */
  runs(c,grens){
    const uit=[];let cur=null;
    const sluit=()=>{if(!cur)return;const seg=cur.seg,l=seg[seg.length-1];
      const boiler=seg.some(r=>r.A[5]);
      const s4max=Math.max(...seg.map(r=>r.S[3])), s3max=Math.max(...seg.map(r=>r.S[2]));
      uit.push({start:seg[0].t,eind:l.t+c.stap*1000,n:seg.length,min:seg.length*c.stap/60,boiler,
        s4max,s3max,s3eind:l.S[2],s4eind:l.S[3],dtAfg:l.S[3]-l.S[2],dtBron:l.S[1]-l.S[0],
        buiten:this.gem(seg.map(r=>r.S[4])),s1min:Math.min(...seg.map(r=>r.S[0])),
        s6start:seg[0].S[5],s6max:Math.max(...seg.map(r=>r.S[5])),
        opGrens:!boiler&&s4max>=grens-1.5});
      cur=null};
    c.rij.forEach((r,i)=>{
      const gat=i&&r.t-c.rij[i-1].t>3*c.stap*1000;
      if(gat)sluit();
      if(r.A[2]){if(!cur)cur={seg:[]};cur.seg.push(r)}else sluit();
    });
    sluit();
    return uit;
  },

  // Starts uit de stroommeting van HA (boven 1.000 W = compressor aan).
  powerRuns(pw){
    const uit=[];let aan=null,max=0;
    pw.forEach(([t,v],i)=>{
      if(v>1000){if(aan===null){aan=t;max=0}max=Math.max(max,v)}
      else if(aan!==null){uit.push({start:aan,eind:t,min:(t-aan)/60000,max,boiler:max>=3000});aan=null}
    });
    return uit;
  },

  // Per dag: alles wat in het overzicht en het rapport staat.
  perDag(c,runs,ha,flow){
    const dagen={};
    const dag=k=>dagen[k]||(dagen[k]={dag:k,runs:[],boiler:[],buiten:[],s1:[],s2:[],s6:[],s6zak:0,warmte:0,stroom:NaN,stroomRun:0});
    runs.forEach(r=>(r.boiler?dag(this.dagSleutel(r.start)).boiler:dag(this.dagSleutel(r.start)).runs).push(r));
    if(c){
      c.rij.forEach((r,i)=>{const d=dag(this.dagSleutel(r.t));d.buiten.push(r.S[4]);d.s1.push(r.S[0]);d.s2.push(r.S[1]);d.s6.push(r.S[5]);
        if(i&&!r.A[2]&&!c.rij[i-1].A[2]){const z=c.rij[i-1].S[5]-r.S[5];if(z>0&&z<2)d.s6zak+=z}
        // afgegeven warmte naar de vloer: flow (l/min) x verschil x 4,186 kJ/kg/K
        if(r.A[2]&&!r.A[5]&&Number.isFinite(r.S[3]-r.S[2]))d.warmte+=flow/60*this.WATER_KJ*(r.S[3]-r.S[2])*c.stap/3600;
      });
    }
    const en=ha&&ha["sensor.energymeter_warmtepomp_energy"], pw=ha&&ha["sensor.energymeter_warmtepomp_power"];
    if(en&&en.length){ // verbruik per dag uit de tellerstand
      const per={};en.forEach(([t,v])=>{const k=this.dagSleutel(t);(per[k]||(per[k]=[])).push(v)});
      Object.entries(per).forEach(([k,l])=>{const d=dagen[k];if(d)d.stroom=Math.max(...l)-Math.min(...l)});
    }
    if(pw&&pw.length&&runs.length){ // stroom tijdens vloerruns (vasthouden tussen de meetpunten)
      runs.filter(r=>!r.boiler).forEach(r=>{
        let e=0;for(let i=0;i<pw.length;i++){const a=pw[i][0],b=i+1<pw.length?pw[i+1][0]:a;
          const lo=Math.max(a,r.start),hi=Math.min(b,r.eind);if(hi>lo)e+=pw[i][1]*(hi-lo)/3600e6}
        dag(this.dagSleutel(r.start)).stroomRun+=e;
      });
    }
    return Object.values(dagen).sort((x,y)=>x.dag<y.dag?-1:1).map(d=>{
      const r=d.runs, lang=r.filter(x=>x.min>=4);
      return {dag:d.dag,starts:r.length,boilerRuns:d.boiler.length,draai:r.reduce((s,x)=>s+x.min,0)+d.boiler.reduce((s,x)=>s+x.min,0),
        gemRun:r.length?r.reduce((s,x)=>s+x.min,0)/r.length:NaN,langste:r.length?Math.max(...r.map(x=>x.min)):NaN,
        opGrens:r.length?r.filter(x=>x.opGrens).length/r.length:NaN,s3max:r.length?Math.max(...r.map(x=>x.s3max)):NaN,
        dtAfg:this.mediaan((lang.length?lang:r).map(x=>x.dtAfg)),dtBron:this.mediaan((lang.length?lang:r).map(x=>x.dtBron)),
        buiten:this.gem(d.buiten),s1min:d.s1.length?Math.min(...d.s1):NaN,s2min:d.s2.length?Math.min(...d.s2):NaN,
        s6max:d.s6.length?Math.max(...d.s6):NaN,s6zak:d.s6zak,
        boilerMin:d.boiler.length?d.boiler.reduce((s,x)=>s+x.min,0)/d.boiler.length:NaN,
        warmte:d.warmte,stroom:d.stroom,stroomRun:d.stroomRun,cop:d.stroomRun>0.05?d.warmte/d.stroomRun:NaN,
        punten:d.buiten.length};
    });
  },

  // Starts per dag uit de stroommeting (als er geen C.M.I.-log is, of als controle).
  perDagStroom(pruns,ha){
    const per={};
    pruns.forEach(r=>{const k=this.dagSleutel(r.start);const d=per[k]||(per[k]={dag:k,starts:0,boiler:0,draai:0,kwh:NaN});
      if(r.boiler)d.boiler++;else d.starts++;d.draai+=r.min});
    const en=ha["sensor.energymeter_warmtepomp_energy"];
    if(en){const pk={};en.forEach(([t,v])=>{const k=this.dagSleutel(t);(pk[k]||(pk[k]=[])).push(v)});
      Object.entries(pk).forEach(([k,l])=>{if(per[k])per[k].kwh=Math.max(...l)-Math.min(...l)})}
    return Object.values(per).sort((x,y)=>x.dag<y.dag?-1:1);
  },

  // Pendelen tegenover de buitentemperatuur: per uur de buitentemperatuur en het aantal starts.
  pendelBuiten(c,runs){
    const uren={};
    c.rij.forEach(r=>{const k=Math.floor(r.t/3600e3);(uren[k]||(uren[k]={b:[],s:0,min:[]})).b.push(r.S[4])});
    runs.filter(r=>!r.boiler).forEach(r=>{const u=uren[Math.floor(r.start/3600e3)];if(u){u.s++;u.min.push(r.min)}});
    const bak={};
    Object.values(uren).forEach(u=>{if(u.b.length<10)return;const g=Math.round(this.gem(u.b));const k=bak[g]||(bak[g]={buiten:g,uren:0,starts:0,min:[]});
      k.uren++;k.starts+=u.s;k.min.push(...u.min)});
    return Object.values(bak).sort((x,y)=>x.buiten-y.buiten).map(k=>({buiten:k.buiten,uren:k.uren,perUur:k.starts/k.uren,gemRun:this.gem(k.min)}));
  },

  // Kamers: gemiddelde per dag, en over een periode (optioneel alleen 's nachts 0-6 uur).
  kamerReeks(ha){
    const uit={};
    Object.entries(ha).forEach(([e,l])=>{const m=/^sensor\.klimaat_(.+)_temperature$/.exec(e);if(m)uit[m[1]]=l});
    return uit;
  },
  // Tijdgewogen gemiddelde (de sensor stuurt alleen bij verandering).
  tijdGem(l,van,tot,nacht){
    let som=0,duur=0;
    for(let i=0;i<l.length;i++){
      const a=Math.max(l[i][0],van),b=Math.min(i+1<l.length?l[i+1][0]:tot,tot);
      if(b<=a)continue;
      if(nacht){ // alleen de stukken tussen 0 en 6 uur
        let t=a;while(t<b){const d=new Date(t),h=d.getHours();const volgend=new Date(d.getFullYear(),d.getMonth(),d.getDate(),h+1).getTime();
          const e=Math.min(volgend,b);if(h<6){som+=l[i][1]*(e-t);duur+=e-t}t=e}
      }else{som+=l[i][1]*(b-a);duur+=b-a}
    }
    return duur>=3600e3?som/duur:NaN;
  },
  // De laatste meting mag niet te oud zijn: een sensor die stil valt, telt niet mee.
  sensorLeeft(l,tot){return l.length>0&&tot-l[l.length-1][0]<12*3600e3},

  /* Inregeladvies. Per graad te warm 25 % minder, per graad te koud 25 % meer, per ronde
     hoogstens 30 %, per groep 0,3 tot 2,5 l/min, het totaal blijft gelijk (de pomp draait
     op zijn maximum). Groepen zonder meting houden hun stand. */
  advies(huidig,gemeten,doel){
    const meet=gemeten.map(Number.isFinite);
    const f=huidig.map((h,i)=>meet[i]?Math.min(1.3,Math.max(0.7,1+0.25*(doel[i]-gemeten[i]))):1);
    const totaal=huidig.reduce((s,x)=>s+x,0);
    let w=huidig.map((h,i)=>h*f[i]);
    for(let ronde=0;ronde<20;ronde++){
      w=w.map((x,i)=>meet[i]?Math.min(2.5,Math.max(0.3,x)):x);
      const som=w.reduce((s,x)=>s+x,0);
      if(Math.abs(som-totaal)<0.005)break;
      // vast: geen meting, of al tegen de grens in de richting waarin we schalen
      const vast=w.map((x,i)=>!meet[i]||(som>totaal&&x<=0.3+1e-9)||(som<totaal&&x>=2.5-1e-9));
      const vrij=w.reduce((s,x,i)=>s+(vast[i]?0:x),0);
      if(vrij<=0)break;
      const k=(totaal-(som-vrij))/vrij;
      w=w.map((x,i)=>vast[i]?x:x*k);
    }
    return w.map(x=>Math.round(x*10)/10);
  }
};
if(typeof module!=="undefined")module.exports=AN;
