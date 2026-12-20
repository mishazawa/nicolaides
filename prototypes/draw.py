"""Hand-drawn-looking dog, two styles, pure code (SVG -> PNG via headless Chrome)."""
import math, random, re, sys

# ---------------------------------------------------------------- geometry utils
def parse_path(d):
    """Absolute M/L/C/Z only -> list of subpaths, each list of segments."""
    toks = re.findall(r'[MLCZ]|-?\d+(?:\.\d+)?', d)
    i, subs, cur, pos, start = 0, [], None, None, None
    while i < len(toks):
        t = toks[i]; i += 1
        if t == 'M':
            pos = (float(toks[i]), float(toks[i+1])); i += 2
            start = pos; cur = {'start': pos, 'segs': [], 'closed': False}; subs.append(cur)
        elif t == 'L':
            p = (float(toks[i]), float(toks[i+1])); i += 2
            cur['segs'].append(('L', pos, p)); pos = p
        elif t == 'C':
            c = [float(x) for x in toks[i:i+6]]; i += 6
            p1, p2, p3 = (c[0], c[1]), (c[2], c[3]), (c[4], c[5])
            cur['segs'].append(('C', pos, p1, p2, p3)); pos = p3
        elif t == 'Z':
            if pos != start:
                cur['segs'].append(('L', pos, start))
            cur['closed'] = True; pos = start
    return subs

def sample_sub(sub, step=4.0):
    pts = [sub['start']]
    for s in sub['segs']:
        if s[0] == 'L':
            a, b = s[1], s[2]
            n = max(2, int(math.dist(a, b) / step))
            pts += [(a[0]+(b[0]-a[0])*k/n, a[1]+(b[1]-a[1])*k/n) for k in range(1, n+1)]
        else:
            p0, p1, p2, p3 = s[1:]
            L = math.dist(p0, p1)+math.dist(p1, p2)+math.dist(p2, p3)
            n = max(3, int(L / step))
            for k in range(1, n+1):
                t = k/n; u = 1-t
                pts.append((u**3*p0[0]+3*u*u*t*p1[0]+3*u*t*t*p2[0]+t**3*p3[0],
                            u**3*p0[1]+3*u*u*t*p1[1]+3*u*t*t*p2[1]+t**3*p3[1]))
    return pts

def catmull(pts, closed=False, per=6):
    """Smooth a coarse polyline (control points) into dense points."""
    P = list(pts)
    if closed: P = [P[-1]] + P + [P[0], P[1]]
    else: P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(1, len(P)-2):
        p0, p1, p2, p3 = P[i-1], P[i], P[i+1], P[i+2]
        seg = max(2, int(math.dist(p1, p2)/per))
        for k in range(seg):
            t = k/seg; t2 = t*t; t3 = t2*t
            out.append(tuple(0.5*((2*p1[j])+(-p0[j]+p2[j])*t+(2*p0[j]-5*p1[j]+4*p2[j]-p3[j])*t2+(-p0[j]+3*p1[j]-3*p2[j]+p3[j])*t3) for j in (0, 1)))
    out.append(P[-2])
    return out

def xf(pts, s=1.0, dx=0.0, dy=0.0, ox=400, oy=570):
    return [((x-ox)*s+ox+dx, (y-oy)*s+oy+dy) for x, y in pts]

