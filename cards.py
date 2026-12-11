"""Draws the SVG cards of this profile README into cards/<mode>/.

Run:  pip install fonttools brotli  &&  python cards.py
      python cards.py --theme noche --out /tmp/x   (one theme into one folder, to try things)

Each card is a plain SVG with CSS animations. The Geist fonts (SIL OFL, see fonts/OFL.txt) are subset and
embedded in every file, so GitHub shows the real type. Edit the CONTENT section and run it again.
"""
import argparse
import base64
import hashlib
import html
import io
import re
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).parent

# ---------------------------------------------------------------- CONTENT
STATUS = 'open to new roles'  # small pulsing pill on the hero card; set to None to hide it

MONOGRAM = 'ng'
HERO_TEXT = 'Backend engineer, Python first. I take messy, business-critical workflows and make them simple and reliable.'
HERO_CHIPS = ['python & django', 'backend + data', 'AI in production', 'Córdoba, AR · UTC−3']

LINKS = [  # (file, label, extra, primary)
    ('btn-linkedin', 'LinkedIn', '', True),
    ('btn-site', 'smiling-boy.com', '', False),
    ('btn-medium', 'Medium', '', False),
    ('btn-leetcode', 'LeetCode', '', False),
    ('btn-email', 'Email', '', False),
]

TERMINAL = [  # (prompt, text, kind)  kind: cmd | strong | out | item
    ('$', 'whoami', 'cmd'),
    ('', 'nico  ·  backend engineer  ·  python since 2015', 'strong'),
    ('', 'I like owning things end to end, from the first call to production.', 'out'),
    ('$', 'cat now.txt', 'cmd'),
    ('→', 'building Tribal: order, pay and pick up at event canteens', 'item'),
    ('→', 'Django, Channels and Mercado Pago, on GCP with Terraform', 'item'),
    ('→', 'two side projects almost ready: a tool for insurance inspectors and an AI job tracker', 'item'),
    ('→', 'open to a long-term backend role with a strong team', 'item'),
]

NUMBERS = [  # (big, what, where)
    ('−90%', 'fraudulent credit intake', 'Mercado Libre'),
    ('−80%', 'feature calculation time', 'Mercado Libre · ~300 features'),
    ('−95%', 'BigQuery query costs', 'Element14'),
    ('15s→3s', 'page load, 800+ posts', 'ProducerSpark'),
]

CAREER = [  # (year, company, what)
    ('2026', 'ProducerSpark', 'owning the backend · DRF → django-ninja · AI standards for a team of 5'),
    ('2024', 'Element14', 'BI and health services on GCP · BigQuery costs down ~95%'),
    ('2023', 'Infineon, via CrossFunctional', 'forecasting and discount pricing workflows in Django'),
    ('2021', 'Mercado Libre', 'ML engineer · ETL and monitoring for the credit lines feature store'),
    ('2018', 'Mercado Libre', 'Flask microservices for payments, credit lines and fraud prevention'),
    ('2015', 'initial commit', 'started writing Python and never stopped'),
]

PROJECTS = [  # (name, tag, description, stack)
    ('Tribal', 'building now', 'Order, pay and pick up at event canteens.', 'Django 5 · Channels · Mercado Pago · Terraform · GCP'),
    ('AdMetricsHub', 'SaaS', 'Analytics for digital advertising.', 'Django Ninja · PostgreSQL · React · BigQuery · AWS'),
    ('Fluxhour', 'SaaS', 'Time tracking and invoicing for freelancers.', 'Django Ninja · React · Material UI · Docker'),
    ('Domum', 'SaaS', 'Construction cost tracking for the Argentine market.', 'Django · PostgreSQL · React'),
]

STACK = [  # (group, items)
    ('daily', ['Python', 'SQL', 'TypeScript']),
    ('backend', ['Django', 'django-ninja', 'DRF', 'Flask', 'Celery', 'Redis']),
    ('data', ['PostgreSQL', 'BigQuery', 'ETL pipelines']),
    ('cloud', ['GCP', 'AWS', 'Docker', 'Terraform', 'CI/CD']),
    ('front', ['React', 'React Native']),
    ('ai', ['OpenAI', 'Claude', 'Gemini', 'MCP', 'Claude Code', 'Codex']),
]

