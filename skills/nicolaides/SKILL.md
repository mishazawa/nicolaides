---
name: nicolaides
description: Draw a picture with the Nicolaïdes engine, a simulated hand that inks a scene TOML into a PNG. Use when the user says "draw it with Nicolaides", "нарисуй Николаидесом", "нарисуй в Николаидесе", "нарисуй сам" in a project that uses it, asks for a hand-drawn line drawing, a blind contour, an ink or manga panel, drawn lettering, or names a style (blind-contour, brush-manga, dotted-contour, book-ink, dry-brush). Not for photoreal or colour images.
---

# Drawing with Nicolaïdes

"Draw it with Nicolaïdes" means: **you** compose the picture as a scene file of rough
landmarks, the engine's hand draws it, you look at the PNG and fix the scene.

Do not do anything else in its place:

- no drawing code of your own (PIL, matplotlib, canvas, turtle, hand-written SVG). A script
  that only edits the scene's numbers (shift, scale, mirror the landmarks) is fine;
- no image generator;
- no changes to the engine's code to get one picture out;
- no description of a picture instead of a picture.

If the engine cannot do what was asked (colour, Cyrillic lettering, a photo look), say so in
one line and draw the nearest thing it can do.

## Run the engine

Use the first of these that works, and keep using it:

1. **The engine's MCP tools**, when the session has them: tools whose names end in
   `render_scene`, `list_styles`, `get_style` and `scene_format` (this plugin starts the
   server, so they are normally there). `render_scene` takes the scene as TOML text and
   returns the picture itself, so you see it at once; pass `save_to` (an absolute `.png`
   path) on the round you keep. Prefer this to the command line.
2. Inside a checkout of the nicolaides repo: `uv run nicolaides <command>`.
3. This plugin's own copy: `uv run --project "${CLAUDE_PLUGIN_ROOT}" nicolaides <command>`.
4. Anywhere with `uv` and network: `uvx --from git+https://github.com/mishazawa/nicolaides nicolaides <command>`.

In a reminiscor-director project, draw the final picture with
`reminiscor-director plugin run nicolaides draw --scene panel.toml --project <p>`, so it lands
on the Canvas. Use the commands below for your own looks before that.

| Command | MCP tool | What it gives |
|---|---|---|
| `nicolaides styles` | `list_styles` | the built-in styles, one line each |
| `nicolaides style <id>` | `get_style` | a style's description, its do and don't lists, its TOML |
| `nicolaides scene-format` | `scene_format` | the scene format reference |
| `nicolaides check scene.toml` | (`render_scene` reports the same errors) | key and type errors, with the place and a suggestion |
| `nicolaides render scene.toml --style <id> --seed 7 -o out.png` | `render_scene` | the PNG and the SVG next to it |
| `nicolaides joints photo.jpg` | none | a `figure` subject with the joints of the person in a photo. Optional: it says how to install what it needs. A first guess, see [figures.md](figures.md) |

## The loop

1. **Style.** Take the one the user named. If none, pick from the table below and say which.
   Read `nicolaides style <id>`: its do and don't lists are part of the brief.
2. **Read `nicolaides scene-format`** if you have not in this session. The examples here do
   not show every key.
3. **Plan before any coordinates.** What is in the picture and how big each thing is; then a
   canvas that fits them with about 10% margin, so no half of it stays empty. Check every
   small thing against the style's limits (table). **A person is a `kind = "figure"`
   subject** (joints or a named pose; the engine builds the body), not raw routes: read
   [figures.md](figures.md) first. For an animal, the same file.
4. **Write the scene** to a `.toml` file. Run `check --style <id>`, then `render`, and read
   the warnings both print. Keep each round's
   PNG (`r1.png`, `r2.png`) to compare.
5. **Look at the PNG** with the Read tool. Go through the checklist below. Never report a
   picture you have not looked at.
6. **Fix the scene and render again with the same seed**, so only your edit changes. Change
   the seed only for "the same, drawn again". Stop when the checklist passes. After four
   rounds on the whole picture, allow two more for one named detail, then show it and say
   what is still off.
7. **Give the user the PNG** (send the file when you can, else its full path), with the
   style and the seed.

## Styles

`nicolaides style <id>` (or `get_style`) ends with a `Limits:` line: read the numbers from
there, they follow the style's settings. For the built-ins:

| Style | Look | Pen | Line width | Smallest closed shape | Narrowest fingertip or gap |
|---|---|---|---|---|---|
| `book-ink` | bold calm contour, one or two solid blacks, short hatching | lifts between routes | 4.9 px | 15 px | 7 px |
| `dotted-contour` | bare outline in dots, no blacks | lifts between routes | 1.9 px | 6 px | 3 px |
| `brush-manga` | loose brush, scribbled blacks, wind-line background, white-out | lifts between routes | 3.4 px | 14 px | 7 px |
| `blind-contour` | one wandering line per subject; the whole drawing bends and drifts on purpose | never lifts inside a subject | 3.6 px | 11 px | 5 px |
| `dry-brush` | a wide half-dry brush: every stroke is streaks of bristles with dry gaps and ragged ends | lifts between routes | 10 px | 30 px | 15 px |

For a clean, readable figure use `book-ink`. `brush-manga` is loose and `blind-contour` is
wrong on purpose: say so before the user reads the looseness as a mistake. A style's don't
list wins over the examples here (no cast shadow in `book-ink`: show the floor with a short
ground stroke instead).

`dry-brush` is for what is made of strands: hair, fur, grass, cloth. Its line is wide, so
draw big and with few routes: one long `smooth` route per lock of hair, several side by
side for a mass, a `zigzag` route for a tuft. Landmarks with `detail >= 0.6` are drawn with
the tip of the brush, as a thin solid line (eyes, a mouth).

