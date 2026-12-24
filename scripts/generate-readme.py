"""Builds README.md, preview.html and every image except stats/ (generate-stats.mjs owns that).

Add a live project: add a line to PROJECTS, then run  python scripts/generate-readme.py
Needs: pip install fonttools brotli. Text is drawn as outlines so the font looks the same everywhere.
"""
import hashlib, math, re
from html import escape
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parent.parent
BG, PANEL, LINE, ICE, SUB = '#05070F', '#0A0F1E', '#24304F', '#EAF1FF', '#93A4C8'
CYAN, BLUE, PINK = '#5CF2FF', '#6C7BFF', '#FF6BD6'

# file, name, what it is, url, icon (48x48 line art)
PROJECTS = [
    ('egnconnectx', 'EGN ConnectX', 'Education leadership summit', 'https://egnconnectx.com/',
     'M24 24L9 11M24 24L40 13M24 24L12 39M24 24L38 37M9 11L40 13M12 39L38 37M20 24a4 4 0 1 0 8 0a4 4 0 1 0-8 0M6 11a3 3 0 1 0 6 0a3 3 0 1 0-6 0M37 13a3 3 0 1 0 6 0a3 3 0 1 0-6 0M9 39a3 3 0 1 0 6 0a3 3 0 1 0-6 0M35 37a3 3 0 1 0 6 0a3 3 0 1 0-6 0'),
    ('egn-floor-plan', 'EGN 3D Floor Plan', 'Interactive event venue', 'https://egn-connectx-3d-design.vercel.app/',
     'M24 6L44 17L24 28L4 17ZM4 17V31L24 42V28M24 42L44 31V17M14 11.500L34 22.500V36.500M34 11.500L14 22.500'),
    ('altuseducation', 'Altus Education', 'Online AI and data courses', 'https://altuseducation.in/',
     'M24 9L45 19L24 29L3 19ZM12 24V34C12 40 36 40 36 34V24M41 21V35'),
    ('studynlearn', 'StudynLearn', 'Smart classroom solutions', 'https://studynlearn.com/',
     'M24 13C18 7 9 7 4 9V38C9 36 18 36 24 41C30 36 39 36 44 38V9C39 7 30 7 24 13ZM24 13V41M10 17H18M10 24H18M30 17H38M30 24H38'),
    ('smartschool', 'SmartSchool', 'EdTech for schools', 'https://smartschoolonline.in/',
     'M5 42H43M9 42V21L24 9L39 21V42M19 42V31H29V42M24 9V3H33V7H24M21 22a3 3 0 1 0 6 0a3 3 0 1 0-6 0'),
    ('experience-center', 'Experience Center', 'SmartSchool classroom tech store', 'https://smartschool-experience-center.vercel.app/',
     'M4 8H44V34H4ZM24 34V42M14 42H34M11 26L18 18L24 24L36 14M30 14H36V20'),
    ('snlsolutions', 'SNL Solutions', 'Studio and smart class setups', 'https://snlsolution.com/',
     'M4 14H31V34H4ZM31 21L44 14V34L31 27M12 24a5 5 0 1 0 10 0a5 5 0 1 0-10 0M10 14V8H22V14'),
    ('shivgn', 'Shivgn International', 'Window to Indian manufacturing', 'https://www.shivgn.com/',
     'M4 42V20L16 28V20L28 28V20L40 28V42ZM36 25V6H42V29M11 35H16M22 35H27M33 35H36'),
    ('fairtek', 'Fairtek', 'Electrical switchgear', 'https://fairtekgroup.com/',
     'M27 4L11 27H23L20 44L37 20H25ZM5 14V8H11M43 34V40H37'),
    ('lendingbazaar', 'Lending Bazaar', 'Financial distribution', 'https://lendingbazaar.in/',
     'M6 12a14 5 0 1 0 28 0a14 5 0 1 0-28 0M6 12V21C6 28 34 28 34 21V12M6 21V30C6 37 34 37 34 30V21M40 40V24M35 29L40 23L45 29'),
    ('thinkgrid', 'ThinkGrid', 'Whiteboard and mind map tool', 'https://thinkgrid-sage.vercel.app/',
     'M17 18H31V30H17ZM4 5H15V13H4ZM33 5H44V13H33ZM4 35H15V43H4ZM33 35H44V43H33ZM15 10L20 18M33 10L28 18M15 38L20 30M33 38L28 30'),
    ('portfolio', 'My Portfolio', 'Selected design and web work', 'https://niranjan-portfolio-bice.vercel.app/',
     'M24 4L42 14V34L24 44L6 34V14ZM6 14L24 24L42 14M24 24V44'),
]
STACK = [('Frontend', 'React, Next.js, Tailwind'), ('Motion', 'Framer Motion'), ('Backend', 'Python, MySQL, PostgreSQL'),
         ('AI', 'ChatGPT, Claude, Claude Code'), ('Design', 'Figma, UI/UX Systems')]
