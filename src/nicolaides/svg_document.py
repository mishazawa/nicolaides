"""Assemble the SVG document: paper, ink (with the ink filter) and the paper-grain overlay.

The filters are the ones validated in the prototypes (`oneline2.py`, `brushonly.py`):
- `#ink` displaces the ink edge with fractal noise (`texture.ink_edge_roughness` is the
  displacement scale) and masks it with a second noise for dry-brush gaps (`texture.ink_breakup`).
- `#paper` is a grain overlay multiplied over everything (`texture.paper_grain` is its opacity).

Output is deterministic: numbers are written with fixed formatting.
"""

from collections.abc import Sequence
from xml.sax.saxutils import quoteattr

from .base_types import InkPath, SubjectInk
from .style_types import Style, Texture

# The breakup mask's alpha is BREAKUP_SLOPE * noise + offset (noise is about 0..1).
# offset = 1 - BREAKUP_OFFSET_FACTOR * ink_breakup: 0 -> solid ink, 0.05 -> the prototypes' 0.05,
# more -> more gaps.
BREAKUP_SLOPE = 2.6
BREAKUP_OFFSET_FACTOR = 19.0


def svg_document(subjects: Sequence[SubjectInk], size: tuple[int, int], style: Style) -> str:
    """A complete SVG: one `<g data-subject data-kind data-lines>` per subject, in draw order."""
    width, height = size
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        filter_defs(size, style.texture),
        f'<rect width="{width}" height="{height}" fill={quoteattr(style.palette.paper)}/>',
        '<g filter="url(#ink)">' if has_ink_texture(style.texture) else "<g>",
    ]
    for subject in subjects:
        parts.append(subject_group(subject))
    parts.append("</g>")
    if style.texture.paper_grain > 0:
        parts.append(
            f'<rect width="{width}" height="{height}" filter="url(#paper)" '
            f'style="mix-blend-mode:multiply" opacity="{num(style.texture.paper_grain)}"/>'
        )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def has_ink_texture(texture: Texture) -> bool:
    """False when the ink filter would change nothing: it is then left off the ink group,
    because the renderer pays for a filter by canvas area even at zero strength."""
    return texture.ink_edge_roughness > 0 or texture.ink_breakup > 0


def filter_defs(size: tuple[int, int], texture: Texture) -> str:
    width, height = size
    ink = [
        f'<filter id="ink" filterUnits="userSpaceOnUse" x="0" y="0" '
        f'width="{width}" height="{height}">',
        '<feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="2" seed="4" result="g"/>',
        f'<feDisplacementMap in="SourceGraphic" in2="g" '
        f'scale="{num(texture.ink_edge_roughness)}" result="d"/>',
    ]
    if texture.ink_breakup > 0:
        offset = 1.0 - BREAKUP_OFFSET_FACTOR * texture.ink_breakup
        ink += [
            '<feTurbulence type="fractalNoise" baseFrequency="1.6" numOctaves="1" seed="9" result="g2"/>',
            '<feColorMatrix in="g2" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  '
            f'{num(BREAKUP_SLOPE)} 0 0 0 {num(offset)}" result="m"/>',
            '<feComposite in="d" in2="m" operator="in"/>',
        ]
    ink.append("</filter>")
    paper = [
        '<filter id="paper" x="0" y="0" width="100%" height="100%">',
        '<feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="2" result="g"/>',
        '<feColorMatrix in="g" type="matrix" '
        'values="0 0 0 0 0.3  0 0 0 0 0.28  0 0 0 0 0.25  -0.6 0 0 0 0.38"/>',
        "</filter>",
    ]
    return "<defs>\n" + "\n".join(ink + paper) + "\n</defs>"


def subject_group(subject: SubjectInk) -> str:
    opening = (
        f"<g data-subject={quoteattr(subject.id)} data-kind={quoteattr(subject.kind)} "
        f'data-lines="{subject.lines}">'
    )
    paths = [ink_path_element(path) for path in subject.paths if len(path.points) >= 3]
    return "\n".join([opening, *paths, "</g>"])


def ink_path_element(path: InkPath) -> str:
    """One filled polygon: `M x,y x,y ... Z`."""
    coords = " ".join(f"{num(x)},{num(y)}" for x, y in path.points)
    opacity = "" if path.opacity >= 1.0 else f' fill-opacity="{num(path.opacity)}"'
    return f'<path d="M{coords}Z" fill={quoteattr(path.color)}{opacity}/>'


def num(value: float) -> str:
    """A number with at most 2 decimals and no trailing zeros ("1.5", "3", "-0.25")."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    if text in ("-0", ""):
        return "0"
    return text
