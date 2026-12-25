import io, zipfile
from app import update

def test_apply_and_version(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("repo-abc/main.py", "new")
    (tmp_path / "keep.brs").write_text("x")
    update.apply(buf.getvalue(), tmp_path)
    assert (tmp_path / "main.py").read_text() == "new" and (tmp_path / "keep.brs").exists()
    assert update.number("v0.10.0") > update.number("0.9.9")