def jitter(pts, amp, rng, closed=False, overshoot=0.0):
    """Offset points along their normal by smooth noise (sum of sines on arc length)."""
    if len(pts) < 2: return pts
    waves = [(rng.uniform(0.004, 0.012), rng.uniform(0, 6.3), 1.0),
             (rng.uniform(0.02, 0.05), rng.uniform(0, 6.3), 0.45),
             (rng.uniform(0.08, 0.15), rng.uniform(0, 6.3), 0.15)]
    out, s = [], 0.0
    for i, p in enumerate(pts):
        if i: s += math.dist(pts[i-1], p)
        a = pts[max(0, i-1)]; b = pts[min(len(pts)-1, i+1)]
        dx, dy = b[0]-a[0], b[1]-a[1]; L = math.hypot(dx, dy) or 1
        nx, ny = -dy/L, dx/L
        o = amp*sum(w*math.sin(f*s+ph) for f, ph, w in waves)
        out.append((p[0]+nx*o, p[1]+ny*o))
    if overshoot and not closed:
        for idx, nb in ((0, 1), (-1, -2)):
            p, q = out[idx], out[nb]
            dx, dy = p[0]-q[0], p[1]-q[1]; L = math.hypot(dx, dy) or 1
            e = rng.uniform(0, overshoot)
            ext = (p[0]+dx/L*e, p[1]+dy/L*e)
            if idx == 0: out.insert(0, ext)
            else: out.append(ext)
    return out

def to_d(pts, closed=False):
    d = 'M%.1f %.1f' % pts[0] + ''.join(' L%.1f %.1f' % p for p in pts[1:])
    return d + (' Z' if closed else '')

# ---------------------------------------------------------------- the dog (local coords, ~800x1100 frame)
def mirror(d):
    return re.sub(r'(-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)', lambda m: '%s %s' % (800-float(m.group(1)), m.group(2)), d)

EAR_L = 'M 305 318 C 255 312 212 345 206 410 C 200 470 215 528 245 530 C 276 532 282 480 285 440 C 288 400 300 362 322 336 Z'
EAR_L_IN = 'M 300 345 C 262 350 238 390 236 440 C 234 480 240 505 250 510'
DOG = [  # (d, fill, role)
    ('M 338 552 C 320 610 305 670 300 720 C 270 740 255 790 268 820 C 278 842 310 846 345 844 L 455 844 C 490 846 522 842 532 820 C 545 790 530 740 500 720 C 495 670 480 610 462 552 Z', 'paper', 'body'),
    ('M 330 740 C 296 760 296 818 334 840', None, 'line'),
    ('M 470 740 C 504 760 504 818 466 840', None, 'line'),
    ('M 372 690 C 368 740 364 790 362 842', None, 'line'),
    ('M 428 690 C 432 740 436 790 438 842', None, 'line'),
    ('M 400 760 C 401 790 400 815 400 843', None, 'line'),
    ('M 372 843 C 372 833 378 830 381 838', None, 'line'), ('M 381 838 C 383 830 389 830 390 840', None, 'line'),
    ('M 410 840 C 411 830 417 830 419 838', None, 'line'), ('M 419 838 C 422 830 428 833 428 843', None, 'line'),
    ('M 528 806 C 575 800 602 760 588 730 C 578 711 556 720 563 738', None, 'tail'),
    ('M 400 300 C 490 300 545 350 548 425 C 551 500 490 545 400 548 C 310 545 249 500 252 425 C 255 350 310 300 400 300 Z', 'paper', 'head'),
    (EAR_L, 'paper', 'ear'), (mirror(EAR_L), 'paper', 'ear'),
    (EAR_L_IN, None, 'earin'), (mirror(EAR_L_IN), None, 'earin'),
    ('M 330 548 C 362 568 438 568 470 548 L 466 566 C 436 586 364 586 334 566 Z', 'paper', 'collar'),
    ('M 382 478 C 390 471 410 471 418 478 C 421 487 408 497 400 498 C 392 497 379 487 382 478 Z', 'ink', 'nose'),
    ('M 400 498 L 400 508', None, 'line'),
    ('M 381 506 C 389 518 398 516 400 508 C 402 516 411 518 419 506', None, 'line'),
]

def ellipse_pts(cx, cy, rx, ry, n=48, rot=0.0):
    r = math.radians(rot)
    return [(cx+rx*math.cos(t)*math.cos(r)-ry*math.sin(t)*math.sin(r),
             cy+rx*math.cos(t)*math.sin(r)+ry*math.sin(t)*math.cos(r))
            for t in (2*math.pi*k/n for k in range(n))]

