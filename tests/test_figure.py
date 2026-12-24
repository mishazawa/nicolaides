"""The `figure` subject: a skeleton in, a structurally correct person's routes out."""

import re

import pytest

from nicolaides.errors import SceneError
from nicolaides.figure import figure_drawing, part_order
from nicolaides.figure_hands import hand_level, thumb_side
from nicolaides.figure_mannequin import POSE_NAMES
from nicolaides.figure_skeleton import full_skeleton, seen_from
from nicolaides.hidden_lines import visible_pieces
from nicolaides.lint import narrowest_turn, scene_warnings
from nicolaides.render import render
from nicolaides.scene import parse_scene
from nicolaides.scene_types import Drawing, Figure
from nicolaides.style import apply_overrides, list_builtin_styles, load_style
from nicolaides.types import Landmark

SVG_ONLY = {"output.formats": ["svg"]}
STYLES = [style_id for style_id, _, _ in list_builtin_styles()]
FRONT = (
    "nose = [250, 160], L_ear = [283, 150], R_ear = [217, 150], L_sh = [325, 240], R_sh = [175, 240], "
    "L_hip = [292, 460], R_hip = [208, 460]"
)
SIDE = (
    "nose = [300, 160], L_ear = [250, 150], R_ear = [250, 150], L_sh = [250, 240], R_sh = [250, 240], "
    "L_hip = [250, 460], R_hip = [250, 460]"
)


def scene(figure: str, header: str = "") -> str:
    return f'seed = 1\n{header}\n[canvas]\nsize = [600, 900]\n[[subjects]]\nid = "p"\nkind = "figure"\n{figure}\n'


def figure(joints: str = FRONT, extra: str = "", head_px: float = 100) -> Figure:
    (subject,) = parse_scene(scene(f"head_px = {head_px}\njoints = {{{joints}}}\n{extra}")).subjects
    assert isinstance(subject, Figure)
    return subject


def drawn(subject: Figure, style: str = "book-ink", **overrides) -> Drawing:
    return figure_drawing(subject, apply_overrides(load_style(style), overrides))


def ids(drawing: Drawing) -> list[str]:
    return [route.id for route in drawing.routes]


def base_ids(drawing: Drawing) -> set[str]:
    """Route ids without the "_2", "_3" of a line cut into visible pieces."""
    return {re.sub(r"_\d+$", "", route_id) if not re.search(r"(finger|line)_\d$", route_id) else route_id for route_id in ids(drawing)}


# ---------------------------------------------------------------- parsing


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (f"joints = {{{FRONT}}}", 'missing required key "head_px"'),
        ("head_px = 100", "give exactly one of joints, pose"),
        (f'head_px = 100\njoints = {{{FRONT}}}\npose = "sit"\nat = [1, 2]', "give exactly one of joints, pose"),
        (f"head_px = 100\njoints = {{{FRONT}, L_elbow = [1, 2]}}", 'unknown key "L_elbow" (did you mean "L_el"?)'),
        ("head_px = 100\njoints = {L_sh = [1, 2], R_sh = [3, 4], L_hip = [1, 9], nose = [2, 0]}", 'missing required key "R_hip"'),
        ("head_px = 100\njoints = {L_sh = [1, 2], R_sh = [3, 4], L_hip = [1, 9], R_hip = [3, 9]}", "the head needs at least one of nose"),
        (f"head_px = 100\njoints = {{{FRONT}, L_wr = [1]}}", "expected [x, y] or [x, y, depth]"),
        (f'head_px = "big"\njoints = {{{FRONT}}}', "expected a number"),
        (f"head_px = 100\njoints = {{{FRONT}}}\nfacing = 1", 'unknown key "facing"'),
        (f'head_px = 100\njoints = {{{FRONT}}}\nhair = "long"', '"long" is not allowed'),
        (f'head_px = 100\njoints = {{{FRONT}}}\nhands = {{detail = "finger"}}', 'did you mean "fingers"'),
        (f"head_px = 100\njoints = {{{FRONT}}}\nhands = {{left = {{curl = 2}}}}", "between 0 (open) and 1 (a fist)"),
        (f"head_px = 100\njoints = {{{FRONT}}}\nbody = {{arms = 0.3}}", 'did you mean "arm"'),
        (f"head_px = 100\njoints = {{{FRONT}}}\nat = [1, 2]", "only a pose is placed with at"),
        ('head_px = 100\npose = "sit"', 'a pose needs "at"'),
        ('head_px = 100\npose = "sat"\nat = [1, 2]', 'did you mean "sit"'),
        ('head_px = 100\npose = "sit"\nat = [1, 2]\ncamera = {distance = 1}', "at least 4 heads"),
        (f'head_px = 100\njoints = {{{FRONT}}}\nroutes = [{{id = "left_hand", points = [[1, 2], [3, 4]]}}]', "used by the figure's own body routes"),
        (f'head_px = 100\njoints = {{{FRONT}}}\ncover = ["hat"]', 'no route "hat"'),
    ],
)
def test_parse_errors(body: str, message: str) -> None:
    with pytest.raises(SceneError) as error:
        parse_scene(scene(body))
    assert message in str(error.value)


