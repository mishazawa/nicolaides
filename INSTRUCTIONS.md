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
full colour: the ink is black on white (`tattoo-flash` adds one pink and silver glitter).

## How

1. Write the scene as a `.toml` file in the project folder (format below).
2. Run:

```bash
reminiscor-director plugin run nicolaides draw --scene panel.toml --project <p>
reminiscor-director plugin run nicolaides draw --scene panel.toml --style blind-contour --seed 7 --project <p>
```

- `--project <p>` adds the PNG as an image (a reference) of the project; it shows on the
  Canvas as a card. `--asset-name <name>` names it; the same name again is its next version.
- `--style`: `book-ink` (old book illustration: bold calm contour, a few solid blacks,
  short hatching), `brush-manga` (brush ink, scribbled blacks, wind-line background),
  `blind-contour` (one continuous wandering line, proportions swim on purpose),
  `dotted-contour` (a bare outline in dots), `dry-brush` (a wide half-dry brush: hair,
  fur, grass) or `tattoo-flash` (a flash sheet on cream paper: clean line, one pink, silver
  glitter). Without it: the scene's `style`, else the `default_style` setting.
- `--style-file my-style.toml`: a style of the creator's own, in the same format as the
  built-ins (wins over `--style`).
- `--seed N`: another take of the same scene. Change the seed, not the landmarks, when the
  creator says "same, but draw it again".

## The scene (write it for the creator)

Before composing, read these two files in this plugin's folder; this page does not repeat them:

- `src/nicolaides/docs/scene-format.md`: every subject kind and key, with an example.
- `skills/nicolaides/SKILL.md`: the per-style limits, the composing rules and the checklist
  for looking at the result (from "Styles" down; its "Run the engine" part is for another
  host). It points to `figures.md` for people and `by-hand.md` for animals and objects.

The shape of a scene (coordinates are px, x right, y down, in `[canvas] size`):

```toml
seed = 7
[canvas]
size = [1280, 720]          # a frame of a shot: take it from the project's ratio

[[subjects]]
id = "frame"
kind = "frame"

[[subjects]]
id = "bubble"
kind = "bubble"
box = [820, 80, 1100, 220]
tail = [760, 290]
text = "Still\nhere..."

[[subjects]]
id = "man"
kind = "figure"             # a person: the engine builds the body from a pose or joints
head_px = 70
pose = "stand"
at = [640, 400]

[[subjects]]
id = "cat"
kind = "drawing"            # anything else: routes of rough landmarks the hand follows
routes = [
  {id = "head", smooth = true, points = [[300, 430], [360, 420], [390, 470], [360, 520], [300, 520], [280, 470], [300, 430]]},
  {id = "ear_l", points = [[296, 436], [290, 388], [326, 420]]},
  {id = "ear_r", points = [[350, 420], [384, 386], [382, 440]]},
  {id = "eye_l", points = [[312, 466, 0.7], [326, 462, 0.7]]},
  {id = "eye_r", points = [[350, 462, 0.7], [364, 466, 0.7]]},
]
```

Worked examples: `examples/dog.toml`, `examples/flash.toml` (colour and glitter), `skills/nicolaides/figure.toml`.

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
- An unknown key or a wrong type fails with the place and a suggestion; fix the scene and
  run again.
- A run's note lists warnings (a form too small for the style, a travel line that will
  show, landmarks off the canvas): fix the scene until there are none.
- `blind-contour` is meant to drift: a face that comes out "wrong" is the style. For a
  tighter one, lower `"line.blind.drift"` in `[overrides]` or use `book-ink`.
- Look at the PNG before building on it (the card on the Canvas). A crooked line is the
  style; count fingers, limbs and eyes, and treat a shape you cannot name as an artifact.
