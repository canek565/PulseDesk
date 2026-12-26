#!/bin/sh
set -eu
id=io.github.canek565.PulseDesk
root=${DESTDIR:-}${PREFIX:-/usr}
for file in pulsedesk monitor tray languages; do
 install -Dm644 "$file.py" "$root/share/pulsedesk/$file.py"
done
install -Dm644 "$id.svg" "$root/share/icons/hicolor/scalable/apps/$id.svg"
install -Dm644 "$id.desktop" "$root/share/applications/$id.desktop"
mkdir -p "$root/bin"
printf '#!/bin/sh\nexec python3 "%s/share/pulsedesk/pulsedesk.py" "$@"\n' "${PREFIX:-/usr}" > "$root/bin/pulsedesk"
chmod 755 "$root/bin/pulsedesk"
if [ "$root" != "/app" ]; then
 install -Dm644 icons/128.png "$root/share/icons/hicolor/128x128/apps/pulsedesk.png"
 sed -i "s/^Icon=.*/Icon=pulsedesk/" "$root/share/applications/$id.desktop"
fi
for size in 22 32 48 64 128; do
 install -Dm644 "icons/$size.png" "$root/share/icons/hicolor/${size}x${size}/apps/$id.png"
done
