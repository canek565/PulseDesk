#!/bin/bash
set -eu
dir=$(mktemp -d)
DESTDIR="$dir/data" sh install.sh
mkdir "$dir/control"
cat > "$dir/control/control" <<END
Package: pulsedesk
Version: 1.2.0-1
Architecture: all
Maintainer: canek565 <canek565@users.noreply.github.com>
Depends: iproute2, python3 (>= 3.8), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0
Description: Linux process manager and resource monitor
END
for x in data control; do
 tar --owner=0 --group=0 -C "$dir/$x" -czf "$dir/$x.tar.gz" .
done
echo 2.0 > "$dir/debian-binary"
ar rcs ../pulsedesk_1.2.0-1_all.deb "$dir/debian-binary" "$dir/control.tar.gz" "$dir/data.tar.gz"
