# B-Roll Studio (Phase 0 – nguyên mẫu)

Ứng dụng desktop chèn B-roll vào A-roll. Giấy phép: GPLv3.

## Chạy thử
Cần Python 3.12 và FFmpeg (Windows: `winget install ffmpeg`; macOS: `brew install ffmpeg`).

    python -m venv .venv
    # Windows:  .venv\Scripts\activate
    # macOS:    source .venv/bin/activate
    pip install -r requirements.txt -r requirements-ai.txt
    python main.py

Test: `pip install pytest` rồi `pytest -q`.

## Chống rung
Cần FFmpeg có vid.stab. Windows: `winget install Gyan.FFmpeg`. macOS: `brew install ffmpeg-full`.

## Đã có
Mở A-roll, chèn và xoá B-roll, thanh timeline, hoàn tác, lưu/mở dự án (.brs), xuất MP4 (CRF 16).

## Chưa có
AI (thử nghiệm, chưa chạy với model thật): AUTO B-ROLL. Chưa có: kéo thả, proxy, sửa transcript, bộ cài. Chưa đóng gói kèm FFmpeg.