LINKS = [('portfolio', 'Portfolio', 'https://niranjan-portfolio-bice.vercel.app'),
         ('linkedin', 'LinkedIn', 'https://www.linkedin.com/in/niranjan-k-a83517229'),
         ('email', 'Email', 'mailto:niranjan991100@gmail.com')]

FONTS = {k: TTFont(ROOT / f'fonts/{k}.woff2') for k in ('display', 'text')}


def text(s, x, y, size, fill, font='text', max_w=None, anchor='start', track=0):
    f = FONTS[font]
    cmap, glyphs, hmtx = f.getBestCmap(), f.getGlyphSet(), f['hmtx']
    names = [cmap[ord(c)] for c in s]
    k = size / f['head'].unitsPerEm
    width = sum(hmtx[n][0] * k + track for n in names) - track
    if max_w and width > max_w:
        return text(s, x, y, size * max_w / width, fill, font, None, anchor, track)
    x -= {'start': 0, 'middle': width / 2, 'end': width}[anchor]
    pen = SVGPathPen(glyphs, ntos=lambda v: f'{v:.1f}'.rstrip('0').rstrip('.'))
    for n in names:
        glyphs[n].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += hmtx[n][0] * k + track
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def svg(w, h, title, body, css=''):
    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="t">
<title id="t">{escape(title)}</title>
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{CYAN}"/><stop offset=".55" stop-color="{BLUE}"/><stop offset="1" stop-color="{PINK}"/></linearGradient></defs>
{f'<style>{css}</style>' if css else ''}{body}
</svg>
'''


def frame(w, h, cut, fill=PANEL, stroke=LINE):
    """Panel with two opposite corners cut off."""
    return f'<path d="M1 1H{w-cut}L{w-1} {cut}V{h-1}H{cut}L1 {h-cut}Z" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'


def hero():
    cx, cy, r = 668, 218, 136
    css = '''.m{transform-box:view-box;transform-origin:0 0;animation:spin 18s cubic-bezier(.37,0,.63,1) infinite alternate}