CODE = '''class Nico:
    role = "Senior Software Engineer"
    focus = ["Backend Engineering", "Data Systems", "Product Architecture"]
    location = "Córdoba, Argentina 🇦🇷"
    coding_since = 2015

    daily = [".py", ".sql", ".tsx", ".ipynb"]

    strengths = [
        "end-to-end ownership",
        "startup execution",
        "founder and customer communication",
        "turning ambiguous requirements into shipped features",
    ]

    ask_me_about = [
        "Python",
        "Django",
        "REST APIs",
        "Data pipelines",
        "BigQuery",
        "PostgreSQL",
        "Fintech systems",
        "SaaS architecture",
    ]

    values = [
        "simple designs",
        "clear ownership",
        "maintainable code",
        "reliable systems",
    ]'''

# ---------------------------------------------------------------- LOOK
# Few colors on purpose: background, surfaces, text, one highlight (hi, for fills) and one accent (acc, for text and lines).
THEMES = {
    'papel': dict(  # light: cream paper, pastel yellow, calm French blue
        bg='#FBF7EC', grid='#F2EBDB', surf='#FFFDF7', line='#E7DEC8', term='#FFFDF7',
        txt='#1D2A4D', mut='#58637F', dim='#8C91A5', hi='#F4E19C', on_hi='#1D2A4D', acc='#3A5AA6', glow='#F4E19C', glow_a=.35,
        str='#8A6A12'),
    'noche': dict(  # dark: deep navy, the same yellow and a soft French blue
        bg='#10152A', grid='#161C34', surf='#161D36', line='#262E4D', term='#131931',
        txt='#F3F0E6', mut='#A4AAC4', dim='#6E7595', hi='#F2E19E', on_hi='#141A30', acc='#97AFEB', glow='#97AFEB', glow_a=.12,
        str='#F2E19E'),
    'smiling': dict(  # dark: Smiling Boy's teal black with a pastel version of its cyan
        bg='#071114', grid='#0D1C20', surf='#0C1A1E', line='#183038', term='#0A171A',
        txt='#F2F8F8', mut='#AEB9BE', dim='#6C7E84', hi='#9BDDE8', on_hi='#06171B', acc='#86D5E3', glow='#86D5E3', glow_a=.12,
        str='#C9E9EF'),
}  # str: string literals in the code card
BUILD = {'light': 'papel', 'dark': 'noche'}  # cards/<mode>/ -> theme; the README swaps them with the viewer's GitHub theme

T = THEMES['papel']
OUT = ROOT / 'cards'

FONT_FILES = {'GS': ROOT / 'fonts/Geist.woff2', 'GM': ROOT / 'fonts/GeistMono.woff2'}
BASE_CSS = """
.s{font-family:'GS',-apple-system,'Segoe UI',Helvetica,Arial,sans-serif}
.m{font-family:'GM',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.up{animation:up .7s cubic-bezier(.2,.8,.2,1) both}
@keyframes up{from{opacity:0;transform:translateY(14px)}}
.pop{transform-box:fill-box;transform-origin:center;animation:pop .5s cubic-bezier(.34,1.56,.64,1) both}
@keyframes pop{from{opacity:0;transform:scale(.6)}}
.pulse{transform-box:fill-box;transform-origin:center;opacity:.3;animation:pulse 1.8s ease-out infinite}
@keyframes pulse{from{opacity:.8;transform:scale(1)}to{opacity:0;transform:scale(2.8)}}
.blink{animation:bl 1.1s steps(1) infinite}@keyframes bl{50%{opacity:0}}
"""
REDUCED = '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'

_fonts, _faces = {}, {}


