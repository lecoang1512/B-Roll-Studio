"""Cân sáng B-roll bằng gamma trên kênh sáng (Y); preview và xuất dùng cùng công thức."""
import math
import av, numpy as np
from app.preview.reader import FrameReader

def apply(frame, gamma: float, du: int = 0, dv: int = 0):
    a = frame.to_ndarray(format="yuv420p").copy()
    flat, n = a.reshape(-1), frame.width * frame.height
    levels = np.arange(256)
    flat[:n] = np.clip((levels / 255) ** (1 / gamma) * 255, 0, 255).astype(np.uint8)[flat[:n]]
    for start, shift in ((n, du), (n + n // 4, dv)):
        part = slice(start, start + n // 4)
        flat[part] = np.clip(levels + shift, 0, 255).astype(np.uint8)[flat[part]]
    return av.VideoFrame.from_ndarray(a, format="yuv420p")

def changed(c) -> bool:
    return c.gamma != 1 or c.du != 0 or c.dv != 0

def filters(c) -> str:
    """Bộ lọc FFmpeg cùng công thức với apply()."""
    return (f"format=yuv420p,lutyuv=y='clip(pow(val/255,{1 / c.gamma:.5f})*255,0,255)'"
            f":u='clip(val+({c.du}),0,255)':v='clip(val+({c.dv}),0,255)'")

def neutral_chroma(path: str, fps, frames) -> np.ndarray:
    """Màu (U,V) trung bình của các điểm gần trắng/xám: tường, trần cho biết ám màu."""
    reader, found = FrameReader(path, fps), []
    for k in frames:
        flat = reader.get(k).reformat(64, 36, "yuv420p").to_ndarray().reshape(-1).astype(float)
        y = flat[:2304].reshape(36, 64)[::2, ::2].ravel()
        uv = np.stack([flat[2304:2880], flat[2880:]], 1)
        near = (y > 80) & (y < 235) & (np.abs(uv - 128) < 30).all(1)
        found.append(uv[near] if near.sum() > 20 else uv)
    reader.box.close()
    return np.concatenate(found).mean(0)

def auto_white(t, clip) -> tuple[int, int]:
    """Độ dịch (du, dv) để mảng trắng của B-roll giống A-roll cùng thời điểm."""
    points = [int(clip.length * k) for k in (0.2, 0.5, 0.8)]
    a = neutral_chroma(t.a_roll, t.fps, [t.source(clip.start + p) for p in points])
    b = neutral_chroma(clip.path, t.fps, [clip.source_in + p for p in points])
    du, dv = np.clip(np.round(a - b), -18, 18).astype(int)
    return int(du), int(dv)

def brightness(path: str, fps, frames) -> float:
    reader = FrameReader(path, fps)
    values = [reader.get(n).reformat(64, 36, "yuv420p").to_ndarray()[:36].mean() for n in frames]
    reader.box.close()
    return float(np.mean(values)) / 255

def auto_gamma(t, clip) -> float:
    """Kéo độ sáng B-roll về gần A-roll cùng thời điểm (giới hạn để không bị bệt)."""
    points = [int(clip.length * k) for k in (0.2, 0.5, 0.8)]
    a = brightness(t.a_roll, t.fps, [t.source(clip.start + p) for p in points])
    b = brightness(clip.path, t.fps, [clip.source_in + p for p in points])
    a, b = min(max(a, 0.05), 0.95), min(max(b, 0.05), 0.95)
    return round(min(max(math.log(b) / math.log(a), 0.7), 1.6), 3)
