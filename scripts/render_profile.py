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
                 ramp=['#1b222b', '#0e5a2d', '#0d7f3b', '#26a641', '#39d353']),
    'light': dict(ink='#1f2328', soft='#59636e', line='#d1d9e0', panel='#f6f8fa', bg='#ffffff', teal='#0e8a8b', prompt='#1a7f37',
                  ramp=['#e9edf1', '#9be9a8', '#40c463', '#30a14e', '#216e39']),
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
REDUCED = '@media (prefers-reduced-motion:reduce){*{animation:none!important}}'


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


# Mungge, an original cloud that rains contribution cells, and the small cloud that follows it.
# One character is one pixel.
MUNGGE = """
........OOOOO...........
......OOLLLLLOO.........
.....OLLLLLLLLLOOOO.....
....OLLLLLLLLLLLLLLO....
..OOOLLLLLLLLLLLLLLLO...
.OLLLLLLLLLLLLLLLLLLLOO.
OLLLLLLELLLLLLLELLLLLLLO
OLLLLLLELLLLLLLELLLLLLLO
OLLLLPPLLLMLMLLLPPLLLLLO
OLLLLLLLLLLMLLLLLLLLLLDO
.ODDLLLLLLLLLLLLLLLLDDO.
..OODDDDDDDDDDDDDDDDOO..
....OOOOOOOOOOOOOOOO....
""".strip('\n').split('\n')
LITTLE = """
...OOOO.....
..OLLLLOOO..
.OLLLLLLLLO.
OLLELLLELLLO
OLLLLMLLLLDO
.ODDDDDDDDO.
..OOOOOOOO..
""".strip('\n').split('\n')
CLOUD_INK = {'O': '#4c8fcf', 'L': '#eaf4ff', 'D': '#b9d8f6', 'E': '#1f2d3d', 'M': '#1f2d3d', 'P': '#ff9fb2'}


def pixel(x, y, w, unit, fill):
    return (f'<rect x="{x * unit:g}" y="{y * unit:g}" width="{w * unit + .2:g}" height="{unit + .2:g}" '
            f'fill="{fill}"/>')


def sprite(rows, unit):
    """Merge equal neighbours so a sprite stays a few dozen rects."""
    out = ''
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            end = x
            while end < len(row) and row[end] == row[x]:
                end += 1
            if row[x] != '.':
                out += pixel(x, y, end - x, unit, CLOUD_INK[row[x]])
            x = end
    return out


def clouds(svg, path, unit):
    """Float both clouds along path, a list of (x, y) points under the big cloud."""
    eyes = [(x, y) for y, row in enumerate(MUNGGE) for x, c in enumerate(row) if c == 'E']
    top = min(y for _, y in eyes)
    blink = ''.join(pixel(x, y, 1, unit, CLOUD_INK['L']) for x, y in eyes if y == top)
    blink += ''.join(pixel(x - 1, y, 3, unit, CLOUD_INK['E']) for x, y in eyes if y > top)
    rain = ''.join(f'<rect class="drop" style="animation-delay:{-delay}s" x="{x * unit:g}" y="{13.6 * unit:g}" '
                   f'width="{1.7 * unit:g}" height="{1.7 * unit:g}" rx="{unit * .3:g}" fill="{svg.t["ramp"][level]}"/>'
                   for x, delay, level in ((5, 0, 4), (8, .9, 3), (11, .35, 4), (14, 1.3, 2), (17, .6, 3)))
    spot = lambda point: f'translate({point[0] - 12 * unit:.1f}px,{point[1] - 13 * unit:.1f}px)'
    frames = ''.join(f'{i / (len(path) - 1) * 100:.2f}%{{transform:{spot(q)}}}' for i, q in enumerate(path))
    rest = path[round(len(path) * .72)]
    svg.add(f'<g class="float" shape-rendering="crispEdges" style="transform:{spot(rest)}">{rain}'
            f'<g transform="translate({-17 * unit} {4 * unit})"><g class="bob late">{sprite(LITTLE, unit)}</g></g>'
            f'<g class="bob">{sprite(MUNGGE, unit)}<g class="blink">{blink}</g></g></g>')
    svg.css += (f'.float{{animation:float 24s linear infinite}}@keyframes float{{{frames}}}'
                f'.bob{{animation:bob 1.6s step-end infinite}}.late{{animation-delay:-.8s}}'
                f'@keyframes bob{{50%{{transform:translateY({unit}px)}}}}'
                '.blink{opacity:0;animation:blink 4s step-end infinite}@keyframes blink{0%{opacity:0}94%{opacity:1}}'
                f'.drop{{animation:drop 1.8s steps(9) infinite}}'
                f'@keyframes drop{{0%{{transform:translateY(0);opacity:1}}70%{{opacity:1}}'
                f'100%{{transform:translateY({11 * unit}px);opacity:0}}}}')


