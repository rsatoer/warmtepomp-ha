#!/usr/bin/env python3
"""Bouwt het handboek: HTML samenvoegen, PDF renderen, paginanummers voor inhoud en register."""
import re, subprocess, sys, os, json, unicodedata
D = os.path.dirname(os.path.abspath(__file__))
DELEN = ['d0_begin.html','d1_werking.html','d2_aansluiten.html','d3_website.html','d4_ha.html','d5_onderhoud.html','d6_einde.html']
GROEPEN = [('Vooraf', lambda n: n=='0' or n.startswith('K')),
           ('Deel 1: Hoe het werkt', lambda n: n.startswith('1.')),
           ('Deel 2: Aansluiten en installeren', lambda n: n.startswith('2.')),
           ('Deel 3: De website', lambda n: n.startswith('3.')),
           ('Deel 4: Home Assistant', lambda n: n.startswith('4.')),
           ('Deel 5: Onderhoud en storingen', lambda n: n.startswith('5.') or n=='Q'),
           ('Achterin', lambda n: n in ('A','B','C','D','E','Begr','Reg'))]
DEELGROEP = {'1':1,'2':2,'3':3,'4':4,'5':5,'B':6}

def code(s): return re.sub(r'[^A-Za-z0-9]', lambda m: 'p' if m.group(0)=='.' else 'x', s)
def marker(kind, ident): return '<span class="pm"><i>ZZ%s%sZZ</i></span>' % (kind, code(ident))

def bron():
    html = ''.join(open(os.path.join(D, f), encoding='utf-8').read() for f in DELEN)
    # koppen met data-toc
    toc = []
    def kop(m):
        tag = m.group(0); nr = re.search(r'data-toc="([^"]+)"', tag).group(1)
        rest = m.group(2)
        t = re.search(r'data-toc-titel="([^"]+)"', tag)
        titel = t.group(1) if t else re.sub(r'<[^>]+>', '', re.sub(r'<span class="nr">[^<]*</span>', '', rest)).replace('{{','').strip()
        titel = re.sub(r'\{\{ix:[^}]*\}\}', '', titel).strip()
        toc.append((nr, titel))
        mk = marker('H', nr)
        if 'qfh' in m.group(1):
            return mk + m.group(1) + rest + '</h2>'
        return m.group(1) + mk + rest + '</h2>'
    html = re.sub(r'(<h2[^>]*data-toc="[^"]+"[^>]*>)(.*?)</h2>', kop, html, flags=re.S)
    # deelpagina's
    n = [0]
    deelids = ['1','2','3','4','5','B']
    def deel(m):
        i = deelids[n[0]]; n[0] += 1
        return m.group(0) + marker('D', i)
    html = re.sub(r'<div class="wat">', deel, html)
    # registerwoorden
    termen = {}; teller = [0]
    def ix(m):
        uit = ''
        for t in m.group(1).split(';'):
            t = t.strip(); teller[0] += 1
            termen.setdefault(t, []).append(str(teller[0]))
            uit += marker('I', str(teller[0]))
        return uit
    html = re.sub(r'\{\{ix:([^}]*)\}\}', ix, html)
    html = autoregister(html, termen, teller)
    return html, toc, termen

