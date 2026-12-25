import av, numpy as np
from app.core.timeline import SAMPLE_RATE

def peaks(pcm: bytes, total: int, bins: int = 4000) -> np.ndarray:
    """Biên độ lớn nhất (0..1) theo từng khoảng; total là số mẫu của cả timeline."""
    x = np.abs(np.frombuffer(pcm, dtype=np.int16)[::2].astype(np.int32))[:total]
    x = np.pad(x, (0, max(total - len(x), 0)))
    edges = np.linspace(0, len(x), bins + 1).astype(int)[:-1]
    return np.maximum.reduceat(x, edges) / 32768 if len(x) else np.zeros(bins)

def load_stream(path: str, index: int) -> np.ndarray:
    with av.open(path) as box:
        rs = av.AudioResampler(format="s16", layout="stereo", rate=SAMPLE_RATE)
        origin = (box.start_time or 0) / av.time_base
        chunks, first = [], None
        for frame in box.decode(audio=index):
            if first is None:
                first = frame.time - origin
            chunks += [f.to_ndarray().reshape(-1, 2) for f in rs.resample(frame)]
        chunks += [f.to_ndarray().reshape(-1, 2) for f in rs.resample(None)]
    lead = np.zeros((max(round((first or 0) * SAMPLE_RATE), 0), 2), np.int16)
    return np.concatenate([lead, *chunks])

def load_pcm(path: str) -> bytes:
    """PCM 16-bit stereo 48 kHz để nghe thử; nhiều đường tiếng thì trộn lại. Giữ trong RAM."""
    with av.open(path) as box:
        count = len(box.streams.audio)
    if not count:
        return b""
    tracks = [load_stream(path, i) for i in range(count)]
    if count == 1:
        return tracks[0].tobytes()
    mix = np.zeros((max(map(len, tracks)), 2), np.int32)
    for x in tracks:
        mix[:len(x)] += x
    return np.clip(mix, -32768, 32767).astype(np.int16).tobytes()

def edit_pcm(pcm: bytes, t) -> bytes:
    """Ghép tiếng theo các đoạn A-roll còn giữ."""
    if not t.cuts or not pcm:
        return pcm
    return b"".join(pcm[t.samples(s) * 4:(t.samples(s) + t.samples(n)) * 4].ljust(t.samples(n) * 4, b"\0")
                    for s, n in t.cuts)

def playback_chunk(pcm: bytes, start: int, rate: int) -> bytes:
    """Đoạn tiếng phát từ mẫu `start`; rate âm là phát ngược, |rate| là tốc độ (tối đa 5 phút nguồn)."""
    x = np.frombuffer(pcm, dtype=np.int16).reshape(-1, 2)
    limit = SAMPLE_RATE * 300
    part = x[start:start + limit] if rate > 0 else x[max(start - limit, 0):start][::-1]
    return part[::abs(rate)].tobytes()
