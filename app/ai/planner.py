import numpy as np
from app.ai.scenes import smoothest
from app.core.timeline import Clip, Timeline

DENSITY = {"Thấp": 0.2, "Vừa": 0.4, "Cao": 0.7}

def plan(t: Timeline, segments, scenes, scores: np.ndarray, density: float,
         threshold: float = 0.05, max_shot: float = 4.0):
    """scores[i, j] = độ khớp câu i với cảnh j. Trả về [(Clip, điểm, câu)]."""
    budget, used, taken, result = int(t.length * density), set(), list(t.broll), []
    pairs = sorted(((float(scores[i, j]), i, j) for i in range(len(segments))
                    for j in range(len(scenes))), reverse=True)
    done = set()
    for score, i, j in pairs:
        if score < threshold or budget <= 0:
            break
        if i in done or j in used:
            continue
        begin, end, text = segments[i]
        sc = scenes[j]
        start = max(int(begin * t.fps), int(3 * t.fps))     # giữ mặt người nói 3 giây đầu
        length = min(int(min(end - begin, max_shot) * t.fps), int((sc["end"] - sc["start"]) * t.fps) - 1,
                     t.length - int(3 * t.fps) - start, budget)
        source = int(np.ceil(smoothest(sc, length / float(t.fps))[0] * t.fps))
        if length < int(1.5 * t.fps) or any(start < c.end and c.start < start + length for c in taken):
            continue
        clip = Clip(sc["path"], start, length, source)
        taken.append(clip); used.add(j); done.add(i); budget -= length
        result.append((clip, score, text))
    return sorted(result, key=lambda r: r[0].start)
