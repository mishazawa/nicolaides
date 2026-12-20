# Scene format

A scene is a TOML file (or TOML text) that says **what** to draw: subjects and rough
landmarks. The style says **how** the hand draws them. Coordinates are px in the canvas,
x to the right, y down. Unknown keys, wrong types and unknown characters are errors that
name the place and suggest a fix.

## Header

| Key | Type | Default | Meaning |
|---|---|---|---|
| `style` | string | none (the caller picks) | Built-in style id (`blind-contour`, `brush-manga`) or a `.toml` path |
| `seed` | integer | `0` | Same seed + same scene = same drawing. Each subject gets its own RNG `"{seed}:{id}"`, so editing one subject doesn't change the others |
| `[canvas] size` | `[w, h]` integers | style `output.size` | The coordinate space of all landmarks. Output pixels = size × style `output.scale` |
| `[overrides]` | table | `{}` | Style keys to change for this scene, dotted: `"line.blind.drift" = 2.0`, `"background.kind" = "none"`. Validated like a style file |
| `[[subjects]]` | list of tables | required | What to draw, see below |

## Subjects

Every subject has a unique `id` and a `kind`: `drawing`, `frame`, `bubble`, `text` or `shadow`.

**Draw order** comes from the style's `continuity.subjects_order` (a list of kinds, e.g.
`["frame", "bubble", "text", "drawing", "shadow"]`): subjects are sorted by kind, file order
within a kind, kinds not in the list last. If the style has no list, file order is used.
Later subjects are drawn on top. Change it per scene with
`[overrides] "continuity.subjects_order" = [...]`.

### `drawing`: a character or object

| Key | Type | Meaning |
|---|---|---|
| `routes` | list of routes, required | Paths the hand moves through, in the order a hand would go |
| `fills` | list, optional | Solid blacks: `{kind = "scribble", between = ["route_a", "route_b"]}` scribbles back and forth in the band between two routes of this drawing. Skipped when the style has `fills.solid_black = "none"` |

A **route** has an `id` (unique in the drawing), optional `part` and `side`, and exactly one
of `points`, `spiral`, `zigzag`:

- `points = [[x, y], [x, y, detail], ...]`, at least 2. `detail` is 0..1, default `0.3`;
  `>= 0.6` marks fine work (eyes, mouth): the hand slows down and drifts less there.
- `spiral = {center = [x, y], radius = r, turns = 3.5, detail = 0.9}`: an inward spiral
  (eyes, curls). `turns` and `detail` are optional.
- `zigzag = {from = [x, y], to = [x, y], width = w, count = n, detail = 0.3}`: travels from
  `from` to `to`, swinging `w/2` to each side, `n` swings. For shading and shadows.
- `part = "head" | "body" | "limb" | "eye"` applies the style's `[proportions]`: `head`
  routes are scaled about the center of all head routes (plus tilt and lift), `body` from
  its top center, `limb` stretched in y by `limb_length`; `eye` moves with the head. No
  `part` = no transform.
- `side = "left" | "right"`: `right` gets `1 + asymmetry` (one ear longer than the other);
  the `right` eye is also scaled by `eye_size_ratio`.

With `continuity.mode = "one_line_per_subject"` all routes of a drawing are one pen line,
in route order: the hand travels from the end of one route to the start of the next, and
the travel line is visible. Order routes so the travel is short and natural.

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
  {id = "ear", part = "head", side = "right", points = [[400, 300], [430, 240], [440, 310]]},
  {id = "eye", part = "eye", side = "right", spiral = {center = [390, 340], radius = 10}},
  {id = "back", part = "body", points = [[300, 400], [260, 520], [280, 640], [420, 640], [430, 520], [400, 400]]},
  {id = "belly", part = "body", points = [[320, 420], [300, 520], [320, 620]]},
]
fills = [{kind = "scribble", between = ["back", "belly"]}]

[[subjects]]
id = "ground"
kind = "shadow"
points = [[260, 660], [440, 660]]
width = 18

[[subjects]]
id = "caption"
kind = "text"
text = "Waiting"
at = [350, 900]
```