## Rules that prevent the usual artifacts

- **Give landmarks, not curves.** 5 to 12 rough points per contour. Add `smooth = true` to a
  round form. A turn sharper than 75° stays a corner even then: a round shoulder or knee
  needs four or five points around the bend, not three.
- **Small forms need `detail`.** `[x, y, 0.7]` for a face's marks; `[x, y, 1.0]` for a form
  near the style's limits (fingers, a thumb, a buckle): the hand then looks at the paper
  and does not drift. The hand slows down for small forms by itself, but under the limits
  even that gives a knot. In `book-ink`,
  `detail >= 0.6` also draws a thinner line, so keep a form's outer contour (a hand's
  outline, a profile's nose) at `0.5` when it is big enough, and use `1.0` only inside it.
- **Keep parallel lines apart.** Two lines closer than 2.5 × the line width merge into one
  blot (a seat and a thigh on it, two shoes side by side). Move one, or drop one.
- **Do not make a thing smaller than the style can draw.** Enlarge the figure, crop closer,
  or simplify the form (a hand as a mitten, an eye as one lid line).
- **A part that should be bigger is drawn bigger.** Styles bend a whole drawing
  (`blind-contour` swims on purpose) but never single out one part. A long ear or a big eye
  is your landmarks.
- **Read the warnings.** `check --style <id>` and every render list what will not draw well:
  a form too small for the style, a travel line that will show, landmarks off the canvas.
  Fix the scene until there are none, or you can say why one stays.
- **Compose once, place with `offset` and `scale`.** Every subject takes them. Build a figure
  in its own coordinates, then move or resize it with these keys, not by rewriting numbers.
- **Light on black is a white route**: `{id = "ray", ink = "white", width = 14, points = [...]}`
  is drawn over the drawing's blacks (a ray, a scratch, a white strand).
- **One-line styles show the travel.** In `blind-contour` the pen travels visibly from the
  end of one route to the start of the next. Order the routes as one walk around the figure,
  each starting where the last one ended. A route listed out of order draws a line across
  the picture.
- **Nothing shows through.** As soon as two things overlap, turn white-out on
  (`"occlusion.mode" = "whiteout"` in `[overrides]`) and list the subjects back to front:
  what is in front is its own subject, after what it covers. Then say what each subject
  hides:
  - a form made of several open lines (a body, an arm): add one closed route with
    `draw = false` that traces its silhouette, and name it: `cover = ["sil"]`;
  - loose lines that hide nothing (a chair's frame, hair strands, folds): `cover = []`;
  - without `cover`, everything between the subject's outermost lines is painted white,
    also under an arch and between two legs.

  [seated.toml](seated.toml) shows all three. Without overlap, just stop a line where
  another form would hide it.
- **In styles that bend proportions, keep a figure in one subject.** `part` transforms and
  the warp are worked out per subject, so in `blind-contour` an arm that is its own subject
  drifts away from its body. There, draw the figure as one subject and leave the overlap
  visible.
- **Grey is a fill**, never a zigzag route: `hatching` or `screentone` between two routes or
  in an `area`.
- **Lettering is Latin only**: `A–Z 0–9 . , ! ? ' - :` and `♥`. Another character fails the
  run. Tell the user and ask for a Latin text.

## Checklist for the look

A wobbly, crooked or loose line is the style and is fine. What is not fine is a picture that
shows **something that does not exist**. Check structure, not neatness:

- Does it read as the thing asked for, at a glance?
- **Count.** Also in a `figure`: the engine gets the structure right, a wrong joint still
  gives a wrong pose. Fingers on each hand (never more than five, a mitten counts as fine), arms,
  legs, eyes, ears, an animal's legs and tail. Count them in the PNG, not in the scene: a
  knot, a loop or a travel line can read as an extra finger or limb.
- Is every shape in the picture something you put there on purpose? Name each one. A shape
  you cannot name is an artifact: find the route that made it.
- Is every part attached where it belongs (hand to wrist, foot to ankle, head to neck)?
- Does every joint bend the way that joint can bend?
- Are both arms about one length, and both legs? Are the feet on one ground line?
- Have two neighbouring forms merged into one blot (two shoes, a hand and what it holds)?
- Does each object read as what it is without a caption?
- Does the figure do what was asked (reading: the head turned to the book)?
- Is the canvas filled, with no empty half?
- Is any line crossing the picture that no hand would draw (travel, a route out of order)?
- Does anything show through that should be hidden?
- Is the lettering inside its bubble and readable?
- Does the picture follow the style's do and don't lists?

For each "no", change the scene (a landmark, a `detail`, the route order, a size), not the
seed. Where an artifact comes from:

| You see | Cause | Fix |
|---|---|---|
| a knot or blot where a small form should be | the form is under the style's limits (a warning says so) | make it bigger or simpler; `detail = 1.0` on its landmarks |
| an extra finger, limb or stripe | a travel line (one-line styles), or a route that doubles back | reorder the routes; split the route in two |
| a shape inside another shape | a hidden line was drawn, or nothing covers it | stop the line; white-out and `cover` |
| the whole figure leans or swells | the style's `proportions.warp` (in `blind-contour`, on purpose) | `"proportions.warp" = 0` in `[overrides]`, or another style |
| a `figure`'s limb bent the wrong way, or twice too long | a joint in the wrong place, or left and right swapped (`L_` is the person's own left) | move the joint; read the bone warnings |
| a `figure`'s arm drawn through the body, or hidden behind it | the engine guessed the wrong order | give the arm's joints a depth: `[x, y, -1]` in front, `[x, y, 1]` behind |
| a part floating away from the body | a `part` that the style moves apart from the rest | `part = "body"` for everything below the neck |
