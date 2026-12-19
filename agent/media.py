"""Creative inspection: ad copy, still images, and frames pulled from videos at given times."""
from __future__ import annotations
import hashlib, shutil, subprocess
from pathlib import Path
from . import data

FRAME_DIR = Path(__file__).resolve().parents[1] / ".frames"


def _ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def video_duration_ms(path: Path) -> int | None:
    try:
        import cv2
        cap = cv2.VideoCapture(str(path))
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT); fps = cap.get(cv2.CAP_PROP_FPS)
        cap.release()
        return int(1000 * n / fps) if fps else None
    except Exception:
        return None


def frame_at(path: Path, ms: int) -> Path | None:
    ff = _ffmpeg()
    if not ff:
        return None
    FRAME_DIR.mkdir(parents=True, exist_ok=True)
    out = FRAME_DIR / f"{hashlib.md5(str(path).encode()).hexdigest()[:10]}_{ms}.jpg"
    if not out.exists():
        subprocess.run([ff, "-loglevel", "error", "-y", "-ss", f"{ms / 1000:.3f}", "-i", str(path),
                        "-frames:v", "1", "-vf", "scale=512:-2", "-q:v", "4", str(out)], check=False)
    return out if out.exists() else None


def creative_views(ad: dict, times_ms: list[int] | None = None) -> tuple[dict, list[Path]]:
    """Returns a text description of the creative plus image files the VLM can look at."""
    p = data.media_path(ad.get("media_path") or "")
    info = {"ad_id": ad["ad_id"], "copy": ad.get("ad_copy"), "cta": ad.get("cta"),
            "media_path": ad.get("media_path") or None, "media_type": None}
    imgs: list[Path] = []
    if p is None:
        info["media_type"] = "text only"
        return info, imgs
    if p.suffix.lower() in (".jpg", ".jpeg", ".png"):
        info["media_type"] = "image"
        imgs.append(p)
    elif p.suffix.lower() in (".mp4", ".mov", ".webm"):
        info["media_type"] = "video"
        dur = video_duration_ms(p)
        info["duration_ms"] = dur
        ts = sorted(set(times_ms or [0, 3000]))
        if dur:
            ts = [t for t in ts if t < dur] or [0]
        info["frames_ms"] = ts[:4]
        for t in ts[:4]:
            f = frame_at(p, t)
            if f:
                imgs.append(f)
    return info, imgs
