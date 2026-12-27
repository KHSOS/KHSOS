"""Draw the profile README artwork: four panels, each in light/dark and wide/narrow.

Run locally with: pip install Pillow fonttools && python scripts/render_profile.py
"""
import math
from html import escape
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageOps

from activity import Activity, fetch

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
LOGIN = 'KHSOS'

# ---- Edit these to change what the profile says. ----
NAME = ['KIM', 'HEESANG']
ROLE = '클라우드 엔지니어'
INTRO = ['OCI와 Kubernetes를 다루고,', '장애가 나면 원인을 찾습니다.']

THEMES = {
    'dark': dict(ink='#e6edf3', soft='#9198a1', line='#30363d', panel='#151b23', bg='#0d1117', teal='#2dcccd', prompt='#39d353',
                 bad='#ff7b72', badbg='#2b1618', ramp=['#1b222b', '#0e5a2d', '#0d7f3b', '#26a641', '#39d353']),
    'light': dict(ink='#1f2328', soft='#59636e', line='#d1d9e0', panel='#f6f8fa', bg='#ffffff', teal='#0e8a8b', prompt='#1a7f37',
                  bad='#cf222e', badbg='#ffebe9', ramp=['#e9edf1', '#9be9a8', '#40c463', '#30a14e', '#216e39']),
}

STYLE = '''
.rise{animation:rise .9s cubic-bezier(.16,1,.3,1) backwards}
.type{animation:type .12s linear backwards}
.cell{animation:cell .5s cubic-bezier(.16,1,.3,1) backwards}
.draw{animation:draw 2s cubic-bezier(.16,1,.3,1) backwards}
@keyframes rise{from{transform:scaleY(.02)}}
@keyframes type{from{clip-path:inset(0 100% 0 0)}}
@keyframes cell{from{opacity:.12}}
@keyframes draw{from{stroke-dashoffset:1}}
'''
REDUCED = '@media (prefers-reduced-motion:reduce){*{animation:none!important}.packets{display:none}}'


class Face:
    """Text as outlines, so Hangul looks the same on every device GitHub serves."""

    def __init__(self, file):
        font = TTFont(HERE / 'fonts' / file)
        self.glyphs, self.cmap = font.getGlyphSet(), font.getBestCmap()
        self.upm = font['head'].unitsPerEm
        self.cache = {}

    def glyph(self, char):
        if char not in self.cache:
            if ord(char) not in self.cmap:
                raise ValueError(f'{char!r} is not in the bundled font')
            glyph = self.glyphs[self.cmap[ord(char)]]
            pen = SVGPathPen(self.glyphs, ntos=lambda v: str(round(v)))
            glyph.draw(pen)
            self.cache[char] = pen.getCommands(), glyph.width
        return self.cache[char]

    def width(self, text, size):
        return sum(self.glyph(c)[1] for c in str(text)) * size / self.upm


FACES = {'text': Face('GothicA1-Medium.ttf'), 'bold': Face('GothicA1-ExtraBold.ttf'),
         'mono': Face('NanumGothicCoding-Regular.ttf')}


class Svg:
    def __init__(self, width, height, theme, title):
        self.w, self.h, self.t, self.title = width, height, THEMES[theme], title
        self.body, self.css, self.defs = [], STYLE, {}

    def add(self, markup):
        self.body.append(markup)

    def text(self, x, y, value, size, fill='ink', face='text', anchor='start'):
        value, font = str(value), FACES[face]
        width = font.width(value, size)
        x -= {'start': 0, 'middle': width / 2, 'end': width}[anchor]
        scale, pen, uses = size / font.upm, 0, []
        for char in value:
            path, advance = font.glyph(char)
            if path:
                key = f'{face[0]}{ord(char):x}'
                self.defs[key] = path
                uses.append(f'<use href="#{key}" x="{pen}"/>')
            pen += advance
        self.add(f'<g fill="{self.t.get(fill, fill)}" transform="translate({x:.1f} {y:.1f}) '
                 f'scale({scale:.5f} {-scale:.5f})">{"".join(uses)}</g>')
        return width

    def rect(self, x, y, w, h, fill, rx=0, extra=''):
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
                 f'fill="{self.t.get(fill, fill)}" {extra}/>')

    def prompt(self, x, command, y=20):
        width = self.text(x, y, 'khsos@github', 15, self.t['prompt'], 'mono')
        self.text(x + width, y, f' ~ $ {command}', 15, 'soft', 'mono')

    def save(self, name):
        defs = ''.join(f'<path id="{k}" d="{d}"/>' for k, d in self.defs.items())
        (ROOT / 'assets' / f'{name}.svg').write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
            f'height="{self.h}" role="img"><title>{escape(self.title)}</title><style>{self.css}{REDUCED}</style>'
            f'<defs>{defs}</defs>{"".join(self.body)}</svg>\n', encoding='utf-8')