def test_a_joint_may_carry_a_depth() -> None:
    subject = figure(FRONT + ", L_wr = [300, 300, -1.5]")
    assert subject.joints["L_wr"] == (300.0, 300.0)
    assert subject.depths == {"L_wr": -1.5}


def test_offset_and_scale_move_the_whole_figure() -> None:
    text = scene(f"head_px = 100\njoints = {{{FRONT}}}\noffset = [10, 20]\nscale = 0.5")
    (subject,) = parse_scene(text).subjects
    assert isinstance(subject, Figure)
    assert subject.head_px == 50
    assert subject.joints["nose"] == (135.0, 100.0)


# ---------------------------------------------------------------- the skeleton


def test_missing_joints_are_placed_from_the_others() -> None:
    skeleton = full_skeleton(figure().joints, 100)
    shoulder, elbow, wrist = skeleton["L_sh"], skeleton["L_el"], skeleton["L_wr"]
    assert shoulder[1] < elbow[1] < wrist[1]  # the arm hangs
    assert elbow[0] > shoulder[0]  # and the elbow bends outward, away from the body
    assert skeleton["L_hip"][1] < skeleton["L_kn"][1] < skeleton["L_an"][1] < skeleton["L_to"][1]


def test_left_and_right_are_mirror_images() -> None:
    skeleton = full_skeleton(figure().joints, 100)
    for name in ("el", "wr", "tip", "kn", "an", "to", "he"):
        left, right = skeleton[f"L_{name}"], skeleton[f"R_{name}"]
        assert left[0] - 250 == pytest.approx(250 - right[0])
        assert left[1] == pytest.approx(right[1])
    drawing = drawn(figure())
    by_id = {route.id: route for route in drawing.routes}
    for name in ("arm_outer", "leg_outer", "foot", "hand", "thumb"):
        left = sorted((round(m.x - 250, 1), round(m.y, 1)) for m in by_id[f"left_{name}"].points)
        right = sorted((round(250 - m.x, 1), round(m.y, 1)) for m in by_id[f"right_{name}"].points)
        assert [v for point in left for v in point] == pytest.approx([v for point in right for v in point], abs=0.01)


@pytest.mark.parametrize(
    ("joints", "view"),
    [
        (FRONT, "front"),
        (SIDE, "right"),
        (SIDE.replace("nose = [300", "nose = [200"), "left"),
        (FRONT.replace("nose = [250", "nose = [270"), "front_right"),
        ("L_ear = [217, 150], R_ear = [283, 150], L_sh = [175, 240], R_sh = [325, 240], L_hip = [208, 460], R_hip = [292, 460]", "back"),
    ],
)
def test_the_view_comes_from_the_joints(joints: str, view: str) -> None:
    assert seen_from(figure(joints).joints, 100) == view


