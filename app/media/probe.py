import json, subprocess
from fractions import Fraction
from app.core.timeline import Timeline

def probe(path: str) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
        capture_output=True, check=True, encoding="utf-8").stdout
    data = json.loads(out)
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    if video is None:
        raise ValueError(f"Không có hình: {path}")
    rate = video.get("avg_frame_rate", "0/0")
    if rate in ("0/0", "0/1"):
        rate = video["r_frame_rate"]
    w, h = video["width"], video["height"]
    sounds = [s for s in data["streams"] if s["codec_type"] == "audio"]
    channels = sum(s.get("channels", 2) for s in sounds)
    if any(abs(int(d.get("rotation", 0))) in (90, 270) for d in video.get("side_data_list", [])):
        w, h = h, w
    return {"codecs": [s.get("codec_name") for s in sounds], "channels": channels, "fps": Fraction(rate).limit_denominator(1001), "width": w, "height": h,
            "duration": Fraction(video.get("duration") or data["format"]["duration"]),
            "has_audio": any(s["codec_type"] == "audio" for s in data["streams"])}

def new_timeline(a_roll: str) -> Timeline:
    m = probe(a_roll)
    return Timeline(a_roll, m["fps"], int(m["duration"] * m["fps"]),
                    m["width"] // 2 * 2, m["height"] // 2 * 2)