def font_at(key, weight):
    if (key, weight) not in _fonts:
        _fonts[key, weight] = instancer.instantiateVariableFont(TTFont(FONT_FILES[key]), {'wght': weight})
    return _fonts[key, weight]


def width(text, size, weight=400, key='GS', spacing=0.0):
    font = font_at(key, weight)
    cmap, hmtx = font.getBestCmap(), font['hmtx']
    units = sum(hmtx[cmap.get(ord(c), cmap[32])][0] for c in text)
    return units * size / font['head'].unitsPerEm + spacing * len(text)


def wrap(text, size, max_width, weight=400, key='GS'):
    lines, line = [], ''
    for word in text.split():
        test = f'{line} {word}'.strip()
        if line and width(test, size, weight, key) > max_width:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line]


def esc(text):
    return html.escape(text, quote=False)


def font_face(key, text):
    if (key, text) not in _faces:
        font = TTFont(FONT_FILES[key], recalcTimestamp=False)  # same input, same bytes: no noise in git diffs
        subsetter = subset.Subsetter(subset.Options(flavor='woff2', layout_features=['kern', 'liga', 'calt']))
        subsetter.populate(text=text)
        subsetter.subset(font)
        buf = io.BytesIO()
        font.flavor = 'woff2'
        font.save(buf)
        data = base64.b64encode(buf.getvalue()).decode()
        _faces[key, text] = f"@font-face{{font-family:'{key}';src:url(data:font/woff2;base64,{data}) format('woff2');font-weight:100 900}}"
    return _faces[key, text]


def frame(w, h):
    return (f'<defs><pattern id="grid" width="36" height="36" patternUnits="userSpaceOnUse">'
            f'<path d="M36 0H0V36" fill="none" stroke="{T["grid"]}" stroke-width="1"/></pattern>'
            f'<radialGradient id="glow" cx="1" cy="0" r="1"><stop offset="0" stop-color="{T["glow"]}" stop-opacity="{T["glow_a"]}"/>'
            f'<stop offset=".6" stop-color="{T["glow"]}" stop-opacity="0"/></radialGradient></defs>'
            f'<rect width="{w}" height="{h}" rx="20" fill="{T["bg"]}"/><rect width="{w}" height="{h}" rx="20" fill="url(#grid)"/>'
            f'<rect width="{w}" height="{h}" rx="20" fill="url(#glow)"/>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="19.5" fill="none" stroke="{T["line"]}"/>')


def save(name, w, h, label, body, css=''):
    text = html.unescape(''.join(re.findall(r'>([^<>]+)<', body))) + ' 0123456789'
    used = {'GS': 's', 'GM': 'm'}  # font -> CSS class that uses it
    faces = ''.join(font_face(k, text) for k, cls in used.items() if re.search(rf'class="(?:[^"]* )?{cls}(?: [^"]*)?"', body))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
           f'aria-label="{html.escape(label)}">\n<style>{faces}{BASE_CSS}{css}\n{REDUCED}</style>\n{body}\n</svg>\n')
    path = OUT / f'{name}.svg'
    path.write_text(svg)
    print(f'{path}  {len(svg) / 1024:.0f} KB')


def delay(seconds):
    return f'style="animation-delay:{seconds:.2f}s"'