# ---------------------------------------------------------------- the routes


def test_a_figure_has_two_arms_two_legs_a_torso_and_a_head() -> None:
    names = base_ids(drawn(figure()))
    for side in ("left", "right"):
        for part in ("arm_outer", "arm_inner", "hand", "thumb", "leg_outer", "leg_inner", "foot"):
            assert f"{side}_{part}" in names
    assert {"head", "eye_far", "eye_near", "nose", "mouth", "hair", "torso_left", "torso_right"} <= names


def finger_ids(drawing: Drawing, side: str) -> list[str]:
    return sorted(route_id for route_id in ids(drawing) if re.fullmatch(rf"{side}_finger_\d", route_id))


@pytest.mark.parametrize("side", ["left", "right"])
def test_hand_levels_have_the_right_number_of_fingers(side: str) -> None:
    fingers = drawn(figure(extra='hands = {detail = "fingers"}'))
    assert finger_ids(fingers, side) == [f"{side}_finger_{k}" for k in (1, 2, 3, 4)]
    assert ids(fingers).count(f"{side}_thumb") == 1

    lines = drawn(figure(extra='hands = {detail = "lines"}'))
    assert finger_ids(lines, side) == []
    assert sorted(i for i in ids(lines) if i.startswith(f"{side}_finger_line")) == [f"{side}_finger_line_{k}" for k in (1, 2, 3)]
    assert ids(lines).count(f"{side}_thumb") == 1

    mitten = drawn(figure(extra='hands = {detail = "mitten"}'))
    assert [i for i in ids(mitten) if "finger" in i] == []
    assert ids(mitten).count(f"{side}_hand") == 1 and ids(mitten).count(f"{side}_thumb") == 1


def test_the_hand_level_follows_the_figure_size_and_the_style() -> None:
    fingertip = narrowest_turn(load_style("book-ink"))
    assert [hand_level("auto", head_px, fingertip) for head_px in (20, 53, 120, 240)] == ["mitten", "mitten", "lines", "fingers"]
    assert hand_level("mitten", 240, fingertip) == "mitten"
    assert "left_finger_1" in ids(drawn(figure(head_px=120), "dotted-contour"))
    assert "left_finger_1" not in ids(drawn(figure(head_px=120), "book-ink"))


def test_thumbs_are_on_the_right_side() -> None:
    up = (0.0, -1.0)
    assert thumb_side("right", "palm", up) == (1.0, 0.0)  # a right palm, fingers up: thumb on the viewer's right
    assert thumb_side("left", "palm", up) == (-1.0, 0.0)
    assert thumb_side("right", "back", up) == (-1.0, 0.0)
    assert thumb_side("left", "back", up) == (1.0, 0.0)
    # Hanging hands of a figure seen from the front: both thumbs towards the body.
    by_id = {route.id: route for route in drawn(figure()).routes}
    assert max(m.x for m in by_id["right_thumb"].points) > max(m.x for m in by_id["right_hand"].points)
    assert min(m.x for m in by_id["left_thumb"].points) < min(m.x for m in by_id["left_hand"].points)


def test_a_hand_can_be_left_out_and_a_face_too() -> None:
    names = base_ids(drawn(figure(extra='hands = {left = {shows = "none"}}\nface = false\nhair = "none"')))
    assert "left_hand" not in names and "left_thumb" not in names and "right_hand" in names
    assert not {"eye_far", "eye_near", "nose", "mouth", "hair"} & names


def test_a_profile_has_one_eye_and_a_nose_in_its_outline() -> None:
    names = base_ids(drawn(figure(SIDE)))
    assert {"profile", "jaw", "eye", "mouth"} <= names
    assert not {"eye_far", "eye_near", "nose"} & names


