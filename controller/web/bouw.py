#!/usr/bin/env python3
"""Maakt warmtepomp_web.h uit web/app.html (gzip, als C-array).
De analyse-scripts (analyse_kern.js, analyse_ui.js) worden op de plek van de
markeringen in app.html ingevoegd."""
import gzip, os, re
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(BASE, 'web')
html = open(os.path.join(WEB, 'app.html'), encoding='utf-8').read()
for mark, naam in (('/*@@ANALYSE_KERN@@*/', 'analyse_kern.js'), ('/*@@ANALYSE_UI@@*/', 'analyse_ui.js'), ('/*@@C8_UI@@*/', 'c8_ui.js'), ('/*@@C9_UI@@*/', 'c9_ui.js'), ('/*@@C10_UI@@*/', 'c10_ui.js')):
    js = open(os.path.join(WEB, naam), encoding='utf-8').read()
    js = js.replace('if(typeof module!=="undefined")module.exports=AN;', '')
    assert mark in html, mark
    html = html.replace(mark, js)
open(os.path.join(WEB, 'app_gebouwd.html'), 'w', encoding='utf-8').write(html)
raw = html.encode('utf-8')
gz = gzip.compress(raw, 9, mtime=0)
rows = ['  ' + ','.join('0x%02x' % b for b in gz[i:i + 24]) + ',' for i in range(0, len(gz), 24)]
out = ('#pragma once\n// Gegenereerd door web/bouw.py uit web/app.html. Niet met de hand wijzigen.\n'
       '#include <cstdint>\n'
       f'// {len(raw)} bytes HTML, {len(gz)} bytes gzip\n'
       'static const uint8_t WP_APP_GZ[] = {\n' + '\n'.join(rows).rstrip(',') + '\n};\n')
open(os.path.join(BASE, 'warmtepomp_web.h'), 'w').write(out)
print(len(raw), '->', len(gz))
