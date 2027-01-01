"""Draws the profile artwork into ./art (dark and light).

    pip install fonttools uharfbuzz
    python tools/build.py

The opening is the real street network of South Mumbai. Dijkstra's algorithm runs over it here,
and the SVG replays the search in the order the streets were actually reached.
Street data: (c) OpenStreetMap contributors, ODbL. Lettering: Bricolage Grotesque (tools/fonts, OFL), saved as outlines.
"""
import collections, heapq, io, json, math, os, random, re, urllib.parse, urllib.request
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, CACHE = os.path.join(ROOT, 'art'), os.path.join(ROOT, 'tools', '.cache', 'streets.json')
W = 1000

# ── words ────────────────────────────────────────────────────────────────
NAME = ('Anuj', 'Srivastava')
ROLE = ('Software Engineer II, HERE Technologies', 'I automate how car maps get made.')
LINKS = [('portfolio', 'Portfolio'), ('resume', 'Resume'), ('linkedin', 'LinkedIn'), ('leetcode', 'LeetCode'), ('email', 'Email')]
METRICS = [('90+', 'hours saved a month', 'by pipeline automation'), ('20+', 'bank formats parsed', 'in production'), ('30+', 'root cause analyses', 'Europe, North America'), ('750+', 'LeetCode problems', '1700+ contest rating')]
PROJECTS = [
    ('bankxl', 'BankXL', ('Bank statements to Excel and Tally, with', 'every number proven. Live, with paying users.'), 'Next.js, TypeScript, Supabase, Razorpay'),
    ('stockswabhava', 'StockSwabhava', ('Paper trading that studies the trader,', 'from over-trading to panic selling.'), 'React, FastAPI, SQLAlchemy'),
    ('quillsense', 'QuillSense', ('Paste a link. Get the article as clean text,', 'or as a short summary.'), 'React, Tailwind CSS, Vite'),
    ('satellite', 'Satellite classification', ('Five families of neural network, compared', 'on EuroSAT land-cover images.'), 'Python, TensorFlow, Keras'),
]
CAREER = [('2022', 'Bennett University', 'B.Tech, CSE', '(AI and ML)'), ('2023', 'First client site', 'School of', 'Simple Living'), ('2024', 'Amazon', 'ML Summer School,', 'top 3,000 in India'), ('2025', 'HERE Technologies', 'SDE intern', ''), ('2026', 'HERE Technologies', 'Software Engineer II', 'Mumbai')]
STACK = [('Languages', 'Python, TypeScript, JavaScript, Java, SQL'), ('Frontend', 'Next.js, React, Tailwind CSS'), ('Backend', 'FastAPI, Node.js, PostgreSQL, Supabase'), ('Cloud, CI', 'AWS S3, GitLab CI/CD, Splunk'), ('AI, ML', 'Claude, Gemini and OpenAI APIs, TensorFlow')]
CONTACT = ('Have something', 'worth building?', 'anujsrivastava176@gmail.com')
START, END = (72.8058, 18.9655, 'Breach Candy'), (72.8338, 18.9222, 'Gateway of India')

THEMES = {
    'dark': dict(ink='#F0F3F6', soft='#B6BEC8', mute='#8B949E', line='#30363D', street='#7D8794', lit='#DCE6F2', accent='#FF6B3D', bg='#0D1117'),
    'light': dict(ink='#14181D', soft='#3D4650', mute='#59636E', line='#D1D9E0', street='#8A949F', lit='#1B2733', accent='#D9430F', bg='#FFFFFF'),
}

# ── type ─────────────────────────────────────────────────────────────────
class Face:
    """One cut of the typeface. `opsz` is its optical size and `track` its letter-spacing in ems."""
    def __init__(self, wght, opsz, track, feats=()):
        f = instantiateVariableFont(TTFont(os.path.join(ROOT, 'tools', 'fonts', 'BricolageGrotesque.ttf')), {'wght': wght, 'wdth': 100, 'opsz': opsz})
        b = io.BytesIO(); f.save(b); self.font, self.gs, self.names, self.em = hb.Font(hb.Face(b.getvalue())), f.getGlyphSet(), f.getGlyphOrder(), f['head'].unitsPerEm
        self.track, self.feats = track * self.em, {'kern': True, 'liga': False, **{k: True for k in feats}}
    def shape(self, s):
        if not s: return []
        b = hb.Buffer(); b.add_str(s); b.guess_segment_properties(); hb.shape(self.font, b, self.feats); return [(i.codepoint, p.x_advance + self.track) for i, p in zip(b.glyph_infos, b.glyph_positions)]
    def width(self, s, size): return (sum(a for _, a in self.shape(s)) - (self.track if s else 0)) * size / self.em
    def left(self, ch): p = BoundsPen(self.gs); self.gs[self.names[self.shape(ch)[0][0]]].draw(p); return p.bounds[0]
    def outline(self, gid): p = SVGPathPen(self.gs, lambda v: str(round(v))); self.gs[self.names[gid]].draw(p); return p.getCommands()
