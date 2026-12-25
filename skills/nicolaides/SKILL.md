---
name: nicolaides
description: Draw a picture with the Nicolaïdes engine, a simulated hand that inks a scene TOML into a PNG. Use when the user says "draw it with Nicolaides", "нарисуй Николаидесом", "нарисуй в Николаидесе", "нарисуй сам" in a project that uses it, asks for a hand-drawn line drawing, a blind contour, an ink or manga panel, drawn lettering, or names a style (blind-contour, brush-manga, dotted-contour, book-ink, dry-brush, tattoo-flash). Not for photoreal or full-colour images.
---

# Drawing with Nicolaïdes

"Draw it with Nicolaïdes" means: **you** compose the picture as a scene file of rough
landmarks, the engine's hand draws it, you look at the PNG and fix the scene.

The picture comes from the engine and nothing else. A script that only edits the scene's
numbers (shift, scale, mirror) is fine; drawing code of your own (PIL, matplotlib, canvas,
hand-written SVG), an image generator, a change to the engine's code for one picture, or a
description in place of a picture is not this task.

If the engine cannot do what was asked (full colour, Cyrillic lettering, a photo look), say so in
one line and draw the nearest thing it can do.

## Run the engine

Use the first of these that works, and keep using it:

1. **The engine's MCP tools** (names end in `render_scene`, `list_styles`, `get_style`,
   `scene_format`). `render_scene` takes the scene as TOML text and returns the picture
   itself; pass `save_to` (an absolute `.png` path) on the round you keep.
2. Inside a checkout of the nicolaides repo: `uv run nicolaides <command>`.
3. This plugin's own copy: `uv run --project "${CLAUDE_PLUGIN_ROOT}" nicolaides <command>`.
4. Anywhere with `uv` and network: `uvx --from git+https://github.com/mishazawa/nicolaides nicolaides <command>`.

In a reminiscor-director project, draw the final picture with
`reminiscor-director plugin run nicolaides draw --scene panel.toml --project <p>`, so it lands
on the Canvas; use the commands below for your own looks before that.

| Command | MCP tool | What it gives |
|---|---|---|
| `nicolaides styles` | `list_styles` | the built-in styles, one line each |
| `nicolaides style <id>` | `get_style` | a style's description, its do and don't lists, its `Limits:` line, its TOML |
| `nicolaides scene-format` | `scene_format` | the scene format: every subject kind and key |
| `nicolaides check scene.toml --style <id>` | (`render_scene` reports the same) | errors with the place and a suggestion; warnings |
| `nicolaides render scene.toml --style <id> --seed 7 -o out.png` | `render_scene` | the PNG, the SVG next to it, warnings |
| `nicolaides joints photo.jpg` | none | a `figure` subject from a photo; see [figures.md](figures.md) |

## The loop

1. **Style.** Take the one the user named; else pick from the table below and say which.
   Read `nicolaides style <id>`: its do and don't lists are part of the brief and win over
   the examples here.
2. **Read `nicolaides scene-format`** once per session. This file does not repeat its keys.
3. **Plan before any coordinates.** What is in the picture and how big each thing is; then a
   canvas that fits them with about 10% margin. Size every small thing against the style's
   limits.
   - A person: a `kind = "figure"` subject. Read [figures.md](figures.md).
   - An animal, an object, or a person a figure cannot do: read [by-hand.md](by-hand.md).
4. **Write the scene** to a `.toml` file, `check --style <id>`, then `render`. Keep each
   round's PNG (`r1.png`, `r2.png`) to compare.
5. **Clear the warnings**: a form too small for the style, a travel line that will show,
   landmarks off the canvas, a bone too long. Fix the scene until none is left, or you can
   say why one stays.
6. **Look at the PNG** with the Read tool and go through the checklist below. A picture
   you have not looked at is not done.
7. **Fix the scene and render again with the same seed**, so only your edit changes. Change
   the seed only for "the same, drawn again". Done when the checklist passes. After four
   rounds on the whole picture, allow two more for one named detail, then show it and say
   what is still off.
8. **Give the user the PNG** (send the file when you can, else its full path), with the
   style and the seed.

## Styles

The `Limits:` line of `nicolaides style <id>` has the numbers for any style. The built-ins:

| Style | Look | Pen | Line width | Smallest closed shape | Narrowest fingertip or gap |
|---|---|---|---|---|---|
| `book-ink` | bold calm contour, one or two solid blacks, short hatching | lifts between routes | 4.9 px | 15 px | 7 px |
| `dotted-contour` | bare outline in dots, no blacks | lifts between routes | 1.9 px | 6 px | 3 px |
| `brush-manga` | loose brush, scribbled blacks, wind-line background, white-out | lifts between routes | 3.4 px | 14 px | 7 px |
| `blind-contour` | one wandering line per subject; the whole drawing bends and drifts on purpose | never lifts inside a subject | 3.6 px | 11 px | 5 px |
| `dry-brush` | a wide half-dry brush: streaks of bristles, dry gaps, ragged ends | lifts between routes | 10 px | 30 px | 15 px |
| `tattoo-flash` | separate designs on cream paper: clean line, one spot colour (pink), silver glitter, flat blacks, white-out | lifts between routes | 3.4 px | 10 px | 5 px |