# ---------------------------------------------------------------- CARDS
def hero():
    w, h = 1200, 320
    tx, ty, ts = 58, 82, 150  # monogram tile
    mono_w = width(MONOGRAM, 66, 800, 'GM', spacing=-3)
    mx = tx + (ts - mono_w - 30) / 2
    tile = f'''
<g class="pop" {delay(.05)}><g transform="rotate(-4 {tx + ts / 2} {ty + ts / 2})">
<rect x="{tx}" y="{ty}" width="{ts}" height="{ts}" rx="30" fill="{T["hi"]}"/>
<text x="{mx:.0f}" y="{ty + 98}" class="m" font-size="66" font-weight="800" letter-spacing="-3" fill="{T["on_hi"]}">{esc(MONOGRAM)}</text>
<rect class="blink" x="{mx + mono_w + 4:.0f}" y="{ty + 91}" width="26" height="8" rx="2" fill="{T["on_hi"]}"/></g></g>'''

    x0 = 262
    hola = 'Hola, I’m'
    hola_w = width(hola, 66, 800, spacing=-2.2)
    name_x = x0 + hola_w + 22
    name_w = width('Nico', 66, 800, spacing=-2.2) + 30
    title = (f'<text x="{x0}" y="124" class="s up" font-size="66" font-weight="800" letter-spacing="-2.2" fill="{T["txt"]}" {delay(.1)}>{esc(hola)}</text>'
             f'<g class="up" {delay(.2)}><rect x="{name_x:.0f}" y="64" width="{name_w:.0f}" height="80" rx="14" fill="{T["hi"]}"/>'
             f'<text x="{name_x + 14:.0f}" y="124" class="s" font-size="66" font-weight="800" letter-spacing="-2.2" fill="{T["on_hi"]}">Nico</text></g>')

    sub = ''.join(f'<text x="{x0 + 2}" y="{182 + i * 31}" class="s up" font-size="23" fill="{T["mut"]}" {delay(.3 + i * .06)}>{esc(line)}</text>'
                  for i, line in enumerate(wrap(HERO_TEXT, 23, w - x0 - 60)))

    chips, x = [], x0 + 2
    for i, chip in enumerate(HERO_CHIPS):
        cw = width(chip, 14, 500, 'GM') + 32
        chips.append(f'<g class="up" {delay(.5 + i * .08)}><rect x="{x:.0f}" y="246" width="{cw:.0f}" height="36" rx="18" fill="{T["surf"]}" '
                     f'stroke="{T["acc"] if i == 0 else T["line"]}"/><text x="{x + 16:.0f}" y="269" class="m" font-size="14" font-weight="500" '
                     f'fill="{T["acc"] if i == 0 else T["txt"]}">{esc(chip)}</text></g>')
        x += cw + 12

    status = ''
    if STATUS:
        sw = width(STATUS, 14, 600, 'GM') + 54
        sx = w - 44 - sw
        status = (f'<g class="up" {delay(.8)}><rect x="{sx:.0f}" y="36" width="{sw:.0f}" height="36" rx="18" fill="{T["surf"]}" stroke="{T["line"]}"/>'
                  f'<circle class="pulse" cx="{sx + 22:.0f}" cy="54" r="5" fill="{T["acc"]}"/><circle cx="{sx + 22:.0f}" cy="54" r="5" fill="{T["acc"]}"/>'
                  f'<text x="{sx + 36:.0f}" y="59" class="m" font-size="14" font-weight="600" fill="{T["txt"]}">{esc(STATUS)}</text></g>')

    label = f"Hola, I'm Nico. {HERO_TEXT} " + ', '.join(HERO_CHIPS) + (f'. Status: {STATUS}.' if STATUS else '')
    save('hero', w, h, label, frame(w, h) + tile + title + sub + ''.join(chips) + status)


def buttons():
    for name, label, extra, primary in LINKS:
        bw = width(label, 15, 700, 'GM') + (width(extra, 13, 400, 'GM') + 10 if extra else 0) + 58
        fg, bg, bd = (T['on_hi'], T['hi'], T['hi']) if primary else (T['txt'], T['surf'], T['line'])
        extra_svg = f'<tspan font-weight="400" font-size="13" fill="{T["mut"]}" dx="10">{esc(extra)}</tspan>' if extra else ''
        body = (f'<rect x="1" y="1" width="{bw - 2:.0f}" height="44" rx="12" fill="{bg}" stroke="{bd}"/>'
                f'<text x="16" y="28" class="m" font-size="15" font-weight="700" fill="{fg}">{esc(label)}{extra_svg}</text>'
                f'<text x="{bw - 28:.0f}" y="28" class="m arrow" font-size="15" font-weight="700" fill="{T["on_hi"] if primary else T["acc"]}">↗</text>')
        css = '.arrow{animation:nudge 2.4s ease-in-out infinite}@keyframes nudge{0%,70%,100%{transform:none}80%{transform:translate(2px,-2px)}}'
        save(name, round(bw), 46, f'{label} {extra}'.strip(), body, css)


