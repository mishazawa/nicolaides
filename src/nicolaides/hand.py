"""The hand: the single way to make a line (hard rule 1).

A pen moves in small steps through rough landmarks, like a hand does: it has inertia
(a heading that turns gradually), wandering curvature, misses each landmark a little and
keeps going a bit past the end. In blind styles an error builds up along the route because
the eye never checks the paper.

Unifies `Pen.path` (prototypes/brushonly.py) and `hand` (prototypes/oneline2.py).
`hand_segments` runs one hand through several landmark lists without lifting the pen and
splits the result back per list (the `one_line` continuity mode, and the routes of one
subject in `one_line_per_subject`).

Style keys (`[line]`, `[line.blind]`) and how they map to the prototypes:

- `step`: px per pen step. Fine points (detail >= 0.6) move `step * blind.detail_step_factor`
  (oneline2: 0.6).
- `steer`: steering gain *at the default landmark detail 0.3*. The gain toward a landmark is
  `steer * detail / 0.3`, so finer landmarks are followed more tightly. This reproduces both
  prototypes: brushonly used a fixed `gain = 0.14` with no detail (landmarks default to 0.3,
  so brush-manga's `steer = 0.14` gives 0.14), and oneline2 used `gain = detail` directly
  (blind-contour's `steer = 0.30` gives gain 0.3 at detail 0.3, 0.9 at detail 0.9).
  Detail below `MIN_STEER_DETAIL` steers as if it were that, so a detail-0 landmark is
  still reached.
  On top of that the pen steers harder when close to the landmark (`0.6 * min(1, 6*step/d)^2`),
  so it does not orbit a landmark it is about to reach.
- `curvature_noise`: sd of the random change of curvature per step.
- `landmark_error`: sd in px of the miss per landmark; fine points miss less (× 0.45, oneline2's
  0.6 vs 1.35).
- `overshoot`: (min, max) px the pen keeps going past the last landmark.
- `max_turn`: largest heading change per step from steering, in radians.
- `blind.drift`: sd in px of new drift added at each landmark (0 = sighted drawing).
- `blind.memory`: how much of the accumulated drift is kept from one landmark to the next.
  Fine points keep at most 0.8 of it (oneline2), so the hand "re-finds" the face.
- `blind.detail_factor`: drift multiplier on fine points.

Short hops: a hand does not swing through a small shape at full speed. When the next
landmark is closer than `SHORT_HOP` turning radii (radius = stride / max_turn), the hand
shortens its stride, may turn as fast as a sighted hand and steers harder, in proportion to
how short the hop is; and it misses a landmark by at most `HOP_MISS` of the hop that leads
to it. Without this a form smaller than the style's turning circle (a finger, a small eye)
comes out as a loop or a knot, which reads as something that is not there.

Landmark detail levels: < 0.6 normal, >= 0.6 fine work (slower, less drift and error),
>= 1.0 (`SIGHTED`) the hand looks at the paper: no drift at all on that landmark, and it
writes carefully: at most `SIGHTED_STEP` px per step and it may turn at least
`SIGHTED_MAX_TURN` rad per step, so even a loose brush hand can form letters. Lettering
landmarks in one-line mode are marked sighted so text stays legible (hard rule 3).
"""

import dataclasses
import math
import random
from collections.abc import Sequence
from typing import TypedDict, Unpack

from .base_types import Landmark, Point
from .style_types import Line

DEFAULT_DETAIL = 0.3  # the detail at which the steering gain equals `line.steer`
FINE_DETAIL = 0.6  # detail >= this: fine work (eyes, mouth)
SIGHTED = 1.0  # detail >= this: the eye checks the paper, no blind drift
SIGHTED_STEP = 1.1  # px: the longest step on a sighted landmark (brushonly's letter step)
SIGHTED_MAX_TURN = 0.9  # rad: a sighted landmark may be turned to at least this fast