def shade(color, factor):
    return '#' + ''.join(f'{min(255, round(int(color[i:i + 2], 16) * factor)):02x}' for i in (1, 3, 5))


def korean_day(day):
    return f'{day.month}월 {day.day}일'


def activity_panel(data, theme, narrow):
    """The last weeks as a rising isometric city, and the whole year as a flat calendar."""
    width = 440 if narrow else 880
    weeks = data.weeks(limit=26)
    n = len(weeks)
    a = min(36, (width - 24) / (n + 7))
    b = a * .44
    peak_height = 96 if narrow else 170
    peak = max(data.best.count, 1)

    towers = []
    for w, week in enumerate(weeks):
        for d, day in week:
            towers.append((w, d, day, max(2.5, day.count / peak * peak_height) if day.count else 0))
    left = (width - (n + 7) * a) / 2
    top = min((d - w - 1) * b - h for w, d, _, h in towers)
    origin = (186 if narrow else 132) - top
    ground = origin + 7 * b
    pitch = (width - (0 if narrow else 28)) / 53
    strip = ground + (62 if narrow else 74)
    svg = Svg(width, math.ceil(strip + 7 * pitch + 30), theme, f'지난 1년 동안 기여 {data.total:,}회')
    t = svg.t

    svg.prompt(0, './contributions.sh')
    size = 74 if narrow else 104
    svg.text(-3, 104 if narrow else 134, f'{data.total:,}', size, face='bold')
    svg.text(0, 138 if narrow else 180, '지난 1년 동안의 기여', 17 if narrow else 20, 'soft')

    def point(w, d, h=0):
        return f'{left + (w + d) * a:.1f},{origin + (d - w) * b - h:.1f}'

    gap = .07
    for w, d, day, h in sorted(towers, key=lambda item: (item[1] - item[0], item[1])):
        color = t['ramp'][day.level]
        w0, w1, d0, d1 = w + gap, w + 1 - gap, d + gap, d + 1 - gap
        roof = ' '.join([point(w0, d0, h), point(w1, d0, h), point(w1, d1, h), point(w0, d1, h)])
        label = f'<title>{korean_day(day.date)} {day.count}회</title>'
        if not h:
            svg.add(f'<polygon points="{roof}" fill="{color}">{label}</polygon>')
            continue
        west = ' '.join([point(w0, d0, h), point(w0, d1, h), point(w0, d1), point(w0, d0)])
        south = ' '.join([point(w0, d1, h), point(w1, d1, h), point(w1, d1), point(w0, d1)])
        base = origin + (d - w + 1) * b
        svg.add(f'<g class="rise" style="transform-origin:0 {base:.1f}px;animation-delay:{(w + d * .4) * .05:.2f}s">'
                f'{label}<polygon points="{west}" fill="{shade(color, .62)}"/>'
                f'<polygon points="{south}" fill="{shade(color, .8)}"/><polygon points="{roof}" fill="{color}"/></g>')

    # Month names follow the front edge; the tallest tower is named directly.
    small = 13 if narrow else 14
    last_x = -99
    for w, week in enumerate(weeks):
        first = week[0][1].date
        if w == 0 or first.month != weeks[w - 1][0][1].date.month:
            x = left + (w + 7.35) * a
            if x - last_x > 34 and w < n - 1:
                svg.text(x, origin + (7 - w) * b + small * .9, f'{first.month}월', small, 'soft')
                last_x = x
    w, d, day, h = max(towers, key=lambda item: item[3])
    x, y = left + (w + d + 1) * a, origin + (d - w) * b - h
    x = min(max(x, 70), width - 70)
    y -= a * .44
    for value, dy, size, fill, face in ((f'{day.count}회', -25, 20 if narrow else 24, 'ink', 'bold'),
                                        (f'하루 최고, {korean_day(day.date)}', -7, small, 'soft', 'text')):
        svg.add(f'<g stroke="{t["bg"]}" stroke-width="260" stroke-linejoin="round" paint-order="stroke">')
        svg.text(x, y + dy, value, size, fill, face, 'middle')
        svg.add('</g>')

    offset = 0 if narrow else 28
    cell = pitch * .8
    last_x = -99
    year = data.weeks()
    for x, week in enumerate(year):
        first = week[0][1].date
        if x and first.month != year[x - 1][0][1].date.month and x < 52:
            px = offset + x * pitch
            if px - last_x > (50 if narrow else 30):
                svg.text(px, strip - 9, f'{first.month}월', small, 'soft')
                last_x = px
        for row, day in week:
            svg.rect(offset + x * pitch, strip + row * pitch, cell, cell, t['ramp'][day.level], 1.5 if narrow else 3,
                     f'class="cell" style="animation-delay:{x * .018:.2f}s"')
    if not narrow:
        for row, label in ((1, '월'), (3, '수'), (5, '금')):
            svg.text(0, strip + row * pitch + 11, label, 13, 'soft')
    y = strip + 7 * pitch + 12
    right = width - 5 * 16 - 32
    svg.text(right - 8, y + 10, '적음', 13, 'soft', anchor='end')
    for i, color in enumerate(t['ramp']):
        svg.rect(right + i * 16, y, 12, 12, color, 3)
    svg.text(right + 84, y + 10, '많음', 13, 'soft')
    return svg


