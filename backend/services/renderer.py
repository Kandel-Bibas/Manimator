import asyncio
import os
import sys
import shutil
import glob


def _find_manim_binary() -> str:
    """Locate the manim CLI binary, preferring the one in the current venv."""
    venv_bin = os.path.dirname(sys.executable)
    venv_manim = os.path.join(venv_bin, "manim")
    if os.path.isfile(venv_manim):
        return venv_manim
    # Fall back to PATH lookup
    found = shutil.which("manim")
    if found:
        return found
    return "manim"


async def render_manim_code(
    code: str,
    job_id: str,
    code_dir: str = "storage/codes",
    video_dir: str = "storage/videos",
    quality: str = "m",
    on_process_started=None,
) -> dict:
    """Render Manim code to video asynchronously.

    Args:
        on_process_started: Optional callback(process) called after subprocess is created,
            before awaiting completion. Used to register the process for cancellation.

    Returns dict with keys: success, video_path (if success), error (if failure), stderr.
    """
    os.makedirs(code_dir, exist_ok=True)
    os.makedirs(video_dir, exist_ok=True)

    scene_file = os.path.join(code_dir, f"scene_{job_id}.py")
    with open(scene_file, "w") as f:
        f.write(code)

    manim_bin = _find_manim_binary()
    process = await asyncio.create_subprocess_exec(
        manim_bin, scene_file, "GeneratedScene", f"-q{quality}",
        "--disable_caching",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    # Register process for cancellation before awaiting
    if on_process_started:
        on_process_started(process)

    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        _safe_remove(scene_file)
        return {
            "success": False,
            "video_path": None,
            "error": stderr.decode().strip(),
            "stderr": stderr.decode().strip(),
        }

    # Find the rendered video in manim's output tree
    scene_name = os.path.splitext(os.path.basename(scene_file))[0]
    quality_map = {"l": "480p15", "m": "720p30", "h": "1080p60"}
    quality_dir = quality_map.get(quality, "720p30")

    pattern = os.path.join("media", "videos", scene_name, quality_dir, "*.mp4")
    mp4_files = glob.glob(pattern)

    if not mp4_files:
        _safe_remove(scene_file)
        return {
            "success": False,
            "video_path": None,
            "error": "Render completed but no video file found.",
            "stderr": stderr.decode().strip(),
        }

    # Move video to deterministic output path
    output_path = os.path.join(video_dir, f"{job_id}.mp4")
    shutil.move(mp4_files[0], output_path)

    # Clean up intermediates
    _safe_remove(scene_file)
    media_scene_dir = os.path.join("media", "videos", scene_name)
    if os.path.isdir(media_scene_dir):
        shutil.rmtree(media_scene_dir, ignore_errors=True)

    return {
        "success": True,
        "video_path": output_path,
        "error": None,
        "stderr": stderr.decode().strip(),
    }


async def cancel_render(process: asyncio.subprocess.Process):
    """Kill a running Manim subprocess."""
    try:
        process.kill()
        await process.wait()
    except ProcessLookupError:
        pass


def _safe_remove(path: str):
    try:
        os.remove(path)
    except OSError:
        pass