def terminal():
    w = 1200
    y, rows = 118, []
    for i, (prompt, text, kind) in enumerate(TERMINAL):
        if kind == 'cmd' and i:
            y += 14
        tc = {'cmd': T['txt'], 'strong': T['txt'], 'out': T['mut'], 'item': T['txt']}[kind]
        weight = 700 if kind in ('cmd', 'strong') else 400
        rows.append(f'<g class="ty" {delay(.4 + i * .38)}>' +
                    (f'<text x="64" y="{y}" class="m" font-size="18" font-weight="700" fill="{T["acc"]}">{prompt}</text>' if prompt else '') +
                    f'<text x="{92 if prompt else 64}" y="{y}" class="m" font-size="18" font-weight="{weight}" fill="{tc}">{esc(text)}</text></g>')
        y += 35
    y += 12
    rows.append(f'<g class="ty" {delay(.4 + len(TERMINAL) * .38)}><text x="64" y="{y}" class="m" font-size="18" font-weight="700" fill="{T["acc"]}">$</text>'
                f'<rect x="92" y="{y - 16}" width="11" height="21" fill="{T["acc"]}" class="blink"/></g>')
    h = y + 52
    dots = ''.join(f'<circle cx="{52 + k * 21}" cy="54" r="6.5" fill="{T["acc"]}" fill-opacity="{a}"/>' for k, a in enumerate((.3, .55, 1)))
    body = frame(w, h) + f'''
<rect x="24" y="24" width="{w - 48}" height="{h - 48}" rx="14" fill="{T["term"]}" stroke="{T["line"]}"/>{dots}
<text x="{w / 2:.0f}" y="59" class="m" font-size="14" fill="{T["dim"]}" text-anchor="middle">nico@cordoba: ~</text>
<line x1="24" y1="80" x2="{w - 24}" y2="80" stroke="{T["line"]}"/>
{''.join(rows)}'''
    css = '.ty{animation:ty .55s steps(22) both}@keyframes ty{from{clip-path:inset(0 100% 0 0)}}'
    label = 'Terminal. whoami: ' + ' '.join(t for _, t, _ in TERMINAL[1:3]) + ' Now: ' + '; '.join(t for _, t, k in TERMINAL if k == 'item')
    save('terminal', w, h, label, body, css)


def numbers():
    w, h = 1200, 330
    tile_w = (w - 96 - 3 * 20) / 4
    tiles = []
    for i, (big, what, where) in enumerate(NUMBERS):
        x = 48 + i * (tile_w + 20)
        size = 60 if width(big, 60, 800, spacing=-2) < tile_w - 44 else 48
        tiles.append(f'''<g class="up" {delay(.15 + i * .1)}><rect x="{x:.0f}" y="112" width="{tile_w:.0f}" height="170" rx="16" fill="{T["surf"]}" stroke="{T["line"]}"/>
<text x="{x + 22:.0f}" y="{180 if size == 60 else 176}" class="s" font-size="{size}" font-weight="800" letter-spacing="-2" fill="{T["acc"]}">{esc(big)}</text>
<rect x="{x + 22:.0f}" y="200" width="{tile_w - 44:.0f}" height="4" rx="2" fill="{T["line"]}"/><rect x="{x + 22:.0f}" y="200" width="{tile_w - 44:.0f}" height="4" rx="2" fill="{T["hi"]}" class="bar" {delay(.5 + i * .12)}/>
<text x="{x + 22:.0f}" y="236" class="s" font-size="17" font-weight="600" fill="{T["txt"]}">{esc(what)}</text>
<text x="{x + 22:.0f}" y="260" class="m" font-size="13" fill="{T["mut"]}">{esc(where)}</text></g>''')
    body = frame(w, h) + f'''
<text x="48" y="74" class="s up" font-size="34" font-weight="800" letter-spacing="-1" fill="{T["txt"]}">Some numbers from production</text>
<text x="{w - 48}" y="72" class="m up" font-size="14" fill="{T["dim"]}" text-anchor="end">approximate · real projects</text>
{''.join(tiles)}'''
    css = '.bar{transform-box:fill-box;transform-origin:left;animation:grow 1s cubic-bezier(.2,.8,.2,1) both}@keyframes grow{from{transform:scaleX(0)}}'
    label = 'Some numbers from production: ' + '; '.join(f'{b} {wh} ({wr})' for b, wh, wr in NUMBERS)
    save('numbers', w, h, label, body, css)


