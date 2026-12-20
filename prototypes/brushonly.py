"""Brush-only drawing: the ONLY mark-making primitive is hand(): a stroke that steers through
rough landmarks like a hand does (inertia, wandering curvature, overshoot, pressure).
No ellipses, no beziers, no polygon fills. Fills are scribbles, occlusion is white-out scribbles."""
import math, random, sys, pathlib
from draw import GLYPHS

class Pen:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.out = []

    # ------------------------------------------------------------ the hand
    def path(self, wps, step=2.4, gain=0.14, noise=0.035, wp_err=3.0, overshoot=(0, 10), maxturn=0.35):
        r = self.rng
        wps = [(x + r.gauss(0, wp_err), y + r.gauss(0, wp_err)) for x, y in wps]
        p = wps[0]
        if len(wps) < 2: return [p]
        h = math.atan2(wps[1][1]-p[1], wps[1][0]-p[0]) + r.gauss(0, 0.25)
        pts, curv = [p], 0.0
        for tgt in wps[1:]:
            for _ in range(3000):
                d = math.dist(p, tgt)
                if d < step*2.2: break
                err = (math.atan2(tgt[1]-p[1], tgt[0]-p[0]) - h + math.pi) % (2*math.pi) - math.pi
                curv = curv*0.88 + r.gauss(0, noise)
                g = gain + 0.6*min(1.0, (step*6/d))**2          # steer harder when close
                h += max(-maxturn, min(maxturn, err*g)) + curv
                p = (p[0] + step*math.cos(h), p[1] + step*math.sin(h)); pts.append(p)
        for _ in range(int(r.uniform(*overshoot)/step)):
            curv = curv*0.9 + r.gauss(0, noise); h += curv
            p = (p[0] + step*math.cos(h), p[1] + step*math.sin(h)); pts.append(p)
        return pts

    def ink(self, pts, w=3.2, color='#121212', taper=(0.18, 0.3), press=0.35, op=1.0):
        """lay ink along a hand path: width = pressure x end tapers."""
        r = self.rng
        if len(pts) < 3: return
        n = len(pts); left, right = [], []
        pr, ta, tb = 1.0, taper[0]*r.uniform(.6, 1.4), taper[1]*r.uniform(.6, 1.4)
        for i, p in enumerate(pts):
            a = pts[max(0, i-1)]; b = pts[min(n-1, i+1)]
            dx, dy = b[0]-a[0], b[1]-a[1]; L = math.hypot(dx, dy) or 1
            nx, ny = -dy/L, dx/L
            t = i/(n-1)
            pr = min(1.25, max(1-press, pr + r.gauss(0, 0.04)))
            tp = min(1.0, t/ta if ta else 1, (1-t)/tb if tb else 1)
            ww = w*pr*max(0.08, tp)**0.6/2
            left.append((p[0]+nx*ww, p[1]+ny*ww)); right.append((p[0]-nx*ww, p[1]-ny*ww))
        poly = left + right[::-1]
        self.out.append('<path d="M%s Z" fill="%s"%s/>' % (' L'.join('%.1f %.1f' % q for q in poly), color, '' if op >= 1 else ' opacity="%.2f"' % op))

    def stroke(self, wps, w=3.2, **kw):
        pk = {k: kw.pop(k) for k in list(kw) if k in ('step', 'gain', 'noise', 'wp_err', 'overshoot', 'maxturn')}
        pts = self.path(wps, **pk); self.ink(pts, w, **kw); return pts

    # ------------------------------------------------------------ things built only from strokes
    def scribble_between(self, A, B, w=5, spacing=3.0, color='#121212', wp_err=1.5):
        """fill the band between two hand paths with back-and-forth strokes (no polygon fill)."""
        A, B = resample(A, spacing), resample(B, spacing)
        n = min(len(A), len(B))
        A, B = A[:n], B[:n]
        for i in range(n):
            j = min(n-1, i + self.rng.randint(0, 2))
            a, b = (A[i], B[j]) if i % 2 else (B[j], A[i])
            self.stroke([a, b], w=w*self.rng.uniform(.8, 1.2), color=color, step=1.6, noise=0.02, wp_err=wp_err, overshoot=(0, 2), taper=(0.1, 0.1))

    def scribble_blob(self, cx, cy, rx, ry, w=3.0, n=14, color='#121212'):
        """dark blob (pupil / nose) as a tight looping scribble around a landmark."""
        r = self.rng
        wps = []
        for k in range(n):
            a = k*2.4 + r.uniform(-.3, .3); f = r.uniform(.05, 1.0)
            wps.append((cx + math.cos(a)*rx*f, cy + math.sin(a)*ry*f))
        self.stroke(wps, w=w, color=color, step=1.2, gain=0.4, maxturn=0.9, wp_err=0.6, overshoot=(0, 2))

    def whiteout(self, contour_pts, inset=2.5, row=3.5, w=7):
        """paint white over the inside of a silhouette (rows between leftmost/rightmost ink)."""
        pts = [p for c in contour_pts for p in c]
        ys = [p[1] for p in pts]
        y = min(ys) + 2
        while y < max(ys) - 1:
            band = [p[0] for p in pts if abs(p[1]-y) < row*1.3]
            if len(band) >= 2 and max(band) - min(band) > 2*inset + 2:
                x0, x1 = min(band)+inset, max(band)-inset
                self.stroke([(x0, y), (x1, y+self.rng.uniform(-1, 1))], w=w, color='#fbfaf6', step=3, noise=0.005, wp_err=0.3, overshoot=(0, 0), taper=(0.02, 0.02), press=0.05)
            y += row

    def letter(self, text, x, y, h, w=2.6, center=True):
        r = self.rng
        widths = [h*GLYPHS[c][0] for c in text]
        total = sum(widths) + h*0.34*(len(text)-1)
        cx = x - total/2 if center else x
        for c, gw in zip(text, widths):
            by = y + r.uniform(-1.8, 1.8); sl = r.uniform(-0.06, 0.06)
            for st in GLYPHS[c][1]:
                pts = st[1:] if st and st[0] == 's' else st
                wps = [(cx + (px + sl*(1-py))*h, by - h + py*h) for px, py in pts]
                if len(wps) == 1: wps = wps*2
                if c == '.':
                    self.stroke([wps[0], (wps[0][0]+2, wps[0][1]+2)], w=w*1.6, step=0.8, overshoot=(0, 1)); continue
                self.stroke(wps, w=w, step=1.1, gain=0.35, maxturn=0.7, noise=0.02, wp_err=0.7, overshoot=(0, 3), taper=(0.12, 0.2))
            cx += gw + h*0.34