PIXELS = {
    'A': '01110 10001 10001 11111 10001 10001 10001', 'E': '11111 10000 10000 11110 10000 10000 11111',
    'G': '01110 10001 10000 10111 10001 10001 01110', 'H': '10001 10001 10001 11111 10001 10001 10001',
    'I': '111 010 010 010 010 010 111', 'K': '10001 10010 10100 11000 10100 10010 10001',
    'M': '10001 11011 10101 10101 10001 10001 10001', 'N': '10001 11001 10101 10011 10001 10001 10001',
    'S': '01111 10000 10000 01110 00001 00001 11110',
}


def portrait(svg, x, y, size):
    """scripts/source-photo.png as two-ink ASCII. Any square photo on a light ground works."""
    source = Image.open(HERE / 'source-photo.png').convert('RGB')
    gray = ImageOps.autocontrast(source.convert('L'))
    box = gray.point(lambda v: 255 if v < 225 else 0).getbbox() or (0, 0, *source.size)
    side = max(box[2] - box[0], box[3] - box[1])
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    crop = tuple(round(v) for v in (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2))
    cols, rows = 92, 48
    gray = gray.crop(crop).resize((cols, rows), Image.Resampling.LANCZOS)
    hue = source.convert('HSV').crop(crop).resize((cols, rows), Image.Resampling.BOX)
    ramp = " .:-=+*cs#%@"
    line = size / rows
    for r in range(rows):
        inks = {'ink': [' '] * cols, 'teal': [' '] * cols}
        for c in range(cols):
            tone = (1 - gray.getpixel((c, r)) / 255) ** .6
            inside = math.hypot((c + .5) / cols - .5, (r + .5) / rows - .5) < .46
            char = ramp[min(len(ramp) - 1, round(tone * (len(ramp) - 1)))] if tone > .12 else ' '
            _, saturation, _ = hue.getpixel((c, r))
            if char != ' ':
                inks['teal' if saturation > 60 else 'ink'][c] = char
            elif inside and (c + 2 * r) % 4 == 0:
                inks['ink'][c] = '.'
        for ink, chars in inks.items():
            row = ''.join(chars)
            if not row.strip():
                continue
            start = len(row) - len(row.lstrip())
            row = row.strip()
            step = size / cols
            # Every run is pinned to the grid, whatever monospace font the viewer has.
            xs = ' '.join(f'{x + (start + i) * step:.1f}' for i in range(len(row)))
            svg.add(f'<text class="type" style="animation-delay:{r * .035:.2f}s" x="{xs}" y="{y + (r + .8) * line:.1f}" '
                    f'font-family="Consolas,Menlo,DejaVu Sans Mono,monospace" font-weight="700" '
                    f'font-size="{line * .98:.1f}" fill="{svg.t[ink]}">{escape(row).replace(" ", "&#160;")}</text>')


