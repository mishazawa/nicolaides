"""SVG -> PNG. The ink and paper filters need feTurbulence + feDisplacementMap, which
cairosvg can't render, so only renderers that do are used, first available wins:

1. `resvg_py` (the `resvg-py` package, a regular dependency: wheels for every platform).
   Checked against Chromium on the prototype SVGs: same filters, same look.
2. the `resvg` CLI on PATH.
3. Playwright Chromium, if `playwright` is importable; `chrome_bin` (or the `CHROME_BIN`
   environment variable) picks the Chrome executable.
"""

import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

Renderer = Callable[[str, float, str | None], bytes]


class PngBackendError(RuntimeError):
    """No PNG renderer is available, or the renderer failed."""


NO_BACKEND_MESSAGE = (
    "no SVG->PNG renderer found. Install one of: the resvg-py package "
    "(`pip install resvg-py`, normally installed with nicolaides), the resvg CLI "
    "(https://github.com/linebender/resvg, e.g. `brew install resvg` or `cargo install resvg`), "
    "or Playwright Chromium (`pip install playwright && playwright install chromium`, "
    "or set CHROME_BIN to a Chrome executable). The SVG output works without any of them."
)


def svg_to_png(svg: str, scale: float, *, chrome_bin: str | None = None) -> bytes:
    """PNG bytes of `svg` rendered at `scale` x its size, with the first available renderer.

    chrome_bin: a Chrome/Chromium executable for the Playwright backend (default: CHROME_BIN).
    """
    backend = pick_backend()
    if backend is None:
        raise PngBackendError(NO_BACKEND_MESSAGE)
    name, render = backend
    try:
        return render(svg, scale, chrome_bin or None)
    except PngBackendError:
        raise
    except Exception as exc:  # a renderer's own failure; name it
        raise PngBackendError(f"{name} failed to render the SVG: {exc}") from exc


def pick_backend() -> tuple[str, Renderer] | None:
    """(name, renderer) of the first available backend, or None."""
    candidates: list[tuple[str, Callable[[], bool], Renderer]] = [
        ("resvg-py", has_resvg_py, render_with_resvg_py),
        ("resvg", has_resvg_cli, render_with_resvg_cli),
        ("playwright", has_playwright, render_with_playwright),
    ]
    for name, is_available, render in candidates:
        if is_available():
            return (name, render)
    return None


def backend_name() -> str | None:
    """Name of the backend svg_to_png would use, or None."""
    backend = pick_backend()
    return backend[0] if backend else None


def has_resvg_py() -> bool:
    return importlib.util.find_spec("resvg_py") is not None


def render_with_resvg_py(svg: str, scale: float, chrome_bin: str | None) -> bytes:
    import resvg_py

    return bytes(resvg_py.svg_to_bytes(svg_string=svg, zoom=scale))


def has_resvg_cli() -> bool:
    return shutil.which("resvg") is not None


def render_with_resvg_cli(svg: str, scale: float, chrome_bin: str | None) -> bytes:
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "in.svg"
        target = Path(folder) / "out.png"
        source.write_text(svg, encoding="utf-8")
        command = ["resvg", "--zoom", str(scale), str(source), str(target)]
        done = subprocess.run(command, capture_output=True, text=True)
        if done.returncode != 0:
            raise PngBackendError(f"resvg failed: {done.stderr.strip()}")
        return target.read_bytes()


def has_playwright() -> bool:
    return importlib.util.find_spec("playwright") is not None


def render_with_playwright(svg: str, scale: float, chrome_bin: str | None) -> bytes:
    from playwright.sync_api import sync_playwright

    width, height = svg_size(svg)
    executable = chrome_bin or os.environ.get("CHROME_BIN") or None
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable, args=["--no-sandbox"])
        try:
            page = browser.new_page(
                viewport={"width": width, "height": height}, device_scale_factor=scale
            )
            page.set_content(f'<html><body style="margin:0">{svg}</body></html>')
            page.wait_for_timeout(300)
            return page.screenshot(full_page=False)
        finally:
            browser.close()


def svg_size(svg: str) -> tuple[int, int]:
    """Width and height from the root <svg> element."""
    match = re.search(r'<svg[^>]*\bwidth="(\d+)"[^>]*\bheight="(\d+)"', svg)
    if not match:
        raise PngBackendError("the SVG has no integer width and height")
    return (int(match.group(1)), int(match.group(2)))
