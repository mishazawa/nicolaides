import pytest

from nicolaides import png


def no_backends(monkeypatch):
    monkeypatch.setattr(png, "has_resvg_py", lambda: False)
    monkeypatch.setattr(png, "has_resvg_cli", lambda: False)
    monkeypatch.setattr(png, "has_playwright", lambda: False)


def test_prefers_resvg_py():
    assert png.backend_name() == "resvg-py"


def test_falls_back_in_order(monkeypatch):
    no_backends(monkeypatch)
    assert png.backend_name() is None
    monkeypatch.setattr(png, "has_playwright", lambda: True)
    assert png.backend_name() == "playwright"
    monkeypatch.setattr(png, "has_resvg_cli", lambda: True)
    assert png.backend_name() == "resvg"


def test_no_backend_is_a_clear_error(monkeypatch):
    no_backends(monkeypatch)
    with pytest.raises(png.PngBackendError, match="resvg-py"):
        png.svg_to_png("<svg/>", 1)


def test_chrome_bin_reaches_playwright(monkeypatch):
    no_backends(monkeypatch)
    monkeypatch.setattr(png, "has_playwright", lambda: True)
    seen = {}

    def fake(svg, scale, chrome_bin):
        seen["chrome_bin"] = chrome_bin
        return b"png"

    monkeypatch.setattr(png, "render_with_playwright", fake)
    assert png.svg_to_png("<svg/>", 2, chrome_bin="/x/chrome") == b"png"
    assert seen["chrome_bin"] == "/x/chrome"


def test_renderer_failure_names_backend(monkeypatch):
    def broken(svg, scale, chrome_bin):
        raise RuntimeError("boom")

    monkeypatch.setattr(png, "render_with_resvg_py", broken)
    with pytest.raises(png.PngBackendError, match="resvg-py failed"):
        png.svg_to_png("<svg/>", 1)


def test_resvg_py_renders_filters():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30">'
        '<defs><filter id="ink"><feTurbulence baseFrequency="0.7" result="g"/>'
        '<feDisplacementMap in="SourceGraphic" in2="g" scale="2"/></filter></defs>'
        '<rect width="40" height="30" fill="#fff"/>'
        '<g filter="url(#ink)"><path d="M5,5 35,5 35,25Z" fill="#000"/></g></svg>'
    )
    data = png.svg_to_png(svg, 2)
    assert data.startswith(b"\x89PNG")
    width = int.from_bytes(data[16:20], "big")
    assert width == 80
