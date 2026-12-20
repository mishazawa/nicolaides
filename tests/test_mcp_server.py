import asyncio

from mcp import Client
from mcp.server.mcpserver import Image

from nicolaides import mcp_server


def test_list_and_get_style():
    assert "brush-manga" in mcp_server.list_styles()
    assert "[texture]" in mcp_server.get_style("brush-manga")
    assert 'did you mean "blind-contour"' in mcp_server.get_style("blind-contur")


def test_scene_format():
    assert "# Scene format" in mcp_server.scene_format()


def test_render_scene_returns_image_and_report(small_scene_text, fake_png):
    image, report = mcp_server.render_scene(small_scene_text, seed=4.0)
    assert isinstance(image, Image)
    assert "style brush-manga, seed 4" in report
    assert "cat (drawing):" in report


def test_render_scene_saves(tmp_path, small_scene_text, fake_png):
    _, report = mcp_server.render_scene(small_scene_text, save_to=str(tmp_path / "a.png"))
    assert (tmp_path / "a.png").exists() and (tmp_path / "a.svg").exists()
    assert "saved:" in report


def test_render_scene_errors_are_text(small_scene_text, fake_png):
    [text] = mcp_server.render_scene(small_scene_text.replace("routes", "rotues"))
    assert text.startswith("Error:") and "did you mean" in text
    [text] = mcp_server.render_scene(small_scene_text, overrides={"line.blind.drfit": 1})
    assert text.startswith("Error:") and "drift" in text
    [text] = mcp_server.render_scene("not = [toml")
    assert text.startswith("Error:")


def test_in_process_client(small_scene_text):
    async def session():
        async with Client(mcp_server.build_server()) as client:
            tools = await client.list_tools()
            names = sorted(t.name for t in tools.tools)
            result = await client.call_tool("render_scene", {"scene_toml": small_scene_text})
            return names, result

    names, result = asyncio.run(session())
    assert names == ["get_style", "list_styles", "render_scene", "scene_format"]
    kinds = [c.type for c in result.content]
    assert kinds == ["image", "text"]
    assert result.content[0].mime_type == "image/png"
