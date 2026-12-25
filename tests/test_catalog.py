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