def pixel_name(svg, x, y, pitch):
    count = 0
    for line, word in enumerate(NAME):
        pen = x
        for letter in word:
            rows = PIXELS[letter].split()
            for r, bits in enumerate(rows):
                for c, bit in enumerate(bits):
                    if bit == '1':
                        count += 1
                        level = 4 if (c * 7 + r * 5 + count) % 3 else 3
                        svg.rect(pen + c * pitch, y + (line * 8.6 + r) * pitch, pitch * .92, pitch * .92,
                                 svg.t['ramp'][level], round(pitch * .14, 1),
                                 f'class="cell" style="animation-delay:{.3 + (pen - x + c * pitch) / 400:.2f}s"')
            pen += (len(rows[0]) + 1) * pitch


def profile_panel(data, theme, narrow):
    width, height = (440, 940) if narrow else (880, 480)
    svg = Svg(width, height, theme, f'KimHeeSang, {ROLE}. {" ".join(INTRO)}')
    svg.prompt(0, 'whoami')
    if narrow:
        portrait(svg, 50, 44, 340)
        x, y, right = 0, 420, 440
    else:
        portrait(svg, 0, 48, 420)
        x, y, right = 470, 48, 880
    pixel_name(svg, x, y, 10 if not narrow else 10.6)
    y += 166 if not narrow else 176
    svg.text(x, y + 38, ROLE, 30, face='bold')
    for i, line in enumerate(INTRO):
        svg.text(x, y + 72 + i * 25, line, 18, 'soft')
    rows = [('현재 연속 기여', f'{data.streak}일'), ('가장 길었던 연속 기여', f'{data.longest}일'),
            ('기여한 날', f'{len(data.active)}일'), ('기여한 날의 평균', f'{data.average:.1f}회')]
    y += 136
    step = 34 if not narrow else 40
    for i, (label, value) in enumerate(rows):
        base = y + i * step + 24
        lw = svg.text(x, base, label, 17, 'soft')
        vw = svg.text(right, base, value, 22, face='bold', anchor='end')
        svg.add(f'<path d="M{x + lw + 12:.1f} {base - 5:.1f}H{right - vw - 12:.1f}" stroke="{svg.t["line"]}" '
                f'stroke-width="2" stroke-linecap="round" stroke-dasharray="0 7"/>')
    svg.h = math.ceil(max(y + len(rows) * step + 6, 0 if narrow else 474))
    return svg