def career():
    w, row_h, top = 1200, 66, 128
    h = top + row_h * len(CAREER) + 24
    gx = 72
    rows = []
    for i, (year, company, what) in enumerate(CAREER):
        y = top + i * row_h
        sha = hashlib.sha1(f'{year}{company}{what}'.encode()).hexdigest()[:7]
        cw = width(company, 20, 700)
        tag = f'<text x="{254 + cw + 14:.0f}" y="{y + 6}" class="m" font-size="14" font-weight="600" fill="{T["acc"]}">(HEAD → now)</text>' if i == 0 else ''
        dot = (f'<circle class="pulse" cx="{gx}" cy="{y}" r="8" fill="{T["acc"]}"/><circle cx="{gx}" cy="{y}" r="8" fill="{T["hi"]}" stroke="{T["acc"]}" stroke-width="3"/>'
               if i == 0 else f'<circle cx="{gx}" cy="{y}" r="7" fill="{T["bg"]}" stroke="{T["acc"]}" stroke-width="3"/>')
        rows.append(f'''<g class="up" {delay(.3 + i * .14)}>{dot}
<text x="104" y="{y + 6}" class="m" font-size="15" font-weight="600" fill="{T["acc"]}">{sha}</text>
<text x="190" y="{y + 6}" class="m" font-size="15" fill="{T["mut"]}">{year}</text>
<text x="254" y="{y + 6}" class="s" font-size="20" font-weight="700" fill="{T["txt"]}">{esc(company)}</text>{tag}
<text x="254" y="{y + 32}" class="m" font-size="14.5" fill="{T["mut"]}">{esc(what)}</text></g>''')
    trunk = row_h * (len(CAREER) - 1)
    body = frame(w, h) + f'''
<text x="48" y="74" class="m up" font-size="26" font-weight="700" fill="{T["txt"]}"><tspan fill="{T["acc"]}">$</tspan> git log --oneline career</text>
<line x1="{gx}" y1="{top}" x2="{gx}" y2="{top + trunk}" stroke="{T["line"]}" stroke-width="3"/>
<line x1="{gx}" y1="{top}" x2="{gx}" y2="{top + trunk}" stroke="{T["acc"]}" stroke-opacity=".5" stroke-width="3" class="trunk"/>
{''.join(rows)}'''
    css = f'.trunk{{stroke-dasharray:{trunk};animation:draw 1.4s cubic-bezier(.2,.8,.2,1) .2s both}}@keyframes draw{{from{{stroke-dashoffset:{trunk}}}}}'
    label = 'Career as a git log: ' + '; '.join(f'{y} {c}: {wh}' for y, c, wh in CAREER)
    save('career', w, h, label, body, css)