# m: the name, h: headlines, l: big figures, s: small headings, r: reading text, t: reading text with equal-width digits
FACES = {'m': Face(600, 68, -.045), 'h': Face(600, 44, -.034), 'l': Face(500, 68, -.042), 's': Face(600, 20, -.018), 'r': Face(400, 16, -.006), 't': Face(400, 16, 0, ['tnum'])}
EDGE = []  # right-hand ends of every line, checked in write()

def text(x, y, s, size, fill, face='r', anchor='start', extra=''):
    f = FACES[face]; w = f.width(s, size); x -= {'start': 0, 'middle': w / 2, 'end': w}[anchor]; k, pen, o = size / f.em, 0, []; EDGE.append((x + w, s))
    if face in 'mhl' and anchor == 'start': x -= f.left(s[0]) * k  # big type starts exactly on the margin
    for g, a in f.shape(s):
        if f.names[g] != 'space': o.append(f'<use href="#{face}{g}"' + (f' x="{round(pen)}"' if round(pen) else '') + '/>')
        pen += a
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.5f} {-k:.5f})" fill="{fill}"{extra}>{"".join(o)}</g>'

def n(v): s = f'{v:.1f}'; return s[:-2] if s.endswith('.0') else s
def write(name, theme, w, h, body, css='', defs='', label=''):
    for end, s in EDGE:
        if end > w + 1 and not name.startswith('hero'): print(f'  too wide: {name} {end:.0f}/{w}: {s}')
    EDGE.clear(); gl = sorted(set(re.findall(r'href="#([a-z])(\d+)"', body)))
    defs += ''.join(f'<path id="{f}{g}" d="{FACES[f].outline(int(g))}"/>' for f, g in gl)
    css += '@media(prefers-reduced-motion:reduce){*{animation:none!important}}' if css else ''
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" fill="none" role="img" aria-label="{label}"><defs>{defs}</defs>' + (f'<style>{css}</style>' if css else '') + body + '</svg>'
    with open(os.path.join(OUT, f'{name}-{theme}.svg'), 'w', encoding='utf-8', newline='\n') as f: f.write(svg)
    return len(svg)
def arrow(x, y, c, s=13, w=2): x = float(x); return f'<path d="M{n(x)} {y}l{s} {-s}M{n(x+s*.25)} {y-s}h{n(s*.75)}v{n(s*.75)}" stroke="{c}" stroke-width="{w}"/>'

# ── the street graph ─────────────────────────────────────────────────────
HW, HH, MPP, LON0, LAT0 = 1000, 600, 9.7, 72.7462, 18.9722
SPEED = dict(motorway=60, trunk=50, primary=42, secondary=34, tertiary=28)
def xy(lon, lat): return (lon - LON0) * 111320 * math.cos(math.radians(18.945)) / MPP, (LAT0 - lat) * 110950 / MPP

def streets():
    if not os.path.exists(CACHE):
        box = '(18.902,72.775,18.984,72.868)'; q = f'[out:json][timeout:50];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$|^(unclassified|residential|living_street)$"]{box};way["natural"="coastline"](18.895,72.77,18.99,72.875);way["railway"="rail"]["service"!~"."]{box};);out body;>;out skel qt;'
        os.makedirs(os.path.dirname(CACHE), exist_ok=True); req = urllib.request.Request('https://overpass-api.de/api/interpreter', urllib.parse.urlencode({'data': q}).encode(), {'User-Agent': 'map-sketch/1.0'}); open(CACHE, 'wb').write(urllib.request.urlopen(req, timeout=60).read())
    d = json.load(open(CACHE, encoding='utf-8'))['elements']
    return {e['id']: xy(e['lon'], e['lat']) for e in d if e['type'] == 'node'}, [e for e in d if e['type'] == 'way']

