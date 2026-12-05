"""Apply the Focal dependency patches in a private build tree."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen

here = Path(__file__).resolve().parent
work = Path(sys.argv[1]).resolve()
metadata = json.loads((work / "metadata.json").read_text())
packages = {p["name"]: p for p in metadata["packages"]}
versions = {
    "webkit2gtk": "2.0.2",
    "webkit2gtk-sys": "2.0.2",
    "javascriptcore-rs-sys": "1.1.1",
    "tauri": "2.10.3",
    "tauri-runtime": "2.10.1",
    "tauri-runtime-wry": "2.10.1",
    "wry": "0.54.3",
}

for name, tested in versions.items():
    actual = packages[name]["version"]
    if actual != tested:
        sys.exit(f"Review scripts/focal/webkit40.patch for {name} {actual} (tested {tested}).")

sources = work / "crates"
sources.mkdir(exist_ok=True)
for name in versions:
    original = Path(packages[name]["manifest_path"]).parent
    subprocess.run(["rsync", "-a", "--delete", str(original) + "/", str(sources / name) + "/"], check=True)

# The upstream Tauri lockfile contains only the Soup 3 bindings.
archive = work / "soup2-sys-0.2.0.crate"
digest = "009ef427103fcb17f802871647a7fa6c60cbb654b4c4e4c0ac60a31c5f6dc9cf"
if not archive.exists():
    with urlopen("https://static.crates.io/crates/soup2-sys/soup2-sys-0.2.0.crate", timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        sys.exit("Invalid checksum for soup2-sys")
    archive.write_bytes(data)
if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
    sys.exit(f"Invalid checksum for {archive}")
soup_sys = sources / "soup2-sys"
soup_sys.mkdir(exist_ok=True)
subprocess.run(["tar", "xf", str(archive), "--strip-components=1", "-C", str(soup_sys)], check=True)
with (here / "webkit40.patch").open() as patch:
    subprocess.run(["patch", "--batch", "--fuzz=0", "-p1"], cwd=sources, stdin=patch, check=True)

paths = {name: sources / name for name in versions}
paths.update({"soup2-sys": soup_sys, "cc-switch-soup2": here / "soup"})
manifest = work / "source/src-tauri/Cargo.toml"
with manifest.open("a") as out:
    out.write("\n[patch.crates-io]\n")
    for name, path in sorted(paths.items()):
        out.write(f"{name} = {{ path = {json.dumps(str(path))} }}\n")