def projects():
    w, h = 1200, 470
    tile_w, tile_h = (w - 96 - 20) / 2, 158
    tiles = []
    for i, (name, tag, desc, stack) in enumerate(PROJECTS):
        x = 48 + (i % 2) * (tile_w + 20)
        y = 112 + (i // 2) * (tile_h + 20)
        tw = width(tag, 13, 600, 'GM') + 24
        live = tag == 'building now'
        tiles.append(f'''<g class="up" {delay(.15 + i * .1)}><rect x="{x:.0f}" y="{y:.0f}" width="{tile_w:.0f}" height="{tile_h}" rx="16" fill="{T["surf"]}" stroke="{T["acc"] if live else T["line"]}"/>
<rect x="{x:.0f}" y="{y + 26:.0f}" width="4" height="34" rx="2" fill="{T["acc"]}"/>
<text x="{x + 26:.0f}" y="{y + 54:.0f}" class="s" font-size="28" font-weight="800" letter-spacing="-.8" fill="{T["txt"]}">{esc(name)}</text>
<rect x="{x + tile_w - 22 - tw:.0f}" y="{y + 30:.0f}" width="{tw:.0f}" height="28" rx="14" fill="{T["hi"] if live else 'none'}" stroke="{T["hi"] if live else T["line"]}"/>
<text x="{x + tile_w - 22 - tw / 2:.0f}" y="{y + 49:.0f}" class="m" font-size="13" font-weight="600" fill="{T["on_hi"] if live else T["mut"]}" text-anchor="middle">{esc(tag)}</text>
<text x="{x + 26:.0f}" y="{y + 94:.0f}" class="s" font-size="18" fill="{T["mut"]}">{esc(desc)}</text>
<text x="{x + 26:.0f}" y="{y + 128:.0f}" class="m" font-size="13.5" fill="{T["dim"]}">{esc(stack)}</text></g>''')
    body = frame(w, h) + f'''
<text x="48" y="74" class="s up" font-size="34" font-weight="800" letter-spacing="-1" fill="{T["txt"]}">Things I’ve built</text>
<text x="{w - 48}" y="72" class="m up" font-size="14" fill="{T["dim"]}" text-anchor="end">via Smiling Boy, my own practice</text>
{''.join(tiles)}'''
    label = 'Things I have built: ' + '; '.join(f'{n} ({t}): {d} {s}' for n, t, d, s in PROJECTS)
    save('projects', w, h, label, body)


def stack():
    w, top, row_h = 1200, 118, 50
    h = top + row_h * len(STACK) + 20
    rows, k = [], 0
    for i, (group, items) in enumerate(STACK):
        y = top + i * row_h
        rows.append(f'<text x="48" y="{y + 24}" class="m up" font-size="14" font-weight="600" fill="{T["acc"]}" {delay(.1 + i * .06)}>{group}</text>')
        x = 170
        for item in items:
            cw = width(item, 15, 500, 'GM') + 40
            rows.append(f'<g class="pop" {delay(.2 + k * .035)}><rect x="{x:.0f}" y="{y}" width="{cw:.0f}" height="36" rx="10" fill="{T["surf"]}" stroke="{T["line"]}"/>'
                        f'<circle cx="{x + 16:.0f}" cy="{y + 18}" r="4.5" fill="{T["acc"]}" fill-opacity="{1 if i == 0 else .55}"/>'
                        f'<text x="{x + 28:.0f}" y="{y + 23.5}" class="m" font-size="15" font-weight="500" fill="{T["txt"]}">{esc(item)}</text></g>')
            x += cw + 10
            k += 1
    body = frame(w, h) + f'''
<text x="48" y="74" class="s up" font-size="34" font-weight="800" letter-spacing="-1" fill="{T["txt"]}">What I work with</text>
<line x1="150" y1="{top - 6}" x2="150" y2="{h - 34}" stroke="{T["line"]}"/>
{''.join(rows)}'''
    label = 'What I work with: ' + '; '.join(f'{g}: {", ".join(it)}' for g, it in STACK)
    save('stack', w, h, label, body)


TOKENS = re.compile(r'(?P<str>"[^"]*")|(?P<num>\b\d+\b)|(?P<kw>\bclass\b)|(?P<punct>[\[\]=,:])|(?P<name>\w+)|(?P<sp> +)|(?P<other>.)')


def code():
    w, size, lh, top, cx = 1200, 16.5, 25, 132, 120
    char = width('x', size, 400, 'GM')
    lines = CODE.splitlines()
    h = top + lh * len(lines) + 40
    colors = {'str': T['str'], 'num': T['acc'], 'kw': T['acc'], 'punct': T['mut'], 'name': T['txt'], 'other': T['txt']}
    rows = []
    for i, line in enumerate(lines):
        y = top + i * lh
        indent = len(line) - len(line.lstrip(' '))
        row = [f'<text x="96" y="{y}" class="m" font-size="{size}" fill="{T["dim"]}" text-anchor="end">{i + 1}</text>']
        if line.strip():
            spans, col, after_class = [], indent, False
            for m in TOKENS.finditer(line[indent:]):
                kind, tok = m.lastgroup, m.group()
                if kind == 'sp':
                    col += len(tok)
                    continue
                x = cx + col * char
                if after_class and kind == 'name':  # the class name gets the same yellow marker as the hero
                    row.append(f'<rect x="{x - 5:.1f}" y="{y - 17}" width="{len(tok) * char + 10:.1f}" height="24" rx="5" fill="{T["hi"]}"/>')
                    spans.append(f'<text x="{x:.1f}" y="{y}" class="m" font-size="{size}" font-weight="700" fill="{T["on_hi"]}">{esc(tok)}</text>')
                else:
                    bold = ' font-weight="700"' if kind == 'kw' else ''
                    spans.append(f'<text x="{x:.1f}" y="{y}" class="m" font-size="{size}"{bold} fill="{colors[kind]}">{esc(tok)}</text>')
                after_class = kind == 'kw'
                col += len(tok)
            row += spans
        rows.append(f'<g class="ln" {delay(.35 + i * .045)}>{"".join(row)}</g>')
    last = lines[-1]
    cursor_x = cx + len(last) * char + 4
    rows.append(f'<rect x="{cursor_x:.1f}" y="{top + (len(lines) - 1) * lh - 16}" width="9" height="21" fill="{T["acc"]}" class="blink"/>')
    dots = ''.join(f'<circle cx="{52 + k * 21}" cy="54" r="6.5" fill="{T["acc"]}" fill-opacity="{a}"/>' for k, a in enumerate((.3, .55, 1)))
    tab_w = width('nico.py', 14, 600, 'GM') + 40
    body = frame(w, h) + f'''
<rect x="24" y="24" width="{w - 48}" height="{h - 48}" rx="14" fill="{T["term"]}" stroke="{T["line"]}"/>{dots}
<rect x="124" y="34" width="{tab_w:.0f}" height="46" rx="8" fill="{T["surf"]}" stroke="{T["line"]}"/><rect x="124" y="76" width="{tab_w:.0f}" height="6" fill="{T["term"]}"/>
<rect x="136" y="76" width="{tab_w - 24:.0f}" height="3" rx="1.5" fill="{T["acc"]}"/>
<text x="{124 + tab_w / 2:.0f}" y="62" class="m" font-size="14" font-weight="600" fill="{T["txt"]}" text-anchor="middle">nico.py</text>
<text x="{w - 52}" y="59" class="m" font-size="13" fill="{T["dim"]}" text-anchor="end">python · utf-8</text>
<line x1="24" y1="80" x2="{w - 24}" y2="80" stroke="{T["line"]}"/>
<line x1="108" y1="80" x2="108" y2="{h - 24}" stroke="{T["line"]}"/>
{''.join(rows)}'''
    css = '.ln{animation:ln .45s cubic-bezier(.2,.8,.2,1) both}@keyframes ln{from{opacity:0;transform:translateX(-10px)}}'
    save('code', w, h, 'nico.py: ' + ' '.join(CODE.split()), body, css)


def build(theme, out):
    global T, OUT
    T, OUT = THEMES[theme], Path(out)
    OUT.mkdir(parents=True, exist_ok=True)
    for card in (hero, buttons, terminal, code, numbers, career, projects, stack):
        card()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--theme', choices=THEMES)
    parser.add_argument('--out')
    args = parser.parse_args()
    if args.theme:
        build(args.theme, args.out or ROOT / 'cards' / args.theme)
    else:
        for mode, theme in BUILD.items():
            build(theme, ROOT / 'cards' / mode)
