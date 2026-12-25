import subprocess
import numpy as np, pytest
from app.core import project
from app.media.probe import new_timeline, probe
from app.preview.audio import edit_pcm, load_pcm
from app.preview.reader import FrameReader
from app.render.ffmpeg import render
from app.render.xmeml import export_xml
from app.core.timeline import Clip
from tests.test_sync import make, level

def test_cut_ripple_render(tmp_path):
    a, out = tmp_path / "a.mp4", tmp_path / "o.mp4"
    make(a, "30000/1001", 8); make(tmp_path / "b.mp4", 30, 6, tone=False)
    t = new_timeline(str(a))
    t.add(Clip(str(tmp_path / "b.mp4"), 150, 30, 0))
    total = t.length
    assert t.split(30) and t.split(90)
    t.ripple_delete(1)
    assert t.length == total - 60 and t.broll[0].start == 90 and t.source(30) == 90
    t.move(0, 100); assert t.broll[0].start == 100
    render(t, str(out), crf=0, preset="ultrafast")
    readers = {p: FrameReader(p, t.fps) for p in (str(a), str(tmp_path / "b.mp4"))}
    result = FrameReader(str(out), t.fps)
    for n in range(t.length):
        path, src = t.resolve(n)
        assert abs(level(readers[path].get(src)) - level(result.get(n))) < 3, n
    assert abs(len(edit_pcm(load_pcm(str(a)), t)) // 4 - t.samples(t.length)) <= 2
    assert abs(len(load_pcm(str(out))) // 4 - t.samples(t.length)) <= 4096
    project.save(t, str(tmp_path / "p.brs")); assert project.load(str(tmp_path / "p.brs")) == t
    export_xml(t, str(tmp_path / "t.xml"))
    assert (tmp_path / "t.xml").read_text().count('<clipitem id="a-v') == 2

@pytest.mark.parametrize("aspect,size", [("Dọc 9:16", (480, 854)), ("21:9", (1120, 480)), ("1:1", (480, 480))])
def test_export_shapes(tmp_path, aspect, size):
    make(tmp_path / "a.mp4", 30, 2)
    t = new_timeline(str(tmp_path / "a.mp4"))
    render(t, str(tmp_path / "o.mp4"), preset="ultrafast", aspect=aspect, res="480p", mbps=2)
    m = probe(str(tmp_path / "o.mp4")); assert (m["width"], m["height"]) == size

def test_modes(tmp_path):
    make(tmp_path / "a.mp4", 30, 3)
    t = new_timeline(str(tmp_path / "a.mp4")); t.split(30); t.ripple_delete(0)
    render(t, str(tmp_path / "v.mp4"), preset="ultrafast", mode="video")
    assert not probe(str(tmp_path / "v.mp4"))["has_audio"]
    render(t, str(tmp_path / "s.wav"), mode="audio")
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,sample_rate,duration",
                          "-of", "csv=p=0", str(tmp_path / "s.wav")], capture_output=True, text=True).stdout
    assert out.startswith("pcm_s16le,48000,2.0")