- For a clean, readable figure use `book-ink`.
- `brush-manga` is loose and `blind-contour` is wrong on purpose: say so before the user
  reads the looseness as a mistake.
- `dry-brush` is for what is made of strands (hair, fur, grass, cloth). Draw big, with few
  routes: one long `smooth` route per lock, several side by side for a mass, a `zigzag` for
  a tuft. Landmarks with `detail >= 0.6` come out as a thin solid line (eyes, a mouth).
- `tattoo-flash` is the only one with colour. Every design needs a closed silhouette in
  `cover`, or the cream paper shows through it. Closed eyes, blacks and pink parts are
  `flat` fills with `area`; big soft masses are `glitter`. Worked example:
  `examples/flash.toml` in the nicolaides repo.

## Composing rules

- **Landmarks, not curves.** 5 to 12 rough points per contour; `smooth = true` on a round
  form. A turn sharper than 75° stays a corner, so a round shoulder or knee needs four or
  five points around the bend.
- **`detail` for small forms.** `[x, y, 0.7]` for a face's marks; `[x, y, 1.0]` for a form
  near the style's limits (a thumb, a buckle), so the hand looks at the paper. In
  `book-ink`, `detail >= 0.6` also thins the line: keep an outer contour at `0.5` and use
  `1.0` inside it.
- **Size to the limits.** Under them a form is a knot whatever its `detail`: enlarge the
  figure, crop closer, or simplify (a hand as a mitten, an eye as one lid line). Keep
  parallel lines 2.5 line widths apart, or they merge into a blot (two shoes, a seat and a
  thigh).
- **A part that should be bigger is drawn bigger.** Styles bend a whole drawing and never
  single out a part: a long ear is your landmarks.
- **Compose once, place with `offset` and `scale`**, which every subject takes.
- **One-line styles: routes are one walk.** The pen's travel from the end of one route to
  the start of the next is visible in `blind-contour`. Start each route where the last one
  ended.
- **Overlap needs white-out.** Put `"occlusion.mode" = "whiteout"` in `[overrides]` and
  list the subjects back to front; what is in front is its own subject. Say what each one
  hides ([seated.toml](seated.toml) shows all three):
  - a form made of several open lines (a body, an arm): a closed `draw = false` route that
    traces its silhouette, named in `cover = ["sil"]`;
  - loose lines that hide nothing (a chair's frame, hair strands, folds): `cover = []`;
  - no `cover`: everything between the subject's outermost lines turns white, also under
    an arch and between two legs.

  Without overlap, stop a line where another form would hide it.
- **In `blind-contour`, one figure is one subject.** Its bending is worked out per subject,
  so an arm that is its own subject drifts away from its body.
- **Grey is a fill** (`hatching` or `screentone`, between two routes or in an `area`); a
  zigzag route reads as teeth.
- **Light on black is a white route**: `{id = "ray", ink = "white", width = 14, points = [...]}`.
- **Lettering is Latin**: `A–Z 0–9 . , ! ? ' - :` and `♥`. Another character fails the run:
  tell the user and ask for a Latin text.

## Checklist for the look

A wobbly, crooked or loose line is the style and is fine. What is not fine is a picture that
shows **something that does not exist**. Check structure, not neatness, in the PNG and not
in the scene:

- Does it read as the thing asked for, at a glance?
- **Count**: fingers on each hand (five at most; a mitten is fine), arms, legs, eyes, ears,
  an animal's legs and tail. A knot, a loop or a travel line can read as an extra one. A
  `figure` has the right parts by construction, but a wrong joint still gives a wrong pose.
- **Name every shape.** One you cannot name is an artifact: find the route that made it.
- Is every part attached where it belongs (hand to wrist, foot to ankle, head to neck)?
- Does every joint bend the way that joint can bend?
- Are both arms about one length, and both legs? Are the feet on one ground line?
- Have two neighbouring forms merged into one blot?
- Does each object read as what it is without a caption?
- Does the figure do what was asked (reading: the head turned to the book)?
- Is the canvas filled, with no empty half?
- Does anything show through that should be hidden?
- Is the lettering inside its bubble and readable?
- Does the picture follow the style's do and don't lists?

For each "no", change the scene, not the seed:

| You see | Cause | Fix |
|---|---|---|
| a knot or blot where a small form should be | the form is under the style's limits | make it bigger or simpler; `detail = 1.0` on its landmarks |
| an extra finger, limb or stripe; a line across the picture | a travel line (one-line styles), or a route that doubles back | reorder the routes; split the route in two |
| a shape inside another shape | a hidden line was drawn, or nothing covers it | stop the line; white-out and `cover` |
| the whole figure leans or swells | `proportions.warp` (in `blind-contour`, on purpose) | `"proportions.warp" = 0` in `[overrides]`, or another style |
| a `figure`'s limb bent the wrong way, or twice too long | a joint in the wrong place, or left and right swapped (`L_` is the person's own left) | move the joint |
| a `figure`'s arm drawn through the body, or hidden behind it | the engine guessed the wrong order | give the arm's joints a depth: `[x, y, -1]` in front, `[x, y, 1]` behind |
| a part floating away from the body | a `part` that the style moves apart from the rest | `part = "body"` for everything below the neck |
