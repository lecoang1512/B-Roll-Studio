import json, os
from dataclasses import asdict
from fractions import Fraction
from app.core.timeline import Timeline, Clip

def save(t: Timeline, path: str) -> None:
    data = {"version": 1, "a_roll": t.a_roll, "fps": str(t.fps), "length": t.length,
            "width": t.width, "height": t.height, "broll": [asdict(c) for c in t.broll], "cuts": t.cuts, "folders": t.folders}
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)

def load(path: str) -> Timeline:
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if d.get("version") != 1:
        raise ValueError("Phiên bản dự án không hỗ trợ")
    missing = [p for p in [d["a_roll"], *(c["path"] for c in d["broll"])] if not os.path.isfile(p)]
    if missing:
        raise FileNotFoundError("Không tìm thấy:\n" + "\n".join(missing))
    t = Timeline(d["a_roll"], Fraction(d["fps"]), d["length"], d["width"], d["height"])
    t.cuts = [tuple(x) for x in d.get("cuts", [])]
    t.folders = d.get("folders", [])
    for c in d["broll"]:
        # dự án cũ có chống rung/chỉnh màu: dùng lại video gốc
        t.add(Clip(c.get("original") or c["path"], c["start"], c["length"], c["source_in"]))
    return t