# Trefwoorden die het register zelf zoekt: per sectie de eerste keer dat het woord in de tekst staat.
AUTO = {
 'Aanvoer':[r'aanvoer'], 'Retour':[r'retour'], 'Bron':[r'bron'], 'Afgifte':[r'afgifte'], 'Glycol':[r'glycol'],
 'Flowmeter':[r'flowmeters?'], 'Relais':[r'relais'], 'Rustcontact':[r'rustcontact'], 'MOSFET-module':[r'MOSFET(-module)?'],
 'GPIO':[r'GPIO'], 'Pulldown':[r'pulldown'], 'ESP32-S3':[r'S3'], 'DevKit':[r'DevKit'], 'C.M.I.':[r'C\.M\.I\.'],
 'Touchscreen':[r'touchscreen'], 'Functie 21':[r'functie 21'], 'Functie 24':[r'functie 24'], 'Functie 28':[r'functie 28'],
 'Functie 30':[r'functie 30'], 'Functie 42':[r'functie 42'], '3-wegklep A6':[r'3-wegklep'], '4-wegklep A5':[r'4-wegklep'],
 'Bronpomp A1':[r'bronpomp'], 'Cv-pomp A2':[r'cv-pomp'], 'Laminaat':[r'laminaat(vloer)?'], 'Testfase':[r'testfase'],
 'Speakers':[r'speakers?'], 'Stille uren':[r'stille uren', r'22:00'], 'Weekend overdag laden':[r'weekend'], 'Wachtgrens':[r'wachtgrens'],
 'Laadduur':[r'laadduur'], 'Doorladen':[r'doorladen'], 'Eenmalig laden':[r'eenmalig laden'], 'Teruglevering':[r'teruglevering'],
 'Salderen':[r'salderen'], 'HomeWizard':[r'HomeWizard'], 'configuration.yaml':[r'configuration\.yaml'],
 'Raw-configuratie-editor':[r'Raw-configuratie-editor'], 'Onderhoud gedaan':[r'Onderhoud gedaan'], 'Referentiedruk':[r'referentie(druk|drukken)?'],
 'Manometer':[r'manometers?'], 'Ontluchten':[r'ontlucht(en)?'], 'Uitlegkaart':[r'uitlegkaart(en)?'], 'Storing tonen':[r'Storing tonen'],
 'Legenda':[r'legenda'], 'CSV':[r'CSV'], 'Op de grens':[r'op de grens'], 'Voor de grens':[r'voor de grens'], 'Uptime':[r'Uptime'],
 'Wifi':[r'wifi'], 'IP-adres':[r'IP-adres(sen)?', r'192\.168\.1\.192'], 'Herstarten':[r'herstart(en)?'],
 'Standaardinstellingen herstellen':[r'Standaardinstellingen herstellen'], 'Logboek wissen':[r'Logboek wissen'],
 'Wachtwoord':[r'wachtwoord'], 'warmtepomp_admin':[r'warmtepomp_admin'], 'Sockets':[r'sockets'], 'Backup':[r'backups?'],
 'Terugdraaien':[r'terugdraaien', r'terugzetten'], 'Inregelronde':[r'ronde(s)?'], 'Kamertemperaturen':[r'kamertemperaturen'],
 'Koelen':[r'koelen'], 'Automatisch (stand)':[r'Automatisch'], 'HA vraagt nu':[r'HA vraagt nu'], 'Comfort':[r'comfort(temperatuur)?'],
 'Lage temperatuur':[r'lage temperatuur', r'Woonkamer laag'], 'Beweging':[r'beweging'], 'Dynamisch contract':[r'dynamisch'],
 'Essent':[r'Essent'], 'Studio Code Server':[r'Studio Code Server'], 'Script':[r'script'],
 'Telefoon':[r'telefoon'], 'Groep':[r'groep(en)?'], 'Minimaal open groepen':[r'minimaal open'], 'Minimale tijd per stand':[r'minimale tijd'],
 'Groepen altijd open':[r'altijd open'], 'Stroom op de stelmotor':[r'stroom (aan|uit)'], 'Relaisbord hoog of laag':[r'Hoog', r'Laag'],
 'Pinnen':[r'pinnen'], 'Bord':[r'bord(je)?'], 'S1 tot en met S6':[r'S1 tot en met S6'], 'A1 tot en met A6':[r'A1 tot en met A6'],
 'D0 tot en met D9':[r'D0 tot en met D9', r'D7 tot en met D9'], 'Storing 1 tot en met 9':[r'storing(en)? 1 tot en met 9', r'1 tot en met 9'],
 'Melding 10 (C.M.I.)':[r'melding 10'], 'Melding 11 (Home Assistant)':[r'melding 11'], 'Melding 12 (P1-meter)':[r'melding 12'],
 'Melding 13 (onderhoud)':[r'melding 13'], 'Onderhoudstaak':[r'onderhoudstaak'], 'Ochtendplan':[r'ochtendplan'], 'Nachtvenster':[r'nachtvenster'],
 'Buzzer stil':[r'stil van', r'stille uren', r"'s nachts stil"], 'Hartslag':[r'hartslag'], 'Piepjes':[r'piepjes'],
 'Koelvraag':[r'koelvraag'], 'Thermische stelmotor':[r'thermische'], 'Verwarmen':[r'verwarmen'], 'Pendelen':[r'pendel(en|t)'],
 'Stooklijn':[r'stooklijn'], 'Klus afbreken':[r'Klus afbreken', r'afgebroken', r'breekt'], 'Bevestigen':[r'bevestig(en|t)?'],
 'Grafieken':[r'grafiek(en)?'], 'Compressorruns':[r'runs?'], 'Dashboard':[r'dashboard'], 'Helpers':[r'helpers?'], 'Package':[r'packages?'],
 'Blueprint':[r'blueprints?'], 'Entiteiten':[r'entiteit(en)?'], 'ESPHome':[r'ESPHome'], 'RAS':[r'RAS'], 'P1-meter':[r'P1-meter'],
 'Nord Pool':[r'Nord Pool'], 'Forecast.Solar':[r'Forecast\.Solar'], 'Avondcheck':[r'avondcheck'], 'Nachtladen':[r'nachtladen'],
 'Zonneladen':[r'zonneladen', r'op zon'], 'Boiler één keer laden':[r'één keer laden'], 'Thermostaat':[r'thermostaat'],
 'Vakantie':[r'vakantie'], 'Handmatig':[r'handmatig'], 'Weekschema':[r'weekschema'], 'Toeslag':[r'toeslag'], 'Verdeler':[r'verdeler'],
 'Stelmotor':[r'stelmotor(en)?'], 'Testrun':[r'testrun'], 'Admin':[r'admin'], 'Website':[r'website'], 'Logboek':[r'logboek'],
 'Onderhoudslogboek':[r'onderhoudslogboek'], 'Klus':[r'klus(sen)?'], 'Drukken':[r'drukken'], 'Doorstroming':[r'doorstroming'],
 'Filter 1':[r'filter 1'], 'Filter 2':[r'filter 2'], 'Led':[r'led'], 'Buzzer':[r'buzzer'], 'Knop':[r'knop'], 'Knippercode':[r'knippercode'],
 'Analyse':[r'Analyse'], 'Inregelen':[r'inregel(en|advies)'], 'COP':[r'COP'], 'Dauwpunt':[r'dauwpunt'], 'Grens aanvoer':[r'grens aanvoer', r'grens van 43', r'Maximale temperatuur opwekker'],
 'UVR610':[r'UVR'], 'CoE':[r'CoE'], 'CAN-bus':[r'CAN-bus'], 'Knoop':[r'knoop'], 'Controller':[r'controller'], 'Home Assistant':[r'Home Assistant'],
 'TAPPS2':[r'TAPPS2'], 'secrets.yaml':[r'secrets\.yaml'], 'GitHub':[r'GitHub'], 'Hotspot':[r'hotspot'], 'Pin':[r'pin'],
 'Bord en pinnen':[r'Bord en pinnen'], 'Energiecontract':[r'energiecontract', r'contract'], 'Daltarief':[r'daltarief'],
 'Boiler slim laden':[r'slim laden'], 'Gewenste temperatuur':[r'gewenste( woonkamer)?temperatuur', r'gewenst'],
 'Gemeten temperatuur':[r'gemeten( temperatuur)?'], 'Verwarmen toegestaan':[r'Verwarmen toegestaan'], 'Begrenzing':[r'begrenz(ing|en|d)'],
 'Melding':[r'melding(en)?'], 'Storing':[r'storing(en)?'], 'Quickfix':[r'quickfix'], 'Simulatie':[r'SIMULATIE', r'tonen een voorbeeld', r'Voorbeeld Boiler laden'],
 'Lampjes':[r'lampjes?'], 'Woonkamer':[r'woonkamer'], 'Compressor':[r'compressor'], 'Avondplan':[r'avondplan'], 'API':[r'API'],
 'NO en NC':[r'NC', r'NO'], 'Relaisbord':[r'relaisbord'], 'D1 Mini':[r'D1 Mini'], 'Instellingen':[r'Instellingen'], 'RGB-led':[r'RGB-led'],
}
OVERSLAAN = ('{{TOC}}', 'class="begrippen"', '{{REGISTER}}')
def autoregister(html, termen, teller):
    pats = [(t, re.compile(r'(?<![\w-])(' + '|'.join(p) + r')(?![\w-])', 0 if t in ('RAS','UVR610','CoE','API','COP','CSV','NO en NC','ESP32-S3','Relaisbord hoog of laag','Analyse','Instellingen','Automatisch (stand)','Uptime','GPIO','Essent','Website' ) else re.I)) for t, p in AUTO.items()]
    def sectie(m):
        sec = m.group(0)
        if any(x in sec for x in OVERSLAAN) or re.match(r'<section class="(omslag|deel|achter)', sec):
            return sec
        delen = re.split(r'(<[^>]+>)', sec)
        in_svg = in_kop = 0; gedaan = set()
        for i, d in enumerate(delen):
            if d.startswith('<'):
                l = d.lower()
                if l.startswith('<svg'): in_svg += 1
                elif l.startswith('</svg'): in_svg -= 1
                elif re.match(r'<h[1-4][ >]', l) or l.startswith('<span class="pm"') or l.startswith('<i>') and False: in_kop += 1 if re.match(r'<h[1-4][ >]', l) else 0
                elif re.match(r'</h[1-4]>', l): in_kop -= 1
                continue
            if in_svg or in_kop or not d.strip() or 'ZZ' in d: continue
            invoeg = []
            for t, rx in pats:
                if t in gedaan: continue
                if len(termen.get(t, [])) >= 7: continue
                mm = rx.search(d)
                if mm:
                    gedaan.add(t); teller[0] += 1
                    termen.setdefault(t, []).append(str(teller[0]))
                    invoeg.append((mm.end(), marker('I', str(teller[0]))))
            for pos, mk in sorted(invoeg, reverse=True):
                d = d[:pos] + mk + d[pos:]
            delen[i] = d
        return ''.join(delen)
    return re.sub(r'<section[\s\S]*?</section>', sectie, html)


