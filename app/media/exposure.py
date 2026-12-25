"""Cân sáng B-roll bằng gamma trên kênh sáng (Y); preview và xuất dùng cùng công thức."""
import math
import av, numpy as np
from app.preview.reader import FrameReader

def apply(frame, gamma: float):
    a = frame.to_ndarray(format="yuv420p").copy()
    h = frame.height
    table = np.clip((np.arange(256) / 255) ** (1 / gamma) * 255, 0, 255).astype(np.uint8)
    a[:h] = table[a[:h]]
    return av.VideoFrame.from_ndarray(a, format="yuv420p")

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