def search(nodes, ways):
    g = collections.defaultdict(list)
    for w in ways:
        hw = w['tags'].get('highway')
        if not hw: continue
        v = SPEED.get(hw.replace('_link', ''), 18); one = w['tags'].get('oneway') == 'yes' or w['tags'].get('junction') == 'roundabout'
        for a, b in zip(w['nodes'], w['nodes'][1:]):
            l = math.dist(nodes[a], nodes[b]) * MPP; g[a].append((b, l / v, l)); 
            if not one: g[b].append((a, l / v, l))
    near = lambda p: min((k for k in g if len(g[k]) > 1), key=lambda k: math.dist(nodes[k], xy(*p[:2])))
    s, t = near(START), near(END); cost, prev, length, seen, q, order = {s: 0}, {}, {s: 0}, set(), [(0, s)], 0
    while q:
        c, a = heapq.heappop(q)
        if a in seen: continue
        seen.add(a)
        if a == t: break
        for b, dt, l in g[a]:
            if c + dt < cost.get(b, 1e18): cost[b] = c + dt; prev[b] = a; length[b] = length[a] + l; heapq.heappush(q, (c + dt, b))
    path = [t]
    while path[-1] != s: path.append(prev[path[-1]])
    return {k: cost[k] for k in seen}, path[::-1], length[t], cost[t]

def rdp(p, e):
    if len(p) < 3: return p
    (x0, y0), (x1, y1) = p[0], p[-1]; L = math.hypot(x1-x0, y1-y0)
    d = [abs((x1-x0)*(y0-y)-(x0-x)*(y1-y0))/L if L else math.hypot(x-x0, y-y0) for x, y in p[1:-1]]; m = max(d)
    if m <= e: return [p[0], p[-1]]
    i = d.index(m) + 1; return rdp(p[:i+1], e)[:-1] + rdp(p[i:], e)
def rel(p):
    p = [(round(x, 1), round(y, 1)) for x, y in p]; o = f'M{n(p[0][0])} {n(p[0][1])}l'; return o + ' '.join(f'{n(b[0]-a[0])} {n(b[1]-a[1])}' for a, b in zip(p, p[1:]))