def resample(pts, spacing):
    out, acc = [pts[0]], 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b); acc += d
        while acc >= spacing:
            t = 1 - (acc-spacing)/d if d else 0
            out.append((a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t)); acc -= spacing
    return out

# ================================================================ the panel
def panel(seed=11):
    pen = Pen(seed); r = pen.rng
    W, H = 700, 990
    X0, Y0, X1, Y1 = 42, 42, 658, 948

    # --- background: wind lines, all hand strokes
    y = Y0 + 8
    while y < Y1 - 6:
        x = X0 + r.uniform(-4, 30)
        while x < X1 - 20:
            L = r.uniform(80, 300)
            x2 = min(X1 - r.uniform(2, 14), x + L)
            mid = ((x+x2)/2, y + r.uniform(-8, 8))
            pen.stroke([(x, y), mid, (x2, y + r.uniform(-6, 6))], w=r.uniform(0.9, 1.7), step=3, gain=0.08, noise=0.01, wp_err=2, overshoot=(0, 6), op=r.uniform(.55, .9))
            x = x2 + r.uniform(10, 60)
        y += r.uniform(9, 16)

    # --- dog silhouette landmarks (rough, deliberately lopsided)
    head_top = [(236, 346), (262, 306), (336, 286), (414, 294), (466, 322)]
    chin = [(252, 470), (286, 521), (358, 537), (430, 515), (458, 466)]
    earL_out = [(240, 322), (196, 344), (170, 420), (176, 500), (204, 550), (236, 546)]
    earL_in = [(236, 546), (252, 480), (262, 400), (250, 334)]
    earR_out = [(462, 316), (514, 330), (547, 412), (550, 512), (534, 594), (500, 590)]
    earR_in = [(500, 590), (482, 500), (472, 410), (468, 330)]
    bodyL = [(298, 526), (277, 602), (261, 690), (238, 762), (250, 822), (300, 842)]
    bodyR = [(422, 520), (441, 610), (456, 700), (481, 770), (471, 826), (420, 843)]
    tail = [(472, 792), (522, 772), (546, 722), (530, 690), (514, 706)]

    # white-out the dog & tail area first (covers the wind lines behind it)
    sil = [pen.path(p, wp_err=0) for p in (head_top, chin, earL_out, earR_out, bodyL, bodyR, [(300, 842), (420, 843)])]
    pen.whiteout(sil, inset=1.5)
    pen.whiteout([pen.path(tail, wp_err=0)], inset=-4, row=3, w=9)

    # ground shadow (scribble)
    for k in range(16):
        yy = 848 + k*1.6 + r.uniform(-1, 1)
        x0 = 230 + abs(k-6)*6 + r.uniform(-8, 8); x1 = 500 - abs(k-6)*6 + r.uniform(-8, 8)
        pen.stroke([(x0, yy), (x1, yy + r.uniform(-2, 2))], w=r.uniform(1.2, 2.4), step=3, gain=0.1, noise=0.012, op=.85)

    # --- body (only the visible parts are drawn: lines start under the chin)
    pen.stroke(tail, w=3.4)
    pen.stroke(bodyL, w=3.6); pen.stroke(bodyR, w=3.6)
    pen.stroke([(300, 842), (360, 848), (420, 843)], w=3.0)
    pen.stroke([(290, 722), (266, 782), (287, 832)], w=2.6)
    pen.stroke([(442, 722), (468, 782), (451, 832)], w=2.6)
    pen.stroke([(318, 640), (312, 752), (309, 838)], w=2.4)
    pen.stroke([(398, 640), (402, 752), (404, 839)], w=2.4)
    pen.stroke([(356, 708), (357, 842)], w=2.0)
    for px in (312, 330, 402, 384):
        pen.stroke([(px, 840), (px+4, 830), (px+9, 840)], w=1.8, step=1.2, gain=0.5, maxturn=0.8, overshoot=(0, 1))
    # collar & tag
    pen.stroke([(296, 536), (360, 554), (424, 534)], w=2.6)
    pen.stroke([(298, 553), (360, 572), (426, 552)], w=2.6)
    pen.stroke([(354, 574), (348, 588), (360, 596), (372, 586), (364, 574), (355, 576)], w=2.2, step=1.2, gain=0.5, maxturn=0.9, wp_err=1)

    # --- head (top & chin only; cheeks are hidden behind the ears)
    pen.stroke(head_top, w=3.8)
    pen.stroke(chin, w=3.8)

    # --- ears: white-out band, black scribble fill, shine, then the edge strokes
    for out_, in_ in ((earL_out, earL_in), (earR_out, earR_in)):
        A = pen.path(out_, wp_err=0, overshoot=(0, 0)); B = pen.path(in_[::-1], wp_err=0, overshoot=(0, 0))
        pen.scribble_between(A, B, w=6, spacing=2.6)
        pen.stroke(out_, w=4.0); pen.stroke(in_, w=3.4)
        mx = sum(p[0] for p in out_)/len(out_); my = out_[1][1] + 40
        for k in range(4):
            sx = mx + (k-1.5)*7 + r.uniform(-2, 2)
            pen.stroke([(sx, my), (sx+2, my+22+r.uniform(0, 10))], w=3, color='#fbfaf6', step=1.4, overshoot=(0, 2))

    # --- face
    pen.stroke([(282, 372), (306, 361)], w=2.6, step=1.5)                     # sad brows
    pen.stroke([(380, 349), (414, 357)], w=2.6, step=1.5)
    pen.stroke([(278, 401), (292, 386), (313, 384), (327, 397)], w=4.4, step=1.5, gain=0.3)   # small eye
    pen.stroke([(283, 415), (301, 424), (322, 416)], w=1.8, step=1.5, gain=0.3)
    pen.scribble_blob(303, 404, 8, 9, w=3.6, n=40)
    pen.stroke([(298, 399), (300, 400)], w=4.4, color='#fbfaf6', step=0.8, overshoot=(0, 1))
    pen.stroke([(364, 393), (380, 369), (410, 366), (430, 389)], w=5.0, step=1.5, gain=0.3)   # big eye
    pen.stroke([(368, 413), (393, 430), (424, 415)], w=2.0, step=1.5, gain=0.3)
    pen.scribble_blob(399, 395, 13, 15, w=4.0, n=60)
    pen.stroke([(392, 386), (395, 388)], w=6.5, color='#fbfaf6', step=0.8, overshoot=(0, 1))
    pen.stroke([(407, 405), (408, 406)], w=3.0, color='#fbfaf6', step=0.8, overshoot=(0, 1))
    pen.scribble_blob(346, 455, 13, 8, w=3.6, n=40)                           # nose
    pen.stroke([(330, 452), (344, 444), (362, 450), (352, 464), (338, 463), (330, 452)], w=2.4, step=1.2, gain=0.5, maxturn=0.9)
    pen.stroke([(346, 465), (347, 476)], w=2.2, step=1.2)
    pen.stroke([(316, 474), (331, 489), (347, 478)], w=2.6, step=1.4, gain=0.35)          # crooked mouth
    pen.stroke([(347, 478), (363, 488), (380, 469)], w=2.6, step=1.4, gain=0.35)
    pen.stroke([(357, 486), (360, 496), (364, 486)], w=1.8, step=0.9, gain=0.6, maxturn=1)  # tooth
    for bx, by in ((268, 450), (420, 440)):                                    # blush hatching
        for k in range(5):
            pen.stroke([(bx + k*7 + 6, by), (bx + k*7, by + 14)], w=1.6, step=1.2, overshoot=(0, 2))
    # sweat drop
    pen.stroke([(470, 300), (462, 318), (468, 328), (477, 320), (470, 300)], w=2.2, step=1.1, gain=0.5, maxturn=0.9, wp_err=0.8)

    # --- speech bubble: one hand stroke around landmarks with a detour to the tail
    bub = [(505, 105), (568, 118), (602, 160), (586, 206), (528, 228), (486, 232), (452, 276), (458, 228),
           (420, 210), (402, 166), (428, 120), (505, 105), (530, 108)]
    bp = pen.path(bub, wp_err=2.5, gain=0.18)
    pen.whiteout([bp[:-8]], inset=1.0, row=3, w=7)
    pen.ink(bp, w=2.8, taper=(0.05, 0.08))
    pen.letter('STILL', 502, 158, 24)
    pen.letter('HERE...', 502, 196, 24)

    # --- panel border: four strokes that overshoot at the corners
    for a, b in (((X0-6, Y0), (X1+8, Y0+1)), ((X1, Y0-6), (X1-1, Y1+8)), ((X1+6, Y1), (X0-8, Y1-1)), ((X0, Y1+6), (X0+1, Y0-8))):
        pen.stroke([a, ((a[0]+b[0])/2, (a[1]+b[1])/2), b], w=3.6, step=3, gain=0.1, noise=0.006, wp_err=1.5, overshoot=(0, 4), taper=(0.04, 0.06))

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
 <filter id="ink" filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">
  <feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="2" seed="4" result="g"/>
  <feDisplacementMap in="SourceGraphic" in2="g" scale="2.2" result="d"/>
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
<g filter="url(#ink)">{''.join(pen.out)}</g>
<rect width="{W}" height="{H}" filter="url(#paper)" style="mix-blend-mode:multiply" opacity=".35"/>
</svg>'''
    return svg, W, H

if __name__ == '__main__':
    o = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    svg, W, H = panel(); (o/'dog-brush-only.svg').write_text(svg); print('ok', svg.count('<path'))
