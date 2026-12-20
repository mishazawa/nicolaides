"""Error types and the shared helpers that make validation messages helpful."""

import difflib
from collections.abc import Iterable


class StyleError(ValueError):
    """A style file or a style override is invalid. The message names the dotted path."""


class SceneError(ValueError):
    """A scene is invalid. The message names where in the scene the problem is."""


def did_you_mean(word: str, choices: Iterable[str]) -> str:
    """' (did you mean "x"?)' when a close match exists, else ''."""
    matches = difflib.get_close_matches(word, list(choices), n=1, cutoff=0.6)
    if not matches:
        return ""
    return f' (did you mean "{matches[0]}"?)'


def unknown_key_message(path: str, known: Iterable[str]) -> str:
    """Message for an unknown key at a dotted path, with a suggestion and the known keys."""
    known_list = sorted(known)
    key = path.rsplit(".", 1)[-1]
    return (
        f'unknown key "{path}"{did_you_mean(key, known_list)}; '
        f"known here: {', '.join(known_list)}"
    )


def join_path(prefix: str, key: str) -> str:
    """Dotted path of `key` under `prefix` ('' means top level)."""
    if not prefix:
        return key
    return f"{prefix}.{key}"
