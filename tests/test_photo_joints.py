"""`nicolaides joints`: detector landmarks -> a figure subject. MediaPipe itself is not run here."""

import builtins

import pytest

from nicolaides.cli import main
from nicolaides.photo_joints import (
    POSE_JOINTS,
    PhotoJointsError,
    detect_pose,
    estimated_head_px,
    figure_toml,
    joints_from_landmarks,
    model_path,
)
from nicolaides.scene import parse_scene
from nicolaides.scene_types import Figure

# A standing person in a 400 x 800 photo, as shares of the image: (x, y, visibility).
STANDING = {
    "nose": (0.5, 0.11), "L_ear": (0.56, 0.1), "R_ear": (0.44, 0.1), "L_sh": (0.66, 0.2), "R_sh": (0.34, 0.2),
    "L_el": (0.7, 0.34), "R_el": (0.3, 0.34), "L_wr": (0.72, 0.46), "R_wr": (0.28, 0.46),
    "L_hip": (0.59, 0.48), "R_hip": (0.41, 0.48), "L_kn": (0.6, 0.68), "R_kn": (0.4, 0.68),
    "L_an": (0.6, 0.88), "R_an": (0.4, 0.88), "L_he": (0.59, 0.9), "R_he": (0.41, 0.9), "L_to": (0.64, 0.93), "R_to": (0.36, 0.93),
}


def fake_landmarks(low: tuple[str, ...] = ()) -> list[tuple[float, float, float]]:
    marks = [(0.0, 0.0, 0.0)] * 33
    for index, name in POSE_JOINTS.items():
        x, y = STANDING[name]
        marks[index] = (x, y, 0.2 if name in low else 0.95)
    return marks


def test_landmarks_become_named_joints_in_canvas_pixels() -> None:
    guesses = {g.name: g for g in joints_from_landmarks(fake_landmarks(), 400, 800, scale=0.5)}
    assert len(guesses) == 19
    assert guesses["L_sh"].point == pytest.approx((132, 80))
    assert guesses["L_sh"].confidence == 0.95
    assert guesses["L_sh"].point[0] > guesses["R_sh"].point[0]  # the person's left is on the viewer's right


def test_head_px_is_estimated_from_the_longest_looking_bone() -> None:
    joints = {g.name: g.point for g in joints_from_landmarks(fake_landmarks(), 400, 800)}
    assert estimated_head_px(joints) == pytest.approx(224 / 2.2, abs=1)  # the torso wins here


def test_the_table_is_a_valid_figure_and_leaves_out_unsure_joints() -> None:
    text = figure_toml(joints_from_landmarks(fake_landmarks(low=("L_wr", "R_hip")), 400, 800))
    assert "# L_wr = [288, 368]   # confidence 0.20: low, left out" in text
    assert "R_hip = [164, 384]   # confidence 0.20: LOW" in text  # needed, so kept and marked
    assert "can be wrong with high confidence" in text
    (subject,) = parse_scene("seed = 1\n" + text).subjects
    assert isinstance(subject, Figure)
    assert "L_wr" not in subject.joints and len(subject.joints) == 18
    assert subject.head_px == pytest.approx(102, abs=1)


def test_a_missing_model_says_how_to_get_it(tmp_path) -> None:
    with pytest.raises(PhotoJointsError) as error:
        model_path(str(tmp_path / "none.task"))
    assert "curl -L -o" in str(error.value) and "--model" in str(error.value)


def test_without_mediapipe_the_command_says_how_to_install_it(tmp_path, monkeypatch, capsys) -> None:
    photo, model = tmp_path / "p.jpg", tmp_path / "m.task"
    photo.write_bytes(b"x")
    model.write_bytes(b"x")
    real_import = builtins.__import__

    def no_mediapipe(name, *args, **kwargs):
        if name.startswith("mediapipe"):
            raise ImportError("No module named 'mediapipe'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_mediapipe)
    with pytest.raises(PhotoJointsError):
        detect_pose(str(photo), model)
    assert main(["joints", str(photo), "--model", str(model)]) == 1
    assert "nicolaides[photo]" in capsys.readouterr().err