def tocHtml(toc, pag, deelpag):
    uit = '<div class="toc">'
    for gi, (g, f) in enumerate(GROEPEN):
        items = [(n, t) for n, t in toc if f(n)]
        if not items: continue
        uit += '<div class="dl"><div class="dt">%s</div>' % g
        for n, t in items:
            shown = '' if n in ('Begr','Reg') else ('!' if n=='Q' else n)
            uit += '<p><span class="n">%s</span><span class="t">%s</span><span class="pg">%s</span></p>' % (shown, t, pag.get('H'+code(n), '00'))
        uit += '</div>'
    return uit + '</div>'

def deeltocHtml(toc, key, pag):
    f = GROEPEN[DEELGROEP[key]][1]
    items = [(n, t) for n, t in toc if f(n)]
    return '<ol>' + ''.join('<li><span>%s</span>%s</li>' % ('!' if n=='Q' else ('' if n in ('Begr','Reg') else n), t) for n, t in items) + '</ol>'

def sleutel(t):
    s = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]', '', s)

def registerHtml(termen, pag):
    rijen = []
    for t in sorted(termen, key=sleutel):
        ps = sorted({int(pag.get('I'+i, 0)) for i in termen[t]})
        ps = [p for p in ps if p] or [0]
        rijen.append((t, ', '.join(str(p) if p else '00' for p in ps)))
    uit = '<div class="register">'; letter = ''
    for t, p in rijen:
        l = sleutel(t)[:1].upper()
        if l.isdigit(): l = '#'
        if l != letter:
            letter = l; uit += '<div class="letter">%s</div>' % l
        uit += '<p><span class="t">%s</span><span class="pg">%s</span></p>' % (t, p)
    return uit + '</div>'

