"""v3: 80s shoujo-manga ink style. Tapered G-pen lines (filled polygons), solid blacks,
sparkly eyes, stripe screentone, floating hearts. Painter's order, nothing see-through."""
import math, random, sys, pathlib
from draw import parse_path, sample_sub, catmull, jitter, to_d, ellipse_pts, mirror
from draw2 import HEAD, EAR_L, EAR_L_OPEN, BODY, LEGLINES, TAIL, NOSE, P

INK = '#111'

def brush(pts, w, rng, taper=0.3, closed=False, wobble=0.25):
    """Tapered pen stroke as a filled polygon."""
    pts = jitter(pts, 0.5, rng, False)
    if closed: pts = pts + pts[:6]                       # overlap the join a little
    L = [0.0]
    for a, b in zip(pts, pts[1:]): L.append(L[-1] + math.dist(a, b))
    tot = L[-1] or 1
    ph = rng.uniform(0, 6.3)
    left, right = [], []
    for i, p in enumerate(pts):
        a = pts[max(0, i-1)]; b = pts[min(len(pts)-1, i+1)]
        dx, dy = b[0]-a[0], b[1]-a[1]; n = math.hypot(dx, dy) or 1
        nx, ny = -dy/n, dx/n
        t = L[i]/tot
        tp = min(1.0, t/taper, (1-t)/taper) if taper > 0 else 1.0
        ww = w * max(0.12, tp)**0.7 * (1 - wobble + wobble*math.sin(L[i]*0.03+ph)**2) / 2
        left.append((p[0]+nx*ww, p[1]+ny*ww)); right.append((p[0]-nx*ww, p[1]-ny*ww))
    return '<path d="%s" fill="%s"/>' % (to_d(left + right[::-1], True), INK)

def heart_pts(cx, cy, s, rot):
    pts = []
    for k in range(60):
        t = 2*math.pi*k/60
        x = 16*math.sin(t)**3
        y = -(13*math.cos(t) - 5*math.cos(2*t) - 2*math.cos(3*t) - math.cos(4*t))
        r = math.radians(rot)
        x, y = x*s/16, y*s/16
        pts.append((cx + x*math.cos(r) - y*math.sin(r), cy + x*math.sin(r) + y*math.cos(r)))
    return pts

