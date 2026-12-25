"""Cập nhật bản chạy từ mã nguồn bằng GitHub Releases (kho công khai)."""
import io, json, shutil, tempfile, urllib.request, zipfile
from pathlib import Path
from app.version import VERSION, REPO

ROOT = Path(__file__).resolve().parent.parent

def number(tag: str) -> tuple:
    return tuple(int(x) for x in tag.lstrip("v").split("."))

def check():
    """(tag, url zip) nếu có bản mới hơn, ngược lại None."""
    url = f"https://api.github.com/repos/{REPO}/releases/latest"
    with urllib.request.urlopen(url, timeout=15) as r:
        d = json.load(r)
    return (d["tag_name"], d["zipball_url"]) if number(d["tag_name"]) > number(VERSION) else None

def apply(data: bytes, root: Path = ROOT) -> None:
    if (root / ".git").exists():
        raise RuntimeError("Đây là thư mục git, hãy cập nhật bằng Pull")
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(io.BytesIO(data)).extractall(tmp)
        source = next(Path(tmp).iterdir())
        if not (source / "main.py").is_file():
            raise RuntimeError("Gói cập nhật không hợp lệ")
        shutil.copytree(source, root, dirs_exist_ok=True)

def install(zip_url: str) -> None:
    with urllib.request.urlopen(zip_url, timeout=120) as r:
        apply(r.read())
