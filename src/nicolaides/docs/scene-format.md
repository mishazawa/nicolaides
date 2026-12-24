# Scene format

A scene is a TOML file (or TOML text) that says **what** to draw: subjects and rough
landmarks. The style says **how** the hand draws them. Coordinates are px in the canvas,
x to the right, y down. Unknown keys, wrong types and unknown characters are errors that
name the place and suggest a fix.

## Header

| Key | Type | Default | Meaning |
|---|---|---|---|
| `style` | string | none (the caller picks) | Built-in style id (`blind-contour`, `brush-manga`, `dotted-contour`, `book-ink`, `dry-brush`) or a `.toml` path |
| `seed` | integer | `0` | Same seed + same scene = same drawing. Each subject gets its own RNG `"{seed}:{id}"`, so editing one subject doesn't change the others |
| `[canvas] size` | `[w, h]` integers | style `output.size` | The coordinate space of all landmarks. Output pixels = size × style `output.scale` |
| `[overrides]` | table | `{}` | Style keys to change for this scene, dotted: `"line.blind.drift" = 2.0`, `"background.kind" = "none"`, `"background.box" = [0, 200, 700, 990]` (background only inside that box, e.g. to keep a caption zone empty). Validated like a style file |
| `[[subjects]]` | list of tables | required | What to draw, see below |

## Subjects

Every subject has a unique `id` and a `kind`: `drawing`, `frame`, `bubble`, `text`, `shadow` or `tone`.

Every kind also takes `offset = [dx, dy]` and `scale = s`: the subject's coordinates are
multiplied by `scale`, then moved by `offset`. Compose a figure in its own coordinates (say
from `[0, 0]`), then place and size it with these two keys instead of rewriting its numbers.
Sizes in px (a shadow's `width`, a text's `size`) scale too; a fill's `gap` and `dot` do not.
The id `background` is reserved (the style's background marks are drawn under that name).

**Draw order** comes from the style's `continuity.subjects_order` (a list of kinds, e.g.
`["frame", "tone", "bubble", "text", "drawing", "shadow"]`): subjects are sorted by kind, file order
within a kind, kinds not in the list last. If the style has no list, file order is used.
Later subjects are drawn on top. Change it per scene with
`[overrides] "continuity.subjects_order" = [...]`.

### `drawing`: a character or object

