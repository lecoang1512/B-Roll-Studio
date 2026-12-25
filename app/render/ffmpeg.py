import subprocess, tempfile
from app.core.timeline import Timeline
from app.media.probe import probe

def build_command(t: Timeline, out: str, crf: int = 16, preset: str = "slow") -> list[str]:
    fps = f"{t.fps.numerator}/{t.fps.denominator}"
    size = f"{t.width}:{t.height}"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", t.a_roll]
    graph = [f"[0:v]fps={fps}:start_time=0,scale={size},setsar=1,"
             f"tpad=stop_mode=clone:stop_duration=2,trim=end_frame={t.length}[v0]"]
    for i, c in enumerate(t.broll, 1):
        cmd += ["-i", c.path]
        graph.append(
            f"[{i}:v]fps={fps}:start_time=0,trim=start_frame={c.source_in}:"
            f"end_frame={c.source_in + c.length},settb={t.fps.denominator}/{t.fps.numerator},"
            f"setpts=N+{c.start},scale={size}:force_original_aspect_ratio=increase,"
            f"crop={size},setsar=1[b{i}]")
        graph.append(f"[v{i-1}][b{i}]overlay=eof_action=pass:"
                     f"enable='between(t,{float(t.seconds(c.start) - t.seconds(1) / 2):.6f},"
                     f"{float(t.seconds(c.end) - t.seconds(1) / 2):.6f})'[v{i}]")
    maps = ["-map", f"[v{len(t.broll)}]"]
    codecs = probe(t.a_roll)["codecs"]
    if codecs:   # giữ mọi đường tiếng gốc của A-roll
        keep = all(c in ("aac", "mp3", "ac3", "alac") for c in codecs)
        maps += ["-map", "0:a", "-c:a", "copy" if keep else "alac"]   # alac: nén không mất dữ liệu
    return cmd + ["-filter_complex", ";".join(graph)] + maps + [
        "-c:v", "libx264", "-crf", str(crf), "-preset", preset,
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]

def run_ffmpeg(cmd: list[str], seconds: float, report=None, cwd=None) -> None:
    """Chạy ffmpeg và báo tỉ lệ đã xong (0..1)."""
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as err:
        p = subprocess.Popen([cmd[0], "-progress", "pipe:1", "-nostats", *cmd[1:]], cwd=cwd,
                             stdout=subprocess.PIPE, stderr=err, encoding="utf-8")
        for line in p.stdout:
            key, _, value = line.strip().partition("=")
            if report and key == "out_time_us" and value.isdigit() and seconds:
                report(min(int(value) / 1e6 / seconds, 1.0))
        if p.wait():
            err.seek(0)
            raise RuntimeError(err.read()[-2000:])

def render(t: Timeline, out: str, report=None, **kw) -> None:
    run_ffmpeg(build_command(t, out, **kw), float(t.seconds(t.length)), report)
