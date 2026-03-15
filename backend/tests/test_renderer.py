import asyncio
import os
import pytest

from services.renderer import render_manim_code


@pytest.mark.asyncio
async def test_render_creates_video_file(tmp_path):
    """Integration test — requires manim installed."""
    code = """
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        circle = Circle()
        self.play(Create(circle))
"""
    video_dir = tmp_path / "videos"
    code_dir = tmp_path / "codes"
    video_dir.mkdir()
    code_dir.mkdir()

    result = await render_manim_code(
        code=code,
        job_id="test-123",
        code_dir=str(code_dir),
        video_dir=str(video_dir),
        quality="l",  # low quality for fast test
    )

    assert result["success"] is True
    assert os.path.exists(result["video_path"])
    assert result["video_path"].endswith(".mp4")


@pytest.mark.asyncio
async def test_render_returns_error_on_bad_code(tmp_path):
    code = """
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        self.play(Create(NonExistentThing()))
"""
    video_dir = tmp_path / "videos"
    code_dir = tmp_path / "codes"
    video_dir.mkdir()
    code_dir.mkdir()

    result = await render_manim_code(
        code=code,
        job_id="test-bad",
        code_dir=str(code_dir),
        video_dir=str(video_dir),
        quality="l",
    )

    assert result["success"] is False
    assert result["error"] is not None