| Key | Type | Meaning |
|---|---|---|
| `routes` | list of routes, required | Paths the hand moves through, in the order a hand would go |
| `cover` | list of route ids, optional | Which outlines hide what is behind the drawing, in styles with white-out. See [Covering](#covering) |
| `fills` | list, optional | Fills of the band between two routes of this drawing: `scribble` (solid black), `hatching` or `screentone` (grey). See [Fills](#fills) |

A **route** has an `id` (unique in the drawing), optional `part` and `side`, and exactly one
of `points`, `spiral`, `zigzag`:

- `points = [[x, y], [x, y, detail], ...]`, at least 2. `detail` is 0..1, default `0.3`;
  `>= 0.6` marks fine work (eyes, mouth): the hand slows down and drifts less there.
- `smooth = true` (with `points` only): the line bends through the points in a smooth curve
  instead of going straight from one to the next. Use it for round forms (a cheek, a nail, a
  puddle, a finger). Turns sharper than 75° stay corners. It adds no wobble or drift.
- `spiral = {center = [x, y], radius = r, turns = 3.5, detail = 0.9}`: an inward spiral
  (eyes, curls). `turns` and `detail` are optional.
- `zigzag = {from = [x, y], to = [x, y], width = w, count = n, detail = 0.3}`: travels from
  `from` to `to`, swinging `w/2` to each side, `n` swings. For shading and shadows.
- `part = "head" | "body" | "limb" | "eye"` applies the style's `[proportions]`: `head`
  routes are scaled about the center of all head routes (plus tilt and lift), `body` from
  its top center, `limb` stretched in y by `limb_length`; `eye` moves with the head. No
  `part` = no transform.
  A style with `proportions.warp` also bends the whole drawing smoothly (all routes, with a
  part or not): sizes and angles swim, lines that met still meet. If one part should be
  bigger or longer in this picture (an ear, an eye), draw it that way in the landmarks.
- `ink = "white"`: the route is drawn in the style's white instead of ink, as its own
  stroke, on top of the drawing's fills and lines: a ray of light cut into a solid black, a
  scratch, a white strand of hair. `width = 14` sets its width in px (default: the style's
  nib width). It is never part of a one line and is not counted in `data-lines`.
- `draw = false`: the route is not inked. Use it for a zone that only bounds a fill
  (`area`, below): the hand still runs along it, so the zone's edge wobbles like a cut, but
  no line shows. It is left out of the one-line routing, and it hides what is behind it
  only when `cover` names it.

With `continuity.mode = "one_line_per_subject"` all routes of a drawing are one pen line,
in route order: the hand travels from the end of one route to the start of the next, and
the travel line is visible. Order routes so the travel is short and natural; a route that
starts where the previous one ended simply continues it. With `continuity.mode = "free"`
every route is its own stroke, and the pen also lifts where a route turns sharply back on
itself (a leg drawn down and up becomes two strokes), so the same scene works in both.

#### Covering

With `occlusion.mode = "whiteout"` a drawing is painted white before it is drawn, so what is
behind it doesn't show. (`"occlusion.mode" = "whiteout"` in `[overrides]` turns this on for a
style that leaves it off.) What gets painted:

- By default everything between the drawing's outermost lines, row by row. This closes a form
  made of several open lines, but it also paints under an arch or between two legs.
- A drawing with a single inked route that ends where it started: exactly the inside of it.
- `cover = ["outline"]`: exactly the inside of the routes named, each closed on itself. A
  route with `draw = false` works too, for a silhouette you don't want inked.
- `cover = []`: nothing. Use it for loose lines on top of something, such as hair or folds.

#### Fills

A fill covers either the **band** between two routes of the same drawing
(`between = ["a", "b"]`), as the hand drew them: the first route, then the second one back
to its start, closed. The routes may run either way (an ear drawn out and back). Or it
covers the **zone** one route outlines (`area = "zone"`): the route is taken as closed
(its last point joins its first). Give exactly one of `between` and `area`. Bands and zones
may be curved or concave. All marks are hand strokes and none of them goes outside.

| `kind` | What | Keys (all optional except `between`) | Skipped when |
|---|---|---|---|
| `scribble` (default) | Solid black: back-and-forth strokes across the band, white shine strokes on top | `between` or `area` | style `fills.solid_black = "none"` |
| `hatching` | Parallel thin strokes | `angle` (degrees, default style `fills.hatching_angle`), `gap` (px between strokes, default `fills.hatching_gap`), `cross = true` (a second pass at `angle + 90`) | style `fills.hatching = "none"` |
| `screentone` | A grid of tiny hand-drawn dots, like manga tone | `angle` (grid rotation, default `fills.screentone_angle`, classic 45), `gap` (px between dots, default `fills.screentone_gap`), `dot` (px across a dot, default `fills.screentone_dot`), `fade = true` (dots get fewer and smaller from the start of the first route towards its end: light falloff; for an `area`, from its first point towards the point halfway round) | style `fills.screentone = "none"` |

Angles are counter-clockwise on the page: `0` horizontal, `45` = `/`, `90` vertical,
`135` = `\`. Hatching stroke width is the style's `fills.hatching_width`. A denser tone is a
smaller `gap` or a bigger `dot`; dark grey is `cross = true` hatching. Other keys are an error.

```toml
[[subjects]]
id = "wall"
kind = "drawing"
routes = [
  {id = "left", points = [[20, 200], [20, 600]]},
  {id = "right", points = [[120, 200], [110, 600]]},
  {id = "beam_top", points = [[20, 160], [280, 170]]},
  {id = "beam_bottom", points = [[20, 190], [280, 196]]},
]
fills = [
  {kind = "screentone", between = ["left", "right"], fade = true},
  {kind = "hatching", between = ["beam_top", "beam_bottom"], angle = 135, gap = 4, cross = true},
]

[[subjects]]
id = "pot"
kind = "drawing"
routes = [
  {id = "body", points = [[420, 380], [600, 380], [630, 500], [580, 620], [450, 620], [400, 500], [420, 380]]},
  {id = "shade", draw = false, points = [[560, 390], [620, 500], [570, 610], [520, 600], [560, 500]]},
]
fills = [{kind = "screentone", area = "shade", gap = 4}]   # grey on the shaded side, no outline
```

Within a drawing the ink is laid in this order: white-out (styles with `occlusion.mode =
"whiteout"`), all `scribble` blacks (with their shine), then the `hatching` and
`screentone` fills in the order listed, then the line work of the routes on top. Fills are
not counted in `data-lines`.

### `frame`: the panel border

| Key | Type | Meaning |
|---|---|---|
| `box` | `[x0, y0, x1, y1]`, optional | The border. Default: the canvas inset by 42 px |

### `bubble`: speech bubble

| Key | Type | Meaning |
|---|---|---|
| `box` | `[x0, y0, x1, y1]`, required | The bubble's extent; the outline is a hand-drawn loop inside it |
| `tail` | `[x, y]`, required | Where the tail's tip points. Outline + tail are one line |
| `text` | string, required | Centered in the box. `\n` starts a new line |

### `text`: free lettering

| Key | Type | Meaning |
|---|---|---|
| `text` | string, required | `\n` starts a new line |
| `at` | `[x, y]`, required | Baseline point of the first line: its center (`align = "center"`) or start (`"left"`) |
| `size` | number, optional | Letter height in px. Default: style `lettering.height` |
| `align` | `"center"` \| `"left"` | Default `"center"` |

### `shadow`: cast shadow

| Key | Type | Meaning |
|---|---|---|
| `points` | landmarks, required | The center line of the shadow |
| `width` | number, required | Band width in px, filled with the style's `fills.shadow` (`zigzag` or `scribble`); skipped when it is `"none"` |
| `follows` | string, optional | The id of a drawing this shadow lies under. Styles change proportions (a smaller body lifts the feet); the shadow then moves and stretches with the drawing's feet, so it stays under them in every style |

### `tone`: a zone of screentone or hatching, outlined by hand

Like a piece of tone film an artist cuts along a hand-drawn outline: grey anywhere on the
panel (a light shaft, a wall in half-shadow, a stripe of grey across a face), not tied to
a drawing's routes.

| Key | Type | Meaning |
|---|---|---|
| `points` | landmarks, required, at least 3 | The zone's outline, closed automatically. It goes through the hand, so the edge wobbles like a cut |
| `pattern` | `"screentone"` (default) \| `"hatching"` | What fills the zone |
| `angle`, `gap` | numbers, optional | As in a drawing fill; default from the style's `[fills]` |
| `dot`, `fade` | optional, screentone only | As in a drawing fill. `fade` runs from the first point towards the point halfway round the outline |
| `cross` | optional, hatching only | A second pass at `angle + 90` |
| `outline` | `true` \| `false` (default) | Ink the zone's edge as a thin line. Off: only the tone shows, like the cut edge of tone film |

Draw order: in styles with `subjects_order` tones come right after the frame, so drawings
(and their white-out) go over them; in file order, a tone listed after a drawing lies on
top of it. `data-lines` is 0, or 1 with `outline = true`. Skipped when the style turns
the pattern off (`fills.screentone` / `fills.hatching = "none"`).

```toml
[[subjects]]
id = "light_shaft"
kind = "tone"
points = [[80, 60], [200, 60], [420, 640], [260, 640]]
fade = true          # densest at the hatch, thinning out towards the floor

[[subjects]]
id = "dark_corner"
kind = "tone"
pattern = "hatching"
cross = true
points = [[450, 80], [620, 100], [640, 260], [470, 280]]
```

## Warnings

`nicolaides check scene.toml --style <id>` and every render also report what is valid but
will not draw well in that style:

- a closed form or a U-turn (a fingertip, the gap between two fingers) smaller than the
  style can draw: it closes into a blot or a knot;
- in a one-line style, a long travel from the end of one route to the start of the next:
  that line shows and reads as something extra;
- landmarks outside the canvas.

Each names the subject and the route. `nicolaides style <id>` prints the style's limits in
px. Fix the scene until a render reports no warnings, or you know why one stays.

## Output

The SVG has one `<g data-subject data-kind data-lines>` per subject, in draw order, after a
`background` group when the style has a background. `data-lines` counts the pen-down ink
strokes of the subject's line work (routes, frame, bubble outline, shadow); white-out, shine,
fills (scribbles, hatching, screentone), tone zones without an outline and the lettering
inside a bubble are not counted, and a `text`
subject counts its letter strokes. So with `one_line_per_subject` every frame, bubble,
drawing and shadow has `data-lines="1"`.

## Lettering

Text is always legible, even in blind styles. The single-stroke font has `A`–`Z`, `0`–`9`,
`. , ! ? ' - :`, space and `♥`. Lowercase is drawn as uppercase. Any other character
(including Cyrillic, for now) is an error naming it.

## Example

```toml
style = "blind-contour"
seed = 7

[canvas]
size = [700, 990]

[overrides]
"line.blind.drift" = 2.0

[[subjects]]
id = "frame"
kind = "frame"

[[subjects]]
id = "bubble"
kind = "bubble"
box = [404, 104, 603, 232]
tail = [454, 274]
text = "Still\nhere..."

[[subjects]]
id = "cat"
kind = "drawing"
routes = [
  {id = "head", part = "head", points = [[300, 300], [380, 280], [430, 330], [400, 400], [310, 400], [280, 340]]},
  {id = "ear", part = "head", points = [[400, 300], [430, 240], [440, 310]]},
  {id = "eye", part = "eye", spiral = {center = [390, 340], radius = 10}},
  {id = "back", part = "body", points = [[300, 400], [260, 520], [280, 640], [420, 640], [430, 520], [400, 400]]},
  {id = "belly", part = "body", points = [[320, 420], [300, 520], [320, 620]]},
]
fills = [{kind = "scribble", between = ["back", "belly"]}]

[[subjects]]
id = "ground"
kind = "shadow"
points = [[260, 660], [440, 660]]
width = 18
follows = "cat"

[[subjects]]
id = "caption"
kind = "text"
text = "Waiting"
at = [350, 900]
```
