from app.core.timeline import Clip
from app.media import exposure
from app.media.probe import new_timeline
from app.preview.reader import FrameReader
from app.render.ffmpeg import render
from dataclasses import replace
import subprocess

def flat(path, value):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    f"color=black:s=64x64:r=30:d=3,format=gray,geq=lum={value},format=yuv420p",
                    "-c:v", "libx264", "-crf", "0", str(path)], check=True)

def mean(frame):
    return frame.to_ndarray(format="yuv420p")[:64].mean()

def test_auto_balance_preview_equals_export(tmp_path):
    flat(tmp_path / "a.mp4", 140); flat(tmp_path / "b.mp4", 90)
    t = new_timeline(str(tmp_path / "a.mp4"))
    clip = Clip(str(tmp_path / "b.mp4"), 30, 30, 0)
    g = exposure.auto_gamma(t, clip)
    assert g > 1
    t.add(replace(clip, gamma=g))
    render(t, str(tmp_path / "o.mp4"), crf=0, preset="ultrafast")
    exported = mean(FrameReader(str(tmp_path / "o.mp4"), t.fps).get(40))
    preview = mean(exposure.apply(FrameReader(clip.path, t.fps).get(10), g))
    target = mean(FrameReader(str(tmp_path / "a.mp4"), t.fps).get(10))
    assert abs(exported - target) < 3 and abs(exported - preview) < 2

def test_xml_points_to_balanced_copy(tmp_path):
    import xml.etree.ElementTree as ET
    from app.render.xmeml import export_xml
    flat(tmp_path / "a.mp4", 140); flat(tmp_path / "b.mp4", 90)
    t = new_timeline(str(tmp_path / "a.mp4"))
    t.add(Clip(str(tmp_path / "b.mp4"), 30, 30, 5, gamma=1.5))
    export_xml(t, str(tmp_path / "du an.xml"))
    made = list((tmp_path / "du an_media").glob("*.mp4"))
    assert len(made) == 1 and t.broll[0].path.endswith("b.mp4")
    assert mean(FrameReader(str(made[0]), t.fps).get(10)) > mean(FrameReader(t.broll[0].path, t.fps).get(10)) + 15
    text = (tmp_path / "du an.xml").read_text()
    assert made[0].name.split("_sang_")[1] in text

def test_white_balance(tmp_path):
    import numpy as np
    for name, u, v in (("a", 128, 128), ("b", 142, 118)):    # b bị ám xanh
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        f"color=gray:s=64x64:r=30:d=3,format=yuv420p,lutyuv=y=150:u={u}:v={v}",
                        "-c:v", "libx264", "-crf", "0", str(tmp_path / f"{name}.mp4")], check=True)
    t = new_timeline(str(tmp_path / "a.mp4"))
    clip = Clip(str(tmp_path / "b.mp4"), 30, 30, 0)
    du, dv = exposure.auto_white(t, clip)
    assert abs(du + 14) <= 1 and abs(dv - 10) <= 1
    t.add(replace(clip, du=du, dv=dv))
    render(t, str(tmp_path / "o.mp4"), crf=0, preset="ultrafast")
    chroma = lambda f: f.to_ndarray(format="yuv420p").reshape(-1)[64 * 64:].astype(float).reshape(2, -1).mean(1)
    exported = chroma(FrameReader(str(tmp_path / "o.mp4"), t.fps).get(40))
    preview = chroma(exposure.apply(FrameReader(clip.path, t.fps).get(10), 1.0, du, dv))
    assert np.abs(exported - 128).max() < 2 and np.abs(exported - preview).max() < 2
