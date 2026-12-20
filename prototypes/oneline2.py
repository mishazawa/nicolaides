"""One-line v2. Rules:
- one continuous line PER SUBJECT (frame / bubble / dog); the pen lifts only between subjects
- lettering is written normally (legible, separate strokes)
- blind drift ~10% lower than v1; proportions pushed further; chisel-nib width (wide/thin by direction)"""
import math, random, sys, pathlib
from brushonly import Pen

rng = random.Random(23)
INK = '#141414'

def hand(W, step=1.9, noise=0.027, blind=2.3, decay=0.97):
    dx = dy = 0.0; tgts = []
    for x, y, g in W:
        fine = g >= 0.6
        b = blind*(0.3 if fine else 1)
        dx = dx*(0.8 if fine else decay) + rng.gauss(0, b); dy = dy*(0.8 if fine else decay) + rng.gauss(0, b)
        e = 0.6 if fine else 1.35
        tgts.append((x+dx+rng.gauss(0, e), y+dy+rng.gauss(0, e), g))
    p = tgts[0][:2]; h = math.atan2(tgts[1][1]-p[1], tgts[1][0]-p[0])
    pts, curv = [p], 0.0
    for tx, ty, g in tgts[1:]:
        for _ in range(4000):
            d = math.dist(p, (tx, ty))
            if d < step*(1.2 if g >= 0.6 else 2.0): break
            err = (math.atan2(ty-p[1], tx-p[0]) - h + math.pi) % (2*math.pi) - math.pi
            curv = curv*0.9 + rng.gauss(0, noise)
            h += max(-0.9, min(0.9, err*(g + 0.7*min(1.0, step*5/d)**2))) + curv
            st = step*0.6 if g >= 0.6 else step
            p = (p[0]+st*math.cos(h), p[1]+st*math.sin(h)); pts.append(p)
    return pts

def chisel(pts, base=3.4, nib=math.radians(38), lo=0.22, hi=1.55, chunk=70):
    """width = nib angle (thick across, thin along) x slow pressure swell; emitted in chunks so crossings stay solid."""
    n = len(pts); ws, pr, tgt = [], 1.0, 1.0
    for i in range(n):
        if rng.random() < 0.012: tgt = rng.uniform(0.45, 1.7)      # the hand presses / lightens for a while
        pr += (tgt - pr)*0.03
        a = pts[max(0, i-2)]; b = pts[min(n-1, i+2)]
        ang = math.atan2(b[1]-a[1], b[0]-a[0])
        k = lo + (hi-lo)*abs(math.sin(ang - nib))
        t = i/(n-1); tp = min(1.0, t/0.01, (1-t)/0.015)
        ws.append(base*k*pr*max(0.12, tp)**0.6/2)
    out = []
    for s in range(0, n-1, chunk):
        L, R = [], []
        for i in range(max(0, s-2), min(n, s+chunk+2)):
            a = pts[max(0, i-1)]; b = pts[min(n-1, i+1)]
            ddx, ddy = b[0]-a[0], b[1]-a[1]; l = math.hypot(ddx, ddy) or 1
            nx, ny = -ddy/l, ddx/l; p = pts[i]; w = ws[i]
            L.append((p[0]+nx*w, p[1]+ny*w)); R.append((p[0]-nx*w, p[1]-ny*w))
        out.append('<path d="M%s Z" fill="%s"/>' % (' L'.join('%.1f %.1f' % q for q in L + R[::-1]), INK))
    return out

def spiral(cx, cy, r, turns=3.5, g=0.9):
    n = int(turns*8)
    return [(cx + math.cos(k*0.8)*r*(1-k/n*0.85), cy + math.sin(k*0.8)*r*1.1*(1-k/n*0.85), g) for k in range(n)]

# ---------------------------------------------------------------- deliberately broken proportions
def head_t(x, y):            # big head, pushed up and tilted
    cx, cy, s = 352, 430, 1.24
    X, Y = (x-cx)*s, (y-cy)*s
    a = math.radians(-6)
    return (cx + X*math.cos(a) - Y*math.sin(a) + 4, cy + X*math.sin(a) + Y*math.cos(a) - 34)
def earR_t(x, y):            # the right ear droops far longer
    hx, hy = head_t(x, y); top = head_t(468, 318)[1]
    return (hx + (hy-top)*0.08, top + (hy-top)*1.45)
def body_t(x, y):            # skinny little body, short legs, shifted right
    return (372 + (x-360)*0.72, 560 + (y-540)*0.86)

