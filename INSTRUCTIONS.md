# nicolaides

Line drawings made by a simulated hand moving a pen: you write a scene (what to draw, as
rough landmarks), a style says how the hand draws it, and the plugin returns a PNG. No AI,
free, nothing leaves the computer, the same scene and seed give the same picture.

## When to use it

- The creator wants a hand-drawn look: a one-line blind contour, a manga panel with ink
  blacks and lettering, a sketchy storyboard frame, a title card with drawn letters.
- You need a precise composition you control point by point (where the bubble is, what it
  says, where the character stands).

Not for photoreal or painted stills (use the director's image generation), and not for
anything that needs colour: the ink is black on white.

## How

1. Write the scene as a `.toml` file in the project folder (format below).
2. Run:

```bash
reminiscor-director plugin run nicolaides draw --scene panel.toml --project <p>
reminiscor-director plugin run nicolaides draw --scene panel.toml --style blind-contour --seed 7 --project <p>
```

- `--project <p>` adds the PNG as an image (a reference) of the project; it shows on the
  Canvas as a card. `--asset-name <name>` names it; the same name again is its next version.
- `--style`: `blind-contour` (one continuous wandering line, like a blind contour study) or
  `brush-manga` (brush ink, scribbled blacks, wind-line background), `dotted-contour` (bare
  outline in dots, crowded at details and sparse on long edges, no blacks), `book-ink` (old book illustration: bold contour, one or two
  solid blacks, short hatching, bare paper) or `dry-brush` (a wide half-dry brush: every
  stroke is streaks of bristles with dry gaps; for hair, fur, grass). Without it: the scene's
  `style`, else the `default_style` setting.
- `--style-file my-style.toml`: a style of the creator's own, in the same format as the
  built-ins (wins over `--style`).
- `--seed N`: another take of the same scene. Change the seed, not the landmarks, when the
  creator says "same, but draw it again".

## The scene (write it for the creator)

Coordinates are px, x to the right, y down, in `[canvas] size`. Full reference: `src/nicolaides/docs/scene-format.md`
in this plugin's folder.

```toml
seed = 7
[canvas]
size = [700, 990]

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
follows = "cat"   # stays under the feet when a style resizes the body
```

- A person is `kind = "figure"`, not raw routes: `head_px` and either `joints = {L_sh, R_sh,
  L_hip, R_hip, nose, ...}` (the person's own left and right; add the elbows, wrists, knees
  and ankles the pose needs) or `pose = "stand" | "walk" | "sit" | "sit_crossed" | "lie"`
  with `at = [x, y]`. The engine builds the body, the hands and what hides what; clothes go
  into the figure's own `routes`. Example: `skills/nicolaides/figure.toml`.
- Subjects: `drawing` (routes the hand follows, in the order a hand would go), `figure`, `frame`,
  `bubble` (`box`, `tail`, `text`), `text` (`text`, `at`, `size?`), `shadow` (`points`, `width`,
  `follows?`: the drawing it lies under), `tone` (a hand-outlined zone of screentone or hatching). The id `background` is reserved.
- A complete example: `examples/dog.toml` in this plugin's folder.
- A route is `points` (`[x, y]` or `[x, y, detail]`, detail ≥ 0.6 = fine work: eyes, mouth),
  or a `spiral`, or a `zigzag`. Landmarks are rough on purpose: the hand adds the wobble.
  For a round form add `smooth = true` to the route; without it few points read as a polygon.
- What a drawing hides behind it (white-out styles): everything between its outermost lines, or
  exactly one closed outline. `cover = ["route"]` names the outline(s) yourself (for legs, an
  arch, a hand), `cover = []` hides nothing (hair, folds).
- Shading inside a form is a `fill` of the band between two routes of the drawing:
  `{kind = "scribble", between = ["a", "b"]}` is a solid black,
  `{kind = "hatching", between = ["a", "b"], angle = 45, gap = 4, cross = true}` thin parallel
  strokes (shaded side of a helmet, a cheek, a wall in half-shadow), and
  `{kind = "screentone", between = ["a", "b"], gap = 6, dot = 3, fade = true}` manga dot tone
  (mid grey: a uniform, a wall, a light shaft; `fade` thins it out towards the end of
  route `a`). Every key but `between` is optional. Draw the two edge routes where the grey
  should stop: the tone fills exactly the space between them. For a grey stripe between two
  blacks, use the black areas' inner edges as the tone's edges. Don't fake grey with zigzag
  routes: they read as teeth.
- Or outline the grey zone by hand, like cutting tone film: a `tone` subject,
  `{id = "shaft", kind = "tone", points = [[80, 60], [200, 60], [420, 640], [260, 640]], fade = true}`
  (`pattern = "hatching"` for hatching; the edge is not inked unless `outline = true`).
  Inside a drawing the same is `fills = [{kind = "screentone", area = "zone"}]` with a route
  `{id = "zone", draw = false, points = [...]}`: the zone bounds the fill but is not drawn.
- `[overrides]` changes style keys for this scene only: `"background.kind" = "none"`,
  `"line.blind.drift" = 2.0`, `"background.box" = [0, 200, 700, 990]` (background only in
  that box, so a caption zone at the top stays empty).
- For a frame of a shot, take `[canvas] size` from the project's ratio (16:9 → `[1280, 720]`).

## Settings (`plugin config nicolaides`)

- `default_style`: the style when neither the run nor the scene names one.
- `write_svg`: also return the SVG as a project document (vector, for print).
- `chrome_bin`: almost never needed: PNG export uses the bundled `resvg-py`. Only if a run
  fails with "no SVG->PNG renderer found": a path to Chrome/Chromium (used through
  Playwright), or better, ask the creator to install `resvg` (`brew install resvg`).

## Pitfalls

- Lettering knows `A`–`Z`, `0`–`9`, `. , ! ? ' - :`, space and `♥`; lowercase is drawn as
  uppercase. Any other character, Cyrillic included, fails the run naming the character:
  write the text in Latin or ask the creator.
- An unknown key or a wrong type fails with the place and a suggestion; fix the scene and run again.
- `blind-contour` is meant to drift: a face that comes out "wrong" is the style. If the
  creator wants it tighter, lower `"line.blind.drift"` in `[overrides]`, or use `brush-manga`.
- In one-line styles the pen travels between routes of a drawing and that travel is visible:
  order routes so each starts near where the last ended.
- A run also prints warnings (a form too small for the style, a travel line that will show,
  landmarks off the canvas): fix the scene until there are none.
- Every subject takes `offset = [dx, dy]` and `scale = s`, so a figure can be composed once
  and placed. A route with `ink = "white"` (and `width`) is a white stroke over the blacks.
- Look at the PNG before building on it (the card on the Canvas). A crooked line is the
  style; count fingers, limbs and eyes, and treat a shape you cannot name as an artifact.
