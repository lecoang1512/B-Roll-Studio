"""Chống rung 2 lượt bằng vid.stab: phân tích chuyển động rồi làm mượt đường máy."""
import hashlib, os, subprocess, tempfile
from pathlib import Path
from app.media.probe import probe
from app.render.ffmpeg import run_ffmpeg

CACHE = Path.home() / "BRollStudio" / "stabilized"

def available() -> bool:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, encoding="utf-8")
    return "vidstabtransform" in r.stdout

def stabilize(path: str, report=None) -> str:
    src = Path(path).resolve()
    st = src.stat()
    key = hashlib.sha1(f"{src}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:12]
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{src.stem}_{key}.mp4"
    if out.exists():
        return str(out)
    part = CACHE / f"{key}.part.mp4"
    with tempfile.TemporaryDirectory() as tmp:   # đường dẫn tương đối, tránh lỗi ổ C:
        seconds = float(probe(str(src))["duration"])
        for step, args in enumerate((["-vf", "vidstabdetect=shakiness=7:accuracy=15:result=t.trf", "-f", "null", "-"],
                     ["-vf", "vidstabtransform=input=t.trf:smoothing=30:optzoom=1:interpol=bicubic,"
                             "unsharp=5:5:0.6:3:3:0.3", "-an", "-c:v", "libx264", "-crf", "12",
                      "-pix_fmt", "yuv420p", str(part)])):
            run_ffmpeg(["ffmpeg", "-y", "-v", "error", "-i", str(src), *args], seconds,
                       report and (lambda f, s=step: report((s + f) / 2)), cwd=tmp)
    os.replace(part, out)
    return str(out)
