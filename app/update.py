"""Cập nhật bản chạy từ mã nguồn bằng GitHub Releases (kho công khai)."""
import io, json, os, shlex, shutil, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path
from app.version import VERSION, REPO

ROOT = Path(__file__).resolve().parent.parent

def number(tag: str) -> tuple:
    return tuple(int(x) for x in tag.lstrip("v").split("."))

def check():
    """(tag, url zip, {tên file đính kèm: url}) nếu có bản mới hơn, ngược lại None."""
    url = f"https://api.github.com/repos/{REPO}/releases/latest"
    with urllib.request.urlopen(url, timeout=15) as r:
        d = json.load(r)
    assets = {a["name"]: a["browser_download_url"] for a in d.get("assets", [])}
    return (d["tag_name"], d["zipball_url"], assets) if number(d["tag_name"]) > number(VERSION) else None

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

def installer_name() -> str:
    return "B-Roll-Studio.dmg" if sys.platform == "darwin" else "B-Roll-Studio-Setup.exe"

def download(url: str, report=None) -> Path:
    target = Path(tempfile.mkdtemp()) / installer_name()
    with urllib.request.urlopen(url, timeout=60) as r, open(target, "wb") as f:
        total, done = int(r.headers.get("Content-Length") or 0), 0
        while chunk := r.read(1 << 20):
            f.write(chunk); done += len(chunk)
            if report and total:
                report(done / total)
    if total and done != total:
        raise RuntimeError("Tải chưa đủ, hãy thử lại")
    return target

def mac_script(dmg: Path, app: Path, pid: int) -> str:
    """Chờ app thoát, chép bản mới đè lên, mở lại. Lỗi thì giữ bản cũ."""
    q = shlex.quote
    mount, new, old = dmg.parent / "mnt", Path(str(app) + ".new"), Path(str(app) + ".old")
    return (f"while kill -0 {pid} 2>/dev/null; do sleep 1; done\n"
            f"hdiutil attach -nobrowse -mountpoint {q(str(mount))} {q(str(dmg))} && "
            f"ditto {q(str(mount / 'B-Roll-Studio.app'))} {q(str(new))} && "
            f"mv {q(str(app))} {q(str(old))} && mv {q(str(new))} {q(str(app))} && rm -rf {q(str(old))}\n"
            f"hdiutil detach {q(str(mount))}\n"
            f"open {q(str(app))}\n")

def launch_installer(path: Path) -> None:
    """Gọi xong thì app phải thoát ngay."""
    if sys.platform == "darwin":
        app = Path(sys.executable).resolve().parents[2]
        if str(app).startswith(("/Volumes/", "/private/var/")) or not os.access(app.parent, os.W_OK):
            raise RuntimeError("Hãy kéo app vào thư mục Applications rồi mở từ đó")
        subprocess.Popen(["/bin/bash", "-c", mac_script(path, app, os.getpid())], start_new_session=True)
    else:
        os.startfile(str(path), arguments="/SILENT /CLOSEAPPLICATIONS")