def rhythm_panel(data, theme, narrow):
    """Cumulative growth since the first contribution, and the weekday split."""
    svg = Svg(440 if narrow else 880, 600 if narrow else 310, theme, '누적 기여와 요일별 기여')
    t = svg.t
    svg.prompt(0, './rhythm.sh')
    # cumulative
    x0, y0, w, h = 0, 100, (440 if narrow else 500), 170
    svg.text(0, 64, '쌓인 기여', 20, face='bold')
    running, points = 0, []
    span = max(len(data.since) - 1, 1)
    for i, day in enumerate(data.since):
        running += day.count
        points.append((x0 + i / span * (w - 6), y0 + h - running / max(data.total, 1) * h))
    line = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in points)
    svg.add(f'<path d="{line}V{y0 + h}H{x0}Z" fill="{t["ramp"][3]}" opacity=".14"/>'
            f'<path d="M{x0} {y0 + h + .5}H{x0 + w}" stroke="{t["line"]}"/>'
            f'<path class="draw" pathLength="1" stroke-dasharray="1" d="{line}" fill="none" stroke="{t["ramp"][3]}" '
            f'stroke-width="3" stroke-linejoin="round"/>')
    ex, ey = points[-1]
    svg.add(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="5" fill="{t["ramp"][3]}" stroke="{t["bg"]}" stroke-width="2"/>')
    svg.text(ex + 5, ey - 14, f'{data.total:,}회', 20, face='bold', anchor='end')
    svg.text(x0, y0 + h + 22, korean_day(data.since[0].date), 14, 'soft')
    svg.text(x0 + w, y0 + h + 22, korean_day(data.since[-1].date), 14, 'soft', anchor='end')
    # weekdays
    x0, top = (0, 330) if narrow else (570, 30)
    w = 440 if narrow else 310
    svg.text(x0, top + 34, '요일별 기여', 20, face='bold')
    peak = max(max(data.weekday), 1)
    for i, (label, count) in enumerate(zip('월화수목금토일', data.weekday)):
        y = top + 58 + i * 29
        strongest = count == peak
        svg.text(x0, y + 14, label, 15, 'ink' if strongest else 'soft')
        length = max(3, count / peak * (w - 80))
        svg.rect(x0 + 28, y, length, 18, t['ramp'][3 if strongest else 2], 4,
                 f'class="grow" style="animation-delay:{i * .06:.2f}s"')
        svg.text(x0 + 28 + length + 9, y + 15, count, 15, 'ink' if strongest else 'soft')
    svg.css += ('.grow{transform-box:fill-box;transform-origin:0 0;animation:grow .9s cubic-bezier(.16,1,.3,1) backwards}'
                '@keyframes grow{from{transform:scaleX(.02)}}')
    return svg


def incident_panel(data, theme, narrow):
    """A 14 second loop: one pod stops answering, is found, taken out of rotation, and returns."""
    svg = Svg(440 if narrow else 880, 640 if narrow else 440, theme,
              '요청이 로드 밸런서와 Kubernetes 서비스를 지나 파드 세 개로 가는 그림. 파드 하나가 멈추면 찾아서 빼고 복구한다.')
    t, green = svg.t, svg.t['ramp'][3]
    svg.prompt(0, './trace.sh')
    svg.text(0, 64, '끊긴 요청은 경로를 따라가며 찾습니다', 22 if narrow else 26, face='bold')
    if narrow:
        size = (118, 46)
        nodes = {'user': (220, 124), 'lb': (220, 220), 'svc': (220, 344),
                 'a': (76, 458), 'b': (220, 458), 'c': (364, 458)}
        oci, k8s = (0, 172, 440, 346), (10, 292, 420, 214)
        bar = 560
    else:
        size = (138, 52)
        nodes = {'user': (70, 226), 'lb': (292, 226), 'svc': (520, 226),
                 'a': (775, 146), 'b': (775, 226), 'c': (775, 306)}
        oci, k8s = (196, 92, 684, 272), (424, 104, 444, 248)
        bar = 396
    labels = {'user': '사용자', 'lb': '로드 밸런서', 'svc': '서비스', 'a': '파드 1', 'b': '파드 2', 'c': '파드 3'}
    for (x, y, w, h), name in ((oci, 'OCI'), (k8s, 'Kubernetes')):
        svg.add(f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="12" fill="none" '
                f'stroke="{t["line"]}"/>')
        svg.text(x + 14, y + 24, name, 14, 'soft', 'mono')

    def route(a, z):
        (x1, y1), (x2, y2) = nodes[a], nodes[z]
        if narrow:
            y1, y2 = y1 + size[1] / 2, y2 - size[1] / 2
            mid = (y1 + y2) / 2
            return f'M{x1} {y1}C{x1} {mid} {x2} {mid} {x2} {y2}'
        x1, x2 = x1 + size[0] / 2, x2 - size[0] / 2
        mid = (x1 + x2) / 2
        return f'M{x1} {y1}C{mid} {y1} {mid} {y2} {x2} {y2}'

    routes = [('user', 'lb'), ('lb', 'svc'), ('svc', 'a'), ('svc', 'b'), ('svc', 'c')]
    for a, z in routes:
        svg.add(f'<path class="{"cut" if z == "b" else "wire"}" d="{route(a, z)}" fill="none" stroke="{t["line"]}" stroke-width="2"/>')
    svg.add('<g class="packets">')
    for i, (a, z) in enumerate(routes):
        group = {'b': 'tob'}.get(z, '')
        for k in range(2):
            svg.add(f'<circle class="{group}" r="4.5" fill="{green}"><animateMotion dur="1.75s" begin="{-k * .875 - i * .2:.3f}s" '
                    f'repeatCount="indefinite" path="{route(a, z)}"/></circle>')
    svg.add('</g>')
    w, h = size
    for key, (x, y) in nodes.items():
        svg.add(f'<rect class="{"podb" if key == "b" else ""}" x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" '
                f'rx="10" fill="{t["panel"]}" stroke="{green if key in "abc" else t["line"]}" stroke-width="1.5"/>')
        if key == 'b':
            for cls, label, fill in (('okb', labels[key], 'ink'), ('badb', '응답 없음', 'bad')):
                svg.add(f'<g class="{cls}">')
                svg.text(x, y + 6, label, 17, fill, anchor='middle')
                svg.add('</g>')
        else:
            svg.text(x, y + 6, labels[key], 17, anchor='middle')

    phases = [('정상', 0, 22), ('감지', 22, 42), ('격리', 42, 70), ('복구', 70, 100)]
    for i, (label, start, end) in enumerate(phases):
        x, x2 = start / 100 * svg.w, end / 100 * svg.w - 6
        svg.rect(x, bar, x2 - x, 4, t['line'], 2)
        color = t['bad'] if i == 1 else green
        svg.add(f'<rect class="p{i}" x="{x:.1f}" y="{bar}" width="{x2 - x:.1f}" height="4" rx="2" fill="{color}"/>')
        svg.text(x, bar + 28, label, 17)
        svg.css += (f'.p{i}{{transform-origin:{x:.1f}px 0;animation:p{i} 14s linear infinite}}@keyframes p{i}{{'
                    f'0%,{start}%{{transform:scaleX(0)}}{end}%,100%{{transform:scaleX(1)}}}}')
    svg.css += f'''
.badb{{opacity:0;animation:bad 14s step-end infinite}}.okb{{animation:ok 14s step-end infinite}}
.podb{{animation:pod 14s step-end infinite}}.cut{{animation:cut 14s step-end infinite}}.tob{{animation:tob 14s step-end infinite}}
@keyframes bad{{0%{{opacity:0}}22%{{opacity:1}}70%,100%{{opacity:0}}}}
@keyframes ok{{0%{{opacity:1}}22%{{opacity:0}}70%,100%{{opacity:1}}}}
@keyframes pod{{0%{{stroke:{green};fill:{t["panel"]}}}22%{{stroke:{t["bad"]};fill:{t["badbg"]}}}70%,100%{{stroke:{green};fill:{t["panel"]}}}}}
@keyframes cut{{0%{{stroke-dasharray:none;opacity:1}}42%{{stroke-dasharray:3 7;opacity:.7}}70%,100%{{stroke-dasharray:none;opacity:1}}}}
@keyframes tob{{0%{{fill:{green};opacity:1}}22%{{fill:{t["bad"]};opacity:1}}42%{{opacity:0}}70%,100%{{fill:{green};opacity:1}}}}'''
    svg.h = bar + 40
    return svg


PANELS = {'activity': activity_panel, 'profile': profile_panel, 'rhythm': rhythm_panel, 'incident': incident_panel}


def main():
    data = Activity(fetch(LOGIN))
    (ROOT / 'assets').mkdir(exist_ok=True)
    for name, panel in PANELS.items():
        for theme in THEMES:
            for size in ('wide', 'narrow'):
                panel(data, theme, size == 'narrow').save(f'{name}-{size}-{theme}')
    print(f'{data.total} contributions, streak {data.streak}, longest {data.longest}, active {len(data.active)}')


if __name__ == '__main__':
    main()
