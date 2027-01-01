"""Plots the last year of GitHub contributions, one line per day.

    python tools/activity.py <github-user> <output-folder>

Standard library only. Runs daily from .github/workflows/activity.yml.
"""
import datetime, html, json, os, re, sys, urllib.request

G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'glyphs.json')))
THEMES = {
    'dark': dict(ink='#F0F3F6', soft='#B6BEC8', mute='#8B949E', line='#30363D', accent='#FF6B3D'),
    'light': dict(ink='#14181D', soft='#3D4650', mute='#59636E', line='#D1D9E0', accent='#D9430F'),
}

def fetch(user):
    req = urllib.request.Request(f'https://github.com/users/{user}/contributions', headers={'User-Agent': 'profile-activity'})
    page = urllib.request.urlopen(req, timeout=30).read().decode('utf-8'); counts, days = {}, []
    for cid, tip in re.findall(r'<tool-tip[^>]*?for="(contribution-day-component-\d+-\d+)"[^>]*>([^<]*)', page):
        m = re.match(r'\s*([\d,]+) contribution', html.unescape(tip)); counts[cid] = int(m[1].replace(',', '')) if m else 0
    for tag in re.findall(r'<td[^>]*data-date=[^>]*>', page):
        days.append((re.search(r'data-date="([\d-]+)"', tag)[1], counts.get(re.search(r'id="(contribution-day-component-\d+-\d+)"', tag)[1], 0)))
    if len(days) < 300 or not counts: sys.exit(f'Only {len(days)} days found: GitHub may have changed its page. Keeping the old plot.')
    return sorted(days)

def width(s, size, face='r'): return sum(G['glyphs'][face + ch][0] for ch in s) * size / G['em']
def text(x, y, s, size, fill, face='r', anchor='start'):
    x -= {'start': 0, 'middle': .5, 'end': 1}[anchor] * width(s, size, face); k, pen, o = size / G['em'], 0, ''
    for ch in s:
        adv, d, _ = G['glyphs'][face + ch]; o += f'<path transform="translate({pen})" d="{d}"/>' if d else ''; pen += adv
    return f'<g transform="translate({x:.1f} {y}) scale({k:.5f} {-k:.5f})" fill="{fill}">{o}</g>'

def draw(days, c, small):
    w, h, base, tall, fs = (500, 356, 298, 136, 21) if small else (1000, 318, 260, 130, 19)
    total, top = sum(n for _, n in days), max(max(n for _, n in days), 1); step = (w - 2) / (len(days) - 1); zero = busy = ''; seen = None; labels = ''
    peak = max(range(len(days)), key=lambda i: days[i][1])
    for i, (d, n) in enumerate(days):
        x = 1 + i * step; date = datetime.date.fromisoformat(d)
        if n: busy += f'M{x:.1f} {base}v-{6 + (tall - 6) * n / top:.1f}'
        else: zero += f'M{x:.1f} {base}v-2.5'
        if date.day == 1 and (not small or date.month % 2 == 1) and x < w - 34: labels += text(x, base + 30, date.strftime('%b'), fs, c['mute'])
    px = 1 + peak * step; date = datetime.date.fromisoformat(days[peak][0]); note = f'Busiest day, {date.day} {date.strftime("%b")}: {top}'; end = px > w * .5; sw = .9 if small else 1.6
    num = f'{total:,}'; head = text(-G['glyphs']['l' + num[0]][2] * 72 / G['em'], 90, num, 72, c['ink'], 'l') + text(width(num, 72, 'l') + 12, 90, 'contributions in the last year', 23, c['soft'])
    body = (f'<path d="M0 .75H{w}" stroke="{c["line"]}" stroke-width="1.5"/>{head}<path d="{zero}" stroke="{c["mute"]}" stroke-width="{sw*.7:.1f}"/><path d="{busy}" stroke="{c["soft"]}" stroke-width="{sw}"/>'
            f'<path d="M{px:.1f} {base}v-{tall}" stroke="{c["accent"]}" stroke-width="{sw+.8:.1f}"/>' + text(px + (-9 if end else 9), base - tall + 14, note, fs, c['accent'], 'r', 'end' if end else 'start') + labels)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" fill="none" role="img" aria-label="{total:,} GitHub contributions in the last year. {note}.">{body}</svg>'

if __name__ == '__main__':
    user, out = sys.argv[1], sys.argv[2]; days = fetch(user); os.makedirs(out, exist_ok=True)
    for theme, c in THEMES.items():
        for small in (False, True):
            with open(os.path.join(out, f'activity{"-small" * small}-{theme}.svg'), 'w', encoding='utf-8', newline='\n') as f: f.write(draw(days, c, small))
    print(f'{len(days)} days, {sum(n for _, n in days)} contributions')