def dog_route():
    W = []
    def add(pts, tf=None, g=0.3):
        for p in pts:
            x, y = tf(p[0], p[1]) if tf else (p[0], p[1])
            W.append((x, y, p[2] if len(p) > 2 else g))
    add([(466, 322), (414, 294), (336, 286), (262, 306), (238, 330), (196, 344), (170, 420), (176, 500), (204, 550),
         (236, 546), (252, 480), (262, 400), (252, 340)], head_t)
    add([(272, 372), (282, 372), (306, 361), (292, 384), (278, 400), (292, 386), (313, 384), (327, 397), (322, 416),
         (301, 424), (283, 415), (296, 402, .6)], head_t, .45)
    add([(p[0], p[1], p[2]) for p in spiral(303, 404, 9)], head_t)
    add([(340, 376), (378, 344), (416, 352), (432, 386), (364, 390), (380, 366), (410, 362), (432, 386), (426, 416),
         (393, 433), (366, 414), (392, 398, .6)], head_t, .45)
    add([(p[0], p[1], p[2]) for p in spiral(399, 397, 15, 4)], head_t)
    add([(362, 450), (346, 444), (330, 452), (338, 463), (352, 464), (362, 450), (346, 458), (347, 476),
         (331, 489), (316, 474), (331, 489), (347, 478), (357, 486), (360, 496), (364, 486), (380, 469)], head_t, .55)
    add([(420, 440), (412, 454), (426, 444), (418, 458)], head_t, .7)
    add([(458, 466), (430, 515), (358, 537), (286, 521), (252, 470)], head_t)
    add([(270, 446), (262, 460), (276, 450), (268, 464)], head_t, .7)
    add([(300, 300), (420, 300), (462, 316)], head_t)
    add([(514, 330), (547, 412), (550, 512), (534, 594), (500, 590), (482, 500), (472, 410), (468, 330)], earR_t)
    add([(424, 534), (360, 554), (296, 536), (298, 553), (360, 572), (426, 552), (364, 574), (348, 588), (360, 596),
         (372, 586), (360, 574)], body_t, .4)
    add([(422, 522), (441, 610), (456, 700), (481, 770), (522, 772), (546, 722), (530, 690), (514, 706), (522, 760),
         (481, 790), (471, 826), (420, 843), (404, 839), (402, 752), (398, 640), (400, 750), (404, 838), (384, 840),
         (357, 842), (356, 708), (357, 842), (330, 840), (309, 838), (312, 752), (318, 640), (310, 750), (300, 842),
         (250, 822), (238, 762), (261, 690), (277, 602), (298, 526)], body_t)
    add([(290, 722), (266, 782), (287, 832), (330, 850)], body_t)
    zig = []
    for k in range(8):
        zig += [(250 + k*4, 852 + k*2), (480 - k*4, 850 + k*2)]
    add(zig, body_t, .25)
    return W

def main(o):
    W, H = 700, 990
    paths = []
    # subject 1: the frame (its own line)
    frame = [(48, 60, .2), (44, 44, .2), (300, 47, .2), (655, 42, .2), (660, 300, .2), (654, 948, .2), (300, 944, .2), (44, 950, .2), (42, 500, .2), (46, 70, .2), (60, 46, .2)]
    paths += chisel(hand(frame, blind=1.6), base=3.0)
    # subject 2: the bubble with its tail (its own line)
    bub = [(505, 104), (568, 118), (603, 160), (586, 206), (528, 228), (488, 232), (454, 274), (458, 228), (420, 210),
           (404, 170), (428, 120), (505, 104), (525, 106)]
    paths += chisel(hand([(x, y, .3) for x, y in bub], blind=1.4), base=3.0)
    # subject 3: the dog, one continuous line
    paths += chisel(hand(dog_route()), base=3.6)
    # lettering: written normally
    pen = Pen(5)
    pen.letter('STILL', 503, 160, 27, w=3.0)
    pen.letter('HERE...', 503, 203, 27, w=3.0)
    paths += pen.out

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
 <filter id="ink" filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">
  <feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="2" seed="4" result="g"/>
  <feDisplacementMap in="SourceGraphic" in2="g" scale="1.8" result="d"/>
  <feTurbulence type="fractalNoise" baseFrequency="1.6" numOctaves="1" seed="9" result="g2"/>
  <feColorMatrix in="g2" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  2.6 0 0 0 0.05" result="m"/>
  <feComposite in="d" in2="m" operator="in"/>
 </filter>
 <filter id="paper" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="2" result="g"/>
  <feColorMatrix in="g" type="matrix" values="0 0 0 0 0.3  0 0 0 0 0.28  0 0 0 0 0.25  -0.6 0 0 0 0.38"/>
 </filter>
</defs>
<rect width="{W}" height="{H}" fill="#fbfaf6"/>
<g filter="url(#ink)">{''.join(paths)}</g>
<rect width="{W}" height="{H}" filter="url(#paper)" style="mix-blend-mode:multiply" opacity=".35"/>
</svg>'''
    (o/'dog-one-line-v2.svg').write_text(svg); print('ok')

if __name__ == '__main__':
    main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.'))