def streaks_panel(data, theme, narrow):
    """A git graph of real days: every run of consecutive days leaves the main line as a branch."""
    width = 440 if narrow else 880
    svg = Svg(width, 0, theme, f'연속으로 기여한 기간과 이정표. 가장 긴 연속 기여는 {data.longest}일')
    t, green = svg.t, svg.t['ramp'][3]
    svg.prompt(0, './streaks.sh')
    svg.text(0, 64, '이어서 작업한 날은 가지가 됩니다', 22 if narrow else 26, face='bold')

    days = data.since
    step = (width - 24) / max(len(days) - 1, 1)
    at = lambda i: 12 + i * step
    rise = 104 if narrow else 150
    unit = 2 if narrow else 3
    main = 64 + 62 + rise + unit * 13
    lifts = [0] * len(days)
    dot = max(1.3, min(5.5, step * .42))
    svg.add(f'<path d="M0 {main}H{width}" stroke="{t["line"]}" stroke-width="3" stroke-linecap="round"/>')

    runs, start = [], None
    for i, day in enumerate(days + [None]):
        if day and day.count:
            start = i if start is None else start
        elif start is not None:
            runs.append((start, i - 1))
            start = None
    dots = []
    labelled = False
    for first, last in runs:
        length = last - first + 1
        lift = 0 if length < 2 else 16 + (rise - 16) * (length / max(data.longest, 2))
        lifts[first:last + 1] = [lift] * length
        y = main - lift
        if lift:
            x0, x1, a, b = at(first - .9), at(last + .9), at(first), at(last)
            svg.add(f'<path class="draw" pathLength="1" stroke-dasharray="1" style="animation-delay:{x0 / width * 1.2:.2f}s" '
                    f'd="M{x0:.1f} {main}C{a:.1f} {main} {x0:.1f} {y:.1f} {a:.1f} {y:.1f}H{b:.1f}'
                    f'C{x1:.1f} {y:.1f} {b:.1f} {main} {x1:.1f} {main}" fill="none" stroke="{green}" stroke-width="2.5"/>')
        for i in range(first, last + 1):
            dots.append((at(i), y, days[i]))
        if length == data.longest and length > 1 and not labelled:
            labelled = True
            label = f'{length}일 연속'
            half = FACES['bold'].width(label, 20) / 2
            svg.text(min(max((at(first) + at(last)) / 2, half), width - half), y - 16, label, 20, face='bold', anchor='middle')
    where = {}
    for x, y, day in dots:
        where[day.date] = x, y
        svg.add(f'<circle class="cell" style="animation-delay:{.3 + x / width * 1.2:.2f}s" cx="{x:.1f}" cy="{y:.1f}" '
                f'r="{dot:.1f}" fill="{t["ramp"][max(day.level, 1)]}" stroke="{t["bg"]}" stroke-width="{min(1.5, dot * .3):.1f}"/>')

    marks = []
    if data.active:
        marks.append((data.best.date, f'하루 최고 {data.best.count}회'))
    # The calendar only reaches back a year. Once activity fills it, the true first
    # contribution and lifetime totals are unknown, so those milestones are left out.
    if data.active and (data.first - data.days[0].date).days > 14:
        marks.append((data.first, '첫 기여'))
        goals = [n * 10 ** e for e in range(2, 6) for n in (1, 5)]
        running, passed = 0, []
        for day in days:
            before, running = running, running + day.count
            passed += [(day.date, f'누적 {g:,}회') for g in goals if before < g <= running]
        marks += passed[-3:]
    # Right to left, each label takes the first row that is free, so none can overlap.
    rows, placed = [], []
    top = main + 46
    for when, label in sorted(marks, key=lambda m: m[0], reverse=True):
        x = where[when][0]
        w = max(FACES['bold'].width(label, 17), FACES['text'].width(korean_day(when), 14))
        left = min(x, width - w)
        row = next((i for i, spans in enumerate(rows) if all(left + w + 16 < a or left > b + 16 for a, b in spans)), len(rows))
        if row == len(rows):
            rows.append([])
        rows[row].append((left, left + w))
        placed.append((x, left, w, top + row * 52, when, label))
    for x, _, _, y, when, _ in placed:
        svg.add(f'<path d="M{x:.1f} {main + 5}V{y - 18}" stroke="{t["soft"]}" stroke-width="1"/>'
                f'<circle cx="{x:.1f}" cy="{where[when][1]:.1f}" r="{dot + 3:.1f}" fill="none" stroke="{t["ink"]}" stroke-width="1.5"/>')
    for _, left, w, y, when, label in placed:
        svg.rect(left - 4, y - 17, w + 8, 42, 'bg')
        svg.text(left, y, label, 17, face='bold')
        svg.text(left, y + 19, korean_day(when), 14, 'soft')
    # The flight path clears every branch under the clouds, then is smoothed into a glide.
    points = 72
    margin = 45 * unit
    xs = [-margin + i / (points - 1) * (width + 2 * margin) for i in range(points)]
    reach = 13 * unit
    clear = [max([lift for i, lift in enumerate(lifts) if abs(at(i) - x) < reach] or [0]) for x in xs]
    near = lambda values, i, n: values[max(0, i - n):i + n + 1]
    clear = [max(near(clear, i, 2)) for i in range(points)]
    for _ in range(2):
        clear = [sum(near(clear, i, 2)) / len(near(clear, i, 2)) for i in range(points)]
    clouds(svg, [(x, main - 14 - 4 * unit - c) for x, c in zip(xs, clear)], unit)
    svg.h = top + max(len(rows), 1) * 52 - 18
    return svg


PANELS = {'activity': activity_panel, 'profile': profile_panel, 'rhythm': rhythm_panel, 'streaks': streaks_panel}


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
