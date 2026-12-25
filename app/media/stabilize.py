"""Chống rung 2 lượt bằng vid.stab: phân tích chuyển động rồi làm mượt đường máy."""
import hashlib, os, subprocess, tempfile
from pathlib import Path
from app.media.probe import probe
from app.render.ffmpeg import run_ffmpeg

CACHE = Path.home() / "BRollStudio" / "stabilized"

# cảnh đi vòng/lia cần mức nhẹ: ít ép đường máy nên ít bóp méo (maxangle: radian, maxshift: điểm ảnh)
LEVELS = {"Nhẹ (đi vòng, lia)": "smoothing=8:maxangle=0.008:maxshift=30",
          "Vừa": "smoothing=15:maxangle=0.03:maxshift=80",
          "Mạnh (đi thẳng, đứng yên)": "smoothing=30"}

def available() -> bool:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, encoding="utf-8")
    return "vidstabtransform" in r.stdout

def stabilize(path: str, report=None, level: str = "Vừa") -> str:
    src = Path(path).resolve()
    st = src.stat()
    key = hashlib.sha1(f"{src}|{st.st_size}|{st.st_mtime_ns}|{LEVELS[level]}".encode()).hexdigest()[:12]
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{src.stem}_{key}.mp4"
    if out.exists():
        return str(out)
    part = CACHE / f"{key}.part.mp4"
    with tempfile.TemporaryDirectory() as tmp:   # đường dẫn tương đối, tránh lỗi ổ C:
        seconds = float(probe(str(src))["duration"])
        for step, args in enumerate((["-vf", "vidstabdetect=shakiness=7:accuracy=15:result=t.trf", "-f", "null", "-"],
                     ["-vf", f"vidstabtransform=input=t.trf:{LEVELS[level]}:optzoom=1:interpol=bicubic,"
                             "unsharp=5:5:0.6:3:3:0.3", "-an", "-c:v", "libx264", "-crf", "12",
                      "-pix_fmt", "yuv420p", str(part)])):
            run_ffmpeg(["ffmpeg", "-y", "-v", "error", "-i", str(src), *args], seconds,
                       report and (lambda f, s=step: report((s + f) / 2)), cwd=tmp)
    os.replace(part, out)
    return str(out)
