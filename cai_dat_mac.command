#!/bin/bash
# Cài B-Roll Studio trên Mac (chạy 1 lần). Cách chạy: mở Terminal, gõ "bash " rồi kéo file này vào, Enter.
dir="$(cd "$(dirname "$0")" && pwd)"
stop() { echo; echo "LỖI: $1"; exit 1; }

[ -f "$dir/main.py" ] || stop "Hãy để file này trong thư mục B-Roll-Studio (cạnh main.py)."
[ "$(uname -m)" = "arm64" ] || stop "Máy này là Mac chip Intel (hoặc Terminal đang chạy Rosetta), thư viện AI không cài được."

brew=/opt/homebrew/bin/brew
[ -x "$brew" ] || stop "Chưa có Homebrew. Cài theo lệnh ở https://brew.sh rồi chạy lại file này."
"$brew" install python@3.12 ffmpeg || stop "Không cài được Python/FFmpeg."

app="$HOME/Applications/B-Roll Studio.app/Contents"
mkdir -p "$app/MacOS" "$app/Resources" "$HOME/BRollStudio"
{
  echo '#!/bin/bash'
  printf 'dir=%q\n' "$dir"
  cat <<'RUN'
export PATH="/opt/homebrew/opt/ffmpeg-full/bin:/opt/homebrew/bin:$PATH"
exec >> "$HOME/BRollStudio/log.txt" 2>&1
note() { osascript -e "display notification \"$1\" with title \"B-Roll Studio\""; }
cd "$dir" || { note "Không tìm thấy thư mục app, hãy chạy lại file cài đặt"; exit 1; }

# Cài thư viện ở lần đầu, hoặc khi bản cập nhật đổi requirements
[ -x .venv/bin/python ] || { rm -f .venv/da_cai; /opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv; }
moi="$(cat requirements.txt requirements-ai.txt | shasum)"
if [ "$moi" != "$(cat .venv/da_cai 2>/dev/null)" ]; then
  note "Đang cài thư viện, vui lòng chờ vài phút"
  if .venv/bin/python -m pip install -r requirements.txt -r requirements-ai.txt; then
    echo "$moi" > .venv/da_cai
  else
    note "Cài thư viện lỗi, xem BRollStudio/log.txt"
  fi
fi
exec .venv/bin/python main.py
RUN
} > "$app/MacOS/run"
chmod +x "$app/MacOS/run"

sips -s format icns "$dir/assets/icon.ico" --out "$app/Resources/icon.icns" >/dev/null 2>&1
cat > "$app/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>run</string>
<key>CFBundleName</key><string>B-Roll Studio</string>
<key>CFBundleIconFile</key><string>icon</string>
</dict></plist>
PLIST

# Cài thư viện ngay bây giờ để thấy tiến trình
cd "$dir" || stop "Không vào được thư mục."
/opt/homebrew/opt/python@3.12/bin/python3.12 -m venv .venv || stop "Không tạo được môi trường Python."
.venv/bin/python -m pip install -r requirements.txt -r requirements-ai.txt || stop "Không cài được thư viện, kiểm tra mạng rồi chạy lại."
cat requirements.txt requirements-ai.txt | shasum > .venv/da_cai

echo; echo "XONG. Mở 'B-Roll Studio' trong thư mục Applications vừa hiện ra, rồi kéo xuống Dock."
open "$HOME/Applications"
