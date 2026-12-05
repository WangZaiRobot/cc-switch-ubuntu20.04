#!/usr/bin/env bash
# Verify the native package on an amd64 Ubuntu 20.04 desktop.
set -euo pipefail
deb=${1:?usage: verify-deb.sh PATH_TO_DEB}
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT

dpkg-deb -x "$deb" "$root"
test "$(dpkg-deb -f "$deb" Architecture)" = amd64
binary="$root/usr/bin/cc-switch"
test -x "$binary"
needed=$(readelf -d "$binary")
for lib in libwebkit2gtk-4.0.so.37 libjavascriptcoregtk-4.0.so.18 libsoup-2.4.so.1; do
  if ! grep -Fq "[$lib]" <<<"$needed"; then
    echo "Missing native Focal dependency: $lib" >&2
    exit 1
  fi
done
if grep -Eq 'lib(webkit2gtk-4\.1|javascriptcoregtk-4\.1|soup-3\.0|ssl\.so\.3|crypto\.so\.3)' <<<"$needed"; then
  echo "Found a dependency from a newer Ubuntu release" >&2
  exit 1
fi
glibc=$(readelf -W --version-info "$binary" | grep -oE 'GLIBC_[0-9.]+' | sort -Vu | tail -1)
dpkg --compare-versions "${glibc#GLIBC_}" le 2.31
symbols=$(readelf -W --dyn-syms "$binary")
if grep -Eq 'UND +wl_proxy_marshal_flags(@|$)' <<<"$symbols"; then
  echo "The desktop requires Wayland 1.20 at startup. Focal provides 1.18." >&2
  exit 1
fi
ldd -r "$binary" > "$root/links" 2>&1
if grep -E 'not found|undefined symbol' "$root/links" >&2; then exit 1; fi
grep -Eq '^Exec=/usr/bin/cc-switch( |$)' "$root/usr/share/applications/cc-switch.desktop"
echo "Verified $(dpkg-deb -f "$deb" Package Version | xargs) on $(uname -m) ($glibc)."
