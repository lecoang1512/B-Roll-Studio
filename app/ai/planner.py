import numpy as np
from app.ai.scenes import smoothest
from app.core.timeline import Clip, Timeline

DENSITY = {"Thấp": 0.2, "Vừa": 0.4, "Cao": 0.7}

def plan_rooms(t: Timeline, views, here, found, there, scores, density: float, max_shot: float = 4.0,
               gap: float = 2.0, min_len: float = 1.5):
    """Mỗi lần MC vào một phòng đều được chèn ít nhất 1 shot, sau đó mới thêm cho đủ mật độ."""
    max_shot, space, shortest = max(max_shot, min_len + 1.5), int(gap * t.fps), int(min_len * t.fps)
    visits = []                                   # [đầu, cuối, phòng, [đoạn]]
    for i, (v, room) in enumerate(zip(views, here)):
        if visits and visits[-1][2] == room and abs(visits[-1][1] - v["start"]) < 0.5:
            visits[-1][1] = v["end"]; visits[-1][3].append(i)
        elif room:
            visits.append([v["start"], v["end"], room, [i]])
    taken, result, uses = list(t.broll), [], [0] * len(found)
    spent = [[] for _ in found]                   # các đoạn nguồn đã dùng của từng cảnh
    total, budget = 0, int(t.length * density)

    def place(visit):
        nonlocal total
        begin, end, room, idx = visit
        options = [j for j, r in enumerate(there) if r == room]
        start = max(int((begin + 0.5) * t.fps), int(2 * t.fps))
        for c in sorted(taken, key=lambda c: c.start):
            if c.start - space < start + shortest and c.end + space > start:
                start = c.end + space
        if start >= int(end * t.fps):             # hết chỗ trong lượt MC ở phòng này
            return False
        room_end = min([max(int(end * t.fps), start + shortest), t.length]
                       + [c.start - space for c in taken if c.start >= start])
        if options:       # nhiều phòng ngủ: chỉ lấy đúng phòng trông giống nhất
            near = found[max(options, key=lambda j: max(scores[i, j] for i in idx))].get("group")
            options = [j for j in options if found[j].get("group") == near]
        for j in sorted(options, key=lambda j: (uses[j], -max(scores[i, j] for i in idx))):
            sc = found[j]
            want = min(int(max_shot * t.fps), room_end - start) / float(t.fps)
            best, edge = None, sc["start"]        # tìm phần chưa dùng của cảnh, lấy chỗ mượt nhất
            for a, b in sorted(spent[j]) + [(sc["end"], sc["end"])]:
                size = min(want, a - edge - 1 / float(t.fps))
                if size >= min_len:
                    part = {"start": edge, "end": a, "jitter": [s for s in sc.get("jitter", []) if edge <= s[0] < a]}
                    at, shake = smoothest(part, size)
                    if best is None or shake < best[0]:
                        best = (shake, at, size)
                edge = max(edge, b)
            if best is None:
                continue
            length, source = int(best[2] * t.fps), int(np.ceil(best[1] * t.fps))
            spent[j].append((best[1], best[1] + best[2]))
            clip = Clip(sc["path"], start, length, source)
            taken.append(clip); uses[j] += 1; total += length
            result.append((clip, float(max(scores[i, j] for i in idx)), room))
            return True
        return False

    for visit in visits:
        place(visit)
    added = True
    while added and total < budget:
        added = False
        for visit in visits:
            if total < budget:
                added = place(visit) or added
    return sorted(result, key=lambda r: r[0].start)

def plan(t: Timeline, segments, scenes, scores: np.ndarray, density: float,
         threshold: float = 0.05, max_shot: float = 4.0,
         gap: float = 0.0, min_len: float = 1.5):
    """scores[i, j] = độ khớp câu i với cảnh j. Trả về [(Clip, điểm, câu)]."""
    budget, used, taken, result = int(t.length * density), set(), list(t.broll), []
    max_shot, space = max(max_shot, min_len + 1.5), int(gap * t.fps)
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
        length = min(int(min(max(end - begin, min_len), max_shot) * t.fps), int((sc["end"] - sc["start"]) * t.fps) - 1,
                     t.length - int(3 * t.fps) - start, budget)
        source = int(np.ceil(smoothest(sc, length / float(t.fps))[0] * t.fps))
        if length < int(min_len * t.fps) or any(start < c.end + space and c.start < start + length + space for c in taken):
            continue
        clip = Clip(sc["path"], start, length, source)
        taken.append(clip); used.add(j); done.add(i); budget -= length
        result.append((clip, score, text))
    return sorted(result, key=lambda r: r[0].start)
