"""v2: painter's order (no see-through primitives), weirder & more crooked dog."""
import math, random, re, sys, pathlib
from draw import parse_path, sample_sub, catmull, jitter, to_d, ellipse_pts, lettering, mirror

# ---------------------------------------------------------------- crooked dog geometry (local frame 800x1100)
def make_warp(rng, amp=16):
    ph = [rng.uniform(0, 6.3) for _ in range(4)]
    def w(p):
        x, y = p
        return (x + amp*math.sin(y*0.011+ph[0]) + amp*0.5*math.sin(x*0.019+y*0.007+ph[1]),
                y + amp*0.8*math.sin(x*0.013+ph[2]) + amp*0.4*math.sin(y*0.023+ph[3]))
    return w

HEAD = 'M 400 305 C 502 294 556 352 547 432 C 539 508 486 553 392 548 C 298 543 242 492 250 418 C 258 346 316 313 400 305 Z'
EAR_L = 'M 305 318 C 252 310 208 348 203 414 C 198 474 214 532 243 534 C 274 536 281 482 285 442 C 289 402 300 362 322 336 Z'
EAR_L_OPEN = EAR_L[:-2]
EAR_L_IN = 'M 300 345 C 262 350 238 390 236 440 C 234 480 240 505 250 510'
BODY = 'M 342 552 C 326 615 312 672 306 722 C 272 744 258 792 270 821 C 281 843 312 846 346 844 L 455 844 C 492 846 526 840 535 817 C 546 784 528 742 497 721 C 492 668 478 612 458 552 Z'
COLLAR = 'M 330 548 C 362 570 438 566 470 546 L 467 566 C 436 588 364 590 333 568 Z'
LEGLINES = ['M 330 742 C 294 762 296 820 334 840', 'M 470 740 C 506 758 506 818 466 840',
            'M 372 690 C 366 742 364 790 360 842', 'M 428 690 C 434 742 438 790 440 842', 'M 400 760 C 402 790 399 815 401 843',
            'M 360 843 C 361 832 369 829 372 838', 'M 372 838 C 375 829 382 830 384 841',
            'M 414 841 C 415 830 422 829 425 838', 'M 425 838 C 428 830 436 832 440 843']
TAIL = 'M 530 806 C 580 802 610 760 593 726 C 581 703 552 716 562 738'
NOSE = 'M 376 482 C 384 474 404 472 413 478 C 417 488 404 499 395 500 C 386 499 373 490 376 482 Z'
MOUTH = ['M 395 500 L 397 511', 'M 372 506 C 382 521 394 520 397 511 C 401 518 414 516 426 499']
TOOTH = 'M 404 515 L 409 527 L 414 513'

def ear_r_pts(open_=False):
    pts = sample_sub(parse_path(mirror(EAR_L)[:-2] if open_ else mirror(EAR_L))[0], 4)
    return [(x, 330 + (y-330)*1.28) for x, y in pts]          # right ear: longer
def ear_r_in_pts():
    pts = sample_sub(parse_path(mirror(EAR_L_IN))[0], 4)
    return [(x, 330 + (y-330)*1.28) for x, y in pts]

EYES = [  # cx, cy, rx, ry, pupil dx, dy, pupil rx, ry
    (336, 430, 29, 39, -7, 10, 12, 20),
    (463, 418, 41, 53, 8, -9, 20, 33),
]

def P(d):  # single subpath -> points
    return sample_sub(parse_path(d)[0], 4)

# ---------------------------------------------------------------- painter-ordered scene builder
class Scene:
    def __init__(self, rng): self.rng, self.out = rng, []
    def add(self, s): self.out.append(s)

