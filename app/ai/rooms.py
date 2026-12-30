"""Nhận dạng phòng bằng cách so ảnh với mô tả đồ đạc đặc trưng. Thêm/sửa mô tả tại đây."""
import re, unicodedata
from pathlib import Path
import numpy as np

ROOMS = {
    "Phòng khách": ["a living room with a sofa and coffee table", "a living room with a TV cabinet", "people standing in a living room with wooden furniture"],
    "Phòng bếp": ["a kitchen with cabinets, a stove and a range hood", "a kitchen with a sink and dining table", "people standing in a kitchen",
                  "kitchen wall cabinets and countertop"],
    "Phòng thờ": ["a Vietnamese ancestor altar room with incense burner", "a wooden altar cabinet with candles and offerings"],
    "Phòng ngủ": ["a bedroom with a bed and pillows", "a bedroom with a wardrobe and bedside table"],
    "Phòng tắm": ["a bathroom with a toilet, washbasin and shower"],
    "Ngoại thất": ["the exterior facade of a house", "a house with a gate, yard and garden seen from outside"],
    None: ["a close-up of a person's face", "a blank wall", "a hallway or staircase", "a blurry photo"],
}
PROMPTS = [(room, text) for room, texts in ROOMS.items() for text in texts]

KEYWORDS = {"bep": "Phòng bếp", "khach": "Phòng khách", "tho": "Phòng thờ", "ngu": "Phòng ngủ",
            "tam": "Phòng tắm", "wc": "Phòng tắm", "ngoai": "Ngoại thất"}

def hint(path: str):
    """Tên thư mục hoặc tên file ghi rõ phòng (bếp, khách, thờ...) thì tin theo đó."""
    p = Path(path)
    for name in (p.stem, p.parent.name):
        plain = unicodedata.normalize("NFD", name.lower().replace("đ", "d")).encode("ascii", "ignore").decode()
        for word in re.split(r"[^a-z]+", plain):
            if word in KEYWORDS:
                return KEYWORDS[word]
    return None

def bedroom_number(path: str):
    """'ngu 2', 'phong_ngu3' trong tên file/thư mục -> số phòng ngủ."""
    p = Path(path)
    for name in (p.stem, p.parent.name):
        plain = unicodedata.normalize("NFD", name.lower()).encode("ascii", "ignore").decode()
        m = re.search(r"ngu[\s_-]*([1-9])(?!\d)", plain)
        if m:
            return int(m.group(1))
    return None

def crops(image: np.ndarray) -> list:
    """Cả khung, nửa trái, nửa phải: để người đứng giữa không che mất căn phòng."""
    w = image.shape[1]
    return [image, image[:, :w * 3 // 5], image[:, w * 2 // 5:]]

def probabilities(images: np.ndarray, texts: np.ndarray) -> np.ndarray:
    sim = images @ texts.T
    per_room = np.stack([sim[:, [i for i, p in enumerate(PROMPTS) if p[0] == r]].max(1) for r in ROOMS], 1)
    z = np.exp(100 * (per_room - per_room.max(1, keepdims=True)))
    return z / z.sum(1, keepdims=True)

def classify(images: np.ndarray, texts: np.ndarray, sure: float = 0.45, per_item: int = 1) -> list:
    """Tên phòng cho mỗi ảnh (hoặc mỗi nhóm per_item mảnh cắt), None nếu không đủ chắc."""
    names = list(ROOMS)
    prob = probabilities(images, texts).reshape(-1, per_item, len(names))
    prob[:, :, names.index(None)] = 0
    best = prob.max(1)
    return [names[r.argmax()] if r.max() >= sure else None for r in best]