@keyframes spin{from{transform:scaleX(1)}to{transform:scaleX(-1)}}
.s{animation:orbit linear infinite}@keyframes orbit{to{offset-distance:100%}}
@media (prefers-reduced-motion:reduce){.m,.s{animation-play-state:paused}}'''
    # A sphere's meridian seen side-on is an ellipse whose width follows a sine, so an eased scaleX reads as rotation.
    n = 9
    meridians = ''.join(f'<circle class="m" r="{r}" vector-effect="non-scaling-stroke" style="animation-delay:{-36*i/(2*n):.2f}s"/>' for i in range(n))
    lats = ''.join(f'<path d="M{-r*math.cos(a):.1f} {r*math.sin(a):.1f}H{r*math.cos(a):.1f}"/>' for a in (math.radians(d) for d in range(-75, 76, 15)))
    orbits = [(194, 50, 26), (182, 66, 34), (168, 34, 21)]
    rings = sats = ''
    for o, (rx, ry, dur) in enumerate(orbits):
        d = f'M{-rx} 0A{rx} {ry} 0 1 1 {rx} 0A{rx} {ry} 0 1 1 {-rx} 0'
        turn = (0, 48, -52)[o]
        cnt = len(PROJECTS) // 3 + (o < len(PROJECTS) % 3)
        dots = ''.join(f'<g class="s" style="offset-path:path(\'{d}\');offset-distance:{100*i/cnt:.0f}%;animation-duration:{dur}s;animation-delay:{-dur*i/cnt:.2f}s">'
                       f'<circle r="9" fill="{CYAN}" opacity=".18"/><circle r="3.6" fill="{ICE}"/></g>' for i in range(cnt))
        rings += f'<g transform="rotate({turn})"><path d="{d}" fill="none" stroke="{SUB}" stroke-opacity=".45"/>{dots}</g>'
    stars = ''.join(f'<circle cx="{(i*197+61)%872+4}" cy="{(i*113+29)%432+4}" r="{(.6,.9,1.3)[i%3]}" opacity="{(.25,.45,.7)[i%3]}"/>' for i in range(70)
                    if not ((i*197+61)%872 < 450 and 45 < (i*113+29)%432 < 415))  # keep stars off the text
    body = f'''{frame(880, 440, 34, BG)}
<g fill="{ICE}">{stars}</g>
<radialGradient id="a"><stop offset=".55" stop-color="{BLUE}" stop-opacity=".05"/><stop offset=".78" stop-color="{BLUE}" stop-opacity=".42"/><stop offset="1" stop-color="{BLUE}" stop-opacity="0"/></radialGradient>
<g transform="translate({cx} {cy}) rotate(-20)">
<circle r="{r*1.28:.0f}" fill="url(#a)"/><circle r="{r}" fill="{BG}" fill-opacity=".72"/>
<linearGradient id="w" gradientUnits="userSpaceOnUse" x1="{-r}" y1="{-r}" x2="{r}" y2="{r}"><stop stop-color="{CYAN}"/><stop offset=".5" stop-color="{BLUE}"/><stop offset="1" stop-color="{PINK}"/></linearGradient>
<g fill="none" stroke="url(#w)" stroke-width="1.1"><g stroke-opacity=".8">{meridians}</g><g stroke-opacity=".45">{lats}</g><circle r="{r}" stroke-width="2"/></g>
{rings}</g>
{text('Niranjan', 42, 118, 72, ICE, 'display', 400)}
{text('Kumar', 42, 192, 72, ICE, 'display', 400)}
<path d="M44 224H132L142 234H300" fill="none" stroke="url(#g)" stroke-width="4"/>
{text('Frontend Dev', 44, 286, 36, ICE)}
{text('AI Product Builder', 44, 328, 36, CYAN)}
{text('SmartSchool Education Ltd, Noida', 44, 376, 24, SUB)}
{text('Building · Learning · Shipping', 44, 406, 24, SUB)}'''
    return svg(880, 440, 'Niranjan Kumar, Frontend Dev and AI Product Builder', body, css)


def card(name, what, url, icon):
    dom = re.sub(r'^https://(www\.)?|/$', '', url)
    return svg(410, 140, f'{name}: {what}. {dom}', f'''{frame(410, 140, 20)}
