"""Small checkers for raw scene TOML values. Each returns a clean value or raises SceneError."""

from typing import Any

from .base_types import Landmark, Point
from .errors import SceneError, did_you_mean
from .schema import describe_value, is_number

DEFAULT_DETAIL = 0.3


def as_table(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SceneError(f"{path}: expected a table, got {describe_value(value)}")
    return value


def check_keys(table: dict[str, Any], allowed: tuple[str, ...], required: tuple[str, ...], path: str) -> None:
    """Raise on an unknown key (with a suggestion) or a missing required key."""
    for key in table:
        if key not in allowed:
            known = ", ".join(allowed)
            raise SceneError(f'{path}: unknown key "{key}"{did_you_mean(key, allowed)}; known here: {known}')
    for key in required:
        if key not in table:
            raise SceneError(f'{path}: missing required key "{key}"')


def as_number(value: Any, path: str) -> float:
    if not is_number(value):
        raise SceneError(f"{path}: expected a number, got {describe_value(value)}")
    return float(value)


def as_positive(value: Any, path: str) -> float:
    number = as_number(value, path)
    if number <= 0:
        raise SceneError(f"{path}: must be greater than 0, got {value}")
    return number


def as_int(value: Any, path: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise SceneError(f"{path}: expected an integer, got {describe_value(value)}")
    return value


def as_bool(value: Any, path: str) -> bool:
    if not isinstance(value, bool):
        raise SceneError(f"{path}: expected true or false, got {describe_value(value)}")
    return value


def as_string(value: Any, path: str) -> str:
    if not isinstance(value, str):
        raise SceneError(f"{path}: expected a string, got {describe_value(value)}")
    return value


def as_choice(value: Any, allowed: tuple[str, ...], path: str) -> str:
    text = as_string(value, path)
    if text not in allowed:
        listed = ", ".join(f'"{a}"' for a in allowed)
        raise SceneError(f'{path}: "{text}" is not allowed{did_you_mean(text, allowed)}; use one of {listed}')
    return text


def as_list(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise SceneError(f"{path}: expected a list, got {describe_value(value)}")
    return value


def as_point(value: Any, path: str) -> Point:
    items = as_list(value, path)
    if len(items) != 2:
        raise SceneError(f"{path}: expected [x, y], got {len(items)} items")
    return (as_number(items[0], f"{path}[0]"), as_number(items[1], f"{path}[1]"))


def as_detail(value: Any, path: str) -> float:
    detail = as_number(value, path)
    if not 0 <= detail <= 1:
        raise SceneError(f"{path}: detail must be between 0 and 1, got {value}")
    return detail


def as_landmark(value: Any, path: str) -> Landmark:
    """[x, y] or [x, y, detail]."""
    items = as_list(value, path)
    if len(items) not in (2, 3):
        raise SceneError(f"{path}: expected [x, y] or [x, y, detail], got {len(items)} items")
    x = as_number(items[0], f"{path}[0]")
    y = as_number(items[1], f"{path}[1]")
    detail = as_detail(items[2], f"{path}[2]") if len(items) == 3 else DEFAULT_DETAIL
    return Landmark(x, y, detail)


def as_landmarks(value: Any, path: str, minimum: int = 2) -> tuple[Landmark, ...]:
    items = as_list(value, path)
    if len(items) < minimum:
        raise SceneError(f"{path}: needs at least {minimum} points, got {len(items)}")
    return tuple(as_landmark(item, f"{path}[{i}]") for i, item in enumerate(items))


def as_box(value: Any, path: str) -> tuple[float, float, float, float]:
    """[x0, y0, x1, y1] with x0 < x1 and y0 < y1."""
    items = as_list(value, path)
    if len(items) != 4:
        raise SceneError(f"{path}: expected [x0, y0, x1, y1], got {len(items)} items")
    x0, y0, x1, y1 = (as_number(item, f"{path}[{i}]") for i, item in enumerate(items))
    if x0 >= x1 or y0 >= y1:
        raise SceneError(f"{path}: expected x0 < x1 and y0 < y1, got {items}")
    return (x0, y0, x1, y1)
