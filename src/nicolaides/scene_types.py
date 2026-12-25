"""The scene as plain frozen dataclasses. The format is documented in src/nicolaides/docs/scene-format.md."""

from dataclasses import dataclass, field
from typing import Any, Literal

from .base_types import Landmark, Point

Box = tuple[float, float, float, float]  # x0, y0, x1, y1


@dataclass(frozen=True)
class Route:
    """A path of landmarks the hand moves through. Helpers are expanded at load time."""

    id: str
    points: tuple[Landmark, ...]
    part: str | None = None  # head | body | limb | eye  (which proportion transform applies)
    draw: bool = True  # False: not inked (a zone used only as a fill `area`)
    ink: str = "black"  # black | white | spot. White and spot: drawn last, over the fills
    width: float | None = None  # px; None = the style's nib.base_width


@dataclass(frozen=True)
class Fill:
    """A fill of the band between two routes of the same drawing (`between`), or of the
    closed zone one route outlines (`area`); exactly one of the two is set.

    `kind`: "scribble" (a solid black), "hatching" or "screentone" (grey), "flat" (an even
    coat of `ink`) or "glitter". None means the style's `[fills]` default.
    """

    between: tuple[str, str] | None = None
    area: str | None = None
    kind: str = "scribble"
    angle: float | None = None  # degrees: hatching direction / screentone grid rotation
    gap: float | None = None  # px between strokes / dots / flecks
    cross: bool = False  # hatching: a second pass at angle + 90
    dot: float | None = None  # screentone, glitter: px across a dot / a fleck
    fade: bool = False  # screentone: fewer, smaller dots towards the end of the band
    ink: str = "black"  # flat: black | white | spot


@dataclass(frozen=True)
class Drawing:
    id: str
    routes: tuple[Route, ...]
    fills: tuple[Fill, ...] = ()
    cover: tuple[str, ...] | None = None  # routes whose inside is whited out; None = see drawing_cover
    kind: Literal["drawing"] = "drawing"


@dataclass(frozen=True)
class Frame:
    """The panel border. box None = canvas inset by FRAME_MARGIN (see scene.frame_box)."""

    id: str
    box: Box | None = None
    kind: Literal["frame"] = "frame"


@dataclass(frozen=True)
class Bubble:
    """Speech bubble: outline + tail drawn as one route, text centered in the box."""

    id: str
    box: Box
    tail: Point  # where the tail's tip points
    text: str  # "\n" separates lines
    kind: Literal["bubble"] = "bubble"


@dataclass(frozen=True)
class Text:
    """Free lettering. `at` is the baseline point: its center (align=center) or start (left)."""

    id: str
    text: str  # "\n" separates lines
    at: Point
    size: float | None = None  # letter height; None = style lettering.height
    align: str = "center"  # center | left
    kind: Literal["text"] = "text"


@dataclass(frozen=True)
class Shadow:
    """A cast shadow: a band of `width` px around a center line, filled with fills.shadow.

    `follows` names a drawing: the shadow moves with that drawing's feet (the bottom of its
    landmarks) when the style's proportions move them, so it stays under it in every style.
    """

    id: str
    points: tuple[Landmark, ...]
    width: float
    follows: str | None = None
    kind: Literal["shadow"] = "shadow"


@dataclass(frozen=True)
class ToneZone:
    """A zone of one of the region fills outlined by hand, like a cut piece of tone film.

    `points` outline the zone (closed automatically). The outline goes through the hand,
    so it wobbles, and the marks are clipped to that drawn outline; it is inked only when
    `outline` is true. The other values work as in a drawing fill; None = style default.
    """

    id: str
    points: tuple[Landmark, ...]
    pattern: str = "screentone"  # screentone | hatching | flat | glitter
    angle: float | None = None
    gap: float | None = None
    cross: bool = False  # hatching only
    dot: float | None = None  # screentone and glitter
    fade: bool = False  # screentone only: from the first point towards halfway round
    ink: str = "black"  # flat only: black | white | spot
    outline: bool = False
    kind: Literal["tone"] = "tone"


@dataclass(frozen=True)
class Body:
    """How thick a figure is, in heads (× `Figure.head_size`). The defaults are an adult."""

    arm: float = 0.32  # across the upper arm at the shoulder
    leg: float = 0.56  # across the thigh at the hip
    neck: float = 0.45
    chest: float = 0.9  # front to back; what shows of the torso in a side view
    shoulders: float = 1.5  # joint to joint, seen from the front: narrower joints = a turned torso


@dataclass(frozen=True)
class Hand:
    """One hand of a figure. `curl`: 0 = open, 0.5 = relaxed, 1 = a fist. `shows`: which
    face is towards the viewer (palm | back), "none" to leave the hand out, None = from the
    view."""

    curl: float = 0.5
    shows: str | None = None


@dataclass(frozen=True)
class Figure:
    """A person given as a skeleton. It is not drawn as such: `figure.figure_drawing` turns
    it into an ordinary `Drawing` once the style is known, and that drawing goes through
    the same hand, proportions, white-out and one-line code as any other.

    `joints` are named points (`L_` and `R_` are the figure's own left and right); the ones
    left out are placed from the others (figure_skeleton.py). `depths` holds the depth of
    the joints that were given one, in heads, bigger = farther: it decides which part
    covers which. A named pose is turned into joints and depths when the scene is loaded
    (figure_mannequin.py). `routes`, `fills` and `cover` are the scene's own additions in
    the same coordinates (clothes, hair, props): they are drawn on top of the body, and a
    route named in `cover` hides the body lines inside it.
    """

    id: str
    joints: dict[str, Point]
    head_px: float  # px per head (crown to chin): the unit of every body number
    depths: dict[str, float] = field(default_factory=dict)
    pose: str | None = None  # the named pose the joints came from; None = the scene's own joints
    hand_detail: str = "auto"  # auto | mitten | lines | fingers
    left_hand: Hand = Hand()
    right_hand: Hand = Hand()
    face: bool = True
    hair: str = "scribble"  # none | scribble | hatching | screentone | flat | glitter
    body: Body = Body()
    routes: tuple[Route, ...] = ()
    fills: tuple[Fill, ...] = ()
    cover: tuple[str, ...] = ()
    kind: Literal["figure"] = "figure"


Subject = Drawing | Frame | Bubble | Text | Shadow | ToneZone | Figure


@dataclass(frozen=True)
class Scene:
    subjects: tuple[Subject, ...]
    style: str | None = None  # built-in style id or .toml path; None = caller decides
    seed: int = 0
    canvas: tuple[int, int] | None = None  # None = style output.size
    overrides: dict[str, Any] = field(default_factory=dict)  # dotted style keys
