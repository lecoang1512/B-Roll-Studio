import subprocess
from fractions import Fraction
import numpy as np, pytest
from app.core.timeline import Clip
from app.media.probe import new_timeline
from app.preview.audio import load_pcm
from app.preview.reader import FrameReader
from app.render.ffmpeg import render

def make(path, fps, seconds, tone=True):
    """Mỗi frame có độ xám riêng; tiếng bíp bắt đầu đúng giây thứ 2."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
           f"color=black:s=64x64:r={fps}:d={seconds},format=gray,geq=lum='16+mod(N*7,220)'"]
    if tone:
        cmd += ["-f", "lavfi", "-i",
                f"aevalsrc='if(gte(t,2),0.5*sin(2*PI*1000*t),0)':s=48000:d={seconds}", "-c:a", "aac"]
    subprocess.run(cmd + ["-c:v", "libx264", "-crf", "0", "-pix_fmt", "yuv420p", str(path)], check=True)

def level(frame):
    return float(frame.to_ndarray(format="gray").mean())

@pytest.mark.parametrize("fps", ["30", "30000/1001"])
def test_preview_matches_export(tmp_path, fps):
    a, b, out = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "o.mp4"
    make(a, fps, 6); make(b, "25", 6, tone=False)
    t = new_timeline(str(a))
    t.add(Clip(str(b), 30, 45, 10))
    render(t, str(out), crf=0, preset="ultrafast")
    readers = {p: FrameReader(p, t.fps) for p in (str(a), str(b))}
    result = FrameReader(str(out), t.fps)
    for n in range(t.length):
        path, src = t.resolve(n)
        assert abs(level(readers[path].get(src)) - level(result.get(n))) < 3, f"lệch frame {n}"
    import av
    with av.open(str(out)) as box:
        assert sum(1 for _ in box.decode(video=0)) == t.length
    pcm = np.frombuffer(load_pcm(str(out)), dtype=np.int16)[::2]
    onset = np.argmax(np.abs(pcm.astype(int)) > 3000) / 48000
    assert abs(onset - 2) < 1 / float(Fraction(fps))
    assert abs(len(pcm) - t.samples(t.length)) <= 1024

def test_no_overlap(tmp_path):
    make(tmp_path / "a.mp4", 30, 3)
    t = new_timeline(str(tmp_path / "a.mp4"))
    t.add(Clip("b", 0, 30, 0))
    with pytest.raises(ValueError):
        t.add(Clip("c", 29, 5, 0))

def test_project_roundtrip(tmp_path):
    from app.core import project
    make(tmp_path / "a.mp4", 30, 3)
    t = new_timeline(str(tmp_path / "a.mp4"))
    t.add(Clip(t.a_roll, 10, 20, 5))
    project.save(t, str(tmp_path / "p.brs"))
    assert project.load(str(tmp_path / "p.brs")) == t

def test_waveform_peaks(tmp_path):
    from app.preview.audio import peaks
    make(tmp_path / "a.mp4", 30, 4)          # im lặng 2 giây đầu, sau đó có tiếng
    p = peaks(load_pcm(str(tmp_path / "a.mp4")), 4 * 48000, 400)
    assert p[:190].max() < 0.02 and p[210:390].min() > 0.3

@pytest.mark.parametrize("fps,base,ntsc", [("30", "30", "FALSE"), ("30000/1001", "30", "TRUE")])
def test_xml_export(tmp_path, fps, base, ntsc):
    import xml.etree.ElementTree as ET
    from app.render.xmeml import export_xml
    make(tmp_path / "a.mp4", fps, 4); make(tmp_path / "b cảnh.mp4", 25, 4, tone=False)
    t = new_timeline(str(tmp_path / "a.mp4"))
    t.add(Clip(str(tmp_path / "b cảnh.mp4"), 30, 45, 10))
    export_xml(t, str(tmp_path / "t.xml"))
    r = ET.parse(tmp_path / "t.xml").getroot()
    assert (r.findtext("sequence/rate/timebase"), r.findtext("sequence/rate/ntsc")) == (base, ntsc)
    b = r.findall("sequence/media/video/track")[1].find("clipitem")
    assert [b.findtext(k) for k in ("start", "end", "in", "out")] == ["30", "75", "10", "55"]
    assert b.findtext("file/pathurl").startswith("file://localhost/")
    assert len(r.findall("sequence/media/audio/track")) == 1

def test_keeps_two_audio_tracks(tmp_path):
    a, out = tmp_path / "a.mp4", tmp_path / "o.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=gray:s=64x64:r=30:d=3",
                    "-f", "lavfi", "-i", "sine=300:r=44100:d=3", "-f", "lavfi", "-i", "sine=900:r=44100:d=3",
                    "-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:a", "aac", str(a)], check=True)
    render(new_timeline(str(a)), str(out), preset="ultrafast")
    def packets(path, i):
        return subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", f"0:a:{i}", "-c", "copy",
                               "-f", "md5", "-"], capture_output=True, check=True).stdout
    assert [packets(a, i) for i in (0, 1)] == [packets(out, i) for i in (0, 1)]

def test_playback_chunk_speed_and_reverse():
    from app.preview.audio import playback_chunk
    pcm = np.repeat(np.arange(10, dtype=np.int16), 2).tobytes()
    left = lambda b: np.frombuffer(b, np.int16)[::2].tolist()
    assert left(playback_chunk(pcm, 2, 2)) == [2, 4, 6, 8]
    assert left(playback_chunk(pcm, 4, -1)) == [3, 2, 1, 0]
