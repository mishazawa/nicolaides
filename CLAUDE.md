# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Nicolaïdes is a headless drawing engine for AI agents: scene TOML + style TOML in, SVG + PNG out.
Every mark is made by a simulated hand moving a pen through rough landmarks. See `README.md`
for the idea and the style format.

**Status:** the engine works end to end: `examples/dog.toml` renders in both built-in styles
(`docs/examples/*.png`). Built-in styles live in `src/nicolaides/styles/*.toml` (the knob spec;
the schema is the dataclasses in `src/nicolaides/style_types.py`), the scene format is in
`src/nicolaides/docs/scene-format.md`, `docs/dog-one-line.png` is the prototype's reference
picture and `prototypes/` holds throwaway experiments.

Pipeline: `scene.py` (load, draw order) → `compose.py` (per subject: white-out, fills,
line work, lettering; the `one_line` mode) using `hand.py` (the hand), `ink.py` (width,
chunked polygons), `proportions.py`, `drawing_marks.py`, `outlines.py` (frame/bubble routes),
`pen_dots.py` / `pen_bristles.py` (the nibs that are not one solid line), `smooth_curve.py`, `outline_cover.py`, `figure.py` (a skeleton → a drawing's routes), `fills.py`, `region_fills.py`, `background.py`, `lettering.py` → `svg_document.py` → `png.py`; `render.py` is the
one entry point the CLI, MCP server and director plugin call.

## Commands

Python ≥ 3.11, managed with `uv`, tests with pytest.

```bash
uv sync                                   # install
uv run pytest                             # all tests
uv run pytest tests/test_x.py::test_name  # one test
uv run nicolaides render examples/dog.toml --style brush-manga --seed 7 -o out.png
uv run nicolaides styles                  # list built-in styles
uv run nicolaides check src/nicolaides/styles/blind-contour.toml
uv run nicolaides joints photo.jpg        # optional (uv sync --extra photo): a person's joints as a figure subject
uv run nicolaides-mcp                     # MCP server on stdio (tools: list_styles, get_style,
                                          #   scene_format, render_scene)
echo '{"inputs": {"scene": "/abs/scene.toml"}, "config": {}, "out_dir": "/tmp/o"}' \
  | uv run nicolaides-director draw       # the reminiscor-director plugin entry point
```

Prototypes (reference only):

```bash
cd prototypes && python3 oneline2.py out/
CHROME_BIN=/path/to/chrome python3 render.py out/   # svg -> 2x png via Playwright
```

## Code style: moderate functional

Goal: a human opens any file and edits it without learning a framework.
- Data is plain values described by types (dataclasses, typed dicts): a scene, a style, a stroke.
- Logic is pure functions: input in, new value out, e.g. `draw_stroke(landmarks, style, rng) -> Stroke`.
  Never mutate inputs; return new values. Randomness comes in as an explicit seeded argument
  (see per-subject RNG below), never a module-level RNG, so the same input gives the same drawing.
- Side effects live at the edges: reading TOML and scene files, writing SVG/PNG, the CLI.
- Modules and closures carry behaviour; a class only where a library requires one.
- One concept per file, small functions with descriptive names.
- Readable beats clever: prefer a plain loop to a chained one-liner that takes effort to follow.
- Type hints everywhere; `Any` only at boundaries such as file loading, narrowed right there.

## Hard rules (the reasons are in prototypes/README.md)

1. **One way to make a line: the hand.** No ellipses, Béziers, `rect`, mirrored copies or
   polygon fills of shapes. Spirals and zigzags are just landmark routes fed to the hand.
2. **Painter's order, back to front, nothing shows through.** Hidden lines are not drawn.
   With `occlusion.mode = "whiteout"`, a subject's silhouette is first covered with white strokes.
3. **Lettering is always legible**, even in blind styles (no drift on text).
4. **`continuity.mode = "one_line_per_subject"`**: the pen lifts only between subjects. No
   connecting lines between frame, bubble, text and character.
5. **Ink is emitted as filled polygons in chunks of ~70 points with overlap** (see `chisel`
   in `oneline2.py`); a single polygon leaves holes where the line crosses itself.

## Design decisions

- **Core has no heavy dependencies** (stdlib `tomllib`, `random`, `math`). Code and docs in English.
- **PNG export** (`png.py`): the `resvg-py` package (a regular dependency, wheels for every
  platform, so a plain install renders PNG; checked against Chromium on the prototype SVGs),
  else the `resvg` CLI on PATH, else Playwright Chromium (`chrome_bin` / `CHROME_BIN`), else a
  clear error. Filters use `feTurbulence`/`feDisplacementMap`, which cairosvg can't render.
  The core stays stdlib-only: only `png.py` imports `resvg_py`, only `mcp_server.py` imports `mcp`.
- **Styles:** built-ins ship inside the package; `--style` also accepts a path. Key names are
  exactly those in `src/nicolaides/styles/*.toml` (schema: `style_types.py`), and every key must actually affect the render. If you
  change what a key means, update README.
- **Validation:** unknown key → error with a `difflib` suggestion; wrong type → error.
- **Warnings** (`lint.py`): what is valid but will not draw well in a style (a form under
  the style's smallest shape, a long travel in a one-line style, landmarks off the canvas).
  `check --style`, the render summary and the MCP report all print them; `nicolaides style`
  prints the limits. They never stop a render.
- **No style key for one example's feature.** A key must be a mechanism that makes sense
  for any drawing. What makes one picture's ear longer goes into that scene's landmarks
  (the old `side = "right"` + `proportions.asymmetry` was removed for this reason).
- **The hand slows down on short hops** (`hand.short_hop_factor`): next to a landmark closer
  than a few turning radii it shortens its stride, turns tighter and misses less, so a small
  form is drawn as a form instead of a loop.
- **`palette.white`** defaults to the paper colour (`style_types.white_color`).
- **The ink filter is left off** when `texture.ink_edge_roughness` and `ink_breakup` are
  both 0 (it costs by canvas area even at zero strength; pixels differ only by rounding).
- **Per-subject RNG:** `random.Random(f"{seed}:{id}")`, so editing one subject doesn't reshuffle others.
- **SVG output** carries `data-subject`, `data-kind` and `data-lines` per subject (tests use
  these to check one-line-per-subject), after a `background` group (the id is reserved).
  `data-lines` = pen-down ink strokes of the line work; white-out, shine, fills (scribble,
  hatching, screentone) and bubble lettering are not counted; a text subject counts its letter strokes.
- **Within a subject:** white-out, then solid blacks (scribble + shine), then hatching and
  screentone fills in the order listed, then the line work, then lettering. Fills and
  white-out use the paths the hand actually drew for the routes; in the one-line modes a
  fill's edges leave out the travel line leading into each route.
- **Region fills** (`region_fills.py`): the band between two drawn edges is a polygon (edge
  A + edge B reversed). Hatching lines are clipped exactly to it (concave bands too), drawn
  by the hand, and the drawn path is cut where it leaves the band; a screentone dot whose
  drawn path leaves the band is dropped. Inside tests bucket polygon edges by row, so a
  full-panel tone (~17k dots) composes in about half a second. Defaults come from
  `[fills] hatching_* / screentone_*`; `"none"` skips a kind. `background.box` limits the
  background to a box inside the frame.
- **Zones:** a fill may use `area = "<route>"` (the closed route's outline, split into two
  halves that make a band) instead of `between`. A route with `draw = false` is not inked,
  not in the one-line routing and not in the white-out silhouette; the hand still runs
  along it (closed, firmly steered, no blind drift) so the zone's edge wobbles. The `tone`
  subject is such a zone on its own (`points`, `pattern`, the fill keys, `outline`), drawn
  right after the frame in styles with `subjects_order`; `data-lines` 0 unless `outline`.
- **A figure becomes an ordinary drawing** (`figure.with_figures`, called first in
  `compose_scene` and in `lint.scene_warnings`): after that it goes through the same hand,
  proportions, white-out and one-line code, and counts as kind `drawing` for
  `subjects_order` and `data-kind`. One concept per file: `figure_skeleton.py` (joint names,
  bone lengths in heads, missing joints, the view, bone warnings), `figure_mannequin.py`
  (named poses, a 3D mannequin seen by a camera), `figure_forms.py` (a form = a closed
  outline + its lines; tubes), `figure_limbs.py`, `figure_torso.py`, `figure_hands.py`,
  `figure_head.py`, `hidden_lines.py`, `plane.py`.
  - The view is read from the joints (`seen_from`), there is no `facing` key.
  - Forms are ordered far to near: by joint depths when any is given (named poses give
    all), else by the view (`view_order`). The part of a line inside a nearer form's
    outline is cut out of the landmarks before the hand draws (`hidden_lines.py`), so
    nothing shows through in styles without white-out too. With `occlusion.mode =
    "whiteout"` each form's outline is also a `draw = false` route in `cover`.
  - Hands: `mitten`, `lines` or `fingers` (always four fingers and a thumb); `auto` takes
    the finest the style can draw (`pen_limits.narrowest_turn` against the palm).
  - Body numbers are constants in those modules, not style keys. A figure's lint is its
    bones and its size; small-shape warnings are only for the scene's own routes.
- **`nicolaides joints photo.jpg`** (`photo_joints.py`): MediaPipe pose landmarks → a
  `figure` subject as TOML text. `mediapipe` is the optional `photo` extra and only that
  module imports it (inside the function); the pose model file is downloaded by the user.
  Joints under `--min-confidence` are written as comments. A first guess to look at.
- **What a drawing whites out:** by default each row from the leftmost to the rightmost inked
  point (closes forms made of open lines). A drawing with one closed inked route, or with
  `cover = [routes]` (`draw = false` ones allowed), whites out exactly the inside of those
  outlines (`outline_cover.py`); `cover = []` nothing.
- **`smooth = true` on a route** (`smooth_curve.py`): passing landmarks on a Catmull-Rom curve,
  added at load time; turns > 75° stay corners. A passing landmark gets no miss or drift of its
  own, so smoothing changes the shape and not the wobble.
- **`nib.fine_width`:** width × this where the hand heads for a landmark with detail >= 0.6.
  Lettering keeps its own width.
- **`occlusion.skip_hidden_lines = false`:** all white-outs go right after the background, so
  subjects hide the background but overlapping subjects show through each other.
- **`continuity.mode = "free"`:** each route is a stroke and the pen also lifts at hairpin
  turns (> 125°), so one-line scenes (legs drawn down and up) also work for brush styles.
- **Every enum value in the style spec is implemented in v1**, through the hand (rule 1):
  - `nib.kind = "round"`: width = `base_width` × pressure, no angle term.
  - `nib.kind = "dots"` (`pen_dots.py`): the pen touches the paper at an even rhythm while the hand
    changes speed, so touches crowd at ends, corners and random hesitations and spread out between
    them. Each touch is a short piece of the hand's path. White-out always uses a solid nib.
  - `nib.kind = "bristle"` (`pen_bristles.py`): a stroke is `nib.bristles` thin lines side by side
    (fewer in a thinner line), each an offset of the hand's path with its own wander, weight and
    ragged start and end. A bristle breaks off and comes back (`bristle_dryness`; more where
    pressure is low and away from ends and corners, where the hand is fast) and runs out past
    `bristle_load` px. `pen_bristles.py` returns (points, half widths) per unbroken run and
    `ink.py` chunks each as usual. Letters (`ink_line(..., solid=True)`, steady pieces of the one
    line) and lines thinner than a hair per bristle (`fine_width`) stay solid. `data-lines`
    counts strokes, not bristles. The keys of the `dots` and `bristle` nibs are tested in
    `tests/test_pen_dots.py` / `tests/test_pen_bristles.py`, not in `PERTURBATIONS`.
  - `background.kind = "hatching"`: parallel diagonal hand strokes; `"screentone"`: a grid of
    tiny hand-drawn dots (short spiral routes). Both reuse `line_width`, `row_gap`, `opacity`.
  - `continuity.mode = "one_line"`: port of `prototypes/oneline.py`, the pen never lifts and
    travels between subjects in draw order. Lettering stays legible: glyph landmarks are
    sighted (no drift, slow careful steps), letters are written with an even touch at
    `lettering.width`, and the travel between glyph strokes is a light hairline. The line has
    its own RNG (`"{seed}:one_line"`), so there an edit changes the whole line.
- **Draw order comes from the style:** `continuity.subjects_order` lists scene `kind`s
  (`frame, tone, bubble, text, drawing, shadow`); subjects are sorted by it, file order within a
  kind. Missing key → plain file order. A scene can change it via `[overrides]`. Draw order is
  also overlap order (later is on top).

### Scene format (full reference for agents: `src/nicolaides/docs/scene-format.md`)

- Header: `style`, `seed`, `[canvas]`, `[overrides]` with dotted keys (`"line.blind.drift" = 2.0`).
  `[canvas].size` is the landmark coordinate space and wins over the style's `output.size`
  (which is only the default); `output.scale` still comes from the style. Background is set by
  the style; a scene changes or disables it with `[overrides]` (`"background.kind" = "none"`).
- `[[subjects]]` drawn in `continuity.subjects_order`, file order within a kind; `id`, `kind` = `drawing | figure | frame | bubble | text | shadow | tone`.
- `drawing.routes`: `id`, `points` as `[x, y]` or `[x, y, detail]`, `part` (`head|body|limb|eye`),
  helpers `spiral`, `zigzag`.
  `fills = [{kind = "scribble" | "hatching" | "screentone", between = [route_a, route_b], ...}]`:
  scribble is a solid black (skipped when `fills.solid_black = "none"`); hatching takes
  `angle`, `gap`, `cross`; screentone `angle`, `gap`, `dot`, `fade` (skipped when
  `fills.hatching` / `fills.screentone` is `"none"`).
- `figure`: a person from a skeleton. `head_px` and either `joints` (the issue-#14 names
  `L_sh`, `R_el`, `L_kn`, `nose`, ...; `[x, y]` or `[x, y, depth]`) or `pose` + `at` (+ `camera`);
  `hands = {detail, left = {curl, shows}, right}`, `face`, `hair`, `body`, own `routes` / `fills` / `cover`.
- `bubble`: `box`, `tail`, `text`; outline + tail is one route, text centered.
- `[proportions]` applied per part as in `oneline2.py`: `head` scaled about its center (+ tilt, lift),
  `body` from its top center, `limb` stretched in y by `limb_length`, `eye` moves with the head.
  Then `warp`: one smooth displacement of the whole drawing (random per drawing, RNG key
  `"{seed}:{id}:warp"`), so proportions swim and nothing comes apart. Proportions are applied
  once, in `compose_scene` (`with_proportions`), before anything is drawn from the routes.
- Every subject takes `offset` and `scale` (`placement.py`, applied at parse time).
- A route with `ink = "white"` (+ `width`) is its own stroke in the white colour, on top of
  the drawing's fills and lines, never in a one line, not counted in `data-lines`.
- `shadow`: `points` (a center line) and `width`; filled along it with the `fills.shadow`
  pattern (`zigzag` or `scribble`, both hand routes); skipped when `fills.shadow = "none"`.
  `follows = "<drawing id>"` moves and stretches it with that drawing's feet as the style's
  proportions move them (a smaller body lifts the feet), so one scene works in every style.
- Lettering: single-stroke font for A–Z, 0–9, `. , ! ? ' - :`, ♥. Lowercase renders as
  uppercase; unknown glyphs are a clear error. Cyrillic is planned next.

## reminiscor-director plugin

The repo root is also a [reminiscor-director](https://github.com/reminiscor-vr/reminiscor-director-contrib)
plugin: `plugin.toml` + `INSTRUCTIONS.md` (for Claude in the director). Installed with
`reminiscor-director plugin add mishazawa/nicolaides`; the director copies the repo, runs
`uv sync` and calls `uv run --project <repo> --no-sync nicolaides-director draw`. Its PNG
becomes an image (reference) of the project and shows on the Canvas.

What the engine must provide for it:
- `pyproject.toml`: `[project.scripts] nicolaides-director = "nicolaides.director_plugin:main"`.
- `src/nicolaides/director_plugin.py`, an edge module (side effects allowed), plugin API 1:
  - stdin: one JSON `{"api", "plugin", "command": "draw", "inputs": {scene, style?, style_file?, seed?},
    "config": {default_style, write_svg, chrome_bin}, "out_dir"}`; file inputs are absolute paths.
  - style: `inputs.style_file` > `inputs.style` > scene `style` > `config.default_style`.
    Seed: `inputs.seed` (a float from JSON, cast to int) > scene `seed`.
  - write `drawing.png` (and `drawing.svg` when `write_svg`) into `out_dir`.
  - stdout, **last line only**, one JSON: `{"outputs": {"image": "drawing.png", "svg": "drawing.svg"?},
    "note": "<style, seed, subjects drawn>"}`. Nothing else on stdout (log to stderr).
  - errors (bad scene key, unknown glyph, no PNG backend): print `{"error": "<the engine's message>"}`
    and exit 1. The message reaches Claude, so keep the engine's place + suggestion text.
  - PNG backend: `config.chrome_bin` counts as `CHROME_BIN` when set.
- Keep `plugin.toml` `[[commands]]`/`[[config]]` and `INSTRUCTIONS.md` in step with the CLI
  and scene format when they change.

## Claude Code plugin: the drawing skill

The repo root is also a Claude Code plugin (`.claude-plugin/plugin.json`, `marketplace.json`)
that starts `nicolaides-mcp` (`mcpServers` in `plugin.json`, not a root `.mcp.json`, which
this repo's own sessions would load too) and has one skill, `skills/nicolaides/`: `SKILL.md` (how to draw with the engine: run it, the
look-and-fix loop, per-style limits), `figures.md` (people: the `figure` subject first, raw
routes for the rest; animals) and the worked examples `figure.toml`, `person.toml`,
`seated.toml` (each must render in every built-in style). `.claude/skills/nicolaides`
is a link to it, so sessions in this repo have the skill too.

- To draw a picture in this repo, follow that skill. Never write separate drawing code.
- Keep it in step with the engine: a new style goes into the skill's styles table (smallest
  shape = 2 × `line.step` / `line.max_turn`), a new CLI command into its commands table.
- Bump `version` in `.claude-plugin/plugin.json` when the skill changes: installed copies
  update only then.

## Porting from prototypes

Port, don't reinvent — these algorithms were validated on rendered images:

- `prototypes/brushonly.py`: `Pen.path` (the hand: inertia, wandering curvature, landmark
  error, overshoot), `Pen.ink` (pressure + end taper), `scribble_between` (solid blacks),
  `whiteout`, `letter`. Glyph data comes from `draw.py`'s `GLYPHS`.
- `prototypes/oneline2.py`: `hand` (blind drift accumulating along the route, slower/finer on
  `detail >= 0.6` points), `chisel` (nib-angle width × pressure swell, chunked output), and the
  proportion transforms `head_t` / `earR_t` / `body_t`. `dog_route()` holds the dog landmarks
  for `examples/dog.toml`.
- Prototypes use a module-level RNG and hardcoded constants; the engine maps those constants to
  style keys (`line.*`, `line.blind.*`, `nib.*`, `pressure.*`, …).

**Do not modify `prototypes/`** — it is an archive.

## Workflow

- After any change that affects rendering, render `examples/dog.toml` in both styles and look
  at the PNGs. Acceptance: `blind-contour` resembles `docs/dog-one-line.png`; `brush-manga`
  resembles the `brushonly.py` output (black scribbled ears with shine strokes, wind-line
  background, nothing shows through).
- Small commits, tests green.

## Git workflow

- `main` is the release branch. Nothing is committed or pushed to it directly.
- `develop` is the main working branch. All work starts from it.
- Features: make a branch from `develop`, then open a pull request **into `develop`** (not into `main`).
- Releases: open a pull request from `develop` **into `main`**.
- When opening a PR, always set the base explicitly: `gh pr create --base develop` for features,
  `--base main` only for a release.
