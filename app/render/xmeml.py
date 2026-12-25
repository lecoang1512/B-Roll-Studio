"""Xuất timeline sang FCP 7 XML (xmeml): Premiere Pro và DaVinci Resolve nhập được."""
import hashlib
import xml.etree.ElementTree as ET
from dataclasses import replace
from app.render.ffmpeg import run_ffmpeg
from pathlib import Path
from app.core.timeline import Timeline, SAMPLE_RATE
from app.media.probe import probe
from app.media import exposure

def node(parent, tag, text=None, **attrs):
    e = ET.SubElement(parent, tag, attrs)
    if text is not None:
        e.text = str(text)
    return e

def bake_light(t: Timeline, out: str, report=None) -> Timeline:
    """Tạo bản B-roll đã cân sáng cạnh file XML (cả file, nên điểm in/out không đổi)."""
    folder = Path(out).resolve().with_suffix("").parent / (Path(out).stem + "_media")
    keys = {(c.path, c.gamma, c.du, c.dv): c for c in t.broll if exposure.changed(c)}
    made = {}
    for n, (key, c) in enumerate(keys.items()):
        path = c.path
        folder.mkdir(exist_ok=True)
        tag = hashlib.sha1(f"{key}|{t.fps}".encode()).hexdigest()[:8]
        made[key] = target = str(folder / f"{Path(path).stem}_sang_{tag}.mp4")
        vf = f"fps={t.fps.numerator}/{t.fps.denominator}:start_time=0," + exposure.filters(c)
        run_ffmpeg(["ffmpeg", "-y", "-v", "error", "-i", path, "-vf", vf, "-an", "-c:v", "libx264",
                    "-crf", "12", "-pix_fmt", "yuv420p", target], float(probe(path)["duration"]),
                   report and (lambda f, i=n: report((i + f) / len(keys))))
    return replace(t, broll=[replace(c, path=made[c.path, c.gamma, c.du, c.dv], gamma=1.0, du=0, dv=0) if exposure.changed(c) else c
                             for c in t.broll])

def export_xml(t: Timeline, out: str, report=None) -> None:
    t = bake_light(t, out, report)
    base, ntsc = round(t.fps), "FALSE" if t.fps.denominator == 1 else "TRUE"
    def rate(e):
        r = node(e, "rate"); node(r, "timebase", base); node(r, "ntsc", ntsc)

    root = ET.Element("xmeml", version="4")
    seq = node(root, "sequence", id="sequence-1")
    node(seq, "name", "B-Roll Studio"); node(seq, "duration", t.length); rate(seq)
    media = node(seq, "media")
    video, audio = node(media, "video"), node(media, "audio")
    fmt = node(node(video, "format"), "samplecharacteristics")
    rate(fmt); node(fmt, "width", t.width); node(fmt, "height", t.height)
    node(fmt, "pixelaspectratio", "square")
    files, info = {}, {}

    def clip(track, cid, path, start, length, source_in, kind):
        m = info.setdefault(path, probe(path))
        item = node(track, "clipitem", id=cid)
        node(item, "name", Path(path).name); node(item, "duration", int(m["duration"] * t.fps))
        rate(item)
        for tag, value in [("start", start), ("end", start + length),
                           ("in", source_in), ("out", source_in + length)]:
            node(item, tag, value)
        if path in files:
            node(item, "file", id=files[path])
        else:
            files[path] = f"file-{len(files) + 1}"
            f = node(item, "file", id=files[path])
            node(f, "name", Path(path).name)
            node(f, "pathurl", Path(path).resolve().as_uri().replace("file:///", "file://localhost/"))
            rate(f); node(f, "duration", int(m["duration"] * t.fps))
            fm = node(f, "media")
            v = node(node(fm, "video"), "samplecharacteristics")
            node(v, "width", m["width"]); node(v, "height", m["height"])
            if m["has_audio"]:
                a = node(fm, "audio"); node(a, "channelcount", m["channels"])
                s = node(a, "samplecharacteristics")
                node(s, "samplerate", SAMPLE_RATE); node(s, "depth", 16)
        if kind:
            src = node(item, "sourcetrack")
            node(src, "mediatype", "audio"); node(src, "trackindex", kind)
        return item, m

    m = probe(t.a_roll)
    channels = min(m["channels"], 2) if m["has_audio"] else 0
    spans = list(t.spans())
    main_track = node(video, "track")
    linked = [[(clip(main_track, f"a-v{k}", t.a_roll, at, n, src, 0)[0], f"a-v{k}", "video", 1)]
              for k, (at, src, n) in enumerate(spans, 1)]
    v2 = node(video, "track")
    for n, c in enumerate(t.broll, 1):
        item, bm = clip(v2, f"b-{n}", c.path, c.start, c.length, c.source_in, 0)
        scale = max(t.width / bm["width"], t.height / bm["height"]) * 100   # phủ kín khung
        effect = node(node(item, "filter"), "effect")
        for tag, value in [("name", "Basic Motion"), ("effectid", "basic"),
                           ("effectcategory", "motion"), ("effecttype", "motion"), ("mediatype", "video")]:
            node(effect, tag, value)
        p = node(effect, "parameter")
        node(p, "parameterid", "scale"); node(p, "name", "Scale"); node(p, "value", f"{scale:.3f}")
    for ch in range(1, channels + 1):
        track = node(audio, "track")
        for k, (at, src, n) in enumerate(spans, 1):
            item, _ = clip(track, f"a-a{ch}-{k}", t.a_roll, at, n, src, ch)
            linked[k-1].append((item, f"a-a{ch}-{k}", "audio", ch))
    for k, group in enumerate(linked, 1):        # gắn hình với tiếng của từng đoạn
        for item, *_ in group:
            for _, ref, kind, index in group:
                link = node(item, "link")
                node(link, "linkclipref", ref); node(link, "mediatype", kind)
                node(link, "trackindex", index); node(link, "clipindex", k)
    with open(out, "wb") as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n')
        ET.ElementTree(root).write(f, encoding="utf-8", xml_declaration=False)