# ---------------------------------------------------------------- single-stroke hand lettering
GLYPHS = {
    'A': (0.8, [[(0, 1), (0.4, 0), (0.8, 1)], [(0.18, 0.6), (0.62, 0.6)]]),
    'E': (0.62, [[(0.62, 0), (0, 0), (0, 1), (0.62, 1)], [(0, 0.5), (0.5, 0.5)]]),
    'G': (0.8, [['s', (0.8, 0.18), (0.55, 0), (0.28, 0.02), (0.06, 0.25), (0, 0.52), (0.08, 0.8), (0.32, 1), (0.6, 0.98), (0.8, 0.82)], [(0.8, 0.82), (0.8, 0.56), (0.48, 0.56)]]),
    'H': (0.72, [[(0, 0), (0, 1)], [(0.72, 0), (0.72, 1)], [(0, 0.5), (0.72, 0.5)]]),
    'I': (0.05, [[(0, 0), (0, 1)]]),
    'L': (0.58, [[(0, 0), (0, 1), (0.58, 1)]]),
    'R': (0.72, [[(0, 1), (0, 0)], ['s', (0, 0), (0.45, 0), (0.68, 0.12), (0.68, 0.36), (0.45, 0.5), (0, 0.5)], [(0.36, 0.5), (0.74, 1)]]),
    'T': (0.8, [[(0, 0), (0.8, 0)], [(0.4, 0), (0.4, 1)]]),
    'W': (1.05, [[(0, 0), (0.24, 1), (0.52, 0.32), (0.8, 1), (1.05, 0)]]),
    'S': (0.7, [['s', (0.68, 0.12), (0.45, 0), (0.15, 0.03), (0.03, 0.22), (0.15, 0.42), (0.5, 0.55), (0.7, 0.75), (0.58, 0.96), (0.25, 1), (0, 0.86)]]),
    "'": (0.05, [[(0, -0.02), (-0.04, 0.26)]]),
    '.': (0.08, [[(0, 0.95), (0.04, 1.0)]]),
    ' ': (0.42, []),
}
HEART = 'M 0 0.35 C -0.05 0.05 -0.55 0.05 -0.5 0.45 C -0.45 0.75 -0.1 0.85 0 1 C 0.1 0.85 0.45 0.75 0.5 0.45 C 0.55 0.05 0.05 0.05 0 0.35 Z'

def lettering(text, x, y, h, rng, amp=0.6, center=True):
    """Returns (stroke paths, heart fills). text may contain '♥'."""
    widths = [(h*0.75 if c == '♥' else h*GLYPHS[c][0]) for c in text]
    total = sum(widths) + h*0.32*(len(text)-1)
    cx = x - total/2 if center else x
    strokes, hearts = [], []
    for c, w in zip(text, widths):
        by = y + rng.uniform(-1.2, 1.2); rot = math.radians(rng.uniform(-2.5, 2.5))
        def place(px, py):
            X, Y = px*h, py*h
            return (cx + X*math.cos(rot) - (Y-h)*math.sin(rot), by - h + X*math.sin(rot) + (Y-h)*math.cos(rot) + h)
        if c == '♥':
            s = h*0.62
            hd = re.sub(r'(-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)', lambda m: '%.1f %.1f' % (cx+w/2+float(m.group(1))*s*1.1, by-h*0.82+float(m.group(2))*s), HEART)
            hearts.append(hd)
        else:
            for st in GLYPHS[c][1]:
                if st and st[0] == 's':
                    pts = catmull([place(*p) for p in st[1:]], per=2)
                else:
                    pts = []
                    for a, b in zip(st, st[1:]):
                        A, B = place(*a), place(*b); n = max(2, int(math.dist(A, B)/3))
                        pts += [(A[0]+(B[0]-A[0])*k/n, A[1]+(B[1]-A[1])*k/n) for k in range(n+1)]
                strokes.append(jitter(pts, amp, rng, overshoot=1.2))
        cx += w + h*0.32
    return strokes, hearts

