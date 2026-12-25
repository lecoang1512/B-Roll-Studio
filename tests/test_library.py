import json
from app.core import library
from app.media import stabilize

def test_delete_keeps_shared_and_source(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "ROOT", tmp_path / "p"); monkeypatch.setattr(stabilize, "CACHE", tmp_path / "c")
    (tmp_path / "c").mkdir()
    own, shared, source = tmp_path / "c" / "own.mp4", tmp_path / "c" / "shared.mp4", tmp_path / "goc.mp4"
    for f in (own, shared, source):
        f.write_text("x")
    def make(files):
        path = library.new_path("a.mp4")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"broll": [{"path": str(x)} for x in files]}, f)
        return path
    first, second = make([own, shared, source]), make([shared])
    assert first != second and len(library.entries()) == 2
    library.delete(first)
    assert not own.exists() and shared.exists() and source.exists() and len(library.entries()) == 1
