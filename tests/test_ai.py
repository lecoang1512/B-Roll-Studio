import pytest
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

def test_trim_head_and_tail(tmp_path):
    make(tmp_path / "a.mp4", 30, 8)
    found = scenes.detect(str(tmp_path / "a.mp4"))
    assert not found or (found[0]["start"] >= 1.45 and found[-1]["end"] <= 6.7)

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

@pytest.mark.parametrize("gap,min_len", [(1.0, 2.0), (6.0, 3.5)])
def test_gap_and_minimum_length(gap, min_len):
    t = Timeline("a", Fraction(30), 30 * 120, 64, 64)
    views = [{"start": i * 4.0, "end": i * 4.0 + 4} for i in range(30)]
    found = [{"path": "k", "start": 0.0, "end": 200.0}]
    by_room = planner.plan_rooms(t, views, ["Phòng bếp"] * 30, found, ["Phòng bếp"], np.ones((30, 1)), 0.7,
                                 gap=gap, min_len=min_len)
    speech = planner.plan(t, [(i * 4.0, i * 4.0 + 1, "x") for i in range(30)],
                          [{"path": f"b{j}", "start": 0.0, "end": 20.0} for j in range(30)],
                          np.ones((30, 30)), 0.7, gap=gap, min_len=min_len)
    for items in (by_room, speech):
        clips = sorted((c for c, _, _ in items), key=lambda c: c.start)
        assert clips and all(c.length >= int(min_len * 30) for c in clips)
        assert all(b.start - a.end >= int(gap * 30) for a, b in zip(clips, clips[1:]))

def test_shot_follows_what_presenter_is_standing_at():
    t = Timeline("a", Fraction(30), 30 * 120, 64, 64)
    views = [{"start": i * 4.0, "end": i * 4.0 + 4} for i in range(30)]
    found = [{"path": p, "start": 0.0, "end": 300.0} for p in ("cong", "san")]
    scores = np.array([[0.9, 0.3] if i < 15 else [0.3, 0.9] for i in range(30)])
    scores[24:] = 0.3                                   # cuối: không có B-roll nào giống
    items = planner.plan_rooms(t, views, ["Ngoại thất"] * 30, found, ["Ngoại thất"] * 2, scores, 0.9,
                               gap=3, min_score=0.65)
    assert items
    for c, score, _ in items:
        assert score >= 0.65 and c.start < 96 * 30
        if c.end <= 60 * 30: assert c.path == "cong"
        if c.start >= 60 * 30: assert c.path == "san"