def test_lines_behind_a_nearer_part_are_not_drawn() -> None:
    # In a side view the far arm hangs behind the torso: most of it is hidden.
    subject = figure(SIDE)
    assert part_order(subject, full_skeleton(subject.joints, 100), "right")[0] == "left_arm"
    names = ids(drawn(subject))
    assert "left_arm_inner" not in names and "right_arm_inner" in names
    # A raised thigh (sitting) goes over the torso, a hanging one under it.
    seated = figure(SIDE + ", R_kn = [430, 470], R_an = [440, 640]")
    order = part_order(seated, full_skeleton(seated.joints, 100), "right")
    assert order.index("right_leg") > order.index("torso") > order.index("left_leg")


def test_depths_decide_what_covers_what() -> None:
    near = figure(FRONT + ", L_kn = [300, 560, -2], L_an = [300, 700, -2], R_kn = [210, 600, 0.5]")
    order = part_order(near, full_skeleton(near.joints, 100), "front")
    assert order.index("left_leg") > order.index("torso") > order.index("right_leg")
    far = figure(FRONT + ", L_el = [330, 350, 3], L_wr = [300, 450, 3]")
    order = part_order(far, full_skeleton(far.joints, 100), "front")
    assert order[0] == "left_arm"


def test_visible_pieces_cuts_out_what_is_inside_an_outline() -> None:
    line = [Landmark(0, 5), Landmark(30, 5)]
    box = [(10.0, 0.0), (20.0, 0.0), (20.0, 10.0), (10.0, 10.0)]
    first, second = visible_pieces(line, [box], shortest=1.0)
    assert [(m.x, m.y) for m in first] == [(0, 5), (10, 5)]
    assert [(m.x, m.y) for m in second] == [(20, 5), (30, 5)]
    assert visible_pieces(line, [box], shortest=15.0) == []
    assert visible_pieces(line, [], shortest=1.0) == [tuple(line)]


def test_own_routes_are_kept_and_a_cover_hides_the_body_behind_it() -> None:
    hat = '{id = "hat", points = [[150, 60], [350, 60], [350, 200], [150, 200], [150, 60]]}'
    plain = drawn(figure(extra=f"routes = [{hat}]"))
    covered = drawn(figure(extra=f'routes = [{hat}]\ncover = ["hat"]'))
    assert ids(plain)[-1] == "hat" and "eye_near" in ids(plain)
    assert "eye_near" not in ids(covered) and "hair" not in ids(covered)
    assert covered.fills == ()  # hair that is partly hidden is not filled


def test_cover_routes_exist_only_in_a_style_that_whites_out() -> None:
    plain = drawn(figure(), "book-ink")
    assert plain.cover == () and all(route.draw for route in plain.routes)
    manga = drawn(figure(), "brush-manga")
    assert "torso_cover" in manga.cover and "left_hand_cover" in manga.cover
    assert all(not route.draw for route in manga.routes if route.id in manga.cover)


# ---------------------------------------------------------------- named poses


@pytest.mark.parametrize("pose", POSE_NAMES)
def test_every_pose_gives_a_whole_figure(pose: str) -> None:
    (subject,) = parse_scene(scene(f'head_px = 60\npose = "{pose}"\nat = [300, 400]')).subjects
    assert isinstance(subject, Figure)
    assert set(subject.depths) == set(subject.joints) and len(subject.joints) == 19
    hips_x = (subject.joints["L_hip"][0] + subject.joints["R_hip"][0]) / 2
    hips_y = (subject.joints["L_hip"][1] + subject.joints["R_hip"][1]) / 2
    assert (hips_x, hips_y) == pytest.approx((300, 400), abs=2)  # perspective shifts the middle a little
    assert len(base_ids(drawn(subject))) > 15


def test_a_nearer_camera_makes_near_joints_bigger() -> None:
    def knee_spread(distance: float) -> float:
        text = scene(f'head_px = 60\npose = "sit"\nat = [300, 400]\ncamera = {{distance = {distance}}}')
        joints = parse_scene(text).subjects[0].joints
        return abs(joints["L_kn"][0] - joints["R_kn"][0])

    assert knee_spread(4.5) > knee_spread(12)


# ---------------------------------------------------------------- warnings


