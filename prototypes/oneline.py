"""One continuous line, pen never lifted (Nicolaides-style blind contour).
Everything — frame, bubble, lettering, dog — is ONE hand path. 'Blind' = accumulated drift."""
import math, random, sys, pathlib
from draw import GLYPHS

rng = random.Random(7)

def glyph_route(text, x, y, h):
    """waypoints for lettering written as one connected line (travel strokes stay visible)."""
    widths = [h*GLYPHS[c][0] for c in text]
    total = sum(widths) + h*0.34*(len(text)-1)
    cx, out = x - total/2, []
    for c, gw in zip(text, widths):
        for st in GLYPHS[c][1]:
            pts = st[1:] if st and st[0] == 's' else st
            if c == '.':
                px, py = cx, y
                out += [(px, py-3, .9), (px+3, py, .9), (px, py+1, .9), (px-2, py-2, .9)]; continue
            out += [(cx + px*h, y - h + py*h, .7) for px, py in pts]
        cx += gw + h*0.34
    return out

def spiral(cx, cy, r, turns=3.5, g=0.9):
    n = int(turns*8)
    return [(cx + math.cos(k*0.8)*r*(1 - k/n*0.85), cy + math.sin(k*0.8)*r*1.1*(1 - k/n*0.85), g) for k in range(n)]

def route():
    W = []
    add = lambda pts, g=0.25: W.extend([(p[0], p[1], p[2] if len(p) > 2 else g) for p in pts])
    # frame (one lap, corners overshoot a bit)
    add([(48, 60), (44, 44), (300, 47), (655, 42), (660, 300), (654, 948), (300, 944), (44, 950), (42, 600), (48, 420)], .2)
    # wander up to the bubble
    add([(160, 300), (330, 230), (420, 205)], .15)
    # bubble outline with the tail, then dive inside to write
    add([(402, 166), (428, 120), (505, 104), (568, 118), (603, 160), (586, 206), (528, 228), (488, 232),
         (454, 274), (458, 228), (420, 210), (404, 170), (440, 150)], .3)
    add(glyph_route('STILL', 503, 160, 28))
    add([(470, 170, .5)])
    add(glyph_route('HERE...', 503, 202, 28))
    # out of the bubble, down to the head
    add([(540, 215), (500, 250), (470, 300)], .25)
    # head top -> left ear loop
    add([(466, 322), (414, 294), (336, 286), (262, 306), (238, 330), (196, 344), (170, 420), (176, 500), (204, 550),
         (236, 546), (252, 480), (262, 400), (252, 340)], .3)
    # into the face: left brow, small eye + pupil, over to the big eye
    add([(272, 372), (282, 372), (306, 361), (292, 384), (278, 400), (292, 386), (313, 384), (327, 397), (322, 416),
         (301, 424), (283, 415), (296, 402, .6)], .45)
    add(spiral(303, 404, 9))
    add([(340, 380), (380, 349), (414, 357), (430, 389), (364, 393), (380, 369), (410, 366), (430, 389), (424, 415),
         (393, 430), (368, 413), (392, 398, .6)], .45)
    add(spiral(399, 395, 14, 4))
    # nose loop, mouth, tooth, chin
    add([(362, 450), (346, 444), (330, 452), (338, 463), (352, 464), (362, 450), (346, 458), (347, 476),
         (331, 489), (316, 474), (331, 489), (347, 478), (357, 486), (360, 496), (364, 486), (380, 469)], .55)
    add([(420, 440), (412, 454), (426, 444), (418, 458)], .7)                 # blush zigzag right
    add([(458, 466), (430, 515), (358, 537), (286, 521), (252, 470)], .3)     # chin
    add([(270, 446), (262, 460), (276, 450), (268, 464)], .7)                 # blush zigzag left
    # back out across the face to the right ear (one loop)
    add([(300, 300), (420, 300), (462, 316), (514, 330), (547, 412), (550, 512), (534, 594), (500, 590), (482, 500),
         (472, 410), (468, 330)], .3)
    # collar, tag loop
    add([(424, 534), (360, 554), (296, 536), (298, 553), (360, 572), (426, 552), (364, 574), (348, 588), (360, 596),
         (372, 586), (360, 574)], .4)
    # right body side, tail loop, bottom, legs, left side
    add([(422, 522), (441, 610), (456, 700), (481, 770), (522, 772), (546, 722), (530, 690), (514, 706), (522, 760),
         (481, 790), (471, 826), (420, 843), (404, 839), (402, 752), (398, 640), (400, 750), (404, 838), (384, 840),
         (357, 842), (356, 708), (357, 842), (330, 840), (309, 838), (312, 752), (318, 640), (310, 750), (300, 842),
         (250, 822), (238, 762), (261, 690), (277, 602), (298, 526)], .3)
    # haunch lines by doubling back, then a ground shadow zigzag to finish
    add([(290, 722), (266, 782), (287, 832), (330, 850)], .3)
    zig = []
    for k in range(9):
        zig += [(232 + k*4, 852 + k*2), (498 - k*4, 850 + k*2)]
    add(zig, .25)
    add([(560, 880), (640, 900)], .15)
    return W

