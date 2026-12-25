"""Nhận dạng phòng bằng cách so ảnh với mô tả đồ đạc đặc trưng. Thêm/sửa mô tả tại đây."""
import numpy as np

ROOMS = {
    "Phòng khách": ["a living room with a sofa and coffee table", "a living room with a TV cabinet"],
    "Phòng bếp": ["a kitchen with cabinets, a stove and a range hood", "a kitchen with a sink and dining table"],
    "Phòng thờ": ["a Vietnamese ancestor altar room with incense burner", "a wooden altar cabinet with candles and offerings"],
    "Phòng ngủ": ["a bedroom with a bed and pillows", "a bedroom with a wardrobe and bedside table"],
    "Phòng tắm": ["a bathroom with a toilet, washbasin and shower"],
    "Ngoại thất": ["the exterior facade of a house", "a house with a gate, yard and garden seen from outside"],
    None: ["a close-up of a person's face", "a blank wall", "a hallway or staircase", "a blurry photo"],
}
PROMPTS = [(room, text) for room, texts in ROOMS.items() for text in texts]

def classify(images: np.ndarray, texts: np.ndarray, sure: float = 0.6) -> list:
    """Tên phòng cho mỗi ảnh, hoặc None nếu không đủ chắc."""
    names = list(ROOMS)
    sim = images @ texts.T
    per_room = np.stack([sim[:, [i for i, p in enumerate(PROMPTS) if p[0] == r]].max(1) for r in names], 1)
    z = 100 * (per_room - per_room.max(1, keepdims=True))
    prob = np.exp(z) / np.exp(z).sum(1, keepdims=True)
    return [names[r.argmax()] if r.max() >= sure else None for r in prob]
