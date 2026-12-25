import subprocess, tempfile
from app.core.timeline import Timeline, SAMPLE_RATE
from app.media.probe import probe

ASPECTS = {"Gốc": None, "Ngang 16:9": 16/9, "Dọc 9:16": 9/16, "1:1": 1.0, "4:3": 4/3, "21:9": 21/9}
HEIGHTS = {"Gốc": 0, "480p": 480, "720p": 720, "1080p": 1080, "4K": 2160}

def frame_size(t: Timeline, aspect: str, res: str):
    """(rộng cắt, cao cắt, rộng xuất, cao xuất). Độ phân giải tính theo cạnh ngắn."""
    r = ASPECTS[aspect] or t.width / t.height
    cw, ch = min(t.width, round(t.height * r)) // 2 * 2, min(t.height, round(t.width / r)) // 2 * 2
    short = HEIGHTS[res] or min(cw, ch)
    w, h = (short * r, short) if r >= 1 else (short, short / r)
    return cw, ch, round(w / 2) * 2, round(h / 2) * 2

def build_command(t: Timeline, out: str, crf: int = 16, preset: str = "slow", aspect: str = "Gốc",
                  res: str = "Gốc", mbps: float = 0, mode: str = "av", position: float = 0.5) -> list[str]:
    fps = f"{t.fps.numerator}/{t.fps.denominator}"
    size = f"{t.width}:{t.height}"
    cmd, graph = ["ffmpeg", "-y", "-v", "error", "-i", t.a_roll], []

    def pieces(label, out_label, split, trim, pts, concat):
        n = len(t.cuts)
        graph.append(f"{label}{split}={n}" + "".join(f"[{out_label}s{i}]" for i in range(n)))
        for i, (source, length) in enumerate(t.cuts):
            graph.append(f"[{out_label}s{i}]{trim(source, length)},{pts}[{out_label}p{i}]")
        graph.append("".join(f"[{out_label}p{i}]" for i in range(n)) + f"concat=n={n}:{concat}[{out_label}]")

    maps = []
    if mode != "audio":
        base = f"[0:v]fps={fps}:start_time=0,scale={size},setsar=1,tpad=stop_mode=clone:stop_duration=2"
        if t.cuts:
            graph.append(base + "[raw]")
            pieces("[raw]", "v0", "split", lambda s, n: f"trim=start_frame={s}:end_frame={s+n}",
                   "setpts=PTS-STARTPTS", "v=1:a=0")
        else:
            graph.append(base + f",trim=end_frame={t.length}[v0]")
        for i, c in enumerate(t.broll, 1):
            cmd += ["-i", c.path]
            graph.append(
                f"[{i}:v]fps={fps}:start_time=0,trim=start_frame={c.source_in}:"
                f"end_frame={c.source_in + c.length},settb={t.fps.denominator}/{t.fps.numerator},"
                f"setpts=N+{c.start},scale={size}:force_original_aspect_ratio=increase,"
                f"crop={size},setsar=1"
                + (f",format=yuv420p,lutyuv=y='clip(pow(val/255,{1 / c.gamma:.5f})*255,0,255)'" if c.gamma != 1 else "")
                + f"[b{i}]")
            a, b = t.seconds(c.start) - t.seconds(1) / 2, t.seconds(c.end) - t.seconds(1) / 2
            graph.append(f"[v{i-1}][b{i}]overlay=eof_action=pass:enable='between(t,{float(a):.6f},{float(b):.6f})'[v{i}]")
        cw, ch, w, h = frame_size(t, aspect, res)
        x = int((t.width - cw) * position) // 2 * 2
        graph.append(f"[v{len(t.broll)}]crop={cw}:{ch}:{x}:{(t.height - ch) // 2},scale={w}:{h},setsar=1[vout]")
        quality = ["-b:v", f"{mbps}M", "-maxrate", f"{mbps}M", "-bufsize", f"{mbps*2}M"] if mbps else ["-crf", str(crf)]
        maps += ["-map", "[vout]", "-c:v", "libx264", *quality, "-preset", preset,
                 "-pix_fmt", "yuv420p", "-movflags", "+faststart"]

    codecs = probe(t.a_roll)["codecs"] if mode != "video" else []
    if mode == "audio" and not codecs:
        raise ValueError("A-roll không có tiếng")
    tracks = []
    if codecs and t.cuts:
        for k in range(len(codecs)):
            graph.append(f"[0:a:{k}]aresample={SAMPLE_RATE}:async=1:first_pts=0,apad[r{k}]")
            pieces(f"[r{k}]", f"a{k}", "asplit",
                   lambda s, n: f"atrim=start_sample={t.samples(s)}:end_sample={t.samples(s) + t.samples(n)}",
                   "asetpts=PTS-STARTPTS", "v=0:a=1")
            tracks.append(f"[a{k}]")
    if mode == "audio":
        tracks = tracks or [f"[0:a:{k}]" for k in range(len(codecs))]
        graph.append("".join(tracks) + (f"amix=inputs={len(tracks)}:normalize=0," if len(tracks) > 1 else "")
                     + f"apad,atrim=end_sample={t.samples(t.length)}[wav]")
        maps += ["-map", "[wav]", "-c:a", "pcm_s16le", "-ar", str(SAMPLE_RATE)]
    elif tracks:     # đã cắt thì phải mã hoá lại tiếng
        for label in tracks:
            maps += ["-map", label]
        maps += ["-c:a", "alac"]
    elif codecs:     # chưa cắt: giữ nguyên tiếng gốc
        keep = all(c in ("aac", "mp3", "ac3", "alac") for c in codecs)
        maps += ["-map", "0:a", "-c:a", "copy" if keep else "alac"]
    return cmd + ["-filter_complex", ";".join(graph)] + maps + [out]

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
