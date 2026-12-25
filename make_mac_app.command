#!/bin/bash
# Tạo biểu tượng "B-Roll Studio" trong ~/Applications (chạy run_mac.command ít nhất 1 lần trước)
dir="$(cd "$(dirname "$0")" && pwd)"
[ -x "$dir/.venv/bin/python" ] || { echo "Hãy chạy run_mac.command trước"; exit 1; }
app="$HOME/Applications/B-Roll Studio.app/Contents"
mkdir -p "$app/MacOS" "$HOME/BRollStudio"
cat > "$app/MacOS/run" <<RUN
#!/bin/bash
export PATH="/opt/homebrew/opt/ffmpeg-full/bin:/usr/local/opt/ffmpeg-full/bin:/opt/homebrew/bin:/usr/local/bin:\$PATH"
cd "$dir" && exec .venv/bin/python main.py >> "$HOME/BRollStudio/log.txt" 2>&1
RUN
chmod +x "$app/MacOS/run"
cat > "$app/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict><key>CFBundleExecutable</key><string>run</string>
<key>CFBundleName</key><string>B-Roll Studio</string></dict></plist>
PLIST
open "$HOME/Applications"
