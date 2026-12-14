// Warmtepomp: eigen pagina in de zijbalk van Home Assistant (fase P1, 0.6.0).
// Eén bestand, geen bouwstap. Leest de toestanden uit hass; de instellingen
// lopen via de gewone opties-flow van de integratie (dezelfde stappen en
// controles als Configureren). In de stijl van de controllerwebsite.

const DOMEIN = "warmtepomp";
const FONT_URL = new URL("./wp-kop.woff", import.meta.url).href;

// Per stand: wat er nu gebeurt.
const STANDEN = [
  { sleutel: "stand_kamers", naam: "Kamers", uitleg: {
    uit: "Uit: de integratie stuurt geen kamers naar de controller.",
    meekijken: "Meekijken: alleen tonen; de woning regelt op de woonkamer.",
    regelen: "Regelen: elke kamer regelt zijn eigen klep (met stelmotoren).",
  } },
  { sleutel: "stand_woonkamer", naam: "Woonkamer", uitleg: {
    uit: "Uit: Home Assistant stuurt niets; na een kwartier regelt de UVR op de RAS.",
    meekijken: "Meekijken: alleen tonen wat Home Assistant zou sturen; de UVR regelt op de RAS.",
    regelen: "Regelen: gewenste en gemeten temperatuur gaan naar de UVR.",
  } },
  { sleutel: "stand_meldingen", naam: "Meldingen", uitleg: {
    uit: "Uit: geen meldingen.",
    meekijken: "Meekijken: storingen van de controller alleen in Home Assistant; kamers, vakantie en boiler wel naar telefoon en speakers.",
    regelen: "Regelen: alles naar telefoon, speakers en Home Assistant.",
  } },
  { sleutel: "stand_boiler", naam: "Boiler", uitleg: {
    uit: "Uit: Home Assistant doet niets; de controller laadt met zijn laatste instellingen.",
    meekijken: "Meekijken: Home Assistant rekent het plan en toont het; de controller laadt met zijn laatste instellingen.",
    regelen: "Regelen: elke avond het plan op de controller; de controller laadt.",
  } },
];
// Wie regelt nu echt: groen = Home Assistant, oranje = controller, rood = de warmtepomp zelf.
const WIE_KLEUR = { home_assistant: "ok", controller: "let", warmtepomp: "fout" };
const WIE_WOONKAMER = { home_assistant: "Home Assistant regelt", warmtepomp: "Warmtepomp regelt (RAS)" };
const WIE_BOILER = { home_assistant: "Home Assistant regelt", controller: "Controller regelt", warmtepomp: "Warmtepomp regelt (tijdprogramma)" };
const STAND_NAAM = { uit: "Uit", meekijken: "Meekijken", regelen: "Regelen" };
const MODUS_NAAM = { heat: "Verwarmen", cool: "Koelen", auto: "Automatisch", off: "Uit", heat_cool: "Verwarmen en koelen" };

const DELEN = [
  { kop: "Algemeen", waarden: ["controller", "aanwezigheid"] },
  { kop: "Kamers", waarden: ["groep_1", "groep_2", "groep_3", "groep_4", "groep_5", "groep_6"] },
  { kop: "Meldingen", waarden: ["meldingen", "telefoon", "speakers"] },
  { kop: "Boiler en energie", waarden: ["energie", "boiler", "boiler_controller"] },
];

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function getal(v, cijfers = 1) {
  const n = typeof v === "number" ? v : parseFloat(v);
  if (!Number.isFinite(n)) return null;
  return n.toLocaleString("nl-NL", { minimumFractionDigits: cijfers, maximumFractionDigits: cijfers });
}

function duur(seconden) {
  const s = Number(seconden);
  if (!Number.isFinite(s)) return null;
  const d = Math.floor(s / 86400), u = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
  if (d > 0) return `${d} d ${u} u`;
  if (u > 0) return `${u} u ${m} min`;
  return `${m} min`;
}

function geleden(iso) {
  const t = Date.parse(iso);
  if (!Number.isFinite(t)) return "";
  const min = Math.round((Date.now() - t) / 60000);
  if (min < 1) return "zojuist";
  if (min < 60) return `${min} min geleden`;
  const u = Math.round(min / 60);
  if (u < 24) return `${u} uur geleden`;
  const d = Math.round(u / 24);
  return d === 1 ? "gisteren" : `${d} dagen geleden`;
}

