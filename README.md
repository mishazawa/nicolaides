# Nicolaïdes

<img src="docs/dog-one-line.png" width="250" align="right" alt="A sad dog drawn as one continuous blind-contour line, saying STILL HERE...">

A headless paint program for AI agents that draws the way a hand does.

No image-generation models and no geometric primitives. The only way to make a mark is a
simulated hand that moves the pen through rough landmarks. It has inertia, its curvature
wanders, it misses a little, overshoots at the ends, and changes pressure. Contours,
solid blacks, white-out, lettering and frames are all made from that one stroke.

The name comes from Kimon Nicolaïdes (*The Natural Way to Draw*) and his blind-contour
exercises: you draw without looking at the paper, the pen never leaves it, and the
proportions drift.

> **Status: early, but it draws.** The hand, the six built-in styles, the scene format, the CLI,
> the MCP server and the reminiscor-director plugin work end to end. The picture on the
> right is the prototype the engine was ported from; the engine's own output is under
> [Styles](#styles).

## Idea

- **Headless.** You give it a scene and get back an SVG and a PNG. There is no UI. An agent
  such as Claude runs it, looks at the result and corrects the scene.
- **Styles are TOML files.** A style describes how the hand moves, not what to draw.
  One scene can be rendered in any style.
- **Scenes come from a prompt.** The agent turns "a dog waiting in the wind, saying
  *still here*" into subjects and landmarks. The engine then draws them by hand.

## Install

Needs [uv](https://docs.astral.sh/uv/). PNG export is built in (`resvg-py`); nothing else to install.

```bash
uv tool install git+https://github.com/mishazawa/nicolaides
```

### Command line

```bash
nicolaides styles                                   # list built-in styles
nicolaides style brush-manga                        # a style's prompt text and its TOML
nicolaides scene-format                             # the scene format reference
nicolaides check my-scene.toml                      # validate a scene or a style file
nicolaides joints photo.jpg                         # a person's joints from a photo, as a figure subject (optional)
nicolaides render my-scene.toml --style brush-manga --seed 7 -o out.png
nicolaides render my-scene.toml --set line.blind.drift=2.0 --set background.kind=none
```

`render` writes `out.png` and, when the style's `output.formats` has `svg`, `out.svg` next
to it. `--style` takes a built-in id or a path to a style `.toml`; without it the scene's
`style` is used. `--set KEY=VALUE` overrides a style key (the value is a TOML literal).

A person is a `figure` subject: joints (or a named pose) and a head size in, a body with two
arms, two legs and five-fingered hands out, drawn by the same hand as everything else:

```toml
[[subjects]]
id = "walker"
kind = "figure"
head_px = 90
pose = "walk"        # or joints = {L_sh = [x, y], R_sh = ..., L_hip = ..., R_hip = ..., nose = ...}
at = [400, 395]
```

`nicolaides joints photo.jpg` reads the joints from a photo with MediaPipe. It is optional:
`uv tool install 'nicolaides[photo] @ git+https://github.com/mishazawa/nicolaides'`
(or `pip install 'nicolaides[photo]'`), and download the pose model once (the command says
how). The engine itself never needs it. The result is a first guess: render it and look.

### MCP server (Claude draws)

The `nicolaides-mcp` server (stdio) gives an agent the tools `list_styles`, `get_style`,
`scene_format` and `render_scene`, which returns the picture so the agent can look at it and
fix the scene.

Claude Code:

```bash
claude mcp add nicolaides -- uvx --from git+https://github.com/mishazawa/nicolaides nicolaides-mcp
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "nicolaides": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/mishazawa/nicolaides", "nicolaides-mcp"]
    }
  }
}
```

If Claude Desktop can't find `uvx`, put its full path in `command` (`which uvx`).

### Claude Code plugin (the drawing skill)

The repo is also a Claude Code plugin: it starts the MCP server above (needs `uv`) and adds
one skill, `nicolaides`. With it, "draw it with Nicolaïdes" makes Claude write a scene,
render it with the engine, look at the picture and fix the scene, instead of writing drawing
code of its own.

```
/plugin install nicolaides --marketplace mishazawa/nicolaides
```

On Claude Code before 2.1.275: `/plugin marketplace add mishazawa/nicolaides`, then
`/plugin install nicolaides@nicolaides`. The skill is `skills/nicolaides/`: `SKILL.md` (the
loop and the rules), `figures.md` (people as `figure` subjects), `by-hand.md` (raw routes, animals, objects) and the worked examples `figure.toml`, `person.toml` and
`seated.toml`.

## Style format

Each style has two parts:

- `[prompt]`: the look in plain words, plus `do` and `dont` lists. The agent reads this
  part when it composes a scene.
- Everything else is a knob the engine reads:

| Section | What it controls |
|---|---|
| `[line]`, `[line.blind]` | How the pen moves: step, steering, wandering, misses, overshoot. Also *blind drift*, an error that builds up because the eye never checks the paper, and how much the hand slows down on details |
| `[nib]`, `[pressure]` | Thick and thin: chisel, taper, round, dots or bristle nib, nib angle, width range, pressure swells; `fine_width` makes the line thinner (or thicker) on fine work such as eyes and mouths. The `dots` nib leaves separate touches: `dot_gap` is the space between them (at a stop, at full speed), `dot_speedup` how far from a stop the hand reaches full speed, `dot_hesitation` how often it slows down for no reason. The `bristle` nib inks a stroke as `bristles` thin lines side by side (fewer in a thinner line), each one wandering and running dry on its own: `bristle_spread` is how much wider than the line they fan out at full pressure, `bristle_dryness` how often a bristle breaks off (0 never; more where the hand is light or fast), `bristle_variation` how unequal the bristles are, `bristle_load` how many px of line one dip of ink lasts before the stroke fades out (0 = never). Letters and fine work (`fine_width`) are drawn with the tip, as a solid line |
| `[continuity]` | When the pen may lift: one line for the whole picture, one per subject, or free (then it also lifts where a route doubles back). Also the draw order by subject kind |
| `[lettering]` | Text, which is always legible even in blind styles |
| `[proportions]` | How far proportions may break: head and body scale, tilt, lift, and `warp`: one smooth bend of the whole drawing (`warp` px far, in bulges `warp_size` px across), so sizes and angles swim while every line still meets the lines it met. A style never singles out one part; what makes one picture's ear longer belongs in that scene's landmarks |
| `[weights]` | Ink width of the engine's own outlines, × `nib.base_width`: `frame`, `bubble`, `tone_outline` |
| `[fills]`, `[occlusion]`, `[background]` | Scribbled blacks and shadows; hatching and dot screentone inside a region (`hatching`, `hatching_gap`, `hatching_angle`, `hatching_width`, `screentone`, `screentone_gap`, `screentone_dot`, `screentone_angle`: the defaults for a drawing's `hatching` / `screentone` fills, `"none"` turns a kind off); `flat` coats and `glitter` (`glitter_gap`, `glitter_fleck`); white-out behind subjects (with `skip_hidden_lines = false` subjects hide only the background, not each other); a background of wind lines, hatching or screentone, optionally only inside `background.box` |
| `[palette]`, `[texture]`, `[output]` | Paper, ink, the white of white-out and white routes (the paper colour unless `white` is set), `spot` (the one extra ink, for `ink = "spot"`), `glitter` (the coat, then its flecks), edge roughness, dry-brush gaps, size. With `ink_edge_roughness` and `ink_breakup` both 0 the ink filter is left out, which renders several times faster |

## Styles

| Style | Look |
|---|---|
| [`blind-contour`](src/nicolaides/styles/blind-contour.toml) | One continuous line per subject, drawn blind. Broken proportions and a chisel nib, so lines go thick and thin. The pen lifts only between subjects |
| [`brush-manga`](src/nicolaides/styles/brush-manga.toml) | A hand-inked manga panel. Contours are built from several strokes, blacks are scribbled, objects are whited out back to front, and the background is wind lines |
| [`dotted-contour`](src/nicolaides/styles/dotted-contour.toml) | A bare outline left by a pen that dots. Dots crowd at corners and details, where the hand is slow, and spread out along long edges. No blacks, no background, contours stop before they close |
| [`book-ink`](src/nicolaides/styles/book-ink.toml) | An old pen-and-ink book illustration on bare paper. A bold contour that swells and thins, one or two solid blacks, short hatching on small dark things |
| [`dry-brush`](src/nicolaides/styles/dry-brush.toml) | A wide, half-dry brush pen. Every stroke is made of bristles: streaks along its length, dry gaps where the hand is fast or light, ragged ends. For hair, fur, grass and anything drawn as strokes side by side |
| [`tattoo-flash`](src/nicolaides/styles/tattoo-flash.toml) | A flash sheet: separate designs on cream paper, white inside. A clean line, one spot colour (pink), silver glitter, crisp flat blacks |

The same scene, [`examples/dog.toml`](examples/dog.toml), in the first two:

<p>
<img src="docs/examples/dog-blind-contour.png" width="300" alt="The dog in blind-contour: one wandering chisel line per subject, a big tilted head, a long droopy right ear, spiral eyes">
<img src="docs/examples/dog-brush-manga.png" width="300" alt="The dog in brush-manga: black scribbled ears with white shine strokes, wind lines behind, lettering in a whited-out bubble">
</p>

And in [`dry-brush`](src/nicolaides/styles/dry-brush.toml), next to two people drawn from
skeletons ([`figure.toml`](skills/nicolaides/figure.toml): one from joints, one from the named
pose `walk`), in `book-ink`:

<p>
<img src="docs/examples/dog-dry-brush.png" width="300" alt="The dog in dry-brush: every stroke is streaks of bristles with dry gaps, the ears are streaky blacks">
<img src="docs/examples/figure-book-ink.png" width="420" alt="Two figures in book-ink: a man in a hat waving, a woman walking in profile">
</p>

[`examples/flash.toml`](examples/flash.toml) in `tattoo-flash`:

<p>
<img src="docs/examples/flash-tattoo-flash.png" width="500" alt="A flash sheet on cream paper: a moth with glitter wings, a glitter snail with a pink shell, a girl with glitter hair and a pink bow, stars">
</p>

Two more scenes in `brush-manga`: [`examples/petinoh.toml`](examples/petinoh.toml), the
Czechoslovak five-legger (scribbled blacks, screentone and cross-hatching in `area` zones, a
bubble, a caption with diacritics), and [`examples/zones.toml`](examples/zones.toml), grey
drawn by hand inside an area (a fading light shaft, a cross-hatched `tone` zone, a pot with
a hatched body and a screentone shade):

<p>
<img src="docs/examples/petinoh-brush-manga.png" width="420" alt="A five-legged creature in a beret with a big black moustache, five black boots, a beer mug, a flag for a tail, saying AHOJ!, captioned CESKOSLOVENSKY PETINOH">
<img src="docs/examples/zones-brush-manga.png" width="300" alt="Tone zones: a fading dot-screentone light shaft, a cross-hatched blob, a pot with horizontal hatching and a screentone shade">
</p>

```bash
nicolaides render examples/dog.toml --style blind-contour -o dog.png
nicolaides render examples/dog.toml --style brush-manga -o dog.png
```

## As a reminiscor-director plugin

This repo is also a plugin for [reminiscor-director](https://github.com/reminiscor-vr/reminiscor-director-contrib):
Claude in the director writes a scene, runs it, and the PNG lands on the project's Canvas.

```bash
reminiscor-director plugin add mishazawa/nicolaides
```

Then tick **Trusted** on its card at `http://127.0.0.1:8765/plugins`. What Claude is told:
[INSTRUCTIONS.md](INSTRUCTIONS.md); the manifest: [plugin.toml](plugin.toml).

## License

[MIT](LICENSE)
