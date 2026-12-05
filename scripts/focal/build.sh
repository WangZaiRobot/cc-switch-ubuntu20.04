#!/usr/bin/env bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
cd "$repo"
. /etc/os-release
if [[ "$ID" != ubuntu || "$VERSION_ID" != 20.04 || "$(dpkg --print-architecture)" != amd64 ]]; then
  echo "Build on Ubuntu 20.04 amd64 to use its glibc, WebKitGTK and OpenSSL." >&2
  exit 1
fi
work=$(realpath -m "${FOCAL_BUILD_DIR:-$repo/src-tauri/target/focal}")
mkdir -p "$work/source/src-tauri"
exec 9>"$work/build.lock"
flock 9

if ! pkg-config --exists 'webkit2gtk-4.0 >= 2.38' 'libsoup-2.4 >= 2.70'; then
  python3 scripts/focal/dev-libs.py "$work/sysroot"
  libdir="$work/sysroot/usr/lib/$(dpkg-architecture -qDEB_HOST_MULTIARCH)"
  export PKG_CONFIG_PATH="$libdir/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
  export LIBRARY_PATH="$libdir${LIBRARY_PATH:+:$LIBRARY_PATH}"
fi
pkg-config --print-errors --exists 'webkit2gtk-4.0 >= 2.38' 'libsoup-2.4 >= 2.70' 'gtk+-3.0 >= 3.24' openssl

rsync -a --delete --exclude=/target/ src-tauri/ "$work/source/src-tauri/"
rsync -a --delete src tests assets docs "$work/source/"
cp -p package.json pnpm-lock.yaml pnpm-workspace.yaml tsconfig.json tsconfig.node.json \
  tailwind.config.cjs postcss.config.cjs vite.config.ts rust-toolchain.toml "$work/source/"
if command -v pnpm >/dev/null; then
  pnpm_cmd=(pnpm)
else
  pnpm_cmd=(corepack pnpm)
fi
(
  cd "$work/source"
  "${pnpm_cmd[@]}" install --frozen-lockfile
  "${pnpm_cmd[@]}" run build:renderer --target safari15
)

export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$work/target}"
cargo metadata --locked --manifest-path src-tauri/Cargo.toml --format-version 1 \
  --filter-platform x86_64-unknown-linux-gnu > "$work/metadata.json"
python3 scripts/focal/prepare.py "$work"
manifest="$work/source/src-tauri/Cargo.toml"
# Record the local path overrides in the private copy of the upstream lockfile.
cargo metadata --offline --manifest-path "$manifest" --format-version 1 \
  --filter-platform x86_64-unknown-linux-gnu > /dev/null
export CARGO_PROFILE_RELEASE_LTO="${CARGO_PROFILE_RELEASE_LTO:-false}"
export CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-6}"
cargo test --locked --release --manifest-path "$manifest" -p cc-switch-soup2 --lib
cargo build --locked --release --manifest-path "$manifest" --features tauri/custom-protocol --bin cc-switch

version=$(node -p 'require("./package.json").version')
count=$(git rev-list --count HEAD)
revision=$(git rev-parse --short=10 HEAD)
bash scripts/focal/package.sh "$CARGO_TARGET_DIR/release/cc-switch" \
  "$version+git$count.$revision-1~focal1" "${FOCAL_OUTPUT_DIR:-$work/packages}"