// Een kleine markdown-lezer voor de uitleg in de instellingen: alinea's,
// lijstjes, tabellen, vet, schuin, code en links.
function inline(tekst) {
  return esc(tekst)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>")
    .replace(/(^|[\s(])_([^_\s][^_]*)_/g, "$1<i>$2</i>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
}

function md(tekst) {
  if (!tekst) return "";
  const regels = String(tekst).replace(/\r/g, "").split("\n");
  const uit = [];
  let i = 0;
  while (i < regels.length) {
    const r = regels[i];
    if (!r.trim()) { i++; continue; }
    if (/^\s*\|/.test(r)) {
      const rijen = [];
      while (i < regels.length && /^\s*\|/.test(regels[i])) { rijen.push(regels[i]); i++; }
      const cellen = (x) => x.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const kop = cellen(rijen[0]);
      const rest = rijen.slice(1).filter((x) => !/^\s*\|?\s*:?-{2,}/.test(x));
      uit.push(`<table><thead><tr>${kop.map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>${rest
        .map((x) => `<tr>${cellen(x).map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
      continue;
    }
    if (/^\s*([-*]|\d+\.)\s+/.test(r)) {
      const genummerd = /^\s*\d+\./.test(r);
      const items = [];
      while (i < regels.length && /^\s*([-*]|\d+\.)\s+/.test(regels[i])) {
        items.push(regels[i].replace(/^\s*([-*]|\d+\.)\s+/, "")); i++;
      }
      const tag = genummerd ? "ol" : "ul";
      uit.push(`<${tag}>${items.map((x) => `<li>${inline(x)}</li>`).join("")}</${tag}>`);
      continue;
    }
    const alinea = [];
    while (i < regels.length && regels[i].trim() && !/^\s*(\||[-*]\s|\d+\.\s)/.test(regels[i])) { alinea.push(regels[i]); i++; }
    uit.push(`<p>${alinea.map(inline).join("<br>")}</p>`);
  }
  return uit.join("");
}

function laadFont() {
  if (document.getElementById("warmtepomp-kop-font")) return;
  const s = document.createElement("style");
  s.id = "warmtepomp-kop-font";
  s.textContent = `@font-face{font-family:"WP Kop";src:url(${FONT_URL}) format("woff");font-weight:500 800;font-style:normal;font-display:swap}`;
  document.head.appendChild(s);
}

const STIJL = `
:host{
  --paper:#070B16;--panel:#0C1324;--ink:#EAF0FB;--sub:#8E9BB8;--line:rgba(140,165,255,.17);
  --cy:#27D7F2;--bl:#4F8CFF;--vi:#8E7BFF;
  --aanvoer:#FF4D6D;--retour:#4F8CFF;--bron:#1FE0B0;--lauw:#FFA94D;--let:#FFB224;--letbg:rgba(255,178,36,.09);--ok:#3EE08F;--fout:#FF4D6D;
  --kop:"WP Kop","Bahnschrift","DIN Condensed","Roboto Condensed","Arial Narrow",sans-serif;
  --tekst:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  --r:14px;--grad:linear-gradient(90deg,var(--cy),var(--bl) 55%,var(--vi));
  display:block;height:100%;overflow-y:auto;color:var(--ink);font:15px/1.55 var(--tekst);
  background:
    radial-gradient(900px 480px at 8% -8%,rgba(39,215,242,.11),transparent 62%),
    radial-gradient(820px 520px at 102% 2%,rgba(142,123,255,.12),transparent 60%),
    linear-gradient(rgba(140,165,255,.035) 1px,transparent 1px) 0 0/44px 44px,
    linear-gradient(90deg,rgba(140,165,255,.035) 1px,transparent 1px) 0 0/44px 44px,
    var(--paper);
  -webkit-font-smoothing:antialiased;
}
*{box-sizing:border-box}
[hidden]{display:none!important}
button,input,select,textarea{font:inherit;color:inherit}
a{color:var(--cy)}
:focus-visible{outline:2px solid var(--cy);outline-offset:2px}
.num{font-variant-numeric:tabular-nums}

.kopbalk{max-width:1160px;margin:0 auto;padding:16px 18px 12px;display:flex;flex-wrap:wrap;gap:8px 24px;align-items:center;justify-content:space-between}
.links{display:flex;align-items:center;gap:12px}
.menuknop{display:none;appearance:none;border:1px solid var(--line);background:rgba(140,165,255,.06);border-radius:10px;width:40px;height:40px;cursor:pointer;padding:0}
.menuknop svg{width:22px;height:22px;fill:var(--ink);display:block;margin:auto}
:host([narrow]) .menuknop{display:block}
.merk{font-family:var(--kop);font-stretch:75%;font-weight:700;font-size:28px;letter-spacing:.07em;line-height:1;text-transform:uppercase}
.merk b{font-weight:700;background:var(--grad);-webkit-background-clip:text;background-clip:text;color:transparent}
.merk small{font-family:var(--tekst);font-weight:400;font-size:13px;color:var(--sub);margin-left:12px;letter-spacing:0;text-transform:none}
.lampjes{display:flex;gap:8px;font-size:13px;flex-wrap:wrap}
.lampje{display:inline-flex;align-items:center;gap:8px;padding:4px 11px;border:1px solid var(--line);border-radius:999px;background:rgba(140,165,255,.05)}
.stip{width:8px;height:8px;border-radius:50%;background:#5C6885;flex:none;display:inline-block}
.stip.ok{background:var(--ok);box-shadow:0 0 0 3px rgba(62,224,143,.14),0 0 10px rgba(62,224,143,.75)}
.stip.fout{background:var(--fout);box-shadow:0 0 0 3px rgba(255,77,109,.16),0 0 10px rgba(255,77,109,.8)}
.stip.let{background:var(--let);box-shadow:0 0 0 3px rgba(255,178,36,.14),0 0 10px rgba(255,178,36,.7)}

nav{position:sticky;top:0;z-index:5;background:rgba(7,11,22,.84);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
nav .rij{max-width:1160px;margin:0 auto;padding:0 10px;display:flex;overflow-x:auto;scrollbar-width:none}
nav button{appearance:none;border:0;cursor:pointer;display:block;padding:13px 12px 12px;color:var(--sub);white-space:nowrap;font-weight:700;font-size:12.5px;letter-spacing:.09em;text-transform:uppercase;background:var(--grad) bottom/0 2px no-repeat}
nav button:hover{color:var(--ink)}
nav button[aria-current=page]{color:var(--ink);background-size:100% 2px}

main{max-width:1160px;margin:0 auto;padding:26px 18px 64px}
h2{font-family:var(--kop);font-weight:700;font-size:22px;line-height:1.2;letter-spacing:.02em;margin:0 0 12px}
h3{font-family:var(--kop);font-weight:700;font-size:18px;letter-spacing:.02em;margin:26px 0 10px;color:var(--sub)}
h3:first-child{margin-top:0}
p{max-width:72ch;margin:0 0 10px}
.zacht{color:var(--sub)}
.klein{font-size:13px}
.vlak,.tabel{background:linear-gradient(180deg,rgba(255,255,255,.05),rgba(255,255,255,.014)),var(--panel);border:1px solid var(--line);border-radius:var(--r)}
.vlak{padding:18px}
.tabel{overflow-x:auto}
.tabel h2{padding:18px 18px 0}

.indeling{display:grid;gap:16px;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);align-items:start}
.kolom{display:grid;gap:16px;min-width:0}
@media (max-width:980px){.indeling{grid-template-columns:minmax(0,1fr)}}

.melding{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;background:var(--letbg);border:1px solid rgba(255,178,36,.45);border-left:5px solid var(--let);padding:13px 16px;border-radius:var(--r)}
.melding b{font-family:var(--kop);font-size:19px;font-weight:700;letter-spacing:.02em}
.melding .ruimte{flex:1;min-width:12em}
.wie{display:flex;gap:10px;align-items:flex-start;margin:0 0 16px;padding:10px 12px;border:1px solid var(--line);border-radius:10px;background:rgba(7,11,22,.45)}
.wie .stip{margin-top:8px}
.wie b{display:block}

.waarden{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:16px 18px}
.waarde{padding-left:11px;border-left:3px solid rgba(140,165,255,.22)}
.waarde.aanvoer{border-color:var(--aanvoer)}.waarde.retour{border-color:var(--retour)}.waarde.bron{border-color:var(--bron)}.waarde.lauw{border-color:var(--lauw)}
.waarde .getal{font-family:var(--kop);font-stretch:85%;font-weight:700;font-size:34px;line-height:1.05;letter-spacing:.01em;white-space:nowrap}
.waarde .getal small{font-size:15px;color:var(--sub);margin-left:4px;font-weight:400}
.waarde .getal.leeg{color:rgba(140,165,255,.3)}
.waarde .getal.modus{font-size:22px;white-space:normal;padding-top:8px;line-height:1.15}
.waarde .wat{font-size:13px;color:var(--sub);margin-top:2px}
.status{display:flex;flex-wrap:wrap;gap:8px 18px;margin-top:16px;padding-top:14px;border-top:1px solid var(--line);font-size:14px}
.status span{display:inline-flex;align-items:center;gap:8px}

.stand{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 14px;align-items:center;padding:12px 0;border-top:1px solid var(--line)}
.stand:first-of-type{border-top:0;padding-top:2px}
.stand b{display:block}
.stand .uitleg{color:var(--sub);font-size:13px}
@media (max-width:520px){.stand{grid-template-columns:minmax(0,1fr)}}
.keuze{display:inline-flex;flex-wrap:wrap;align-items:center;gap:4px;padding:4px;border:1px solid var(--line);border-radius:12px;background:rgba(7,11,22,.6)}
.keuze button{white-space:nowrap;appearance:none;border:0;background:transparent;color:var(--sub);padding:6px 12px;border-radius:8px;cursor:pointer;font-weight:700;font-size:13px}
.keuze button:hover{color:var(--ink)}
.keuze button[aria-pressed=true]{background:var(--grad);color:#06101F}
.keuze button:disabled{cursor:not-allowed;opacity:.5}

.groot{font-family:var(--kop);font-weight:700;font-size:26px;letter-spacing:.02em;line-height:1.15;margin:0 0 6px}
.tekst{color:var(--sub);font-size:14px;margin:0 0 14px;max-width:62ch}
.knoppen{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.knop{appearance:none;border:1px solid var(--ink);background:var(--ink);color:#070B16;border-radius:10px;padding:8px 16px;cursor:pointer;font-weight:700;font-size:14px;transition:box-shadow .12s,border-color .12s}
.knop:hover:not(:disabled){box-shadow:0 0 0 3px rgba(39,215,242,.22)}
.knop.licht{background:rgba(140,165,255,.06);color:var(--ink);border-color:var(--line)}
.knop.licht:hover:not(:disabled){border-color:var(--cy)}
.knop.zeker{background:var(--let);border-color:var(--let);color:#1a1205}
.knop:disabled{opacity:.4;cursor:not-allowed}
a.knop{display:inline-block;text-decoration:none}

table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;vertical-align:middle;padding:10px 14px;border-top:1px solid var(--line);white-space:nowrap}
th{font-weight:700;color:var(--sub);border-top:0;font-size:13px}
td.r,th.r{text-align:right}
tbody tr[data-actie]{cursor:pointer}
tbody tr[data-actie]:hover td{background:rgba(140,165,255,.05)}
.kamer small{display:block;font-weight:400;color:var(--sub);font-size:12px}
@media (max-width:560px){th,td{padding:9px 7px}th:first-child,td:first-child{padding-left:14px;white-space:normal}td.r,th.r{padding-left:4px}}
.open{color:var(--ok);font-weight:700}
.dicht{color:var(--sub);font-weight:700}

.lijst{list-style:none;margin:0;padding:0}
.lijst li{display:flex;gap:11px;align-items:baseline;padding:9px 0;border-top:1px solid var(--line)}
.lijst li:first-child{border-top:0;padding-top:0}
.lijst .naam{font-weight:700;min-width:8.5em}
.lijst .uitleg{color:var(--sub);font-size:14px}

/* instellingen */
.delen{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(240px,1fr))}
.deel{appearance:none;text-align:left;cursor:pointer;padding:14px 16px;border:1px solid var(--line);border-radius:12px;background:linear-gradient(180deg,rgba(255,255,255,.05),rgba(255,255,255,.014)),var(--panel);color:var(--ink);font-weight:700;transition:border-color .12s}
.deel:hover{border-color:var(--cy)}
.deel small{display:block;font-weight:400;color:var(--sub);font-size:13px;margin-top:2px}
.terug{appearance:none;border:0;background:none;color:var(--cy);cursor:pointer;padding:0;font-weight:700;font-size:14px;margin:0 0 14px}
.beschrijving{color:var(--sub);font-size:14.5px;margin:0 0 16px;max-width:76ch}
.beschrijving table{width:auto;margin:6px 0 12px;font-size:13.5px}
.beschrijving th,.beschrijving td{white-space:normal;padding:6px 12px}
.beschrijving ul,.beschrijving ol{margin:4px 0 10px;padding-left:20px}
code{font-size:.92em;background:rgba(140,165,255,.1);border-radius:5px;padding:1px 5px}
.veld{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 16px;align-items:center;padding:12px 0;border-top:1px solid var(--line)}
.veld:first-child{border-top:0;padding-top:0}
.veld.breed{grid-template-columns:minmax(0,1fr)}
.veld label.naam{font-weight:700}
.veld .uitleg{grid-column:1/-1;color:var(--sub);font-size:13px;margin-top:-2px}
.veld .uitleg p{margin:0 0 4px}
.veld .fout{grid-column:1/-1;color:var(--fout);font-size:13px;font-weight:700}
.veld.heeftfout input,.veld.heeftfout select{border-color:var(--fout)}
@media (max-width:620px){.veld{grid-template-columns:minmax(0,1fr)}}
.invoer{display:flex;align-items:center;gap:6px;flex-wrap:wrap;min-width:0}
.invoer input,.invoer select,.invoer textarea{padding:7px 10px;border:1px solid var(--line);border-radius:9px;background:rgba(7,11,22,.85)}
.invoer input[type=number]{width:7.5em;text-align:right}
.invoer input[type=time]{width:7.5em;color-scheme:dark}
.invoer input[type=text],.invoer textarea{width:min(30em,100%)}
.invoer select{max-width:min(30em,100%);background:rgba(7,11,22,.95)}
.invoer input:focus,.invoer select:focus,.invoer textarea:focus{border-color:var(--cy);outline:0;box-shadow:0 0 0 3px rgba(39,215,242,.18)}
.invoer .eenheid{color:var(--sub);font-size:13px;min-width:2.4em}
.invoer .zoekje{flex:0 0 9.5em;width:9.5em}
.veld.breed .invoer select{flex:1 1 16em;max-width:36em}
.vinkjes{display:flex;flex-wrap:wrap;gap:6px 8px}
.vink{display:inline-flex;align-items:center;gap:6px;padding:5px 11px;border:1px solid var(--line);border-radius:9px;cursor:pointer;font-size:14px}
.vink input{accent-color:var(--cy);width:16px;height:16px;margin:0}
.vink:has(input:checked){border-color:var(--cy);background:rgba(39,215,242,.08)}
.chips{display:flex;flex-wrap:wrap;gap:6px;width:100%}
.chip{display:inline-flex;align-items:center;gap:6px;padding:4px 6px 4px 11px;border:1px solid var(--cy);border-radius:999px;background:rgba(39,215,242,.08);font-size:13.5px}
.chip button{appearance:none;border:0;background:rgba(140,165,255,.15);color:var(--ink);border-radius:50%;width:20px;height:20px;line-height:20px;padding:0;cursor:pointer;font-weight:700}
.schakel{position:relative;display:inline-block;width:46px;height:26px;cursor:pointer}
.schakel input{position:absolute;opacity:0;width:100%;height:100%;margin:0;cursor:pointer}
.schakel span{position:absolute;inset:0;border-radius:999px;background:rgba(140,165,255,.16);border:1px solid var(--line);transition:background .15s}
.schakel span::after{content:"";position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:var(--sub);transition:transform .15s,background .15s}
.schakel input:checked+span{background:rgba(39,215,242,.3);border-color:var(--cy)}
.schakel input:checked+span::after{transform:translateX(20px);background:var(--cy)}
.schakel input:focus-visible+span{outline:2px solid var(--cy);outline-offset:2px}
.opslaanbalk{position:sticky;bottom:0;z-index:4;display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center;margin-top:16px;padding:13px 18px;background:rgba(12,19,36,.94);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);border:1px solid var(--line);border-radius:var(--r)}
.opslaanbalk span{flex:1;min-width:12em;font-size:14px}
.basisfout{background:rgba(255,77,109,.08);border:1px solid rgba(255,77,109,.5);border-left:5px solid var(--fout);border-radius:var(--r);padding:12px 16px;margin:0 0 16px}
.goed{background:rgba(62,224,143,.08);border:1px solid rgba(62,224,143,.45);border-left:5px solid var(--ok);border-radius:var(--r);padding:12px 16px;margin:0 0 16px}
.laden{color:var(--sub);padding:30px 0}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
`;

class WarmtepompPaneel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._tab = "overzicht";
    this._data = null;
    this._t = {};
    this._flow = null;        // de lopende opties-flow
    this._delen = null;       // de onderdelen uit de eerste stap van de flow
    this._invoer = {};
    this._fouten = {};
    this._bericht = null;     // {soort: "goed"|"fout", tekst}
    this._bezig = false;
    this._zeker = null;       // knop die nog een keer getikt moet worden
    this._gekozen = {};       // net gekozen standen, tot hass ze laat zien
    this._handtekening = "";
    this._volgende = 0;
    this.shadowRoot.addEventListener("click", (e) => this._klik(e));
    this.shadowRoot.addEventListener("input", (e) => this._wijzig(e));
    this.shadowRoot.addEventListener("change", (e) => this._wijzig(e));
    this.shadowRoot.addEventListener("submit", (e) => { e.preventDefault(); this._opslaan(); });
  }

  set hass(hass) {
    const eerste = !this._hass;
    this._hass = hass;
    if (eerste) this._start();
    else if (this._tab === "overzicht") this._planVerversen();
    else this._meldingenVerversen();
  }

  get hass() { return this._hass; }

  set narrow(n) {
    this.toggleAttribute("narrow", !!n);
  }

  set panel(p) {
    this._paneel = p;
    if (this._hass) this._tekenKop();
  }

  connectedCallback() {
    // Eigenschappen die gezet zijn voordat het element bekend was, alsnog via de setters.
    for (const naam of ["panel", "narrow", "hass"]) {
      if (Object.prototype.hasOwnProperty.call(this, naam)) {
        const waarde = this[naam];
        delete this[naam];
        this[naam] = waarde;
      }
    }
  }

  disconnectedCallback() {
    this._flowWeg();
  }

  async _start() {
    laadFont();
    this._kopHtml = "";
    this.shadowRoot.innerHTML = `<style>${STIJL}</style><div id="kop"></div><nav><div class="rij" id="tabs"></div></nav><main id="inhoud"><div class="laden">Laden…</div></main>`;
    this._tekenKop();
    await Promise.all([this._laadOverzicht(), this._laadVertalingen()]);
    this._teken();
  }

  async _laadOverzicht() {
    try {
      this._data = await this._hass.callWS({ type: `${DOMEIN}/overzicht` });
    } catch (e) {
      this._data = { entry_id: null, fout: this._foutTekst(e) };
    }
    if (!this._data.entry_id) {
      clearTimeout(this._opnieuw);
      this._opnieuw = setTimeout(async () => { await this._laadOverzicht(); this._teken(); }, 5000);
    }
  }

  async _laadVertalingen() {
    const taal = this._hass.language || "nl";
    for (const categorie of ["options", "selector"]) {
      try {
        const r = await this._hass.callWS({ type: "frontend/get_translations", language: taal, category: categorie, integration: [DOMEIN] });
        Object.assign(this._t, r.resources || {});
      } catch (e) { /* zonder vertaling: dan de sleutels */ }
    }
  }

  _tr(sleutel) {
    return this._t[`component.${DOMEIN}.${sleutel}`] || "";
  }

  // ---------------------------------------------------------------- hulp
  _st(id) { return id ? this._hass.states[id] : undefined; }

  _num(id) {
    const s = this._st(id);
    if (!s) return null;
    const n = parseFloat(s.state);
    return Number.isFinite(n) ? n : null;
  }

  _c(domein, eind) {
    return (this._data?.controller || []).find((e) => e.startsWith(`${domein}.`) && e.endsWith(eind));
  }

  _e(sleutel) { return this._data?.eigen?.[sleutel]; }

  _aan(id) { return this._st(id)?.state === "on"; }

  _bekend(id) {
    const s = this._st(id);
    return s && s.state !== "unavailable" && s.state !== "unknown";
  }

  _staat(stateObj, waarde) {
    if (!stateObj) return waarde;
    if (typeof this._hass.formatEntityState === "function") {
      try { return this._hass.formatEntityState(stateObj, waarde); } catch (e) { /* oudere HA */ }
    }
    return waarde;
  }

  _foutTekst(e) {
    if (!e) return "Onbekende fout";
    const body = e.body || e.error;
    if (body && typeof body === "object" && body.message) return body.message;
    if (typeof body === "string") {
      try { const j = JSON.parse(body); if (j.message) return j.message; } catch (x) { /* geen JSON */ }
      return body;
    }
    return e.message || String(e);
  }

  // ---------------------------------------------------------------- tekenen
  _planVerversen() {
    if (this._gepland) return;
    const wacht = Math.max(0, this._volgende - Date.now());
    this._gepland = setTimeout(() => {
      this._gepland = null;
      this._volgende = Date.now() + 1000;
      const h = this._handtekeningNu();
      if (h !== this._handtekening) this._tekenOverzicht();
      this._tekenKop();
    }, wacht);
  }

  _handtekeningNu() {
    if (!this._data) return "";
    const ids = [...Object.values(this._data.eigen || {}), ...(this._data.controller || [])];
    for (const k of this._data.kamers || []) ids.push(k.temp, k.vocht);
    return ids.map((id) => { const s = this._st(id); return s ? s.last_updated : "-"; }).join("|") + (this._zeker ? this._zeker.eid : "");
  }

  _teken() {
    this._tekenKop();
    this._tekenTabs();
    if (this._tab === "overzicht") this._tekenOverzicht();
    else this._tekenInstellingen();
  }

  _tekenKop() {
    const kop = this.shadowRoot.getElementById("kop");
    if (!kop) return;
    const versie = this._paneel?.config?.versie;
    const lamp = (naam, id) => {
      if (!id) return "";
      const s = this._st(id);
      const klasse = !s || s.state === "unavailable" ? "fout" : s.state === "on" ? "ok" : "fout";
      return `<span class="lampje"><span class="stip ${klasse}"></span>${esc(naam)}</span>`;
    };
    const uptime = this._c("sensor", "_uptime");
    const controller = uptime ? `<span class="lampje"><span class="stip ${this._bekend(uptime) ? "ok" : "fout"}"></span>Controller</span>` : "";
    const html = `<div class="kopbalk">
      <div class="links">
        <button class="menuknop" data-actie="menu" aria-label="Menu"><svg viewBox="0 0 24 24"><path d="M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z"/></svg></button>
        <div class="merk"><b>Warmtepomp</b>${versie ? `<small>integratie ${esc(versie)}</small>` : ""}</div>
      </div>
      <div class="lampjes">${controller}${lamp("C.M.I.", this._c("binary_sensor", "_c_m_i_bereikbaar"))}${lamp("P1-meter", this._c("binary_sensor", "_p1_meter_bereikbaar"))}</div>
    </div>`;
    if (this._kopHtml !== html) { this._kopHtml = html; kop.innerHTML = html; }
  }

  _tekenTabs() {
    const tabs = this.shadowRoot.getElementById("tabs");
    const t = (id, naam) => `<button data-actie="tab" data-tab="${id}" ${this._tab === id ? 'aria-current="page"' : ""}>${naam}</button>`;
    tabs.innerHTML = t("overzicht", "Overzicht") + t("instellingen", "Instellingen");
  }

  _waarde(naam, waarde, eenheid, klasse = "", cijfers = 1) {
    const g = getal(waarde, cijfers);
    return `<div class="waarde ${klasse}"><div class="getal num${g === null ? " leeg" : ""}">${g === null ? "–" : g}${g === null ? "" : `<small>${eenheid}</small>`}</div><div class="wat">${esc(naam)}</div></div>`;
  }

  _tekenOverzicht() {
    const main = this.shadowRoot.getElementById("inhoud");
    if (!this._data) return;
    this._handtekening = this._handtekeningNu();
    if (!this._data.entry_id) {
      main.innerHTML = `<div class="vlak"><h2>Nog even geduld</h2><p class="zacht">De integratie Warmtepomp is (nog) niet gestart${this._data.fout ? `: ${esc(this._data.fout)}` : ""}. De pagina probeert het over een paar seconden opnieuw.</p></div>`;
      return;
    }
    main.innerHTML = `<div class="indeling">
      <div class="kolom">${this._melding()}${this._nu()}${this._woonkamer()}${this._kamers()}</div>
      <div class="kolom">${this._standen()}${this._boiler()}${this._controller()}</div>
    </div>`;
  }

  _melding() {
    const id = this._c("sensor", "_melding");
    const s = this._st(id);
    if (!s || !s.state || ["Geen", "geen", "unknown", "unavailable", ""].includes(s.state)) return "";
    const knop = this._c("button", "_melding_bevestigen") || this._e("bevestigen");
    return `<div class="melding"><span class="stip let"></span><div class="ruimte"><b>${esc(s.state)}</b><div class="zacht klein">Melding van de controller, ${esc(geleden(s.last_changed))}</div></div>${knop ? `<button class="knop licht" data-actie="knop" data-eid="${esc(knop)}">Bevestigen</button>` : ""}</div>`;
  }

  _nu() {
    const comp = this._c("binary_sensor", "_compressor_uvr");
    const geladen = this._c("binary_sensor", "_boiler_wordt_geladen");
    const ras = this._st(this._c("sensor", "_ras_stand"));
    const compTekst = !this._bekend(comp) ? "onbekend" : this._aan(comp) ? (this._aan(geladen) ? "aan, laadt de boiler" : "aan, verwarmt") : "uit";
    return `<div class="vlak"><h2>Nu</h2>
      <div class="waarden">
        ${this._waarde("Buiten (S5)", this._num(this._c("sensor", "_buiten_s5")), "°C")}
        ${this._waarde("Aanvoer (S4)", this._num(this._c("sensor", "_aanvoer_s4")), "°C", "aanvoer")}
        ${this._waarde("Retour (S3)", this._num(this._c("sensor", "_retour_s3")), "°C", "retour")}
        ${this._waarde("Boiler (S6)", this._num(this._c("sensor", "_boiler_s6")), "°C", "lauw")}
        ${this._waarde("Van de bron (S2)", this._num(this._c("sensor", "_van_de_bron_s2")), "°C", "bron")}
        ${this._waarde("Naar de bron (S1)", this._num(this._c("sensor", "_naar_de_bron_s1")), "°C", "bron")}
      </div>
      <div class="status">
        <span><span class="stip ${this._aan(comp) ? "ok" : ""}"></span>Compressor ${esc(compTekst)}</span>
        ${ras ? `<span class="zacht">Stand van de RAS: <b style="color:var(--ink)">${esc(ras.state)}</b></span>` : ""}
      </div>
    </div>`;
  }

  _woonkamer() {
    const nr = this._data.woonkamer_groep || 5;
    const kamer = (this._data.kamers || []).find((k) => k.nr === nr) || {};
    const th = this._st(kamer.thermostaat);
    const gemeten = th?.attributes?.current_temperature ?? this._num(kamer.temp);
    const doelNu = this._num(kamer.doel);
    const naarUvr = this._num(this._e("naar_de_uvr"));
    let modus = th ? (MODUS_NAAM[th.state] || this._staat(th, th.state)) : "–";
    if (th?.attributes?.preset_mode === "vakantie") modus = "Vakantie";
    return `<div class="vlak"><h2>${esc(kamer.naam || "Woonkamer")}</h2>
      ${this._wie("woonkamer_wie_regelt", WIE_WOONKAMER)}
      <div class="waarden">
        ${this._waarde("Gemeten", gemeten, "°C")}
        ${this._waarde("Doel nu", doelNu, "°C")}
        ${this._waarde("Naar de UVR", naarUvr, "°C")}
        <div class="waarde"><div class="getal modus">${esc(modus)}</div><div class="wat">Thermostaat${th?.attributes?.temperature != null ? `, ingesteld ${esc(getal(th.attributes.temperature))} °C` : ""}</div></div>
      </div>
      ${kamer.thermostaat || kamer.schema ? `<div class="knoppen">${kamer.thermostaat ? `<button class="knop licht" data-actie="info" data-eid="${esc(kamer.thermostaat)}">Thermostaat</button>` : ""}${kamer.schema ? `<button class="knop licht" data-actie="schema" data-eid="${esc(kamer.schema)}">Weekschema</button>` : ""}</div>` : ""}
    </div>`;
  }

  // Wie regelt nu echt, met een lampje en de uitleg van de integratie.
  _wie(sleutel, namen) {
    const s = this._st(this._e(sleutel));
    if (!s) return "";
    const weg = s.state === "unavailable" || s.state === "unknown";
    const naam = weg ? "Onbekend" : namen[s.state] || this._staat(s, s.state);
    const uitleg = !weg && s.attributes?.uitleg ? `<div class="zacht klein">${esc(s.attributes.uitleg)}</div>` : "";
    return `<div class="wie" data-wie="${esc(sleutel)}"><span class="stip ${weg ? "fout" : WIE_KLEUR[s.state] || "fout"}"></span><div><b>${esc(naam)}</b>${uitleg}</div></div>`;
  }

  _klep(nr) {
    const id = (this._data.controller || []).find((e) => e.startsWith("switch.") && e.includes(`_verdeler_groep_${nr}_`) && e.endsWith("_open"));
    const s = this._st(id);
    if (!s || s.state === "unavailable") return `<span class="zacht">–</span>`;
    return s.state === "on" ? `<span class="open">open</span>` : `<span class="dicht">dicht</span>`;
  }

  _kamers() {
    const rijen = (this._data.kamers || []).map((k) => {
      const th = this._st(k.thermostaat);
      const nu = th?.attributes?.current_temperature ?? this._num(k.temp);
      const doel = this._num(k.doel) ?? th?.attributes?.temperature;
      const vocht = this._num(k.vocht);
      const attr = k.thermostaat ? `data-actie="info" data-eid="${esc(k.thermostaat)}"` : "";
      return `<tr ${attr}><td class="kamer"><b>${esc(k.naam)}</b>${k.regelen ? "" : "<small>geen regeling</small>"}</td>
        <td class="r num">${getal(nu) === null ? "–" : `${getal(nu)} °C`}</td>
        <td class="r num">${getal(doel) === null ? "–" : `${getal(doel)} °C`}</td>
        <td class="r num">${getal(vocht, 0) === null ? "–" : `${getal(vocht, 0)} %`}</td>
        <td>${this._klep(k.nr)}</td></tr>`;
    }).join("");
    return `<div class="tabel"><h2>Kamers</h2><table><thead><tr><th>Kamer</th><th class="r">Nu</th><th class="r">Doel</th><th class="r">Vocht</th><th>Klep</th></tr></thead><tbody>${rijen}</tbody></table></div>`;
  }

  _standen() {
    const rijen = STANDEN.map((d) => {
      const id = this._e(d.sleutel);
      const s = this._st(id);
      if (!id) return "";
      const huidig = this._gekozen[id] && Date.now() < this._gekozen[id].tot ? this._gekozen[id].optie : s?.state;
      const opties = s?.attributes?.options || ["uit", "meekijken", "regelen"];
      const knoppen = opties.map((o) => `<button data-actie="stand" data-eid="${esc(id)}" data-optie="${esc(o)}" aria-pressed="${huidig === o}" ${!s || s.state === "unavailable" ? "disabled" : ""}>${esc(STAND_NAAM[o] || this._staat(s, o))}</button>`).join("");
      const uitleg = d.uitleg[huidig] || (s?.state === "unavailable" ? "Niet beschikbaar." : "");
      return `<div class="stand"><div><b>${d.naam}</b><span class="uitleg">${esc(uitleg)}</span></div><div class="keuze" role="group" aria-label="${d.naam}">${knoppen}</div></div>`;
    }).join("");
    return `<div class="vlak"><h2>Standen</h2>${rijen}</div>`;
  }

  _knop(eid, tekst, zeker = false) {
    if (!eid) return "";
    const wacht = this._zeker && this._zeker.eid === eid && Date.now() < this._zeker.tot;
    return `<button class="knop ${wacht ? "zeker" : "licht"}" data-actie="knop" data-eid="${esc(eid)}" ${zeker ? 'data-zeker="1"' : ""} ${this._bekend(eid) || this._st(eid)?.state === "unknown" ? "" : "disabled"}>${wacht ? "Nog een keer tikken" : esc(tekst)}</button>`;
  }

  _boiler() {
    const planId = this._e("boiler_plan");
    const plan = this._st(planId);
    const a = plan?.attributes || {};
    const geladen = this._c("binary_sensor", "_boiler_wordt_geladen");
    const reden = this._st(this._c("sensor", "_boiler_laden_reden"));
    const lv = this._num(this._c("sensor", "_laadvermogen_boiler_gemeten"));
    const leer = this._st(this._e("boiler_leerpunten"));
    const status = this._aan(geladen)
      ? `<div class="status" style="margin-top:0;padding-top:0;border:0;margin-bottom:12px"><span><span class="stip ok"></span>Laadt nu${reden && reden.state && reden.state !== "geen" ? `: ${esc(reden.state)}` : ""}</span></div>` : "";
    return `<div class="vlak"><h2>Boiler</h2>
      ${this._wie("boiler_wie_regelt", WIE_BOILER)}
      ${status}
      <div class="groot">${esc(plan ? plan.state : "Nog geen plan")}</div>
      ${a.tekst ? `<p class="tekst">${esc(a.tekst)}</p>` : ""}
      <div class="waarden">
        ${this._waarde("Boiler (S6)", this._num(this._c("sensor", "_boiler_s6")), "°C", "lauw")}
        ${this._waarde("Laadvermogen", lv === null ? null : lv / 1000, "kW")}
        ${this._waarde("Minuten per graad", a.minuten_per_graad, "min")}
      </div>
      <p class="zacht klein" style="margin:14px 0 0">${leer && leer.state !== "unknown" ? `Leerpunten: ${esc(leer.state)}${leer.state === "0" ? " (niets misgegaan)" : ""}.` : ""}${a.weekend ? ` Weekend: ${esc(a.weekend)}` : ""}</p>
      <div class="knoppen">${this._knop(this._c("button", "_boiler_een_keer_laden"), "Boiler één keer laden", true)}${planId ? `<button class="knop licht" data-actie="info" data-eid="${esc(planId)}">Plan in detail</button>` : ""}</div>
    </div>`;
  }

  _meldingen() {
    const laatste = this._st(this._e("laatste_melding"));
    const leeg = !laatste || ["unknown", "unavailable", ""].includes(laatste.state);
    return `<div class="vlak"><h2>Laatste melding</h2>
      <div class="groot" style="font-size:21px">${leeg ? "Nog geen melding" : esc(laatste.state)}</div>
      ${leeg ? "" : `<p class="zacht klein" style="margin:0">${esc(geleden(laatste.last_changed))}</p>`}
      <div class="knoppen">${this._knop(this._e("testmelding"), "Testmelding")}${this._knop(this._e("bevestigen"), "Bevestigen")}</div>
    </div>`;
  }

  _meldingenVerversen() {
    const blok = this.shadowRoot.getElementById("meldingenblok");
    if (!blok) return;
    const html = this._meldingen();
    if (blok._html !== html) { blok._html = html; blok.innerHTML = html; }
  }

  _knoppenVerversen() {
    if (this._tab === "overzicht") this._tekenOverzicht();
    else this._meldingenVerversen();
  }

  // De tekst van de controller (kamerregeling) in gewone woorden: waar regelt hij op?
  _regeltOp(s) {
    if (!s || s.state === "unavailable" || s.state === "unknown") return ["onbekend", "fout"];
    const t = s.state;
    if (t.startsWith("Per kamer gekozen, maar")) return ["woning (terugval: geen kamergegevens)", "let"];
    if (t.startsWith("Per kamer, alleen tonen")) return ["woning (per kamer alleen tonen)", "ok"];
    if (t.startsWith("Per kamer")) {
      const volgt = t.match(/UVR volgt ([^,]+)/);
      const extra = t.match(/(\d+) extra open/);
      return [`kamer (grootste vraag${volgt ? `: ${volgt[1]}` : ""})${extra ? `, ${extra[1]} extra open` : ""}`, "ok"];
    }
    if (t.startsWith("Woonkamer")) return ["woning", "ok"];
    return [t, "let"];
  }

  _controller() {
    const rij = (naam, waarde, klasse = "") => `<li>${klasse !== null ? `<span class="stip ${klasse}"></span>` : ""}<span class="naam">${esc(naam)}</span><span class="uitleg">${esc(waarde)}</span></li>`;
    const bereik = (id) => (!this._st(id) ? null : this._aan(id) ? ["Bereikbaar", "ok"] : ["Niet bereikbaar", "fout"]);
    const cmi = bereik(this._c("binary_sensor", "_c_m_i_bereikbaar"));
    const p1 = bereik(this._c("binary_sensor", "_p1_meter_bereikbaar"));
    const up = this._st(this._c("sensor", "_uptime"));
    const wifi = this._num(this._c("sensor", "_wifi_signaal"));
    const regeling = this._st(this._c("sensor", "_kamerregeling"));
    const verdeler = this._st(this._c("sensor", "_verdeler"));
    const filters = [1, 2].filter((n) => this._aan(this._c("binary_sensor", `_filter_${n}_schoonmaken`)));
    const onderhoud = this._aan(this._c("binary_sensor", "_onderhoud_bezig"));
    const regels = [
      cmi ? rij("C.M.I.", cmi[0], cmi[1]) : "",
      p1 ? rij("P1-meter", p1[0], p1[1]) : "",
      up ? rij("Draait", up.state === "unavailable" ? "Niet bereikbaar" : `${duur(up.state) || "–"} sinds de laatste herstart`, up.state === "unavailable" ? "fout" : "ok") : "",
      wifi !== null ? rij("Wifi", `${getal(wifi, 0)} dBm`, wifi > -70 ? "ok" : "let") : "",
      regeling ? rij("Regelt op", ...this._regeltOp(regeling)) : "",
      verdeler ? rij("Verdeler", verdeler.state === "unavailable" ? "Niet bereikbaar" : verdeler.state, verdeler.state === "unavailable" ? "fout" : "ok") : "",
      onderhoud ? rij("Onderhoud", "Er loopt een onderhoudsklus", "let") : "",
      filters.length ? rij("Filter", `Filter ${filters.join(" en ")} schoonmaken`, "let") : "",
    ].join("");
    const url = this._data.controller_url;
    return `<div class="vlak"><h2>Controller</h2>
      ${regels ? `<ul class="lijst">${regels}</ul>` : '<p class="zacht">Geen controller gevonden. Kies hem bij Instellingen, Controller.</p>'}
      ${url ? `<div class="knoppen"><a class="knop licht" href="${esc(url)}" target="_blank" rel="noopener">Controller-website openen</a></div>` : ""}
    </div>`;
  }

  // ---------------------------------------------------------------- instellingen
  async _tekenInstellingen() {
    const main = this.shadowRoot.getElementById("inhoud");
    if (!this._data?.entry_id) { this._tekenOverzicht(); return; }
    if (!this._hass.user?.is_admin) {
      main.innerHTML = `<div class="vlak"><h2>Instellingen</h2><p class="zacht">Alleen een beheerder van Home Assistant kan de instellingen wijzigen.</p></div>`;
      return;
    }
    if (this._flow && this._flow.type === "form" && this._flow.step_id !== "init") { this._tekenFormulier(); return; }
    const bericht = this._bericht ? `<div class="${this._bericht.soort === "goed" ? "goed" : "basisfout"}">${esc(this._bericht.tekst)}</div>` : "";
    if (!this._delen) {
      main.innerHTML = `${bericht}<div class="laden">Instellingen laden…</div>`;
      try {
        await this._flowStart();
      } catch (e) {
        main.innerHTML = `${bericht}<div class="basisfout">De instellingen openen lukt niet: ${esc(this._foutTekst(e))}</div>`;
        return;
      }
    }
    const opties = this._delen || [];
    const label = (w) => (opties.find((o) => o.value === w) || {}).label;
    const blokken = DELEN.map((g) => {
      const knoppen = g.waarden.filter((w) => label(w)).map((w) => {
        return `<button class="deel" data-actie="deel" data-waarde="${esc(w)}">${esc(label(w))}</button>`;
      }).join("");
      if (!knoppen) return "";
      const extra = g.kop === "Meldingen" ? `<div id="meldingenblok" style="margin:0 0 10px">${this._meldingen()}</div>` : "";
      return `<h3>${g.kop}</h3>${extra}<div class="delen">${knoppen}</div>`;
    }).join("");
    const bekend = new Set(DELEN.flatMap((g) => g.waarden));
    const rest = opties.filter((o) => !bekend.has(o.value)).map((o) => `<button class="deel" data-actie="deel" data-waarde="${esc(o.value)}">${esc(o.label)}</button>`).join("");
    main.innerHTML = `${bericht}<p class="zacht" style="margin:0 0 18px">Alle instellingen van de integratie, dezelfde als bij Instellingen, Apparaten en diensten, Warmtepomp, Configureren. Na opslaan start de integratie opnieuw; dat duurt een paar seconden.</p>${blokken}${rest ? `<h3>Overig</h3><div class="delen">${rest}</div>` : ""}`;
  }

  async _flowStart() {
    await this._flowWeg();
    const r = await this._hass.callApi("POST", "config/config_entries/options/flow", { handler: this._data.entry_id, show_advanced_options: false });
    this._flow = r;
    const veld = (r.data_schema || [])[0];
    const sel = veld?.selector?.select;
    this._delen = (sel?.options || []).map((o) => (typeof o === "string" ? { value: o, label: o } : o));
    this._kiesVeld = veld?.name || "onderdeel";
  }

  async _flowWeg() {
    const f = this._flow;
    this._flow = null;
    this._delen = null;
    if (f && f.flow_id && f.type === "form") {
      try { await this._hass.callApi("DELETE", `config/config_entries/options/flow/${f.flow_id}`); } catch (e) { /* al weg */ }
    }
  }

  async _openDeel(waarde) {
    this._bericht = null;
    const main = this.shadowRoot.getElementById("inhoud");
    main.innerHTML = `<div class="laden">Laden…</div>`;
    for (let poging = 0; poging < 2; poging++) {
      try {
        if (!this._flow || this._flow.step_id !== "init") await this._flowStart();
        const r = await this._hass.callApi("POST", `config/config_entries/options/flow/${this._flow.flow_id}`, { [this._kiesVeld]: waarde });
        this._flow = r;
        this._fouten = r.errors || {};
        this._invoer = this._beginwaarden(r.data_schema || []);
        if (r.type !== "form") { this._klaar(r); return; }
        this._tekenFormulier();
        return;
      } catch (e) {
        this._flow = null;
        if (poging === 1) {
          this._bericht = { soort: "fout", tekst: `Openen lukt niet: ${this._foutTekst(e)}` };
          this._delen = null;
          this._tekenInstellingen();
        }
      }
    }
  }

  _beginwaarden(schema) {
    const w = {};
    for (const item of schema) {
      let v = item.description?.suggested_value;
      if (v === undefined) v = item.default;
      if (v === undefined) continue;
      const sel = item.selector ? Object.keys(item.selector)[0] : null;
      if (sel === "time" && typeof v === "string") v = v.slice(0, 5);
      w[item.name] = v;
    }
    return w;
  }

  _tekenFormulier() {
    const main = this.shadowRoot.getElementById("inhoud");
    const f = this._flow;
    const stap = f.step_id;
    let titel = this._tr(`options.step.${stap}.title`) || stap;
    let uitleg = this._tr(`options.step.${stap}.description`);
    for (const [k, v] of Object.entries(f.description_placeholders || {})) {
      titel = titel.split(`{${k}}`).join(String(v ?? ""));
      uitleg = uitleg.split(`{${k}}`).join(String(v ?? ""));
    }
    const basis = this._fouten.base ? `<div class="basisfout">${esc(this._tr(`options.error.${this._fouten.base}`) || this._fouten.base)}</div>` : "";
    const bericht = this._bericht ? `<div class="${this._bericht.soort === "goed" ? "goed" : "basisfout"}">${esc(this._bericht.tekst)}</div>` : "";
    const velden = (f.data_schema || []).map((item) => this._veld(item, stap)).join("");
    main.innerHTML = `<button class="terug" data-actie="terug">Alle instellingen</button>
      <h2>${esc(titel)}</h2>
      ${uitleg ? `<div class="beschrijving">${md(uitleg)}</div>` : ""}
      ${bericht}${basis}
      <div class="vlak"><form id="formulier" autocomplete="off" novalidate>${velden || '<p class="zacht">Hier valt niets in te stellen.</p>'}</form></div>
      <div class="opslaanbalk"><span class="zacht">${this._bezig ? "Opslaan…" : "Nog niet opgeslagen."}</span><button class="knop licht" data-actie="terug" ${this._bezig ? "disabled" : ""}>Annuleren</button><button class="knop" data-actie="opslaan" ${this._bezig ? "disabled" : ""}>Opslaan</button></div>`;
  }

  _opties(item, c) {
    const tk = c.translation_key;
    return (c.options || []).map((o) => {
      const waarde = typeof o === "string" ? o : o.value;
      let label = typeof o === "string" ? o : o.label ?? o.value;
      if (tk) label = this._tr(`selector.${tk}.options.${waarde}`) || label;
      return { waarde, label };
    });
  }

  _kandidaten(c) {
    const filters = (Array.isArray(c.filter) ? c.filter : c.filter ? [c.filter] : [{}]).map((f) => ({
      domein: f.domain ? [].concat(f.domain) : null,
      klasse: f.device_class ? [].concat(f.device_class) : null,
      integratie: f.integration || null,
    }));
    const lijst = Object.values(this._hass.states).filter((s) => {
      const domein = s.entity_id.split(".")[0];
      return filters.some((f) => (!f.domein || f.domein.includes(domein))
        && (!f.klasse || f.klasse.includes(s.attributes.device_class))
        && (!f.integratie || this._hass.entities?.[s.entity_id]?.platform === f.integratie));
    });
    return lijst
      .map((s) => ({ id: s.entity_id, naam: s.attributes.friendly_name || s.entity_id }))
      .sort((a, b) => a.naam.localeCompare(b.naam, "nl"));
  }

  _entiteitOpties(naam, kandidaten, huidig, zoek, leeg) {
    const z = (zoek || "").toLowerCase();
    let lijst = z ? kandidaten.filter((k) => k.naam.toLowerCase().includes(z) || k.id.includes(z)) : kandidaten;
    if (huidig && !lijst.some((k) => k.id === huidig)) {
      const k = kandidaten.find((x) => x.id === huidig) || { id: huidig, naam: `${huidig} (niet gevonden)` };
      lijst = [k, ...lijst];
    }
    return `${leeg ? `<option value="">${esc(leeg)}</option>` : ""}${lijst.map((k) => `<option value="${esc(k.id)}" ${k.id === huidig ? "selected" : ""}>${esc(k.naam)}${k.naam !== k.id ? ` (${esc(k.id)})` : ""}</option>`).join("")}`;
  }

  _veld(item, stap) {
    const naam = item.name;
    const sel = item.selector ? Object.keys(item.selector)[0] : null;
    const c = (item.selector && item.selector[sel]) || {};
    const label = this._tr(`options.step.${stap}.data.${naam}`) || naam;
    const uitleg = this._tr(`options.step.${stap}.data_description.${naam}`);
    const foutcode = this._fouten[naam];
    const fout = foutcode ? (this._tr(`options.error.${foutcode}`) || foutcode) : "";
    const v = this._invoer[naam];
    const id = `v-${naam}`;
    const n = esc(naam);
    let invoer = "";
    let breed = false;
    const leegTekst = item.required ? "" : "(geen)";
    switch (sel) {
      case "number":
        invoer = `<input id="${id}" type="number" inputmode="decimal" data-naam="${n}" data-soort="getal" value="${v ?? ""}" ${c.min != null ? `min="${c.min}"` : ""} ${c.max != null ? `max="${c.max}"` : ""} step="${c.step ?? "any"}">${c.unit_of_measurement ? `<span class="eenheid">${esc(c.unit_of_measurement)}</span>` : ""}`;
        break;
      case "boolean":
        invoer = `<label class="schakel"><input id="${id}" type="checkbox" role="switch" data-naam="${n}" data-soort="schakel" ${v ? "checked" : ""}><span></span></label>`;
        break;
      case "time":
        invoer = `<input id="${id}" type="time" step="60" data-naam="${n}" data-soort="tijd" value="${esc(typeof v === "string" ? v.slice(0, 5) : "")}">`;
        break;
      case "select": {
        const opties = this._opties(item, c);
        if (c.multiple) {
          const gekozen = new Set([].concat(v ?? []));
          breed = true;
          invoer = `<div class="vinkjes">${opties.map((o) => `<label class="vink"><input type="checkbox" data-naam="${n}" data-soort="keuzes" value="${esc(o.waarde)}" ${gekozen.has(o.waarde) ? "checked" : ""}>${esc(o.label)}</label>`).join("")}</div>`;
        } else if (c.mode !== "dropdown" && opties.length <= 4 && opties.every((o) => String(o.label).length <= 22)) {
          invoer = `<div class="keuze" role="group" aria-label="${esc(label)}">${opties.map((o) => `<button type="button" data-actie="kies" data-naam="${n}" data-waarde="${esc(o.waarde)}" aria-pressed="${v === o.waarde}">${esc(o.label)}</button>`).join("")}</div>`;
        } else {
          invoer = `<select id="${id}" data-naam="${n}" data-soort="keuze">${!item.required || v == null ? `<option value="">${esc(leegTekst || "Kies…")}</option>` : ""}${opties.map((o) => `<option value="${esc(o.waarde)}" ${v === o.waarde ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select>`;
        }
        break;
      }
      case "entity": {
        const kandidaten = this._kandidaten(c);
        if (c.multiple) {
          breed = true;
          const gekozen = [].concat(v ?? []);
          const naamVan = (e) => this._st(e)?.attributes?.friendly_name || e;
          invoer = `<div class="chips">${gekozen.map((e) => `<span class="chip">${esc(naamVan(e))}<button type="button" data-actie="weg" data-naam="${n}" data-waarde="${esc(e)}" aria-label="${esc(naamVan(e))} weghalen">×</button></span>`).join("")}</div>
            <select id="${id}" data-naam="${n}" data-soort="entiteit-erbij"><option value="">Toevoegen…</option>${kandidaten.filter((k) => !gekozen.includes(k.id)).map((k) => `<option value="${esc(k.id)}">${esc(k.naam)} (${esc(k.id)})</option>`).join("")}</select>`;
        } else {
          breed = true;
          const zoek = kandidaten.length > 20 ? `<input class="zoekje" type="search" data-zoek="${n}" placeholder="Zoeken" aria-label="Zoeken in ${esc(label)}">` : "";
          const domeinen = [].concat(c.filter || []).flatMap((f) => [].concat(f.domain || []));
          const schema = domeinen.length === 1 && domeinen[0] === "schedule"
            ? `<button type="button" class="knop licht" data-actie="schema" data-naam="${n}" ${v ? "" : "disabled"}>Weekschema</button>` : "";
          invoer = `${zoek}<select id="${id}" data-naam="${n}" data-soort="entiteit">${this._entiteitOpties(naam, kandidaten, v, "", item.required && v ? "" : (leegTekst || "Kies…"))}</select>${schema}`;
        }
        break;
      }
      default: {
        const type = c.type === "password" ? "password" : "text";
        invoer = c.multiline
          ? `<textarea id="${id}" rows="3" data-naam="${n}" data-soort="tekst">${esc(v ?? "")}</textarea>`
          : `<input id="${id}" type="${type}" data-naam="${n}" data-soort="tekst" value="${esc(v ?? "")}">`;
      }
    }
    const optioneel = !item.required && sel !== "boolean" ? ' <span class="zacht klein">(mag leeg)</span>' : "";
    return `<div class="veld${breed ? " breed" : ""}${fout ? " heeftfout" : ""}">
      <label class="naam" for="${id}">${esc(label)}${optioneel}</label>
      <div class="invoer">${invoer}</div>
      ${uitleg ? `<div class="uitleg">${md(uitleg)}</div>` : ""}
      ${fout ? `<div class="fout">${esc(fout)}</div>` : ""}
    </div>`;
  }

  _wijzig(e) {
    const el = e.target;
    if (el.dataset.zoek !== undefined && el.dataset.zoek !== "") {
      const naam = el.dataset.zoek;
      const item = (this._flow?.data_schema || []).find((i) => i.name === naam);
      const select = this.shadowRoot.getElementById(`v-${naam}`);
      if (item && select) {
        const c = item.selector.entity || {};
        select.innerHTML = this._entiteitOpties(naam, this._kandidaten(c), this._invoer[naam], el.value, item.required && this._invoer[naam] ? "" : "(geen)");
      }
      return;
    }
    const naam = el.dataset.naam;
    if (!naam) return;
    switch (el.dataset.soort) {
      case "getal": this._invoer[naam] = el.value === "" ? "" : Number(el.value); break;
      case "schakel": this._invoer[naam] = el.checked; break;
      case "tijd": this._invoer[naam] = el.value; break;
      case "keuze": case "tekst": this._invoer[naam] = el.value; break;
      case "entiteit": {
        this._invoer[naam] = el.value;
        const knop = this.shadowRoot.querySelector(`button[data-actie="schema"][data-naam="${CSS.escape(naam)}"]`);
        if (knop) knop.disabled = !el.value;
        break;
      }
      case "keuzes": {
        const vakjes = [...this.shadowRoot.querySelectorAll(`input[data-soort="keuzes"][data-naam="${CSS.escape(naam)}"]`)];
        this._invoer[naam] = vakjes.filter((x) => x.checked).map((x) => x.value);
        break;
      }
      case "entiteit-erbij":
        if (e.type === "change" && el.value) {
          this._invoer[naam] = [...[].concat(this._invoer[naam] ?? []), el.value];
          this._tekenFormulier();
        }
        break;
      default: break;
    }
  }

  _payload() {
    const uit = {};
    const ontbreekt = {};
    for (const item of this._flow?.data_schema || []) {
      const sel = item.selector ? Object.keys(item.selector)[0] : null;
      let v = this._invoer[item.name];
      if (sel === "boolean") { uit[item.name] = !!v; continue; }
      const leeg = v === undefined || v === null || v === "" || (Array.isArray(v) && v.length === 0 && !item.required);
      if (leeg) {
        if (item.required) ontbreekt[item.name] = "Vul dit in.";
        continue;
      }
      if (sel === "time" && typeof v === "string" && v.length === 5) v = `${v}:00`;
      if (sel === "number") v = Number(v);
      uit[item.name] = v;
    }
    return { uit, ontbreekt };
  }

  async _opslaan() {
    const { uit, ontbreekt } = this._payload();
    if (Object.keys(ontbreekt).length) {
      this._fouten = ontbreekt;
      this._tekenFormulier();
      return;
    }
    this._bezig = true;
    this._tekenFormulier();
    try {
      const r = await this._hass.callApi("POST", `config/config_entries/options/flow/${this._flow.flow_id}`, uit);
      this._bezig = false;
      if (r.type === "form") {
        this._flow = r;
        this._fouten = r.errors || {};
        this._bericht = Object.keys(this._fouten).length ? { soort: "fout", tekst: "Niet opgeslagen: kijk bij de rode tekst." } : null;
        this._tekenFormulier();
        return;
      }
      this._klaar(r);
    } catch (e) {
      this._bezig = false;
      this._bericht = { soort: "fout", tekst: `Niet opgeslagen: ${this._foutTekst(e)}` };
      this._tekenFormulier();
    }
  }

  _klaar(r) {
    this._flow = null;
    this._delen = null;
    this._fouten = {};
    if (r.type === "create_entry") {
      this._bericht = { soort: "goed", tekst: "Opgeslagen. De integratie start opnieuw; de waarden in het overzicht zijn er over een paar seconden weer." };
      setTimeout(async () => { await this._laadOverzicht(); if (this._tab === "overzicht") this._tekenOverzicht(); }, 4000);
    } else if (r.type === "abort") {
      this._bericht = { soort: "fout", tekst: this._tr(`options.abort.${r.reason}`) || `Gestopt: ${r.reason}` };
    }
    this._tekenInstellingen();
  }

  // ---------------------------------------------------------------- klikken
  async _klik(e) {
    const el = e.target.closest("[data-actie]");
    if (!el || el.disabled) return;
    const actie = el.dataset.actie;
    switch (actie) {
      case "menu":
        this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
        break;
      case "tab":
        if (this._tab === el.dataset.tab) return;
        this._tab = el.dataset.tab;
        this._bericht = null;
        if (this._tab === "overzicht") await this._flowWeg();
        this._teken();
        break;
      case "info":
        this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: el.dataset.eid } }));
        break;
      case "schema": {
        // Het weekschema: meteen de instellingen van de schedule-helper (daar zit de editor).
        const eid = el.dataset.eid || this._invoer[el.dataset.naam];
        if (eid) this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: eid, view: "settings" } }));
        break;
      }
      case "stand": {
        const eid = el.dataset.eid, optie = el.dataset.optie;
        this._gekozen[eid] = { optie, tot: Date.now() + 5000 };
        this._tekenOverzicht();
        try {
          await this._hass.callService("select", "select_option", { entity_id: eid, option: optie });
        } catch (x) {
          delete this._gekozen[eid];
          this._tekenOverzicht();
        }
        break;
      }
      case "knop": {
        const eid = el.dataset.eid;
        if (el.dataset.zeker && !(this._zeker && this._zeker.eid === eid && Date.now() < this._zeker.tot)) {
          this._zeker = { eid, tot: Date.now() + 4000 };
          this._knoppenVerversen();
          setTimeout(() => { if (this._zeker && Date.now() >= this._zeker.tot) { this._zeker = null; this._knoppenVerversen(); } }, 4100);
          return;
        }
        this._zeker = null;
        el.disabled = true;
        try {
          await this._hass.callService("button", "press", { entity_id: eid });
        } finally {
          this._knoppenVerversen();
        }
        break;
      }
      case "deel":
        await this._openDeel(el.dataset.waarde);
        break;
      case "kies":
        this._invoer[el.dataset.naam] = el.dataset.waarde;
        for (const b of el.parentElement.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b === el));
        break;
      case "weg":
        this._invoer[el.dataset.naam] = [].concat(this._invoer[el.dataset.naam] ?? []).filter((x) => x !== el.dataset.waarde);
        this._tekenFormulier();
        break;
      case "opslaan":
        e.preventDefault();
        await this._opslaan();
        break;
      case "terug":
        e.preventDefault();
        this._bericht = null;
        this._fouten = {};
        await this._flowWeg();
        this._tekenInstellingen();
        break;
      default:
        break;
    }
  }
}

if (!customElements.get("warmtepomp-paneel")) customElements.define("warmtepomp-paneel", WarmtepompPaneel);