def hero(theme, data, small=False):
    c, (nodes, ways, cost, path, length, secs) = THEMES[theme], data; B = 44; top = max(cost.values()); vis = lambda p: any(-20 < x < HW+20 and -20 < y < HH+20 for x, y in p)
    bands, idle, coast, rail, seg = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(list), [], [], 0
    for w in ways:
        tag, ns = w['tags'], w['nodes']; hw = tag.get('highway')
        if not hw:
            p = [nodes[k] for k in ns]
            if vis(p) and min(y for _, y in p) < HH - 40: (coast if tag.get('natural') else rail).append(rel(rdp(p, .3)))
            continue
        cls = 0 if hw.startswith(('motorway', 'trunk', 'primary')) else 1 if hw.startswith(('secondary', 'tertiary')) else 2
        run, last = [ns[0]], None
        def flush(r, b):
            p = rdp([nodes[k] for k in r], .3)
            if len(r) > 1 and vis(p): (idle[cls] if b is None else bands[b][cls]).append(rel(p))
        for a, b in zip(ns, ns[1:]):
            t = None if a not in cost and b not in cost else min(B-1, int(B * (min(cost.get(a, 1e18), cost.get(b, 1e18)) / top) ** .85)); seg += t is not None
            if last is not None and t != last[0]: flush(run, last[0]); run = [a]
            run.append(b); last = (t,)
        flush(run, last[0])
    T, SW, sw = 15, 4.6, (1.35, .95, .6); o = ''
    o += f'<path d="{"".join(coast)}" stroke="{c["mute"]}" stroke-width="1" opacity=".75"/><path d="{"".join(rail)}" stroke="{c["street"]}" stroke-width=".8" stroke-dasharray="1.5 3" opacity=".5"/>'
    for k in sorted(idle): o += f'<path d="{"".join(idle[k])}" stroke="{c["street"]}" stroke-width="{sw[k]}" opacity="{(.5, .4, .3)[k]}"/>'
    for b in sorted(bands):
        o += f'<g class="s" style="animation-delay:{b / B * SW:.2f}s">' + ''.join(f'<path d="{"".join(bands[b][k])}" stroke-width="{sw[k]}"/>' for k in sorted(bands[b])) + '</g>'
    p = [nodes[k] for k in path]; d = rel(rdp(p, .15)); a, z = p[0], p[-1]
    route = f'<path class="r" pathLength="100" d="{d}" stroke="{c["accent"]}" stroke-width="3.4" stroke-linejoin="round" stroke-linecap="round"/><path class="g" pathLength="100" d="{d}" stroke="{c["ink"]}" stroke-width="3.4" stroke-linecap="round"/>'
    marks = f'<circle cx="{n(a[0])}" cy="{n(a[1])}" r="5" fill="{c["bg"]}" stroke="{c["accent"]}" stroke-width="2.6"/><circle class="p" cx="{n(z[0])}" cy="{n(z[1])}" r="6" stroke="{c["accent"]}" stroke-width="1.5"/><circle cx="{n(z[0])}" cy="{n(z[1])}" r="6" fill="{c["accent"]}"/>'
    halo = lambda s: f'<g stroke="{c["bg"]}" stroke-width="400" stroke-linejoin="round">{s}</g>' + s
    fs = 20 if small else 18
    lab = halo(text(a[0]-15, a[1]+6, START[2], fs, c['soft'], 'r', 'end')) + halo(text(z[0]-16, z[1]+7, END[2], fs, c['soft'], 'r', 'end'))
    l1, l2 = f'Fastest route, {length/1000:.1f} km', f'Found by searching {seg:,} real street segments'
    mark = lambda y: f'<path d="M0 {y}h26" stroke="{c["accent"]}" stroke-width="3"/>'
    if small:
        w, h = 500, 988; place = ' transform="translate(-474 306) scale(.97)"'
        words = text(0, 92, NAME[0], 112, c['ink'], 'm') + text(0, 196, NAME[1], 112, c['ink'], 'm') + text(0, 251, ROLE[0], 25.5, c['ink'], 's') + text(0, 285, ROLE[1], 25.5, c['mute']) + mark(h-85) + text(0, h-52, l1, 23, c['ink'], 's') + text(0, h-22, l2, 23, c['mute'])
    else:
        w, h, place = HW, HH, ''
        words = text(0, 138, NAME[0], 112, c['ink'], 'm') + text(0, 242, NAME[1], 112, c['ink'], 'm') + text(0, 302, ROLE[0], 24, c['ink'], 's') + text(0, 335, ROLE[1], 24, c['mute']) + mark(h-80) + text(0, h-46, l1, 19, c['ink'], 's') + text(0, h-20, l2, 19, c['mute'])
    css = (f'.s{{stroke:{c["street"]};opacity:.78;animation:s {T}s linear infinite backwards}}@keyframes s{{0%{{stroke:{c["street"]};opacity:.78}}1%{{stroke:{c["lit"]};opacity:1}}9%{{stroke:{c["lit"]};opacity:.62}}52%{{stroke:{c["lit"]};opacity:.62}}62%,100%{{stroke:{c["street"]};opacity:.78}}}}'
           f'.r{{stroke-dasharray:100;animation:r {T}s linear infinite}}@keyframes r{{0%{{stroke-dashoffset:0;opacity:1}}2%,31%{{stroke-dashoffset:100;opacity:0}}31.1%{{stroke-dashoffset:100;opacity:1;animation-timing-function:cubic-bezier(.5,0,.1,1)}}46%,100%{{stroke-dashoffset:0;opacity:1}}}}'
           f'.g{{stroke-dasharray:1.6 200;stroke-dashoffset:2;animation:g {T}s linear infinite}}@keyframes g{{0%,50%{{stroke-dashoffset:2;opacity:0}}51%{{stroke-dashoffset:2;opacity:1}}73%{{stroke-dashoffset:-99;opacity:1}}74%,100%{{stroke-dashoffset:-99;opacity:0}}}}'
           f'.p{{animation:p 3s ease-out infinite}}@keyframes p{{0%{{r:6px;opacity:.9}}80%,100%{{r:24px;opacity:0}}}}@media(prefers-reduced-motion:reduce){{.g{{display:none}}}}')
    defs = '<linearGradient id="v" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#000"/><stop offset=".13" stop-color="#fff"/><stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient><linearGradient id="h"><stop offset=".86" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000"/></linearGradient>' + f'<mask id="f" maskUnits="userSpaceOnUse" x="0" y="0" width="{HW}" height="{HH}"><rect width="{HW}" height="{HH}" fill="url(#v)"/><rect width="{HW}" height="{HH}" fill="url(#h)"/></mask>'
    return write('hero' + '-small' * small, theme, w, h, f'<g{place}><g mask="url(#f)">{o}</g>{route}{marks}{lab}</g>{words}', css, defs, f'{" ".join(NAME)}. {" ".join(ROLE)} Behind the name, a shortest-path search runs across the real streets of South Mumbai.'), seg

