"""Check raw TOML values against a dataclass and build it.

The dataclass is the schema: field names are keys, type hints are types, defaults fill
missing keys and `metadata["choices"]` restricts enum values. Supported hints: str, int,
float (ints accepted), bool, tuple[X, X] (fixed length), tuple[X, ...], `X | None`, and
nested dataclasses (TOML sub-tables).
"""

import dataclasses
import types
import typing
from typing import Any, TypeVar

from .errors import join_path, unknown_key_message

T = TypeVar("T")


def build_dataclass(cls: type[T], data: Any, path: str, error: type[ValueError]) -> T:
    """A new `cls` from the table `data`, or `error` naming the dotted path of the problem."""
    if not isinstance(data, dict):
        where = path or "the top level"
        raise error(f"{where}: expected a table, got {describe_value(data)}")
    hints = typing.get_type_hints(cls)
    fields = {f.name: f for f in dataclasses.fields(cls)}  # type: ignore[arg-type]
    kwargs: dict[str, Any] = {}
    for key, value in data.items():
        key_path = join_path(path, key)
        if key not in fields:
            raise error(unknown_key_message(key_path, fields))
        hint = hints[key]
        if dataclasses.is_dataclass(hint):
            kwargs[key] = build_dataclass(hint, value, key_path, error)  # type: ignore[arg-type]
            continue
        converted = convert_value(hint, value, key_path, error)
        check_choices(fields[key], converted, key_path, error)
        kwargs[key] = converted
    return cls(**kwargs)


def convert_value(hint: Any, value: Any, path: str, error: type[ValueError]) -> Any:
    """`value` checked against `hint`; lists become tuples and ints become floats."""
    origin = typing.get_origin(hint)
    args = typing.get_args(hint)
    if origin in (types.UnionType, typing.Union):
        if value is None and type(None) in args:
            return None
        inner = [a for a in args if a is not type(None)][0]
        return convert_value(inner, value, path, error)
    if origin is tuple:
        return convert_tuple(hint, args, value, path, error)
    if hint is float and is_number(value):
        return float(value)
    if hint is int and isinstance(value, int) and not isinstance(value, bool):
        return value
    if hint is bool and isinstance(value, bool):
        return value
    if hint is str and isinstance(value, str):
        return value
    raise error(f"{path}: expected {describe_hint(hint)}, got {describe_value(value)}")


def convert_tuple(
    hint: Any, args: tuple[Any, ...], value: Any, path: str, error: type[ValueError]
) -> tuple[Any, ...]:
    """A list/tuple value checked item by item against tuple[X, X] or tuple[X, ...]."""
    if not isinstance(value, (list, tuple)):
        raise error(f"{path}: expected {describe_hint(hint)}, got {describe_value(value)}")
    is_variadic = len(args) == 2 and args[1] is Ellipsis
    if not is_variadic and len(value) != len(args):
        raise error(f"{path}: expected {describe_hint(hint)}, got {len(value)} items")
    items = []
    for index, item in enumerate(value):
        item_hint = args[0] if is_variadic else args[index]
        items.append(convert_value(item_hint, item, f"{path}[{index}]", error))
    return tuple(items)


def check_choices(
    field: dataclasses.Field[Any], value: Any, path: str, error: type[ValueError]
) -> None:
    """Raise if `value` (or any item of a tuple value) is not among the field's choices."""
    allowed = field.metadata.get("choices")
    if not allowed or value is None:
        return
    values = value if isinstance(value, tuple) else (value,)
    for item in values:
        if item not in allowed:
            listed = ", ".join(f'"{a}"' for a in allowed)
            raise error(f'{path}: "{item}" is not allowed; use one of {listed}')


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def describe_hint(hint: Any) -> str:
    """Human words for a type hint: 'a number', 'a list of 2 numbers', ..."""
    origin = typing.get_origin(hint)
    args = typing.get_args(hint)
    if origin in (types.UnionType, typing.Union):
        inner = [a for a in args if a is not type(None)][0]
        return describe_hint(inner)
    if origin is tuple:
        if len(args) == 2 and args[1] is Ellipsis:
            return f"a list of {plural(args[0])}"
        if len(set(args)) == 1:
            return f"a list of {len(args)} {plural(args[0])}"
        return "a list of " + ", ".join(describe_hint(a) for a in args)
    names = {float: "a number", int: "an integer", bool: "true or false", str: "a string"}
    return names.get(hint, str(hint))


def plural(hint: Any) -> str:
    names = {float: "numbers", int: "integers", bool: "booleans", str: "strings"}
    return names.get(hint, describe_hint(hint))


def describe_value(value: Any) -> str:
    """Human words for a raw TOML value, e.g. 'string "fast"' or 'a table'."""
    if isinstance(value, bool):
        return f"boolean {str(value).lower()}"
    if isinstance(value, str):
        return f'string "{value}"'
    if isinstance(value, (int, float)):
        return f"number {value}"
    if isinstance(value, (list, tuple)):
        return f"a list of {len(value)} items"
    if isinstance(value, dict):
        return "a table"
    return type(value).__name__
