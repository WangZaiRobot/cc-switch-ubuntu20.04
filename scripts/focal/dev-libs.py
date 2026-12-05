"""Extract missing WebKit development files locally using the host's APT indexes."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit
from urllib.request import urlopen

root = Path(sys.argv[1]).resolve()
downloads = root / "downloads"
downloads.mkdir(parents=True, exist_ok=True)
multiarch = subprocess.check_output(["dpkg-architecture", "-qDEB_HOST_MULTIARCH"], text=True).strip()
libdir = root / "usr/lib" / multiarch
packages = ("libwebkit2gtk-4.0-dev", "libjavascriptcoregtk-4.0-dev", "libsoup2.4-dev",
            "libpsl-dev", "libbrotli-dev")
for pkg in packages:
    entries = subprocess.check_output(["apt-get", "--print-uris", "download", pkg], text=True)
    records = [shlex.split(line) for line in entries.splitlines() if line.startswith("'")]
    if len(records) != 1 or len(records[0]) != 4:
        sys.exit(f"Cannot resolve a checksummed APT package for {pkg}")
    url, filename, _, checksum = records[0]
    algorithm, _, expected = checksum.partition(":")
    if algorithm not in ("SHA256", "SHA512"):
        sys.exit(f"Unsupported APT checksum for {pkg}: {algorithm}")
    target = downloads / Path(filename).name
    if not target.exists():
        parts = urlsplit(url)
        if parts.scheme == "http":
            url = urlunsplit(parts._replace(scheme="https"))
        with urlopen(url, timeout=60) as response:
            data = response.read()
        if hashlib.new(algorithm.lower(), data).hexdigest() != expected:
            sys.exit(f"Invalid APT checksum for {pkg}")
        target.write_bytes(data)
    if hashlib.new(algorithm.lower(), target.read_bytes()).hexdigest() != expected:
        sys.exit(f"Invalid APT checksum for {target}")
    subprocess.run(["dpkg-deb", "-x", str(target), str(root)], check=True)

# Keep pkg-config and the linker pointed at the extracted headers and the
# installed, versioned runtime libraries. GTK and OpenSSL come from the host.
for pc in (libdir / "pkgconfig").glob("*.pc"):
    contents = pc.read_text().replace("prefix=/usr\n", f"prefix={root}/usr\n")
    pc.write_text(contents.replace("libdir=/usr/lib/", "libdir=${prefix}/lib/"))
for link in libdir.glob("*.so"):
    if link.is_symlink() and not link.exists():
        soname = Path(os.readlink(link)).name
        runtime = Path("/usr/lib") / multiarch / soname
        if runtime.exists():
            (libdir / soname).symlink_to(runtime)
