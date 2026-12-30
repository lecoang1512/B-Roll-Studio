import subprocess
import numpy as np
from app.ai import catalog

class Fake:
    def images(self, x): return np.zeros((len(x), 64))
    def texts(self, s): return np.zeros((len(s), 64))

def test_scan_includes_subfolders_and_remembers(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "STORE", tmp_path / "rooms.json")
    (tmp_path / "br" / "bep").mkdir(parents=True)
    for name, extra in (("br/bep/a.mp4", "color=gray:d=8"), ("br/toi.mp4", "color=black:d=2")):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", extra + ":s=64x64", str(tmp_path / name)],
                       check=True)
    found, bad = catalog.scan([str(tmp_path / "br")], "", lambda *x: None, Fake())
    by_name = {s["path"].split("br")[-1].replace("\\", "/"): s for s in found}
    assert set(by_name) == {"/bep/a.mp4", "/toi.mp4"} and not bad
    assert by_name["/bep/a.mp4"]["room"] == "Phòng bếp" and by_name["/toi.mp4"]["room"] is None
    catalog.save({catalog.key(by_name["/toi.mp4"]): "Phòng thờ"})
    again, _ = catalog.scan([str(tmp_path / "br")], "", lambda *x: None, Fake())
    assert sorted(s["room"] for s in again) == ["Phòng bếp", "Phòng thờ"]

def test_bedrooms_numbered_and_matched():
    from fractions import Fraction
    from app.ai import planner, rooms
    from app.core.timeline import Timeline
    v = np.eye(3)
    found = [{"path": f"b{i}", "start": 0.0, "end": 10.0, "room": "Phòng ngủ", "group": None, "vector": v[k]}
             for i, k in enumerate((0, 1, 0))]
    catalog.number_bedrooms(found)
    assert [s["group"] for s in found] == [1, 2, 1]
    t = Timeline("a", Fraction(30), 600, 64, 64)
    items = planner.plan_rooms(t, [{"start": 4.0, "end": 12.0}], ["Phòng ngủ"], found, ["Phòng ngủ"] * 3,
                               np.array([[0.1, 0.9, 0.2]]), 0.5)
    assert {c.path for c, _, _ in items} == {"b1"}
    assert rooms.bedroom_number("/x/phong ngu 2/C1.mp4") == 2 and rooms.bedroom_number("/x/ngu/C0012.mp4") is None
