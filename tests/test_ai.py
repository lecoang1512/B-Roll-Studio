import numpy as np
from fractions import Fraction
from app.ai import planner, scenes
from app.core.timeline import Timeline
from tests.test_sync import make

def test_plan_no_overlap_no_reuse():
    t = Timeline("a", Fraction(30), 1800, 64, 64)
    segs = [(i * 3.0, i * 3.0 + 3, f"câu {i}") for i in range(20)]
    found = [{"path": f"b{j}", "start": 0.0, "end": 10.0} for j in range(8)]
    items = planner.plan(t, segs, found, np.random.default_rng(1).uniform(0.1, 0.2, (20, 8)), 0.4)
    for clip, _, _ in items:
        assert clip.start >= 90 and clip.end <= 1710
        t.add(clip)                       # lỗi nếu chồng nhau
    assert items and len({c.path for c, _, _ in items}) == len(items)
    assert sum(c.length for c in t.broll) <= 720

def test_low_score_is_left_empty():
    t = Timeline("a", Fraction(30), 900, 64, 64)
    found = [{"path": "b", "start": 0.0, "end": 9.0}]
    assert planner.plan(t, [(5, 8, "x")], found, np.array([[0.01]]), 0.7) == []

def test_detect_scenes(tmp_path):
    import subprocess
    out = tmp_path / "s.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x303030:s=64x64:d=3",
                    "-f", "lavfi", "-i", "color=c=0xc0c0c0:s=64x64:d=3",
                    "-filter_complex", "concat=n=2", str(out)], check=True)
    assert len(scenes.detect(str(out))) == 2

def test_smoothest_skips_shaky_part():
    s = {"start": 0.0, "end": 6.0, "jitter": [(i / 10, 5.0 if i < 30 else 0.1) for i in range(60)]}
    assert scenes.smoothest(s, 2.0)[0] >= 3.0

def test_trim_and_stabilize(tmp_path, monkeypatch):
    import subprocess
    from app.media import stabilize
    src = tmp_path / "rung.mp4"
    # cảnh tĩnh nhiều chi tiết, máy rung ngẫu nhiên vài điểm ảnh
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "color=gray:s=80x45:r=30:d=8,format=gray,noise=alls=100:allf=u:all_seed=7,"
                    "scale=640:360:flags=bilinear",
                    "-vf", "loop=loop=-1:size=1,trim=end_frame=240,setpts=N/30/TB,"
                    "crop=560:300:40+9*sin(n*2.1)+5*sin(n*5.3):30+7*cos(n*2.7)",
                    "-pix_fmt", "yuv420p", str(src)], check=True)
    found = scenes.detect(str(src))
    assert found[0]["start"] >= 1.45 and found[-1]["end"] <= 6.7
    if stabilize.available():
        monkeypatch.setattr(stabilize, "CACHE", tmp_path / "c")
        out = stabilize.stabilize(str(src))
        def shake(p):
            return np.mean([j for s in scenes.detect(p) for _, j in s["jitter"]])
        print("RUNG trước/sau:", shake(str(src)), shake(out))
        assert shake(out) < shake(str(src))

def test_aroll_windows(tmp_path):
    make(tmp_path / "a.mp4", 30, 10)
    w = scenes.windows(str(tmp_path / "a.mp4"))
    assert [round(v["start"]) for v in w] == [0, 4, 8] and w[0]["image"].shape == (384, 384, 3)

def test_room_classify():
    from app.ai import rooms
    texts = np.eye(len(rooms.PROMPTS))
    kitchen = next(i for i, p in enumerate(rooms.PROMPTS) if p[0] == "Phòng bếp")
    images = np.stack([texts[kitchen] * 0.2, np.full(len(rooms.PROMPTS), 0.1)])
    assert rooms.classify(images, texts) == ["Phòng bếp", None]

def test_every_room_visit_gets_broll():
    t = Timeline("a", Fraction(30), 30 * 120, 64, 64)
    views = [{"start": i * 4.0, "end": i * 4.0 + 4} for i in range(30)]
    here = ["Phòng khách"] * 20 + ["Phòng bếp"] * 10
    found = [{"path": f"b{j}", "start": 0.0, "end": 9.0} for j in range(9)]
    there = ["Phòng khách"] * 8 + ["Phòng bếp"]
    scores = np.full((30, 9), 0.9); scores[:, 8] = 0.1        # bếp điểm thấp vẫn phải có
    items = planner.plan_rooms(t, views, here, found, there, scores, 0.2)
    assert any(room == "Phòng bếp" and c.path == "b8" and c.start >= 80 * 30 for c, _, room in items)
    for c, _, _ in items:
        t.add(c)

def test_folder_name_hint_and_audio_decode(tmp_path):
    from app.ai import rooms, models
    assert rooms.hint("/x/Bếp/C001.mp4") == "Phòng bếp" and rooms.hint("/x/phong tho 2.mp4") == "Phòng thờ"
    assert rooms.hint("/x/C001.mp4") is None
    make(tmp_path / "a.mp4", 30, 3)
    assert abs(len(models.decode_audio(str(tmp_path / "a.mp4"))) - 48000) < 2000

def test_long_clip_fills_room_without_repeating():
    t = Timeline("a", Fraction(30), 30 * 60, 64, 64)
    views = [{"start": i * 4.0, "end": i * 4.0 + 4} for i in range(15)]
    found = [{"path": "bep", "start": 0.0, "end": 60.0}]
    items = planner.plan_rooms(t, views, ["Phòng bếp"] * 15, found, ["Phòng bếp"], np.ones((15, 1)), 0.7)
    assert len(items) >= 7
    used = sorted((c.source_in, c.source_in + c.length) for c, _, _ in items)
    assert all(a[1] <= b[0] for a, b in zip(used, used[1:]))
    for c, _, _ in items:
        t.add(c)
