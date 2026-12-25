from pathlib import Path
import numpy as np
from app.ai import models, planner, rooms, scenes

VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".m4v"}

def auto_broll(t, folders, density, by_scene, report):
        if True:
            files = [str(p) for p in (q for d in folders for q in sorted(Path(d).iterdir()))
                     if p.suffix.lower() in VIDEO and str(p) != t.a_roll]
            if by_scene:
                report("Đang xem không gian trong A-roll...", None)
                views = [{**v, "start": a, "end": b} for v in scenes.windows(t.a_roll)
                         for a, b in t.to_timeline(v["start"], v["end"])]
                segments = []
            else:
                report("Đang chép lời A-roll...", None)
                segments = [(a, b, text) for begin, end, text in models.transcribe(t.a_roll)
                            for a, b in t.to_timeline(begin, end)]
            found = []
            for n, path in enumerate(files, 1):
                report(f"Đang chia cảnh {n}/{len(files)}", (n - 1) / len(files) * 0.8)
                found += scenes.detect(path)
            if not (views if by_scene else segments) or not found:
                raise ValueError("Không đọc được A-roll, không có lời thoại hoặc không có cảnh B-roll dùng được")
            report("Đang tải model và khớp hình...", 0.8)
            ai = models.Embedder()
            broll = ai.images([s["image"] for s in found])
            if by_scene:   # chỉ ghép khi nhận ra phòng và hai bên cùng phòng
                query = ai.images([v["image"] for v in views])
                labels = ai.texts([p[1] for p in rooms.PROMPTS])
                here, there = rooms.classify(query, labels), rooms.classify(broll, labels)
                if not any(here):
                    raise ValueError("AI không nhận ra phòng nào trong A-roll")
                same = np.array([[a is not None and a == b for b in there] for a in here])
                scores, limit = np.where(same, query @ broll.T, -1.0), 0.0
                segments = [(v["start"], v["end"], r or "") for v, r in zip(views, here)]
            else:
                scores, limit = ai.texts([s[2] for s in segments]) @ broll.T, 0.05
            return (planner.plan(t, segments, found, scores, density, limit))
