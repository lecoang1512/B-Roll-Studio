import numpy as np
from app.ai.scenes import smoothest
from app.core.timeline import Clip, Timeline

DENSITY = {"Thấp": 0.2, "Vừa": 0.4, "Cao": 0.7}

def plan_rooms(t: Timeline, views, here, found, there, scores, density: float, max_shot: float = 4.0,
               gap: float = 2.0, min_len: float = 1.5, min_score: float = 0.0):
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

    def unused(j, want):
        """Phần chưa dùng, mượt nhất của cảnh j: (độ rung, giây bắt đầu, độ dài) hoặc None."""
        sc, best = found[j], None
        edge = sc["start"]
        for a, b in sorted(spent[j]) + [(sc["end"], sc["end"])]:
            size = min(want, a - edge - 1 / float(t.fps))
            if size >= min_len:
                part = {"start": edge, "end": a, "jitter": [x for x in sc.get("jitter", []) if edge <= x[0] < a]}
                at, shake = smoothest(part, size)
                if best is None or shake < best[0]:
                    best = (shake, at, size)
            edge = max(edge, b)
        return best

    def place(visit):
        """Chèn 1 shot vào chỗ trống đầu tiên mà có B-roll đủ giống đúng khung MC lúc đó."""
        nonlocal total
        begin, end, room, idx = visit
        options = [j for j, r in enumerate(there) if r == room]
        start, limit = max(int((begin + 0.5) * t.fps), int(2 * t.fps)), int(end * t.fps)
        while options and start < limit:
            clash = [c for c in taken if c.start - space < start + shortest and c.end + space > start]
            if clash:
                start = max(c.end for c in clash) + space
                continue
            room_end = min([max(limit, start + shortest), t.length]
                           + [c.start - space for c in taken if c.start >= start])
            want = min(int(max_shot * t.fps), room_end - start) / float(t.fps)
            if want < min_len - 1 / float(t.fps):
                break
            # chỉ so với khung A-roll nằm đúng chỗ sẽ chèn, không lấy điểm của cả lượt
            a0, a1 = start / float(t.fps), start / float(t.fps) + want
            near = [i for i in idx if views[i]["start"] < a1 and views[i]["end"] > a0] or idx[-1:]
            local = {j: float(np.mean([scores[i, j] for i in near])) for j in options}
            group = found[max(options, key=local.get)].get("group")      # đúng phòng ngủ
            for j in sorted(options, key=lambda j: uses[j] * 0.03 - local[j]):
                if local[j] < min_score or found[j].get("group") != group:
                    continue
                best = unused(j, want)
                if best is None:
                    continue
                length, source = int(best[2] * t.fps), int(np.ceil(best[1] * t.fps))
                spent[j].append((best[1], best[1] + best[2]))
                clip = Clip(found[j]["path"], start, length, source)
                taken.append(clip); uses[j] += 1; total += length
                result.append((clip, local[j], room))
                return True
            start += int(2 * t.fps)          # không có cảnh đủ giống: giữ hình MC, thử đoạn sau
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