<path d="M1 34V1H60" fill="none" stroke="url(#g)" stroke-width="3"/>
<g transform="translate(20 42) scale(1.17)"><path d="{icon}" fill="none" stroke="url(#g)" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"/></g>
{text(name, 94, 50, 24, ICE, 'display', 296)}
{text(what, 94, 82, 21, SUB, max_w=292)}
{text(dom, 94, 112, 19, CYAN, max_w=292)}''')


def heading(s):
    return svg(410, 56, s, f'<path d="M1 1H398L409 12V55H12L1 44Z" fill="{BG}" stroke="{LINE}" stroke-width="1.5"/><path d="M18 18L28 28L18 38M31 18L41 28L31 38" fill="none" stroke="url(#g)" stroke-width="3.5"/>{text(s, 58, 38, 27, ICE, "display")}')


def stack():
    rows = ''
    for i, (k, v) in enumerate(STACK):
        y = 62 + i * 66
        rows += text(k, 36, y + 2, 28, CYAN, 'display') + text(v, 286, y + 3, 34, ICE)
        if i:
            rows += f'<path d="M36 {y-39}H844" stroke="{LINE}"/>'
    return svg(880, 376, 'Stack. ' + '. '.join(f'{k}: {v}' for k, v in STACK), frame(880, 376, 26) + rows)


def button(s):
    return svg(172, 46, s, frame(172, 46, 12, PANEL, 'url(#g)') + text(s, 86, 30, 19, ICE, 'display', anchor='middle'))


def write(rel, s):
    p = ROOT / rel
    p.parent.mkdir(exist_ok=True)
    p.write_text(s, encoding='utf-8', newline='\n')


write('hero/hero.svg', hero())
for f, name, what, url, icon in PROJECTS:
    write(f'projects/{f}.svg', card(name, what, url, icon))
heads = {'projects': f'{len(PROJECTS)} Live Projects', 'stack': 'Stack', 'stats': 'GitHub Stats'}
for f, s in heads.items():
    write(f'ui/heading-{f}.svg', heading(s))
for f, s, _ in LINKS:
    write(f'ui/link-{f}.svg', button(s))
write('ui/stack.svg', stack())

readme = ROOT / 'README.md'
m = re.search(r'stats/dark\.svg(\?v=\w+)?', readme.read_text(encoding='utf-8'))
stats_v = (m and m.group(1)) or ''


def head(f):
    return f'<h3 align="center"><img src="ui/heading-{f}.svg" width="410" alt="{heads[f]}"></h3>'


body = '\n'.join([
    '<a href="https://github.com/niranjan910"><img src="hero/hero.svg" width="100%" alt="Niranjan Kumar, Frontend Dev and AI Product Builder at SmartSchool Education Ltd, Noida, India"></a>',
    '<p align="center">',
    *[f'<a href="{u}"><img src="ui/link-{f}.svg" width="172" alt="{s}"></a>' for f, s, u in LINKS],
    '<br><a href="mailto:niranjan991100@gmail.com">niranjan991100@gmail.com</a> &nbsp;·&nbsp; +91 96411 43646',
    '</p>',
    head('projects'),
    # Fixed width: two per row on a laptop, one per row on a phone.
    '<p align="center">',
    *[f'<a href="{u}"><img src="projects/{f}.svg" width="410" alt="{n}: {w}"></a>' for f, n, w, u, _ in PROJECTS],
    '</p>',
    head('stack'),
    f'<img src="ui/stack.svg" width="100%" alt="{"; ".join(f"{k}: {v}" for k, v in STACK)}">',
    head('stats'),
    f'<img src="stats/dark.svg{stats_v}" width="100%" alt="GitHub stats for niranjan910">',
]) + '\n'
# GitHub and browsers cache images by URL, so tie each URL to the file's content.
body = re.sub(r'src="((?:hero|projects|ui)/[^"]+)"', lambda m: f'src="{m[1]}?v={hashlib.sha1((ROOT / m[1]).read_bytes()).hexdigest()[:8]}"', body)
write('README.md', body)
write('preview.html', '''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>README preview</title>
<style>:root{color-scheme:light dark}body{max-width:846px;margin:auto;padding:24px 16px;font:16px/1.5 "Segoe UI",sans-serif;background:light-dark(#fff,#0d1117);color:light-dark(#1f2328,#f0f6fc)}img{max-width:100%}a{color:light-dark(#0969da,#4493f8)}h3{margin:24px 0 16px}</style>
''' + body + '</html>\n')