def test_a_plain_figure_has_no_warnings() -> None:
    for style in STYLES:
        assert scene_warnings(parse_scene(scene(f"head_px = 100\njoints = {{{FRONT}}}")), load_style(style)) == []
    posed = parse_scene(scene('head_px = 80\npose = "sit_crossed"\nat = [300, 400]'))
    assert scene_warnings(posed, load_style("book-ink")) == []


def test_an_impossible_body_is_a_warning_not_an_error() -> None:
    def warnings(joints: str) -> str:
        return "\n".join(scene_warnings(parse_scene(scene(f"head_px = 100\njoints = {{{joints}}}")), load_style("dotted-contour")))

    assert "left forearm (L_el to L_wr) is 3.01 heads long" in warnings(FRONT + ", L_el = [340, 360], L_wr = [340, 661]")
    assert "left forearm has no length" in warnings(FRONT + ", L_el = [340, 360], L_wr = [340, 362]")
    upside_down = FRONT.replace("L_hip = [292, 460]", "L_hip = [292, 200]").replace("R_hip = [208, 460]", "R_hip = [208, 200]")
    assert "hips are on the head's side of the shoulders" in warnings(upside_down)
    assert "shoulders are 3.00 heads apart" in warnings(FRONT.replace("R_sh = [175", "R_sh = [25"))


def test_too_fine_hands_and_too_small_figures_are_reported() -> None:
    style = load_style("book-ink")
    fine = parse_scene(scene(f'head_px = 60\njoints = {{{FRONT}}}\nhands = {{detail = "fingers"}}'))
    assert any('hands.detail = "fingers"' in warning and '"mitten" at most' in warning for warning in scene_warnings(fine, style))
    small = parse_scene(scene(f"head_px = 20\njoints = {{{FRONT}}}"))
    assert any("head_px = 20 is small for this style" in warning for warning in scene_warnings(small, style))


def test_own_routes_of_a_figure_are_checked_like_a_drawing() -> None:
    button = '{id = "button", points = [[250, 300], [254, 300], [254, 304], [250, 304], [250, 300]]}'
    warnings = scene_warnings(parse_scene(scene(f"head_px = 100\njoints = {{{FRONT}}}\nroutes = [{button}]")), load_style("book-ink"))
    assert len(warnings) == 1 and '"button"' in warnings[0]


# ---------------------------------------------------------------- rendering

TWO_FIGURES = scene(
    f'head_px = 70\njoints = {{{FRONT}}}\n[[subjects]]\nid = "w"\nkind = "figure"\nhead_px = 60\npose = "walk"\nat = [480, 400]\n'
    '[[subjects]]\nid = "s"\nkind = "shadow"\npoints = [[150, 880], [350, 880]]\nwidth = 8\nfollows = "p"'
)


@pytest.mark.parametrize("style", STYLES)
def test_figures_render_in_every_builtin_style(style: str) -> None:
    result = render(parse_scene(TWO_FIGURES), style=style, overrides=SVG_ONLY)
    kinds = {subject.id: subject.kind for subject in result.subjects}
    assert kinds["p"] == "drawing" and kinds["w"] == "drawing"  # a figure is drawn, and ordered, as a drawing
    assert 'data-subject="p" data-kind="drawing"' in result.svg
    assert all(subject.paths for subject in result.subjects)


def test_a_figure_is_one_line_in_a_one_line_per_subject_style() -> None:
    result = render(parse_scene(TWO_FIGURES), style="blind-contour", overrides=SVG_ONLY)
    lines = {subject.id: subject.lines for subject in result.subjects}
    assert lines["p"] == 1 and lines["w"] == 1


def test_the_expansion_needs_no_randomness() -> None:
    subject = figure()
    assert drawn(subject) == drawn(subject)
    first = render(parse_scene(TWO_FIGURES), style="book-ink", overrides=SVG_ONLY)
    second = render(parse_scene(TWO_FIGURES), style="book-ink", overrides=SVG_ONLY)
    assert first.svg == second.svg
