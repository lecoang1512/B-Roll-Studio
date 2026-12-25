"""Nối nhiều A-roll thành một file, chép nguyên hình và tiếng (không nén lại)."""
import hashlib, os, tempfile
from pathlib import Path
from app.media.probe import probe
from app.render.ffmpeg import run_ffmpeg

CACHE = Path.home() / "BRollStudio" / "joined"

def join(paths: list[str], report=None) -> str:
    info = [probe(p) for p in paths]
    same = lambda m: (m["fps"], m["width"], m["height"], m["codecs"], m["channels"])
    for p, m in zip(paths, info):
        if same(m) != same(info[0]):
            raise ValueError(f"{Path(p).name} khác thông số với video đầu (độ phân giải, fps hoặc tiếng). "
                             "Các A-roll cần quay cùng một máy, cùng thiết lập.")
    files = [Path(p).resolve() for p in paths]
    key = hashlib.sha1("|".join(f"{f}{f.stat().st_size}{f.stat().st_mtime_ns}" for f in files).encode()).hexdigest()[:8]
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{files[0].stem} +{len(files) - 1}_{key}.mov"
    if out.exists():
        return str(out)
    part = CACHE / f"{key}.part.mov"
    with tempfile.TemporaryDirectory() as tmp:
        listing = Path(tmp) / "list.txt"
        listing.write_text("".join("file '{}'\n".format(f.as_posix().replace("'", "'\\''")) for f in files),
                           encoding="utf-8")
        run_ffmpeg(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-map", "0:v:0", "-map", "0:a?", "-c", "copy", str(part)],
                   float(sum(m["duration"] for m in info)), report)
    os.replace(part, out)
    return str(out)