# ── project figures: 380 x 150, drawn in hairlines ───────────────────────
def fig_bankxl(c):
    r, o, css = random.Random(3), '', ''; bal = 48250
    for i in range(6): # raw lines on the left resolve into a checked ledger on the right
        y = 13 + i * 25; x = r.choice((0, 7, 3, 12)); 
        for w in (r.randint(18, 26), r.randint(26, 48), r.randint(12, 22)): o += f'<path d="M{x} {y}h{w}" stroke="{c["mute"]}" stroke-width="3" opacity=".55"/>'; x += w + r.randint(4, 9)
        amt = r.choice((-1, -1, 1)) * r.randint(4, 189) * 50; bal += amt
        o += text(238, y+5, f'{"+" if amt > 0 else "-"}{abs(amt):,}', 16.5, c['soft'], 't', 'end') + text(332, y+5, f'{bal:,}', 16.5, c['ink'], 't', 'end') + f'<path class="k" style="animation-delay:{i*.28:.2f}s" d="M362 {y}l5 5l10 -11" stroke="{c["accent"]}" stroke-width="2.2"/>'
        if i < 5: o += f'<path d="M168 {y+12.5}H378" stroke="{c["line"]}"/>'
    return o, '.k{animation:k 14s linear infinite backwards}@keyframes k{0%{opacity:0}2%,97%{opacity:1}100%{opacity:0}}'
def fig_stock(c):
    r, v, o, px = random.Random(22), 60., '', []
    for i in range(30):
        a = v; v = max(14, min(128, v + r.gauss(1.5, 11))); hi, lo = max(a, v) + r.uniform(2, 9), min(a, v) - r.uniform(2, 9); x = 6 + i * 12.6; up = v >= a
        o += f'<path d="M{n(x)} {n(146-hi)}V{n(146-max(a,v))}M{n(x)} {n(146-min(a,v))}V{n(146-lo)}" stroke="{c["mute"]}"/><rect x="{n(x-3.2)}" y="{n(146-max(a,v))}" width="6.4" height="{n(max(1.5,abs(v-a)))}" stroke="{c["soft"]}" stroke-width="1.1" fill="{c["bg"] if up else c["soft"]}"/>'; px.append((x, 146 - v))
    av = [(px[i][0], sum(p[1] for p in px[max(0, i-5):i+1]) / len(px[max(0, i-5):i+1])) for i in range(30)]
    return o + f'<path class="d" pathLength="100" d="M{"L".join(f"{n(x)} {n(y)}" for x, y in av)}" stroke="{c["accent"]}" stroke-width="2.4" stroke-linejoin="round"/>', '.d{stroke-dasharray:100;animation:d 14s cubic-bezier(.4,0,.2,1) infinite}@keyframes d{0%{stroke-dashoffset:100}22%,100%{stroke-dashoffset:0}}'
