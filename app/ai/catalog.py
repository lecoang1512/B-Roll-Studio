"""Kho B-roll theo phòng: quét hết file (cả thư mục con), nhớ phòng anh đã sửa."""
import json
from pathlib import Path
from app.ai import models, rooms, scenes
from app.media.probe import probe

VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".mts", ".m2ts", ".mxf"}
STORE = Path.home() / "BRollStudio" / "rooms.json"
_cache: dict = {}
last: list = []      # kết quả quét gần nhất, cho bảng B-roll
BED = "Phòng ngủ"

def files(folders, exclude="") -> list[str]:
    found = (p for d in folders for p in sorted(Path(d).rglob("*")))
    return list(dict.fromkeys(str(p) for p in found
                              if p.suffix.lower() in VIDEO and p.is_file() and str(p) != exclude))

def key(s: dict) -> str:
    return f"{s['path']}|{Path(s['path']).stat().st_size}|{s['start']:.1f}"

def saved() -> dict:
    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def save(labels: dict) -> None:
    STORE.parent.mkdir(exist_ok=True)
    STORE.write_text(json.dumps({**saved(), **labels}, ensure_ascii=False), encoding="utf-8")

def cut(path: str) -> list[dict]:
    """Các cảnh của một file; file tối hoặc quá ngắn vẫn giữ lại thành một cảnh."""
    stamp = (path, Path(path).stat().st_mtime_ns)
    if stamp not in _cache:
        _cache[stamp] = scenes.detect(path) or [
            {**w, "path": path, "end": float(probe(path)["duration"])} for w in scenes.windows(path, 1e9)]
    return _cache[stamp]

def number_bedrooms(found, same: float = 0.85) -> None:
    """Các cảnh phòng ngủ trông khác nhau được đánh số 1, 2, 3."""
    beds = [s for s in found if s["room"] == BED]
    reps = {}
    for s in beds:
        if s["group"]:
            reps.setdefault(s["group"], s["vector"])
    for s in beds:
        if s["group"]:
            continue
        best = max(reps, key=lambda g: float(s["vector"] @ reps[g]), default=None)
        if best is None or float(s["vector"] @ reps[best]) < same:
            best = max(reps, default=0) + 1
            reps[best] = s["vector"]
        s["group"] = best
    if len(reps) < 2:
        for s in beds:
            s["group"] = None

def scan(folders, exclude, report, ai=None):
    """(danh sách cảnh có 'room' và 'image', lỗi từng file)."""
    paths, found, bad = files(folders, exclude), [], []
    for n, path in enumerate(paths):
        report(f"Đang quét B-roll {n + 1}/{len(paths)}", n / len(paths) * 0.8)
        try:
            found += [dict(s) for s in cut(path)]
        except Exception:
            bad.append(path)
    if not found:
        raise ValueError("Không đọc được cảnh B-roll nào trong các thư mục đã chọn")
    report("Đang nhận dạng phòng...", 0.85)
    ai = ai or models.Embedder()
    vectors = ai.images([s["image"] for s in found])
    guess = rooms.classify(vectors, ai.texts([p[1] for p in rooms.PROMPTS]))
    memory = saved()
    for s, vector, room in zip(found, vectors, guess):
        k = key(s)
        s["vector"] = vector
        name = (memory[k] or None) if k in memory else rooms.hint(s["path"]) or room
        s["group"] = None
        if name and name.startswith(BED + " "):
            name, s["group"] = BED, int(name.rsplit(" ", 1)[1])
        elif k not in memory and name == BED:
            s["group"] = rooms.bedroom_number(s["path"])
        s["room"] = name
    number_bedrooms(found)
    last[:] = found
    return found, bad