# ---------------------------------------------------------------- style A: pink wash + pencil
def style_pencil(seed=7):
    rng = random.Random(seed)
    W, H = 800, 1100
    GR = '#3a3531'
    PAPER = '#EEE3C5'
    fills, lines, inkfills, wash = [], [], [], []

    def pencil(pts, closed=False, fill=None, amp=1.6, passes=2, width=2.1):
        base = jitter(pts, amp*0.6, rng, closed)
        if fill == 'paper': fills.append('<path d="%s" fill="%s"/>' % (to_d(base, True), PAPER))
        if fill == 'ink': inkfills.append('<path d="%s" fill="%s"/>' % (to_d(base, True), GR))
        for k in range(passes):
            p = jitter(base, amp*(0.9 if k else 0.3), rng, closed, overshoot=0 if closed else 4)
            lines.append('<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" stroke-opacity="%.2f" stroke-linecap="round" stroke-linejoin="round"/>'
                         % (to_d(p, closed), GR, width*(1 if k == 0 else 0.6), 0.9 if k == 0 else 0.45))

    # --- watercolor sky with ragged bottom
    edge = []
    x = 36
    while x <= 764:
        y = 712 + 14*math.sin(x*0.013+1) + 7*math.sin(x*0.051) + rng.uniform(-4, 4) + (rng.uniform(4, 22) if rng.random() < .12 else 0)
        edge.append((x, y)); x += 9
    drips = []
    for _ in range(9):
        dx = rng.uniform(60, 740); dl = rng.uniform(10, 34)
        drips.append('<path d="M %.0f %.0f l %.1f %.1f l %.1f %.1f Z" fill="#E99AA2"/>' % (dx-6, 712, 6, dl, 6, -dl))
    sky = 'M 36 36 L 764 36 ' + ' '.join('L %.1f %.1f' % p for p in reversed(edge)) + ' Z'
    wash.append('<path d="%s" fill="#E99AA2"/>' % sky)

    # --- moon, clouds, sparkles
    moon = ellipse_pts(640, 140, 38, 38)
    pencil(moon, True, 'paper')
    pencil(catmull([(620, 116), (612, 140), (622, 164)], per=3), amp=0.6, width=1.6)
    def cloud(x0, y0, w, h, curl=1):
        pts, x = [], x0
        while x < x0 + w:
            r = rng.uniform(0.7, 1.25)*h
            for k in range(13):
                a = math.pi*1.1 + math.pi*0.8*k/12
                pts.append((x + r + r*math.cos(a), y0 + r*0.85*math.sin(a)))
            x += r + r*math.cos(math.pi*0.1)
        end = pts[-1][0]
        bottom = catmull([pts[-1], (end+14, y0+h*0.35), (end-10, y0+h*0.62), ((x0+end)/2, y0+h*0.55), (x0+12, y0+h*0.68), (x0-16, y0+h*0.4), pts[0]], per=4)
        pts = pts + bottom[1:-1]
        pencil(pts, True, 'paper', amp=1.2)
        cx = x0 + 22
        sw = catmull([(cx, y0+h*0.3), (cx-10, y0), (cx+6, y0-h*0.45), (cx+26, y0-h*0.2), (cx+18, y0+h*0.12)], per=3)
        pencil(sw, amp=0.6, width=1.5, passes=1)
    cloud(70, 125, 240, 26); cloud(330, 215, 170, 22); cloud(530, 285, 190, 24); cloud(95, 318, 130, 19)
    for sx, sy, r in [(250, 90, 9), (560, 175, 7), (700, 330, 8), (160, 420, 6), (620, 470, 7)]:
        pencil([(sx-r, sy), (sx+r, sy)], amp=0.3, width=1.5, passes=1)
        pencil([(sx, sy-r*1.4), (sx, sy+r*1.4)], amp=0.3, width=1.5, passes=1)

    # --- ground contours
    for gy, x0, x1 in [(760, 36, 300), (770, 520, 764), (812, 60, 280), (880, 36, 360), (905, 470, 764), (850, 560, 740)]:
        pts = [(x, gy + 5*math.sin(x*0.035+gy)) for x in range(int(x0), int(x1), 4)]
        pencil(pts, amp=1.0, width=1.7, passes=1)
    for tx, ty in [(110, 790), (230, 860), (600, 820), (690, 885), (520, 925), (160, 925)]:
        for k in (-1, 0, 1):
            pencil([(tx+k*6, ty), (tx+k*9, ty-12-rng.uniform(0, 6))], amp=0.3, width=1.5, passes=1)

    # --- flowers (daisies) with ink leaves
    def daisy(cx, cy, r):
        for i in range(7):
            a = 2*math.pi*i/7 + rng.uniform(-.1, .1)
            pencil(ellipse_pts(cx+math.cos(a)*r*0.9, cy+math.sin(a)*r*0.9*0.7, r*0.62, r*0.28, 20, math.degrees(a)), True, 'paper', amp=0.4, width=1.5, passes=1)
        pencil(ellipse_pts(cx, cy, r*0.38, r*0.3, 18), True, 'paper', amp=0.3, width=1.6, passes=1)
        for sgn in (-1, 1):
            lx, ly = cx+sgn*r*1.5, cy+r*0.9
            b0 = (cx+sgn*r*0.3, cy+r*0.75); tip = (cx+sgn*r*2.0, cy+r*0.55)
            leaf = catmull([b0, (cx+sgn*r*1.1, cy+r*0.2), tip, (cx+sgn*r*1.1, cy+r*1.05)], closed=True, per=2)
            pencil(leaf, True, 'ink', amp=0.4, width=1.4, passes=1)
    for fx, fy, fr in [(140, 860, 17), (215, 905, 13), (600, 880, 16), (680, 930, 12), (95, 925, 11), (545, 805, 11)]:
        daisy(fx, fy, fr)

    # --- leash on the ground (empty, nobody holds it)
    leash = catmull([(400, 592), (404, 660), (397, 760), (405, 846), (440, 872), (520, 868), (585, 888), (650, 878), (688, 896)], per=4)
    pencil(leash, amp=0.8, width=3.2, passes=1)
    pencil(ellipse_pts(708, 903, 22, 11, 36, 12), True, None, amp=0.5, width=3.0, passes=1)

    # --- the dog
    for d, fill, role in DOG:
        for sub in parse_path(d):
            pts = sample_sub(sub, 4)
            pencil(pts, sub['closed'], fill, amp=1.7 if role not in ('nose',) else 0.5,
                   width=2.3 if role in ('head', 'body', 'ear') else 1.9)
    pencil(ellipse_pts(400, 594, 12, 12, 28), True, 'paper', amp=0.3, width=1.8)  # tag
    pencil(ellipse_pts(400, 594, 4, 4, 14), True, None, amp=0.1, width=1.2, passes=1)
    # blush
    for bx in (318, 482):
        wash.append('<ellipse cx="%d" cy="472" rx="24" ry="10" fill="#E99AA2" opacity=".75"/>' % bx)
    # eyes
    for ex in (345, 455):
        pencil(ellipse_pts(ex, 425, 33, 45, 48), True, 'paper', amp=0.5, width=2.1)
        pencil(ellipse_pts(ex+2, 430, 17, 31, 40), True, 'ink', amp=0.3, width=1.4, passes=1)
        for hx, hy, hr in [(ex-3, 414, 6.5), (ex+7, 446, 3)]:
            inkfills.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (hx, hy, hr, PAPER))
        for k in range(9):  # little dots around pupil
            a = -1.3 + k*0.33
            px, py = ex+2+math.cos(a)*25, 430+math.sin(a)*39
            if abs(px-ex) < 30: lines.append('<circle cx="%.1f" cy="%.1f" r="1.6" fill="%s" opacity=".7"/>' % (px, py, GR))
        sx, sy = ex-18 if ex < 400 else ex+18, 395
        pencil([(sx-5, sy), (sx+5, sy)], amp=0.2, width=1.2, passes=1)
        pencil([(sx, sy-6), (sx, sy+6)], amp=0.2, width=1.2, passes=1)

    # --- frame + caption
    frame_parts = [[(36, 36), (764, 36)], [(764, 36), (764, 1064)], [(764, 1064), (36, 1064)], [(36, 1064), (36, 36)], [(36, 948), (764, 948)], [(60, 1022), (740, 1022)]]
    for a, b in frame_parts:
        n = int(math.dist(a, b)/5)
        pts = [(a[0]+(b[0]-a[0])*k/n, a[1]+(b[1]-a[1])*k/n) for k in range(n+1)]
        pencil(pts, amp=0.9, width=1.6 if b[1] != 1022 else 0.9, passes=1 if b[1] == 1022 else 2)
    ghost = []
    strokes, hearts = lettering("♥ I'LL WAIT RIGHT HERE ♥", 400, 1015, 26, rng)
    text = ''.join('<path d="%s" fill="none" stroke="%s" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" opacity=".9"/>' % (to_d(s), GR) for s in strokes)
    text += ''.join('<path d="%s" fill="%s"/>' % (h, GR) for h in hearts)
    ghost_svg = ''.join('<path d="%s" fill="none" stroke="%s" stroke-width="2" stroke-linecap="round" opacity=".13"/>' % (to_d(s), GR) for s in ghost)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
 <filter id="wash" x="-5%" y="-5%" width="110%" height="110%">
  <feTurbulence type="fractalNoise" baseFrequency="0.011" numOctaves="3" seed="4" result="n"/>
  <feDisplacementMap in="SourceGraphic" in2="n" scale="20" xChannelSelector="R" yChannelSelector="G" result="d"/>
  <feTurbulence type="fractalNoise" baseFrequency="0.018" numOctaves="3" seed="9" result="n2"/>
  <feColorMatrix in="n2" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0.8 0 0 0 0.5" result="a"/>
  <feComposite in="d" in2="a" operator="in" result="w"/>
  <feMorphology in="d" operator="erode" radius="2.5" result="er"/>
  <feComposite in="d" in2="er" operator="out" result="edge"/>
  <feGaussianBlur in="edge" stdDeviation="1.2" result="eb"/>
  <feColorMatrix in="eb" type="matrix" values="0.85 0 0 0 0  0 0.8 0 0 0  0 0 0.85 0 0  0 0 0 0.55 0" result="ed"/>
  <feMerge><feMergeNode in="w"/><feMergeNode in="ed"/></feMerge>
 </filter>
 <filter id="graphite" x="-2%" y="-2%" width="104%" height="104%">
  <feTurbulence type="fractalNoise" baseFrequency="1.1" numOctaves="1" seed="2" result="g"/>
  <feColorMatrix in="g" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  2.4 0 0 0 -0.35" result="ga"/>
  <feComposite in="SourceGraphic" in2="ga" operator="in" result="c"/>
  <feDisplacementMap in="c" in2="g" scale="1.2"/>
 </filter>
 <filter id="paper" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="11" result="g"/>
  <feColorMatrix in="g" type="matrix" values="0 0 0 0 0.35  0 0 0 0 0.28  0 0 0 0 0.18  -0.9 0 0 0 0.55"/>
 </filter>
 <filter id="mottle" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency="0.004" numOctaves="3" seed="5" result="g"/>
  <feColorMatrix in="g" type="matrix" values="0 0 0 0 0.6  0 0 0 0 0.5  0 0 0 0 0.3  0.5 0 0 0 -0.18"/>
 </filter>
