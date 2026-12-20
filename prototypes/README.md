# Prototypes

These are the throwaway scripts from the first experiments, in the order they were written.
They are here as a reference for the real engine: they show what was tried, what worked,
and why the rules in the main README exist. They are not the engine and have no tests,
so don't build on them directly.

```bash
cd prototypes
python3 oneline2.py out/          # each script writes .svg files into the given folder
CHROME_BIN=/path/to/chrome python3 render.py out/   # every .svg in the folder -> 2x .png (Playwright)
```

Scripts import each other (`draw` → `draw2` → `draw3`, `draw` → `brushonly` → `oneline2`),
so run them from this folder.

| Script | Output | What it tried | Takeaway |
|---|---|---|---|
| `draw.py` | `dog-pink-pencil`, `dog-ink-manga` | Bezier and ellipse shapes plus smooth noise jitter, watercolor and paper grain as SVG filters, and a tiny single-stroke font | Looks digital and geometric. All fills were drawn first and all lines on top, so shapes showed through each other |
| `draw2.py` | `*-v2` | Painter's order (each object's fill and lines go together, back to front), a global warp for crooked proportions, a speech bubble drawn as one outline with its tail | Fixes see-through overlaps and the bubble seam. Ears are stroked as open paths so they grow out of the head |
| `draw3.py` | `dog-shoujo` | 80s shoujo-manga ink: tapered G-pen strokes as filled polygons, solid blacks, sparkly eyes, stripe screentone | A clean style works, but it's still built on primitives |
| `brushonly.py` | `dog-brush-only` | **No primitives at all.** `Pen.path()` is the hand: inertia, wandering curvature, landmark error, overshoot, pressure. Scribble fills, white-out for occlusion, hand lettering | The geometric look is gone. The basis of the `brush-manga` style |
| `oneline.py` | `dog-one-line` | Blind contour: the whole picture is one continuous line, with drift that builds up along the route | Fun, but lines between subjects and the blind lettering were unwanted |
| `oneline2.py` | `dog-one-line-v2` (the README picture) | One line per subject, legible lettering, 10% less drift, broken proportions by part (head, body, right ear), chisel nib plus pressure swells, ink emitted in chunks so self-crossings stay solid | The basis of the `blind-contour` style |

The key pieces to port: `Pen.path` / `Pen.ink` / `scribble_between` / `whiteout` / `letter` in
`brushonly.py`, and `hand` / `chisel` / the proportion transforms in `oneline2.py`.
