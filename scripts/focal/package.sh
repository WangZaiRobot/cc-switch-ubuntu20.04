#!/usr/bin/env bash
set -euo pipefail
binary=${1:?usage: package.sh BINARY DEBIAN_VERSION OUTPUT_DIRECTORY}
version=${2:?}
out=$(realpath -m "${3:?}")
repo=$(cd "$(dirname "$0")/../.." && pwd)
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/debian" "$stage/pkg/DEBIAN" "$out"
install -Dm755 "$binary" "$stage/pkg/usr/bin/cc-switch"
install -Dm644 "$repo/LICENSE" "$stage/pkg/usr/share/doc/cc-switch-focal/copyright"
for size in 32 64 128; do
  install -Dm644 "$repo/src-tauri/icons/${size}x${size}.png" \
    "$stage/pkg/usr/share/icons/hicolor/${size}x${size}/apps/cc-switch.png"
done
install -Dm644 "$repo/src-tauri/icons/128x128@2x.png" \
  "$stage/pkg/usr/share/icons/hicolor/256x256/apps/cc-switch.png"
install -Dm644 "$repo/scripts/focal/cc-switch.desktop" \
  "$stage/pkg/usr/share/applications/cc-switch.desktop"

# Let Ubuntu's own symbol tables determine libc, GTK, OpenSSL and X11 dependencies.
cat > "$stage/debian/control" <<'EOF'
Source: cc-switch-focal
Section: utils
Priority: optional
Maintainer: CC Switch local build <noreply@localhost>

Package: cc-switch-focal
Architecture: amd64
Description: CC Switch desktop for Ubuntu 20.04
EOF
deps=$(cd "$stage" && dpkg-shlibdeps -O -xlibwebkit2gtk-4.0-37 -xlibsoup2.4-1 -e"pkg/usr/bin/cc-switch")
cat > "$stage/pkg/DEBIAN/control" <<EOF
Package: cc-switch-focal
Version: $version
Architecture: amd64
Section: utils
Priority: optional
Maintainer: CC Switch local build <noreply@localhost>
Depends: ${deps#shlibs:Depends=}, libwebkit2gtk-4.0-37 (>= 2.38), libsoup2.4-1 (>= 2.70), libayatana-appindicator3-1 | libappindicator3-1
Provides: cc-switch
Conflicts: cc-switch
Replaces: cc-switch
Homepage: https://github.com/farion1231/cc-switch
Description: CC Switch desktop for Ubuntu 20.04 (native WebKitGTK)
 Graphical provider manager built for Ubuntu 20.04 amd64.
EOF
deb="$out/cc-switch-focal_${version}_amd64.deb"
dpkg-deb --root-owner-group --build "$stage/pkg" "$stage/result.deb"
bash "$repo/scripts/focal/verify-deb.sh" "$stage/result.deb"
install -m644 "$stage/result.deb" "$deb"
echo "$deb"