FINE_ERROR_FACTOR = 0.45  # landmark error on fine points (oneline2: 0.6 vs 1.35)
FINE_MEMORY = 0.8  # drift memory on fine points (oneline2)
START_HEADING_SD = 0.25  # rad of random error in the first heading (brushonly)
CURVATURE_DECAY = 0.88  # curvature persistence per step while steering (brushonly)
OVERSHOOT_CURVATURE_DECAY = 0.9  # curvature persistence while running past the end
CLOSE_STEER = 0.6  # extra gain when close to a landmark (brushonly)
CLOSE_RANGE = 6.0  # "close" = within this many steps
ARRIVE = 2.2  # a landmark is reached within ARRIVE steps (brushonly)
FINE_ARRIVE = 1.2  # ... or FINE_ARRIVE steps on fine points (oneline2)
MAX_STEPS_PER_LANDMARK = 4000
BUDGET_SLACK = 12  # extra steps per landmark (see step_budget)
MIN_STEER_DETAIL = 0.1  # detail 0 would mean no steering at all
SHORT_HOP = 4.0  # a hop under this many turning radii is drawn slower and tighter
SHORT_HOP_FLOOR = 0.25  # ... down to this fraction of the stride
MIN_STRIDE = 0.8  # px: the slowest the hand goes
HOP_ARRIVE = 0.25  # a landmark at the end of a short hop is reached within this much of the hop
HOP_MISS = 0.12  # a landmark is missed by at most this fraction of the hop leading to it


class HandTweaks(TypedDict, total=False):
    """`line` keys changed for one call (see `hand_walk`)."""

    step: float | None
    steer: float | None
    noise: float | None
    landmark_error: float | None
    overshoot: tuple[float, float] | None
    max_turn: float | None
    blind: bool


def hand_path(
    landmarks: Sequence[Landmark],
    line: Line,
    rng: random.Random,
    *,
    step: float | None = None,
    steer: float | None = None,
    noise: float | None = None,
    landmark_error: float | None = None,
    overshoot: tuple[float, float] | None = None,
    max_turn: float | None = None,
    blind: bool = True,
) -> list[Point]:
    """The points a hand's pen passes through on its way along `landmarks`.

    Keyword arguments override the matching `line` key for one call (fills, lettering and
    background strokes use their own handling). `blind=False` turns blind drift off for the
    call; lettering always passes it.
    """
    points, _ = hand_walk(
        landmarks, line, rng, step=step, steer=steer, noise=noise, landmark_error=landmark_error,
        overshoot=overshoot, max_turn=max_turn, blind=blind,
    )
    return points


def hand_segments(
    segments: Sequence[Sequence[Landmark]], line: Line, rng: random.Random, **tweaks: Unpack[HandTweaks]
) -> list[list[Point]]:
    """One continuous pen line through several landmark lists, split back per list.

    The hand never lifts and its blind drift carries on from one list to the next (the
    `one_line` continuity mode). Segment k holds the points drawn on the way to its own
    landmarks; it starts at the last point of segment k - 1, so the pieces join up. The
    run-on past the very end belongs to the last segment. Empty lists give empty segments.
    """
    pieces, _, _ = hand_pieces(segments, line, rng, **tweaks)
    return pieces


def hand_pieces(
    segments: Sequence[Sequence[Landmark]], line: Line, rng: random.Random, **tweaks: Unpack[HandTweaks]
) -> tuple[list[list[Point]], list[int], list[list[float]]]:
    """`hand_segments`, plus the arrivals and the details of each piece.

    An arrival is the index of the point where the pen reached the segment's first
    landmark: the points before it are the travel from the previous segment (0 for the first
    segment and for empty ones). The details give, for every point of a piece, the detail of
    the landmark the hand was heading for.
    """
    landmarks = [mark for segment in segments for mark in segment]
    points, owners = hand_walk(landmarks, line, rng, **tweaks)
    owner_segment = []
    first_owner = []
    for k, segment in enumerate(segments):
        first_owner.append(len(owner_segment))
        owner_segment += [k] * len(segment)
    pieces: list[list[Point]] = [[] for _ in segments]
    details: list[list[float]] = [[] for _ in segments]
    travel = [0] * len(segments)
    for point, owner in zip(points, owners):
        k = owner_segment[owner]
        pieces[k].append(point)
        details[k].append(landmarks[owner].detail)
        if owner == first_owner[k]:
            travel[k] += 1
    last: Point | None = None
    arrivals = []
    for k, piece in enumerate(pieces):
        joined_on = False
        if piece and last is not None:
            joined_on = True
            piece.insert(0, last)
            details[k].insert(0, details[k][0])
        if piece:
            last = piece[-1]
        arrivals.append(travel[k] if joined_on else 0)
    return pieces, arrivals, details