# ================================================================ STYLE A: pink wash + pencil
def style_pencil(seed=21):
    rng = random.Random(seed)
    W, H, GR, PAPER, PINK = 800, 1100, '#3a3531', '#EEE3C5', '#E99AA2'
    out = []
    warp = make_warp(rng, 15)

    def obj(pts, closed=True, fill='paper', amp=2.3, passes=2, width=2.1, wp=False):
        """one object = its fill + its own strokes, emitted together (painter's order)."""
        if wp: pts = [warp(p) for p in pts]
        base = jitter(pts, amp*0.6, rng, closed)
        s = ''
        if fill and closed:
            col = PAPER if fill == 'paper' else (GR if fill == 'ink' else fill)
            # stroke in fill colour widens the fill a touch so nothing peeks between fill and line
            s += '<path d="%s" fill="%s" stroke="%s" stroke-width="3"/>' % (to_d(base, True), col, col)
        st = ''
        for k in range(passes):
            p = jitter(base, amp*(0.9 if k else 0.3), rng, closed, overshoot=0 if closed else 5)
            st += '<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" stroke-opacity="%.2f" stroke-linecap="round" stroke-linejoin="round"/>' % (
                to_d(p, closed), GR, width*(1 if k == 0 else 0.6), 0.9 if k == 0 else 0.45)
        out.append(s + '<g filter="url(#graphite)">%s</g>' % st)
        return base

    def line(pts, **kw):
        kw.setdefault('passes', 1); kw.setdefault('width', 1.8)
        return obj(pts, closed=False, fill=None, **kw)

    # --- sky wash (bottom layer)
    edge, x = [], 36
    while x <= 764:
        edge.append((x, 712 + 16*math.sin(x*0.013+1) + 8*math.sin(x*0.051) + rng.uniform(-4, 4) + (rng.uniform(4, 24) if rng.random() < .12 else 0)))
        x += 9
    sky = 'M 36 36 L 764 36 ' + ' '.join('L %.1f %.1f' % p for p in reversed(edge)) + ' Z'
    out.append('<g filter="url(#wash)" style="mix-blend-mode:multiply" opacity=".92"><path d="%s" fill="%s"/></g>' % (sky, PINK))

    # --- moon, clouds, sparkles
    obj(ellipse_pts(640, 140, 38, 40), amp=1.4)
    line(catmull([(620, 116), (612, 140), (622, 164)], per=3), amp=0.8, width=1.6)
    def cloud(x0, y0, w, h):
        pts, x = [], x0
        while x < x0 + w:
            r = rng.uniform(0.7, 1.25)*h
            pts += [(x + r + r*math.cos(a), y0 + r*0.85*math.sin(a)) for a in (math.pi*1.1 + math.pi*0.8*k/12 for k in range(13))]
            x += r + r*math.cos(math.pi*0.1)
        end = pts[-1][0]
        bottom = catmull([pts[-1], (end+14, y0+h*0.35), (end-10, y0+h*0.62), ((x0+end)/2, y0+h*0.55), (x0+12, y0+h*0.68), (x0-16, y0+h*0.4), pts[0]], per=4)
        obj(pts + bottom[1:-1], amp=1.8)
        cx = x0 + 22
        line(catmull([(cx, y0+h*0.3), (cx-10, y0), (cx+6, y0-h*0.45), (cx+26, y0-h*0.2), (cx+18, y0+h*0.12)], per=3), amp=0.8, width=1.5)
    cloud(70, 125, 240, 26); cloud(330, 215, 170, 22); cloud(530, 285, 190, 24); cloud(95, 318, 130, 19)
    for sx, sy, r in [(250, 90, 9), (560, 175, 7), (700, 330, 8), (160, 420, 6), (640, 480, 7)]:
        line([(sx-r, sy), (sx+r, sy)], amp=0.4, width=1.5); line([(sx, sy-r*1.4), (sx, sy+r*1.4)], amp=0.4, width=1.5)

    # --- ground
    for gy, x0, x1 in [(760, 36, 300), (770, 520, 764), (812, 60, 280), (880, 36, 360), (905, 470, 764), (850, 560, 740)]:
        line([(x, gy + 6*math.sin(x*0.035+gy)) for x in range(int(x0), int(x1), 4)], amp=1.6, width=1.7)
    for tx, ty in [(110, 790), (230, 860), (600, 820), (690, 885), (520, 925), (160, 925)]:
        for k in (-1, 0, 1):
            line([(tx+k*6, ty), (tx+k*9, ty-12-rng.uniform(0, 6))], amp=0.4, width=1.5)
    def daisy(cx, cy, r):
        for sgn in (-1, 1):  # leaves first (behind)
            obj(catmull([(cx+sgn*r*0.3, cy+r*0.75), (cx+sgn*r*1.1, cy+r*0.2), (cx+sgn*r*2.0, cy+r*0.55), (cx+sgn*r*1.1, cy+r*1.05)], closed=True, per=2), fill='ink', amp=0.5, width=1.4, passes=1)
        for i in range(7):
            a = 2*math.pi*i/7 + rng.uniform(-.15, .15)
            obj(ellipse_pts(cx+math.cos(a)*r*0.9, cy+math.sin(a)*r*0.9*0.7, r*0.62*rng.uniform(.8, 1.2), r*0.28, 20, math.degrees(a)), amp=0.6, width=1.5, passes=1)
        obj(ellipse_pts(cx, cy, r*0.38, r*0.3, 18), amp=0.4, width=1.6, passes=1)
    for fx, fy, fr in [(140, 860, 17), (215, 905, 13), (600, 880, 16), (680, 930, 12), (95, 925, 11), (548, 800, 11)]:
        daisy(fx, fy, fr)

    # --- dog, back to front
    line(P(TAIL), wp=True, amp=2.0, width=2.2, passes=2)
    obj(P(BODY), wp=True, width=2.3)
    for d in LEGLINES: line(P(d), wp=True, amp=1.6, width=1.9)
    obj(P(COLLAR), wp=True, width=2.0)
    tag = warp((400, 596))
    obj(ellipse_pts(tag[0], tag[1], 12, 12, 28), amp=0.5, width=1.8)
    obj(ellipse_pts(tag[0], tag[1], 4, 4, 14), fill=None, amp=0.2, width=1.2, passes=1)
    leash = catmull([(tag[0], tag[1]+12), (tag[0]+6, 660), (397, 760), (405, 846), (440, 872), (520, 868), (585, 888), (650, 878), (688, 896)], per=4)
    line(leash, amp=1.4, width=3.2)
    obj(ellipse_pts(708, 903, 22, 11, 36, 12), fill=None, amp=0.7, width=3.0, passes=1)
    obj(P(HEAD), wp=True, width=2.4)
    for e, eo, ein in ((P(EAR_L), P(EAR_L_OPEN), P(EAR_L_IN)), (ear_r_pts(), ear_r_pts(True), ear_r_in_pts())):
        obj(e, wp=True, width=2.3, passes=0)
        line(eo, wp=True, amp=2.3, width=2.3, passes=2)
        line(ein, wp=True, amp=1.4, width=1.8)
    # blush on top of head fill
    for bx, by in ((310, 478), (490, 474)):
        c = warp((bx, by))
        out.append('<g filter="url(#wash)" style="mix-blend-mode:multiply"><ellipse cx="%.1f" cy="%.1f" rx="24" ry="10" fill="%s" opacity=".8"/></g>' % (c[0], c[1], PINK))
    for cx, cy, rx, ry, pdx, pdy, prx, pry in EYES:
        c = warp((cx, cy))
        obj(ellipse_pts(c[0], c[1], rx, ry, 52), amp=0.9, width=2.1)
        # ornament ring: dots and tiny crosses between pupil and rim
        for k in range(14):
            a = k*2*math.pi/14 + rng.uniform(-.1, .1)
            px, py = c[0]+math.cos(a)*rx*0.74, c[1]+math.sin(a)*ry*0.78
            if k % 3 == 0:
                line([(px-3, py), (px+3, py)], amp=0.1, width=1.1); line([(px, py-3), (px, py+3)], amp=0.1, width=1.1)
            else:
                out.append('<circle cx="%.1f" cy="%.1f" r="1.7" fill="%s" opacity=".75"/>' % (px, py, GR))
        pc = (c[0]+pdx, c[1]+pdy)
        obj(ellipse_pts(pc[0], pc[1], prx, pry, 40, rng.uniform(-12, 12)), fill='ink', amp=0.5, width=1.4, passes=1)
        out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/><circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (
            pc[0]-prx*0.3, pc[1]-pry*0.35, prx*0.38, PAPER, pc[0]+prx*0.35, pc[1]+pry*0.4, prx*0.16, PAPER))
    obj(P(NOSE), wp=True, fill='ink', amp=0.7, width=1.6, passes=1)
    for d in MOUTH: line(P(d), wp=True, amp=0.9, width=1.9)
    obj(P(TOOTH) + [P(TOOTH)[0]], wp=True, amp=0.3, width=1.5, passes=1)

    # --- frame + caption
    for a, b in [[(36, 36), (764, 36)], [(764, 36), (764, 1064)], [(764, 1064), (36, 1064)], [(36, 1064), (36, 36)], [(36, 948), (764, 948)], [(60, 1022), (740, 1022)]]:
        n = int(math.dist(a, b)/5)
        line([(a[0]+(b[0]-a[0])*k/n, a[1]+(b[1]-a[1])*k/n) for k in range(n+1)], amp=1.3, width=1.6 if b[1] != 1022 else 0.9, passes=1 if b[1] == 1022 else 2)
    strokes, hearts = lettering("♥ I'LL WAIT RIGHT HERE ♥", 400, 1015, 26, rng, amp=0.9)
    txt = ''.join('<path d="%s" fill="none" stroke="%s" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" opacity=".9"/>' % (to_d(s), GR) for s in strokes)
    txt += ''.join('<path d="%s" fill="%s"/>' % (h, GR) for h in hearts)
    out.append('<g filter="url(#graphite)">%s</g>' % txt)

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
 <filter id="graphite" x="-5%" y="-5%" width="110%" height="110%" filterUnits="userSpaceOnUse">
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
{''.join(out)}
<rect width="{W}" height="{H}" filter="url(#paper)" style="mix-blend-mode:multiply" opacity=".55"/>
</svg>'''
    return svg, W, H

# ================================================================ STYLE B: scratchy ink, painter's order
def style_ink(seed=5):
    rng = random.Random(seed)
    W, H, INK = 700, 990, '#141414'
    X0, Y0, X1, Y1 = 40, 40, 660, 950
    out, defs = [], []
    warp = make_warp(rng, 20)
    S, DX, DY = 1.45, -20, 210
    def T(pts): return [((x-400)*S+400+DX, (y-570)*S+570+DY) for x, y in (warp(p) for p in pts)]

    def scratch_str(pts, closed, passes, amp, w=(0.7, 1.8), op=(0.55, 0.95), overshoot=14):
        s = ''
        for _ in range(passes):
            p = jitter(pts, amp*rng.uniform(0.4, 1.0), rng, closed, overshoot=overshoot)
            c = closed
            if closed and rng.random() < 0.5:
                k = rng.randrange(len(p)); p = p[k:]+p[:k]; p = p[:int(len(p)*rng.uniform(0.7, 1.0))]; c = False
            s += '<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" stroke-opacity="%.2f" stroke-linecap="round"/>' % (to_d(p, c), INK, rng.uniform(*w), rng.uniform(*op))
        return s

    def hairs(pts, n_per=5):
        s = ''
        for _ in range(int(len(pts)/n_per)):
            i = rng.randrange(1, len(pts)-1); a, b = pts[i-1], pts[i+1]
            tx, ty = b[0]-a[0], b[1]-a[1]; L = math.hypot(tx, ty) or 1
            ln = rng.uniform(8, 28); ang = rng.uniform(-.6, .6)
            ux, uy = (tx*math.cos(ang)-ty*math.sin(ang))/L, (tx*math.sin(ang)+ty*math.cos(ang))/L
            p0 = (pts[i][0]+rng.uniform(-4, 4), pts[i][1]+rng.uniform(-4, 4))
            q = jitter([p0, ((p0[0]*2+ux*ln)/2, (p0[1]*2+uy*ln)/2), (p0[0]+ux*ln, p0[1]+uy*ln)], 1.5, rng)
            s += '<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" opacity="%.2f" stroke-linecap="round"/>' % (to_d(q), INK, rng.uniform(.5, 1.3), rng.uniform(.4, .9))
        return s

    def obj(pts, closed=True, fill=True, passes=6, amp=6.0, hair=True, extra=''):
        """fill + strokes + inner detail emitted together: whatever comes later covers it."""
        s = ''
        if closed and fill:
            # white fill is slightly larger than the drawn contour, so everything behind is hidden
            s += '<path d="%s" fill="#fff" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>' % to_d(jitter(pts, 1.0, rng, True), True)
        s += extra
        s += scratch_str(pts, closed, passes, amp)
        if hair: s += hairs(pts)
        out.append(s)

    # --- wind hatching background
    bg, y = '', Y0 + 4
    while y < Y1:
        x = X0 - 20
        while x < X1:
            seg = rng.uniform(100, 420); ph = rng.uniform(0, 6.3); A = rng.uniform(3, 10)
            pts = [(xx, y + A*math.sin(xx*0.012+ph+y*0.02) + 4*math.sin(xx*0.05+ph)) for xx in range(int(x), int(min(x+seg, X1+20)), 6)]
            if len(pts) > 2:
                bg += '<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" opacity="%.2f"/>' % (to_d(jitter(pts, 1.6, rng)), INK, rng.uniform(0.5, 1.2), rng.uniform(0.45, 0.9))
            x += seg + rng.uniform(-30, 25)
        y += rng.uniform(4, 10)
    out.append(bg)

    # --- dog back to front: body, collar (+chin shadow), head, ears (+hatching), face
    obj(T(P(BODY)))
    chin = ''
    for _ in range(55):
        x = rng.uniform(325, 478); yy = rng.uniform(556, 610)
        p = T([(x-14, yy), (x+14, yy+rng.uniform(-4, 4))])
        chin += '<path d="%s" stroke="%s" stroke-width="%.2f" opacity=".7"/>' % (to_d(jitter(p, 1.2, rng)), INK, rng.uniform(.6, 1.3))
    obj(T(P(COLLAR)), passes=4, amp=4.0, hair=False)
    out.append(chin)
    obj(T(P(HEAD)), passes=8)
    for idx, (e, eo, ein) in enumerate(((P(EAR_L), P(EAR_L_OPEN), P(EAR_L_IN)), (ear_r_pts(), ear_r_pts(True), ear_r_in_pts()))):
        ep = T(e)
        defs.append('<clipPath id="ear%d"><path d="%s"/></clipPath>' % (idx, to_d(ep, True)))
        hatch = ''
        xs = [p[0] for p in ep]; ys = [p[1] for p in ep]
        for k in range(70):
            cx, cy = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
            ln = rng.uniform(14, 40)
            q = jitter([(cx-ln/2, cy-ln*0.45), (cx, cy), (cx+ln/2, cy+ln*0.45)], 1.5, rng)
            hatch += '<path d="%s" fill="none" stroke="%s" stroke-width="%.2f" opacity=".75"/>' % (to_d(q), INK, rng.uniform(.6, 1.3))
        inner = scratch_str(T(ein), False, 3, 3.0)
        obj(ep, passes=0, hair=False, extra='<g clip-path="url(#ear%d)">%s</g>%s' % (idx, hatch, inner))
        out.append(scratch_str(T(eo), False, 7, 6.0, overshoot=6) + hairs(T(eo)))
    # eyes
    for cx, cy, rx, ry, pdx, pdy, prx, pry in EYES:
        c = T([(cx, cy)])[0]
        ring = ellipse_pts(c[0], c[1], rx*S, ry*S, 64)
        spiral = [(c[0]+pdx*S+math.cos(t)*(3+t*1.15)*S*rx/35, c[1]+pdy*S+math.sin(t)*(3+t*1.15)*S*ry/45) for t in [k*0.17 for k in range(95)]]
        dot = '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/><circle cx="%.1f" cy="%.1f" r="%.1f" fill="#fff"/>' % (
            c[0]+pdx*S, c[1]+pdy*S, prx*0.42*S, INK, c[0]+pdx*S-prx*0.2*S, c[1]+pdy*S-pry*0.18*S, prx*0.14*S)
        obj(ring, passes=5, amp=3.0, hair=False, extra=scratch_str(spiral, False, 3, 1.6, overshoot=4) + dot)
    # tears / scratches under the small eye
    tx, ty = T([(318, 474)])[0]
    out.append(scratch_str([(tx, ty+i*3) for i in range(18)], False, 2, 1.4, overshoot=3))
    nose = T(P(NOSE))
    out.append('<path d="%s" fill="%s"/>' % (to_d(jitter(nose, 1.2, rng, True), True), INK) + scratch_str(nose, True, 3, 2.0))
    for d in MOUTH: out.append(scratch_str(T(P(d)), False, 3, 2.2, overshoot=5))
    tooth = T(P(TOOTH))
    out.append('<path d="%s" fill="#fff"/>' % to_d(tooth, True) + scratch_str(tooth, False, 2, 1.0, overshoot=2))

    # --- speech bubble: ONE outline (bubble + tail), no seam
    bx, by, brx, bry = 500, 165, 100, 64
    t1, t2 = math.radians(112), math.radians(128)       # where the tail leaves the ellipse
    tip = (bx-95, by+125)
    arc = [(bx+brx*math.cos(t), by+bry*math.sin(t)) for t in (t2 + (2*math.pi-(t2-t1))*k/90 for k in range(91))]
    bubble = arc + [tip]
    out.append('<path d="%s" fill="#fff" stroke="#fff" stroke-width="6" stroke-linejoin="round"/>' % to_d(bubble, True)
               + scratch_str(bubble, True, 2, 1.0, w=(1.3, 1.9), op=(0.85, 1), overshoot=0).replace('stroke-linecap="round"', 'stroke-linecap="round" stroke-linejoin="round"'))
    s1, _ = lettering('STILL', bx, by-6, 25, rng, amp=0.9)
    s2, _ = lettering('HERE...', bx, by+32, 25, rng, amp=0.9)
    out.append(''.join('<path d="%s" fill="none" stroke="%s" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>' % (to_d(s), INK) for s in s1+s2))

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
 <clipPath id="panel"><rect x="{X0}" y="{Y0}" width="{X1-X0}" height="{Y1-Y0}"/></clipPath>
 {''.join(defs)}
 <filter id="bleed" filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="1" seed="3" result="g"/><feDisplacementMap in="SourceGraphic" in2="g" scale="1.4"/></filter>
</defs>
<rect width="{W}" height="{H}" fill="#fbfbf9"/>
<g clip-path="url(#panel)"><g filter="url(#bleed)">{''.join(out)}</g></g>
<rect x="{X0}" y="{Y0}" width="{X1-X0}" height="{Y1-Y0}" fill="none" stroke="{INK}" stroke-width="3"/>
</svg>'''
    return svg, W, H

if __name__ == '__main__':
    o = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    for name, fn in (('dog-pink-pencil-v2', style_pencil), ('dog-ink-manga-v2', style_ink)):
        svg, W, H = fn(); (o/f'{name}.svg').write_text(svg); print(name)