KOP = open(os.path.join(D, 'kop.html'), encoding='utf-8').read()
STAART = open(os.path.join(D, 'staart.html'), encoding='utf-8').read()

def maak(html, toc, termen, pag, markers=True):
    h = html.replace('{{TOC}}', tocHtml(toc, pag, None)).replace('{{REGISTER}}', registerHtml(termen, pag))
    for k in DEELGROEP:
        h = h.replace('{{DEELTOC:%s}}' % k, deeltocHtml(toc, k, pag))
    if not markers:
        h = re.sub(r'<span class="pm"><i>ZZ[A-Za-z0-9]+ZZ</i></span>', '<span class="pm"></span>', h)
    return KOP + h + STAART

def render(html, pdf):
    open(os.path.join(D, 'handboek.html'), 'w', encoding='utf-8').write(html)
    subprocess.run(['node', os.path.join(D, 'pdf.js'), os.path.join(D, 'handboek.html'), pdf], check=True,
                   env=dict(os.environ, NODE_PATH='/opt/node22/lib/node_modules'))
    tekst = subprocess.run(['pdftotext', '-enc', 'UTF-8', pdf, '-'], capture_output=True, text=True).stdout
    paginas = tekst.split('\f')
    pag = {}
    for i, p in enumerate(paginas, 1):
        for m in re.finditer(r'ZZ([HID])([A-Za-z0-9]+?)ZZ', p.replace(' ', '')):
            pag.setdefault(m.group(1)+m.group(2), i)
    return pag, len(paginas) - (1 if paginas and not paginas[-1].strip() else 0), paginas