def hand_walk(
    landmarks: Sequence[Landmark],
    line: Line,
    rng: random.Random,
    *,
    step: float | None = None,
    steer: float | None = None,
    noise: float | None = None,
    landmark_error: float | None = None,
    overshoot: tuple[float, float] | None = None,
    max_turn: float | None = None,
    blind: bool = True,
) -> tuple[list[Point], list[int]]:
    """The hand's points, and for each point the index of the landmark it was heading for
    (the start point belongs to landmark 0, the run-on past the end to the last one)."""
    if not landmarks:
        return [], []
    step = line.step if step is None else step
    steer = line.steer if steer is None else steer
    noise = line.curvature_noise if noise is None else noise
    error = line.landmark_error if landmark_error is None else landmark_error
    overshoot = line.overshoot if overshoot is None else overshoot
    max_turn = line.max_turn if max_turn is None else max_turn
    drift = line.blind.drift if blind else 0.0

    targets = aimed_targets(landmarks, line, drift, error, rng)
    position = (targets[0].x, targets[0].y)
    if len(targets) < 2:
        return [position], [0]

    first = targets[1]
    heading = math.atan2(first.y - position[1], first.x - position[0])
    heading += rng.gauss(0, START_HEADING_SD)
    points = [position]
    owners = [0]
    curvature = 0.0
    for index, target in enumerate(targets[1:], start=1):
        fine = target.detail >= FINE_DETAIL
        stride = step * line.blind.detail_step_factor if fine else step
        arrive = step * (FINE_ARRIVE if fine else ARRIVE)
        turn_limit = max_turn
        if target.detail >= SIGHTED:
            stride = min(stride, SIGHTED_STEP)
            arrive = min(arrive, SIGHTED_STEP * FINE_ARRIVE)
            turn_limit = max(max_turn, SIGHTED_MAX_TURN)
        gain = steer * max(target.detail, MIN_STEER_DETAIL) / DEFAULT_DETAIL
        slow = short_hop_factor(targets[index - 1], target, stride, turn_limit)
        if slow < 1.0:
            hop = math.dist((targets[index - 1].x, targets[index - 1].y), (target.x, target.y))
            stride = max(MIN_STRIDE, stride * slow)
            arrive = min(arrive, max(stride * FINE_ARRIVE, hop * HOP_ARRIVE))
            turn_limit = max(turn_limit, SIGHTED_MAX_TURN)
            gain = max(gain, steer / slow)
        for _ in range(step_budget(position, target, stride, turn_limit)):
            distance = math.dist(position, (target.x, target.y))
            if distance < arrive:
                break
            bearing = math.atan2(target.y - position[1], target.x - position[0])
            error_angle = (bearing - heading + math.pi) % (2 * math.pi) - math.pi
            curvature = curvature * CURVATURE_DECAY + rng.gauss(0, noise)
            pull = gain + CLOSE_STEER * min(1.0, step * CLOSE_RANGE / distance) ** 2
            turn = max(-turn_limit, min(turn_limit, error_angle * pull))
            heading += turn + curvature
            position = (position[0] + stride * math.cos(heading), position[1] + stride * math.sin(heading))
            points.append(position)
            owners.append(index)

    run_on = rng.uniform(*overshoot)
    last = len(targets) - 1
    for _ in range(int(run_on / step)):
        curvature = curvature * OVERSHOOT_CURVATURE_DECAY + rng.gauss(0, noise)
        heading += curvature
        position = (position[0] + step * math.cos(heading), position[1] + step * math.sin(heading))
        points.append(position)
        owners.append(last)
    return points, owners