def fig_quill(c):
    r, o = random.Random(8), ''; keep = {2: 0, 5: 1, 8: 2}
    for i in range(11):
        y = 5 + i * 14; w = r.randint(118, 178) if i % 4 != 3 else r.randint(50, 90); o += f'<path d="M0 {y}h{w}" stroke="{c["mute"]}" stroke-width="2.6" opacity=".45"/>'
        if i in keep: k = keep[i]; o += f'<path d="M0 {y}h{w}" stroke="{c["accent"]}" stroke-width="2.6"/><path class="c" pathLength="100" style="animation-delay:{k*.25:.2f}s" d="M{w+8} {y}C{w+55} {y} 205 {61+k*16} 244 {61+k*16}" stroke="{c["line"]}" stroke-width="1.4"/><path class="c" pathLength="100" style="animation-delay:{.5+k*.25:.2f}s" d="M250 {61+k*16}h{(128, 110, 82)[k]}" stroke="{c["ink"]}" stroke-width="3.4"/>'
    return o, '.c{stroke-dasharray:100;animation:c 14s ease-in-out infinite backwards}@keyframes c{0%{stroke-dashoffset:100}9%,100%{stroke-dashoffset:0}}'
def fig_sat(c):
    r, o, S = random.Random(12), '', 31.5; defs = ''
    for k, (ang, gap) in enumerate(((0, 4), (45, 5), (90, 7), (135, 3.4), (0, 9))): defs += f'<pattern id="t{k}" width="{gap}" height="{gap}" patternUnits="userSpaceOnUse" patternTransform="rotate({ang})"><path d="M0 0H{gap}" stroke="{c["soft"]}" stroke-width="1.1"/></pattern>'
    g = [[0]*12 for _ in range(5)]
    for y in range(5):
        for x in range(12): g[y][x] = (g[y][x-1] if x and r.random() < .5 else g[y-1][x] if y and r.random() < .55 else r.randrange(6)); k = g[y][x]; o += f'<rect x="{x*S+1}" y="{y*S+1}" width="{S-2}" height="{S-2}" fill="{"url(#t%d)" % k if k < 5 else c["line"]}" opacity=".8"/>'
    stops = [(3, 1), (7, 3), (10, 0), (5, 2), (1, 3)]; kf = ''.join(f'{i*20}%,{i*20+15}%{{transform:translate({x*S}px,{y*S}px)}}' for i, (x, y) in enumerate(stops)) + f'100%{{transform:translate({stops[0][0]*S}px,{stops[0][1]*S}px)}}'
    return o + f'<rect class="b" width="{S}" height="{S}" stroke="{c["accent"]}" stroke-width="2.6" style="transform:translate({3*S}px,{S}px)"/>', '.b{animation:b 11s cubic-bezier(.6,0,.2,1) infinite}@keyframes b{' + kf + '}', defs
FIG = dict(bankxl=fig_bankxl, stockswabhava=fig_stock, quillsense=fig_quill, satellite=fig_sat)

def rule(c, w, y=.75): return f'<path d="M0 {y}H{w}" stroke="{c["line"]}" stroke-width="1.5"/>'

