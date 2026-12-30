"""Kho dự án tự lưu, mỗi lần mở video mới là một dự án riêng."""
import hashlib, json, subprocess, time
from pathlib import Path
from app.media import join

ROOT = Path.home() / "BRollStudio" / "projects"

def new_path(a_roll: str) -> str:
    ROOT.mkdir(parents=True, exist_ok=True)
    name = f"{Path(a_roll).stem} {time.strftime('%d-%m-%Y %Hh%M')}"
    path, n = ROOT / f"{name}.brs", 2
    while path.exists():
        path, n = ROOT / f"{name} ({n}).brs", n + 1
    return str(path)

def entries() -> list[Path]:
    return sorted(ROOT.glob("*.brs"), key=lambda p: p.stat().st_mtime, reverse=True)

def used(path: Path) -> set[Path]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {Path(c["path"]) for c in data["broll"]} | {Path(data.get("a_roll", ""))}
    except (OSError, ValueError, KeyError):
        return set()

def rename(path: str, name: str) -> str:
    name = "".join(c for c in name if c not in '\\/:*?"<>|').strip(" .")
    if not name:
        raise ValueError("Tên không hợp lệ")
    target = Path(path).with_name(name + ".brs")
    if target != Path(path) and target.exists():
        raise ValueError("Đã có dự án tên này")
    Path(path).rename(target)
    return str(target)

def video_thumbnail(video) -> str:
    try:
        out = ROOT.parent / "thumbs" / (hashlib.sha1(str(video).encode()).hexdigest()[:12] + ".jpg")
        if not out.exists():
            out.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", str(video), "-frames:v", "1",
                            "-vf", "scale=192:-2", str(out)], capture_output=True, timeout=20)
        return str(out)
    except Exception:
        return ""

def thumbnail(path: Path) -> str:
    try:
        return video_thumbnail(json.loads(Path(path).read_text(encoding="utf-8"))["a_roll"])
    except Exception:
        return ""

def delete(path: str) -> None:
    """Xoá dự án và bản chống rung không dự án nào khác dùng. Video gốc giữ nguyên."""
    mine = used(Path(path))
    Path(path).unlink(missing_ok=True)
    others = set().union(*(used(p) for p in entries()))
    for f in mine - others:
        if f.parent == join.CACHE:
            f.unlink(missing_ok=True)