</defs>
<rect width="{W}" height="{H}" fill="{PAPER}"/>
<rect width="{W}" height="{H}" filter="url(#mottle)"/>
<g filter="url(#wash)" style="mix-blend-mode:multiply" opacity=".92">{''.join(wash)}</g>
<g>{''.join(fills)}</g>
<g filter="url(#graphite)">{''.join(inkfills)}{''.join(lines)}{text}{ghost_svg}</g>
<rect width="{W}" height="{H}" filter="url(#paper)" style="mix-blend-mode:multiply" opacity=".55"/>
</svg>'''
    return svg, W, H

# ---------------------------------------------------------------- style B: scratchy ink manga panel
def style_ink(seed=3):
    rng = random.Random(seed)
    W, H = 700, 990
    INK = '#141414'
    bg, whites, lines = [], [], []
    X0, Y0, X1, Y1 = 40, 40, 660, 950

    def scratch(pts, closed=False, passes=4, amp=4.5, w=(0.7, 1.7), op=(0.55, 0.95)):
        for _ in range(passes):
            p = jitter(pts, amp*rng.uniform(0.4, 1.0), rng, closed, overshoot=18)
            if closed and rng.random() < 0.5:  # leave gaps, start somewhere else
                k = rng.randrange(len(p)); p = p[k:]+p[:k]; p = p[:int(len(p)*rng.uniform(0.75, 1.0))]
                closed_ = False
            else: closed_ = closed
            lines.append('<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" stroke-opacity="%.2f" stroke-linecap="round"/>'
                         % (to_d(p, closed_), INK, rng.uniform(*w), rng.uniform(*op)))

    # --- wind hatching
    y = Y0 + 4
    while y < Y1:
        x = X0 - 20
        while x < X1:
            seg = rng.uniform(120, 420)
            ph = rng.uniform(0, 6.3); A = rng.uniform(3, 9)
            pts = [(xx, y + A*math.sin(xx*0.012+ph+y*0.02) + 4*math.sin(xx*0.05+ph)) for xx in range(int(x), int(min(x+seg, X1+20)), 6)]
            if len(pts) > 2:
                bg.append('<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" opacity="%.2f"/>' % (to_d(jitter(pts, 1.2, rng)), INK, rng.uniform(0.5, 1.1), rng.uniform(0.45, 0.9)))
            x += seg + rng.uniform(-30, 25)
        y += rng.uniform(5, 10)

    # --- dog, close-up: scale & shift so the head fills the lower panel
    S, DX, DY = 1.45, -20, 210
    T = lambda pts: xf(pts, S, DX, DY)
    for d, fill, role in DOG:
        for sub in parse_path(d):
            pts = T(sample_sub(sub, 4))
            if fill in ('paper', 'ink') and role != 'nose':
                whites.append('<path d="%s" fill="#fff"/>' % to_d(jitter(pts, 1.0, rng, True), True))
            if role == 'nose':
                lines.append('<path d="%s" fill="%s"/>' % (to_d(jitter(pts, 1.0, rng, True), True), INK))
            scratch(pts, sub['closed'], passes=7 if role in ('head', 'ear') else 3, amp=4.5 if role != 'line' else 1.8)
            if role in ('head', 'ear', 'body'):  # short nervous hairs along the contour
                for _ in range(int(len(pts)/6)):
                    i = rng.randrange(1, len(pts)-1); a, b = pts[i-1], pts[i+1]
                    tx, ty = b[0]-a[0], b[1]-a[1]; L = math.hypot(tx, ty) or 1
                    ln = rng.uniform(6, 22); ang = rng.uniform(-.5, .5)
                    ux, uy = (tx*math.cos(ang)-ty*math.sin(ang))/L, (tx*math.sin(ang)+ty*math.cos(ang))/L
                    p0 = (pts[i][0]+rng.uniform(-3, 3), pts[i][1]+rng.uniform(-3, 3))
                    lines.append('<path d="M%.1f %.1f L%.1f %.1f" stroke="%s" stroke-width="%.2f" opacity="%.2f" stroke-linecap="round"/>' % (p0[0], p0[1], p0[0]+ux*ln, p0[1]+uy*ln, INK, rng.uniform(.5, 1.2), rng.uniform(.4, .9)))
    # ear shading: scribble hatching inside ears
    for sgn in (-1, 1):
        for k in range(26):
            t = k/26
            cx = 400 + sgn*(165 - 40*t) ; cy = 360 + 150*t
            a = (cx-14, cy-8); b = (cx+14, cy+10)
            p = T([a, ((a[0]+b[0])/2+rng.uniform(-4, 4), (a[1]+b[1])/2), b])
            lines.append('<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" opacity=".75"/>' % (to_d(jitter(p, 1.5, rng)), INK, rng.uniform(.6, 1.2)))
    # shadow under the chin
    for k in range(40):
        x = rng.uniform(320, 480); yy = rng.uniform(552, 600)
        p = T([(x-12, yy), (x+12, yy+rng.uniform(-3, 3))])
        lines.append('<path d="%s" stroke="%s" stroke-width="1" opacity=".7"/>' % (to_d(p), INK))
    # eyes: wide, wet, scribbled circles
    for ex in (345, 455):
        c = T([(ex, 425)])[0]
        whites.append('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="#fff"/>' % (c[0], c[1], 33*S, 44*S))
        scratch(ellipse_pts(c[0], c[1], 33*S, 44*S, 60), True, passes=4, amp=2.0)
        sp = [(c[0]+2+math.cos(t)*(4+t*1.25)*S, c[1]+4+math.sin(t)*(4+t*1.25)*S*1.12) for t in [k*0.18 for k in range(90)]]
        scratch(sp, passes=3, amp=1.4, w=(0.8, 1.8))
        lines.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (c[0]+2, c[1]+5, 6*S, INK))
        lines.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#fff"/>' % (c[0]-4, c[1]-6, 3.2*S))
        # tear line under the left eye
    tx, ty = T([(330, 472)])[0]
    scratch([(tx, ty+i*3) for i in range(14)], passes=2, amp=1.2, w=(0.8, 1.3))

    # --- speech bubble
    bx, by, brx, bry = 505, 165, 95, 62
    whites.append('<ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="#fff"/>' % (bx, by, brx+4, bry+4))
    tail = [(bx-40, by+52), (bx-75, by+115), (bx-10, by+58)]
    whites.append('<path d="%s" fill="#fff"/>' % to_d(tail, True))
    lines.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.6"/>' % (to_d(jitter(ellipse_pts(bx, by, brx, bry, 70), 0.8, rng, True), True), INK))
    s1, _ = lettering('STILL', bx, by-6, 24, rng, amp=0.5)
    s2, _ = lettering('HERE...', bx, by+30, 24, rng, amp=0.5)
    for s in s1+s2:
        lines.append('<path d="%s" fill="none" stroke="%s" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>' % (to_d(s), INK))

    frame = '<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="%s" stroke-width="3"/>' % (X0, Y0, X1-X0, Y1-Y0, INK)
    tailstroke = '<path d="M %.0f %.0f L %.0f %.0f L %.0f %.0f" fill="none" stroke="%s" stroke-width="1.6"/>' % (tail[0]+tail[1]+tail[2]+(INK,))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
 <clipPath id="panel"><rect x="{X0}" y="{Y0}" width="{X1-X0}" height="{Y1-Y0}"/></clipPath>
 <filter id="bleed"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="1" seed="3" result="g"/><feDisplacementMap in="SourceGraphic" in2="g" scale="1.4"/></filter>
</defs>
<rect width="{W}" height="{H}" fill="#fbfbf9"/>
<g clip-path="url(#panel)" filter="url(#bleed)">{''.join(bg)}{''.join(whites)}{''.join(lines)}{tailstroke}</g>
{frame}
</svg>'''
    return svg, W, H

if __name__ == '__main__':
    import pathlib
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    for name, fn in (('dog-pink-pencil', style_pencil), ('dog-ink-manga', style_ink)):
        svg, W, H = fn()
        (out/f'{name}.svg').write_text(svg)
        print(name, W, H)