def sections(th, c, small):
    """Everything under the map. `small` is the phone layout: half as wide, so the type reads twice as large."""
    w, tag = (500, '-small') if small else (W, '')
    save = lambda name, h, body, css='', defs='', label='': write(name + tag, th, w, h, body, css, defs, label)
    for k, s in LINKS:
        if small: b = text(100, 62, s, 37, c['ink'], 'r', 'middle')
        else: b = text(0, 46, s, 24, c['ink']) + arrow(FACES['r'].width(s, 24) + 11, 45, c['accent'], 11, 2)
        h = 100 if small else 76; write('link-' + k + tag, th, 200, h, rule(c, 200) + rule(c, 200, h - .75) + b, label=s)
    b, n_, gap, step = '', (2 if small else 4), 250, 182 if small else 196
    for i, (v, l1, l2) in enumerate(METRICS):
        x, y = i % n_ * gap, i // n_ * step; b += text(x, y+90, v, 72, c['ink'], 'l') + text(x, y+130, l1, 21.5, c['ink'], 's') + text(x, y+158, l2, 20.5, c['mute'])
    save('metrics', step * (len(METRICS) // n_) + 4, b, label='. '.join(' '.join(m) for m in METRICS))
    for k, name, lines, stack in PROJECTS:
        f = FIG[k](c); px = 23.4 if small else 22.5
        b = rule(c, w) + text(0, 78, name, 44, c['ink'], 'h') + arrow(FACES['h'].width(name, 44) + 15, 75, c['accent'], 17, 2.8) + ''.join(text(0, 119 + i*32, l, px, c['soft']) for i, l in enumerate(lines)) + text(0, 194, stack, 22 if small else 19, c['mute'])
        save('project-' + k, 462 if small else 240, b + f'<g transform="translate({"0 230) scale(1.3" if small else "622 46"})">{f[0]}</g>', f[1], f[2] if len(f) > 2 else '', f'{name}. {" ".join(lines)}')
    pulse = '.p{animation:p 3s ease-out infinite}@keyframes p{0%{r:7px;opacity:.9}80%,100%{r:24px;opacity:0}}'; last = len(CAREER) - 1
    dot = lambda x, y, now: (f'<circle class="p" cx="{x}" cy="{y}" r="7" stroke="{c["accent"]}" stroke-width="1.5"/>' if now else '') + f'<circle cx="{x}" cy="{y}" r="{7 if now else 5.5}" fill="{c["accent"] if now else c["bg"]}" stroke="{c["accent"] if now else c["mute"]}" stroke-width="2"/>'
    if small:
        b = rule(c, w) + f'<path d="M8 54V{54+last*92}" stroke="{c["mute"]}" stroke-width="1.5"/>'
        for i, (y, t1, t2, t3) in enumerate(CAREER): q = 54 + i*92; b += dot(8, q, i == last).replace('class="p" ', 'opacity="0" ') + text(38, q+10, y, 30, c['ink'], 'l') + text(130, q+9, t1, 26, c['ink'], 's') + text(130, q+41, f'{t2}, {t3}' if t3 == 'Mumbai' else f'{t2} {t3}'.strip(), 21, c['mute'])
        h = 54 + last*92 + 72
    else:
        b = rule(c, w) + f'<path d="M7 72H{last*203+7}" stroke="{c["mute"]}" stroke-width="1.5"/>'; h = 248
        for i, (y, t1, t2, t3) in enumerate(CAREER): x = i*203; b += dot(x+7, 72, i == last) + text(x, 128, y, 32, c['ink'], 'l') + text(x, 163, t1, 20.5, c['ink'], 's') + text(x, 190, t2, 19, c['mute']) + text(x, 214, t3, 19, c['mute'])
    save('career', h, b, pulse, label='. '.join(' '.join(x for x in s if x) for s in CAREER))
    b = rule(c, w)
    for i, (k, v) in enumerate(STACK): b += text(0, 50+i*78, k, 21, c['mute']) + text(0, 81+i*78, v, 24, c['ink']) if small else text(0, 64+i*41, k, 21.5, c['mute']) + text(250, 64+i*41, v, 21.5, c['ink'])
    save('stack', 50 + 5*78 - 14 if small else 270, b, label='. '.join(f'{k}: {v}' for k, v in STACK))
    a, e = (35.5, 29) if small else (54, 27); y = 86 if small else 100
    mid = FACES['h'].width(CONTACT[0] + ' ', a) + FACES['h'].track * a / 1000
    save('contact', y + 84, rule(c, w) + text(0, y, CONTACT[0], a, c['ink'], 'h') + text(mid, y, CONTACT[1], a, c['mute'], 'h') + text(0, y+52, CONTACT[2], e, c['accent'], 's') + arrow(FACES['s'].width(CONTACT[2], e) + 12, y+51, c['accent'], 13, 2.4), label=' '.join(CONTACT))

def main():
    os.makedirs(OUT, exist_ok=True); nodes, ways = streets(); cost, path, length, secs = search(nodes, ways)
    for th, c in THEMES.items():
        for small in (False, True): size, seg = hero(th, (nodes, ways, cost, path, length, secs), small); sections(th, c, small)
        print(f'{th}: hero {size/1024:.0f} KB, route {length/1000:.2f} km, {seg} segments searched')
    glyphs = {}  # lettering for tools/activity.py, which runs on GitHub without these fonts
    for k, chars in (('l', '0123456789,'), ('r', ''.join(map(chr, range(32, 127))))):
        for ch in chars: (g, adv), = FACES[k].shape(ch); glyphs[k + ch] = [round(adv, 1), FACES[k].outline(g), FACES[k].left(ch) if k == 'l' else 0]
    json.dump({'em': FACES['r'].em, 'glyphs': glyphs}, open(os.path.join(ROOT, 'tools', 'glyphs.json'), 'w'), separators=(',', ':'))
    print(len(os.listdir(OUT)), 'files')

if __name__ == '__main__': main()
