"""Chia cảnh và đo độ rung của B-roll (10 mẫu/giây)."""
import av, numpy as np

TRIM = 1.5   # giây bỏ ở đầu và cuối file: lúc bấm quay và ngắt quay

def shift(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Độ dịch toàn khung giữa hai ảnh (phase correlation)."""
    f = np.fft.rfft2(a - a.mean()) * np.conj(np.fft.rfft2(b - b.mean()))
    c = np.fft.irfft2(f / (np.abs(f) + 1e-6), s=a.shape)
    peak = np.array(np.unravel_index(np.argmax(c), c.shape))
    size = np.array(c.shape)
    return np.where(peak > size // 2, peak - size, peak).astype(float)

def detect(path: str, step: float = 0.1, cut: float = 28.0, images: bool = True) -> list[dict]:
    scenes, group, prev, last = [], [], None, np.zeros(2)
    with av.open(path) as box:
        origin = (box.start_time or 0) / av.time_base
        duration = (box.duration or 0) / av.time_base
        edge = TRIM if duration > 2 * TRIM + 2 else 0.0
        def close():
            if group and group[-1][0] - group[0][0] >= 1:
                scenes.append({"path": path, "start": group[0][0], "end": group[-1][0] + step,
                               "jitter": [(g[0], g[1]) for g in group],
                               "image": group[len(group) // 2][2]})
            group.clear()
        nxt = 0.0
        for f in box.decode(video=0):
            t = f.time - origin
            if t < nxt - 0.001:
                continue
            nxt += step
            small = f.reformat(160, 90, "gray").to_ndarray().astype(np.float32)
            jitter = 0.0
            if prev is not None:
                if np.abs(small - prev).mean() > cut and np.abs(small.mean() - prev.mean()) > cut / 2:
                    close(); last = np.zeros(2)
                else:
                    move = shift(prev, small)
                    jitter = float(np.linalg.norm(move - last))   # lia đều thì gần 0
                    last = move
            prev = small
            if edge <= t <= duration - edge + 0.001 or not duration:
                if 20 < small.mean() < 235:
                    picture = f.reformat(384, 384, "rgb24").to_ndarray() if images else None
                    group.append((t, jitter, picture))
        close()
    return scenes

def smoothest(scene: dict, seconds: float) -> tuple[float, float]:
    """(giây bắt đầu, độ rung trung bình) của đoạn mượt nhất dài `seconds`."""
    samples = scene.get("jitter") or []
    if not samples:
        return scene["start"], 0.0
    times = np.array([s[0] for s in samples]); values = np.array([s[1] for s in samples])
    best = (scene["start"], float("inf"))
    for t in times:
        if t + seconds > scene["end"] + 1e-6:
            break
        score = float(values[(times >= t) & (times < t + seconds)].mean())
        if score < best[1]:
            best = (float(t), score)
    return best if best[1] < float("inf") else (scene["start"], float(values.mean()))

def windows(path: str, seconds: float = 4.0) -> list[dict]:
    """Chia A-roll thành từng đoạn, lấy khung ở giữa đoạn để biết MC đang đứng ở đâu."""
    out = []
    with av.open(path) as box:
        origin = (box.start_time or 0) / av.time_base
        stream = box.streams.video[0]
        total = (box.duration or 0) / av.time_base
        for begin in np.arange(0, total - 1, seconds):
            middle = min(begin + seconds / 2, total - 0.5)
            box.seek(int((middle + origin) / stream.time_base), stream=stream)
            for f in box.decode(stream):
                if f.time - origin >= middle - 0.05:
                    out.append({"start": float(begin), "end": float(min(begin + seconds, total)),
                                "image": f.reformat(384, 384, "rgb24").to_ndarray()})
                    break
    return out
