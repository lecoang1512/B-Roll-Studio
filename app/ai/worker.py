from pathlib import Path
import numpy as np
from app.ai import catalog, models, planner, rooms, scenes

VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".m4v"}

def auto_broll(t, folders, density, by_scene, report, gap=3.0, min_len=2.5, min_score=0.65):
        if True:
            if by_scene:
                report("Đang xem không gian trong A-roll...", None)
                views = [{**v, "start": a, "end": b} for v in scenes.windows(t.a_roll)
                         for a, b in t.to_timeline(v["start"], v["end"])]
                segments = []
            else:
                report("Đang chép lời A-roll...", None)
                segments = [(a, b, text) for begin, end, text in models.transcribe(t.a_roll)
                            for a, b in t.to_timeline(begin, end)]
            report("Đang tải model...", None)
            ai = models.Embedder()
            found, _ = catalog.scan(folders, t.a_roll, report, ai)
            if not (views if by_scene else segments) or not found:
                raise ValueError("Không đọc được A-roll, không có lời thoại hoặc không có cảnh B-roll dùng được")
            broll = np.stack([s["vector"] for s in found])
            if by_scene:
                labels = ai.texts([p[1] for p in rooms.PROMPTS])
                report("Đang nhận dạng phòng trong A-roll...", 0.85)
                query = ai.images([part for v in views for part in rooms.crops(v["image"])])
                here = rooms.classify(query, labels, per_item=3)
                there = [s["room"] for s in found]
                if not any(here):
                    raise ValueError("AI không nhận ra phòng nào trong A-roll")
                scores = (query @ broll.T).reshape(len(views), 3, -1).max(1)   # mảnh khung giống nhất
                names = [r for r in rooms.ROOMS if r and (r in here or r in there)]
                summary = "AI thấy: " + "; ".join(
                    f"{r}: {here.count(r)} đoạn A-roll, {there.count(r)} cảnh B-roll" for r in names)
                return planner.plan_rooms(t, views, here, found, there, scores, density, gap=gap, min_len=min_len,
                                          min_score=min_score), summary
            scores = ai.texts([s[2] for s in segments]) @ broll.T
            return planner.plan(t, segments, found, scores, density, gap=gap, min_len=min_len), ""
