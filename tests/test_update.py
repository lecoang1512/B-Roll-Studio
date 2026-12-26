import io, sys, zipfile
from app import update

def test_apply_and_version(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("repo-abc/main.py", "new")
    (tmp_path / "keep.brs").write_text("x")
    update.apply(buf.getvalue(), tmp_path)
    assert (tmp_path / "main.py").read_text() == "new" and (tmp_path / "keep.brs").exists()
    assert update.number("v0.10.0") > update.number("0.9.9")

def test_mac_update_script_replaces_app_and_quotes_paths(tmp_path):
    import subprocess
    script = update.mac_script(tmp_path / "a b.dmg", tmp_path / "My Apps" / "B-Roll-Studio.app", 999999)
    assert "'" in script and "ditto" in script and script.rstrip().endswith("B-Roll-Studio.app'")
    import shutil
    if sys.platform != "win32" and shutil.which("bash"):   # bash trên Windows là WSL
        subprocess.run(["bash", "-n", "-c", script], check=True)

def test_download_checks_size(tmp_path):
    src = tmp_path / "s.bin"; src.write_bytes(b"x" * 3_000_000)
    got = []
    assert update.download(src.as_uri(), got.append).read_bytes() == src.read_bytes() and got[-1] == 1
