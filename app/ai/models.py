"""Model chạy trên máy. Import trễ để app vẫn mở được khi chưa cài gói AI."""
import subprocess
import numpy as np

CLIP_ID = "google/siglip2-base-patch16-224"

def decode_audio(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "pipe:1"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()

def transcribe(path: str) -> list[tuple[float, float, str]]:
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(decode_audio(path), vad_filter=True)
    return [(s.start, s.end, s.text.strip()) for s in segments]

class Embedder:
    def __init__(self):
        import torch
        from transformers import AutoModel, AutoProcessor
        self.torch = torch
        self.device = ("cuda" if torch.cuda.is_available()
                       else "mps" if torch.backends.mps.is_available() else "cpu")
        self.model = AutoModel.from_pretrained(CLIP_ID).to(self.device).eval()
        self.proc = AutoProcessor.from_pretrained(CLIP_ID)

    def _run(self, fn, items, **kw):
        out = []
        for i in range(0, len(items), 8):
            batch = self.proc(return_tensors="pt", **{k: items[i:i+8] for k in [kw["key"]]},
                              **kw.get("args", {})).to(self.device)
            with self.torch.no_grad():
                v = fn(**batch)
            out.append((v / v.norm(dim=-1, keepdim=True)).cpu().numpy())
        return np.concatenate(out)

    def images(self, arrays):
        return self._run(self.model.get_image_features, arrays, key="images")

    def texts(self, strings):
        return self._run(self.model.get_text_features, strings, key="text",
                         args={"padding": "max_length", "max_length": 64, "truncation": True})