def short_hop_factor(previous: Landmark, target: Landmark, stride: float, max_turn: float) -> float:
    """1 for an ordinary hop; less (down to SHORT_HOP_FLOOR) the shorter the hop is against
    the hand's turning radius. Passing landmarks of a smoothed route only show the way and
    never slow the hand."""
    if target.passing:
        return 1.0
    radius = stride / max(max_turn, 0.05)
    hop = math.dist((previous.x, previous.y), (target.x, target.y))
    if hop >= SHORT_HOP * radius:
        return 1.0
    return max(SHORT_HOP_FLOOR, hop / (SHORT_HOP * radius))


def step_budget(position: Point, target: Landmark, stride: float, max_turn: float) -> int:
    """How many steps the hand spends on one landmark before it gives up and moves on.

    Enough to cover twice the distance plus a full turn around; a pen that circles a
    landmark it keeps missing (landmarks closer together than the arrival radius plus the
    landmark error) stops after that instead of drawing loops.
    """
    distance = math.dist(position, (target.x, target.y))
    full_turn = 2 * math.pi / max(max_turn, 0.05)
    return min(MAX_STEPS_PER_LANDMARK, int(2 * distance / stride + full_turn + BUDGET_SLACK))


def aimed_targets(
    landmarks: Sequence[Landmark], line: Line, drift: float, error: float, rng: random.Random
) -> list[Landmark]:
    """Where the hand actually aims: each landmark plus accumulated blind drift and a miss.

    A passing landmark gets no error of its own: it shifts along with the landmarks around
    it, so a smoothed route wobbles as much as the same route unsmoothed.
    """
    drift_x = drift_y = 0.0
    targets: list[Landmark] = []
    previous: Landmark | None = None  # the aimed landmark before this one
    for mark in landmarks:
        if mark.passing:
            targets.append(mark)
            continue
        fine = mark.detail >= FINE_DETAIL
        if drift > 0 and mark.detail < SIGHTED:
            memory = min(line.blind.memory, FINE_MEMORY) if fine else line.blind.memory
            spread = drift * (line.blind.detail_factor if fine else 1.0)
            drift_x = drift_x * memory + rng.gauss(0, spread)
            drift_y = drift_y * memory + rng.gauss(0, spread)
        miss = error * (FINE_ERROR_FACTOR if fine else 1.0)
        if previous is not None:
            miss = min(miss, HOP_MISS * math.dist((previous.x, previous.y), (mark.x, mark.y)))
        previous = mark
        offset_x, offset_y = (0.0, 0.0) if mark.detail >= SIGHTED else (drift_x, drift_y)
        x = mark.x + offset_x + rng.gauss(0, miss)
        y = mark.y + offset_y + rng.gauss(0, miss)
        targets.append(Landmark(x, y, mark.detail))
    return shifted_passing(landmarks, targets)


def shifted_passing(landmarks: Sequence[Landmark], targets: list[Landmark]) -> list[Landmark]:
    """`targets` with every passing landmark moved by the shift of the aimed landmarks before
    and after it, blended by its place between them."""
    aimed = [i for i, mark in enumerate(landmarks) if not mark.passing]
    result = list(targets)
    for before, after in zip(aimed, aimed[1:]):
        for i in range(before + 1, after):
            t = (i - before) / (after - before)
            shift_x = blend(targets[before].x - landmarks[before].x, targets[after].x - landmarks[after].x, t)
            shift_y = blend(targets[before].y - landmarks[before].y, targets[after].y - landmarks[after].y, t)
            result[i] = dataclasses.replace(landmarks[i], x=landmarks[i].x + shift_x, y=landmarks[i].y + shift_y)
    return result


def blend(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def landmarks_from_points(points: Sequence[Point], detail: float = DEFAULT_DETAIL) -> list[Landmark]:
    """Plain points as landmarks of one detail level."""
    return [Landmark(x, y, detail) for x, y in points]
