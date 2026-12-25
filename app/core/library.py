"""Kho dự án tự lưu, mỗi lần mở video mới là một dự án riêng."""
import json, time
from pathlib import Path
from app.media import stabilize, join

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

def delete(path: str) -> None:
    """Xoá dự án và bản chống rung không dự án nào khác dùng. Video gốc giữ nguyên."""
    mine = used(Path(path))
    Path(path).unlink(missing_ok=True)
    others = set().union(*(used(p) for p in entries()))
    for f in mine - others:
        if f.parent in (stabilize.CACHE, join.CACHE):
            f.unlink(missing_ok=True)