if __name__ == '__main__':
    html, toc, termen = bron()
    pag, n1, _ = render(maak(html, toc, termen, {}), os.path.join(D, 'p1.pdf'))
    print('pass 1:', n1, 'paginas,', len(pag), 'markers')
    for ronde in range(3):
        pag2, n2, _ = render(maak(html, toc, termen, pag), os.path.join(D, 'p2.pdf'))
        print('pass', ronde+2, ':', n2, 'paginas')
        if pag2 == pag: break
        verschil = {k: (pag.get(k), pag2.get(k)) for k in set(pag) | set(pag2) if pag.get(k) != pag2.get(k)}
        print('  verschoven:', list(verschil.items())[:8])
        pag = pag2
    ontbreekt = [n for n, t in toc if 'H'+code(n) not in pag] + [t for t, ids in termen.items() if not any('I'+i in pag for i in ids)]
    print('zonder pagina:', ontbreekt)
    json.dump(pag, open(os.path.join(D, 'paginas.json'), 'w'))
    eind = maak(html, toc, termen, pag, markers=False)
    pag3, n3, paginas = render(eind, os.path.join(D, 'Handboek-warmtepomp-C9b.pdf'))
    print('eind:', n3, 'paginas')
    # controle: staan de koppen op dezelfde pagina?
    fout = []
    for nr, titel in toc:
        p = pag.get('H'+code(nr))
        if not p: continue
        zoek = titel[:22]
        if zoek.replace(' ', '') not in paginas[p-1].replace(' ', '').replace('\n', ''):
            fout.append((nr, titel, p))
    print('koppen niet op verwachte pagina:', fout)
