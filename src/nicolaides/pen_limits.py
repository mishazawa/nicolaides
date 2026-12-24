"""What a style's pen can draw: the smallest form, the narrowest turn, the closest lines."""

from .style_types import Style

SMALLEST_SHAPE_WIDTHS = 3.0  # a form narrower than this many line widths closes into a blot
SMALLEST_SHAPE_TURNS = 2.0  # ... or than this many turning radii of the hand
U_TURN_WIDTHS = 1.5  # a U-turn tighter than this many line widths fills with ink
LINE_GAP_WIDTHS = 2.5  # two lines closer than this many line widths merge


def smallest_shape(style: Style) -> float:
    """px: the narrowest form (a finger, an eye) this style draws as a form."""
    turning = SMALLEST_SHAPE_TURNS * style.line.step / max(style.line.max_turn, 0.05)
    return max(SMALLEST_SHAPE_WIDTHS * style.nib.base_width, turning)


def narrowest_turn(style: Style) -> float:
    """px: the narrowest U-turn (the tip of a finger, the gap between two) that stays open."""
    return max(U_TURN_WIDTHS * style.nib.base_width, style.line.step / max(style.line.max_turn, 0.05))


def line_gap(style: Style) -> float:
    """px: how far apart two lines must be to stay two lines."""
    return LINE_GAP_WIDTHS * style.nib.base_width