def style_shoujo(seed=8):
    rng = random.Random(seed)
    W, H = 800, 900
    out, defs = [], []
    DY = -70
    def T(pts): return [(x, y+DY) for x, y in pts]

    def shape(pts, fill='#fff', w=4.0, closed=True, taper=0.12):
        s = ''
        if fill: s += '<path d="%s" fill="%s" stroke="%s" stroke-width="4" stroke-linejoin="round"/>' % (to_d(pts, True), fill, fill)
        if w: s += brush(pts, w, rng, taper=taper, closed=closed)
        out.append(s)

    # --- floating hearts & sparkles (behind the dog)
    for cx, cy, s, rot in [(600, 120, 26, 12), (680, 210, 20, -10), (560, 230, 16, 18), (700, 330, 24, 6), (130, 150, 18, -14),
                           (90, 270, 13, 10), (640, 420, 15, -6), (180, 70, 11, 20), (720, 90, 13, -18)]:
        shape(heart_pts(cx, cy, s, rot), w=2.6, taper=0.05)
    for sx, sy, r in [(250, 130, 12), (520, 90, 9), (150, 380, 10), (690, 500, 9), (110, 520, 7)]:
        star = []
        for k in range(8):
            rr = r if k % 2 == 0 else r*0.22
            a = math.pi/4*k - math.pi/2
            star.append((sx+math.cos(a)*rr, sy+math.sin(a)*rr))
        out.append('<path d="%s" fill="%s"/>' % (to_d(catmull(star, closed=True, per=1), True), INK))
    # rain-ish bubbles, very sparse, like old screentone dots
    for _ in range(26):
        x, y = rng.uniform(60, 740), rng.uniform(40, 560)
        if 230 < x < 570 and y > 200: continue
        out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="1.3"/>' % (x, y, rng.uniform(2, 4.5), INK))

    # --- dog, back to front
    out.append(brush(T(P(TAIL)), 4.0, rng, taper=0.25))
    shape(T(P(BODY)), w=4.2)
    for d in LEGLINES[:5]: out.append(brush(T(P(d)), 2.8, rng, taper=0.35))
    for d in LEGLINES[5:]: out.append(brush(T(P(d)), 2.0, rng, taper=0.3))

    # striped bandana (screentone stripes clipped to the triangle)
    band = T(catmull([(318, 546), (400, 560), (484, 544), (470, 580), (430, 622), (402, 660), (372, 622), (332, 582)], closed=True, per=3))
    defs.append('<clipPath id="band"><path d="%s"/></clipPath>' % to_d(band, True))
    stripes = ''.join('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2"/>' % (x, 460, x+18, 640, INK) for x in range(300, 500, 7))
    out.append('<path d="%s" fill="#fff"/><g clip-path="url(#band)">%s</g>' % (to_d(band, True), stripes) + brush(band, 3.6, rng, taper=0.08, closed=True))
    knot = T(ellipse_pts(400, 556, 16, 11, 30))
    shape(knot, w=3.0)

    shape(T(P(HEAD)), w=4.6, taper=0.08)

    # black glossy ears with white shine strokes and white hearts (like the ink-black hair)
    for idx, (closed_d, open_d) in enumerate(((EAR_L, EAR_L_OPEN), (mirror(EAR_L), mirror(EAR_L)[:-2]))):
        ep = T(P(closed_d))
        defs.append('<clipPath id="ear%d"><path d="%s"/></clipPath>' % (idx, to_d(ep, True)))
        shine = ''
        xs = [p[0] for p in ep]; ys = [p[1] for p in ep]
        cx = sum(xs)/len(xs)
        for k in range(5):
            x = cx - 22 + k*9 + rng.uniform(-2, 2); y = min(ys) + 60 + rng.uniform(-6, 6)
            shine += brush([(x, y), (x+1, y+12), (x+2, y+26)], 3.0, rng, taper=0.45).replace(INK, '#fff')
        hearts = ''
        for hx, hy, hs in [(cx+4, min(ys)+130, 11), (cx-10, min(ys)+175, 8)]:
            hearts += '<path d="%s" fill="#fff"/>' % to_d(heart_pts(hx, hy, hs, rng.uniform(-15, 15)), True)
        out.append('<path d="%s" fill="%s" stroke="%s" stroke-width="3"/>' % (to_d(ep, True), INK, INK)
                   + '<g clip-path="url(#ear%d)">%s%s</g>' % (idx, shine, hearts))
        out.append(brush(T(P(open_d)), 3.4, rng, taper=0.1))

    # eyes: big shoujo eyes
    for ex, side in ((342, -1), (458, 1)):
        ey = 432 + DY
        eye = ellipse_pts(ex, ey, 37, 47, 64)
        out.append('<path d="%s" fill="#fff"/>' % to_d(eye, True))
        defs.append('<clipPath id="eye%d"><path d="%s"/></clipPath>' % (ex, to_d(eye, True)))
        iris = ellipse_pts(ex + side*2, ey + 6, 30, 40, 60)
        ring = ''.join('<path d="%s" fill="none" stroke="#fff" stroke-width="1.6"/>' % to_d([(ex+side*2+math.cos(t)*r, ey+6+math.sin(t)*r*1.33) for t in [0.25 + k*0.05 for k in range(52)]]) for r in (18, 23))
        hl = ('<circle cx="%.1f" cy="%.1f" r="11" fill="#fff"/><circle cx="%.1f" cy="%.1f" r="5" fill="#fff"/>'
              '<circle cx="%.1f" cy="%.1f" r="2.4" fill="#fff"/><circle cx="%.1f" cy="%.1f" r="1.8" fill="#fff"/>') % (
              ex-10, ey-12, ex+12, ey+22, ex+16, ey-6, ex-14, ey+24)
        out.append('<g clip-path="url(#eye%d)"><path d="%s" fill="%s"/>%s%s</g>' % (ex, to_d(iris, True), INK, ring, hl))
        # heavy upper lid that overshoots the eye, lashes on the outer corner, thin lower lid
        lid = [(ex + math.cos(t)*40, ey + math.sin(t)*49) for t in [math.pi*1.05 + k*math.pi*0.9/30 for k in range(31)]]
        if side < 0: lid = lid[::-1]
        out.append(brush(lid, 7.5, rng, taper=0.35))
        ox, oy = lid[-1]
        for k, (lx, ly) in enumerate([(-14, -8), (-16, 2), (-12, 12)]):
            out.append(brush([(ox, oy+k*5), (ox + side*-lx*0.5, oy + ly*0.5 + k*5), (ox + side*-lx, oy + ly + k*5)], 3.2, rng, taper=0.5))
        low = [(ex + math.cos(t)*36, ey + math.sin(t)*47) for t in [math.pi*0.3 + k*math.pi*0.4/14 for k in range(15)]]
        out.append(brush(low, 2.0, rng, taper=0.5))
    # blush: diagonal hatching
    for bx in (305, 495):
        for k in range(6):
            x = bx - 20 + k*8
            out.append(brush([(x+8, 488+DY), (x, 508+DY)], 1.8, rng, taper=0.4))
    # nose & a small happy mouth
    out.append('<path d="%s" fill="%s"/>' % (to_d(T(P(NOSE)), True), INK))
    nx, ny = 395, 500+DY
    out.append(brush([(nx, ny), (nx+1, ny+9)], 2.4, rng, taper=0.3))
    out.append(brush(catmull([(nx-20, ny+6), (nx-10, ny+16), (nx+1, ny+9)], per=2), 2.6, rng, taper=0.35))
    out.append(brush(catmull([(nx+1, ny+9), (nx+12, ny+16), (nx+22, ny+6)], per=2), 2.6, rng, taper=0.35))

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>{''.join(defs)}
 <filter id="ink" filterUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="1" seed="6" result="g"/><feDisplacementMap in="SourceGraphic" in2="g" scale="1.6"/></filter>
</defs>
<rect width="{W}" height="{H}" fill="#fdfdfb"/>
<g filter="url(#ink)">{''.join(out)}</g>
</svg>'''
    return svg, W, H

if __name__ == '__main__':
    o = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    svg, W, H = style_shoujo(); (o/'dog-shoujo.svg').write_text(svg); print('dog-shoujo')