def hand(W, step=1.9, noise=0.03, blind=2.6, decay=0.97):
    """steer through waypoints; 'blind' = drift that accumulates because the eye never checks the paper."""
    dx = dy = 0.0
    tgts = []
    for x, y, g in W:
        fine = g >= 0.6                         # lettering / tiny details: the hand slows down and looks a bit more
        b = blind*(0.25 if fine else 1)
        dx = dx*(0.8 if fine else decay) + rng.gauss(0, b); dy = dy*(0.8 if fine else decay) + rng.gauss(0, b)
        e = 0.6 if fine else 1.5
        tgts.append((x + dx + rng.gauss(0, e), y + dy + rng.gauss(0, e), g))
    p = tgts[0][:2]; h = math.atan2(tgts[1][1]-p[1], tgts[1][0]-p[0])
    pts, curv = [p], 0.0
    for tx, ty, g in tgts[1:]:
        for _ in range(4000):
            d = math.dist(p, (tx, ty))
            if d < step*(1.2 if g >= 0.6 else 2.0): break
            err = (math.atan2(ty-p[1], tx-p[0]) - h + math.pi) % (2*math.pi) - math.pi
            curv = curv*0.9 + rng.gauss(0, noise)
            gg = g + 0.7*min(1.0, step*5/d)**2
            h += max(-0.9, min(0.9, err*gg)) + curv
            st = step*0.6 if g >= 0.6 else step
            p = (p[0] + st*math.cos(h), p[1] + st*math.sin(h)); pts.append(p)
    return pts

def ink_chunks(pts, w=2.6, chunk=80):
    """one line, emitted in overlapping chunks so self-crossings don't punch holes in the fill."""
    n = len(pts); widths, pr = [], 1.0
    for i in range(n):
        pr = min(1.35, max(0.55, pr + rng.gauss(0, 0.03)))
        t = i/(n-1); tp = min(1.0, t/0.004, (1-t)/0.006)
        widths.append(w*pr*max(0.1, tp)**0.6/2)
    out = []
    for s in range(0, n-1, chunk):
        seg = range(max(0, s-2), min(n, s+chunk+2))
        L, R = [], []
        for i in seg:
            a = pts[max(0, i-1)]; b = pts[min(n-1, i+1)]
            ddx, ddy = b[0]-a[0], b[1]-a[1]; l = math.hypot(ddx, ddy) or 1
            nx, ny = -ddy/l, ddx/l; p = pts[i]; ww = widths[i]
            L.append((p[0]+nx*ww, p[1]+ny*ww)); R.append((p[0]-nx*ww, p[1]-ny*ww))
        poly = L + R[::-1]
        out.append('<path d="M%s Z" fill="#141414"/>' % ' L'.join('%.1f %.1f' % q for q in poly))
    return out

def main(o):
    W, H = 700, 990
    pts = hand(route())
    body = ink_chunks(pts)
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
<g filter="url(#ink)">{''.join(body)}</g>
<rect width="{W}" height="{H}" filter="url(#paper)" style="mix-blend-mode:multiply" opacity=".35"/>
</svg>'''
    (o/'dog-one-line.svg').write_text(svg)
    print('points in the single line:', len(pts))

if __name__ == '__main__':
    main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.'))
