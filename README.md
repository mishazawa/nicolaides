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

> **Status: design stage.** The engine isn't written yet. For now the repo holds the style
> format, two styles taken from the first experiments, and the throwaway
> [prototypes](prototypes/) those styles came from.

## Idea

- **Headless.** You give it a scene and get back an SVG and a PNG. There is no UI. An agent
  such as Claude runs it, looks at the result and corrects the scene.
- **Styles are TOML files.** A style describes how the hand moves, not what to draw.
  One scene can be rendered in any style.
- **Scenes come from a prompt.** The agent turns "a dog waiting in the wind, saying
  *still here*" into subjects and landmarks. The engine then draws them by hand.

## Style format

Each style has two parts:

- `[prompt]`: the look in plain words, plus `do` and `dont` lists. The agent reads this
  part when it composes a scene.
- Everything else is a knob the engine reads:

| Section | What it controls |
|---|---|
| `[line]`, `[line.blind]` | How the pen moves: step, steering, wandering, misses, overshoot. Also *blind drift*, an error that builds up because the eye never checks the paper, and how much the hand slows down on details |
| `[nib]`, `[pressure]` | Thick and thin: chisel or taper nib, nib angle, width range, pressure swells |
| `[continuity]` | When the pen may lift: one line for the whole picture, one per subject, or free |
| `[lettering]` | Text, which is always legible even in blind styles |
| `[proportions]` | How far proportions may break: head and body scale, tilt, asymmetry |
| `[fills]`, `[occlusion]`, `[background]` | Scribbled blacks, white-out behind subjects, wind lines and hatching |
| `[palette]`, `[texture]`, `[output]` | Paper, ink, edge roughness, dry-brush gaps, size |

## Styles

| Style | Look |
|---|---|
| [`blind-contour`](src/nicolaides/styles/blind-contour.toml) | One continuous line per subject, drawn blind. Broken proportions and a chisel nib, so lines go thick and thin. The pen lifts only between subjects. This is the picture above |
| [`brush-manga`](src/nicolaides/styles/brush-manga.toml) | A hand-inked manga panel. Contours are built from several strokes, blacks are scribbled, objects are whited out back to front, and the background is wind lines |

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
