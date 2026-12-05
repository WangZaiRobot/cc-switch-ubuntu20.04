"""Test the rendered desktop and Antigravity terminal in a disposable Focal session."""
import json
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def webdriver(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = Request("http://127.0.0.1:4444" + path, data=body,
                  headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=70) as response:
            return json.load(response)["value"]
    except HTTPError as exc:
        raise RuntimeError(exc.read().decode()) from exc


def wait_for(check, description, seconds=35):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (ConnectionError, URLError):
            pass
        time.sleep(0.25)
    raise RuntimeError("Timed out waiting for " + description)


def inside():
    project = Path.home() / "test project with spaces"
    project.mkdir()
    stub = Path.home() / ".local/bin/agy"
    stub.parent.mkdir(parents=True)
    stub.write_text("""#!/usr/bin/python3
import json, os, pathlib, sys
arg = next(a for a in sys.argv[1:] if a.startswith('--gemini_dir='))
config = pathlib.Path(arg.split('=', 1)[1]) / 'config/config.json'
gateway = json.loads(config.read_text())['gateway']
pathlib.Path('/tmp/terminal.json').write_text(json.dumps({
    'cwd': os.getcwd(), 'url': gateway['url'], 'key': gateway['apiKey'],
    'vte': os.environ.get('VTE_VERSION'), 'key_in_env': 'GEMINI_API_KEY' in os.environ,
}))
""")
    stub.chmod(0o755)
    (Path.home() / ".bashrc").write_text('export PATH="$HOME/.local/bin:$PATH"\n')
    Path(os.environ["XDG_RUNTIME_DIR"]).mkdir(mode=0o700, exist_ok=True)
    with subprocess.Popen(["/tools/Xvfb", ":91", "-ac", "-nolisten", "tcp",
                           "-screen", "0", "1280x900x24"]) as display:
        try:
            wait_for(lambda: subprocess.run(["xdpyinfo"], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL).returncode == 0, "X11")
            with subprocess.Popen(["/tools/WebKitWebDriver", "--port=4444"]) as driver:
                try:
                    wait_for(lambda: webdriver("/status"), "WebKitWebDriver")
                    session = webdriver("/session", {"capabilities": {"alwaysMatch": {
                        "webkitgtk:browserOptions": {"binary": "/app/cc-switch"}
                    }}})["sessionId"]
                    prefix = "/session/" + session + "/execute/"

                    def js(script, args=None, asynchronous=False):
                        return webdriver(prefix + ("async" if asynchronous else "sync"),
                                         {"script": script, "args": args or []})

                    wait_for(lambda: js("return document.querySelectorAll('#root button').length >= 2"),
                             "the rendered React interface")
                    print("Rendered desktop:", js("return [document.title, location.href, document.querySelectorAll('#root button').length]"), flush=True)
                    provider = {"id": "focal-smoke", "name": "Test relay", "category": "custom",
                                "settingsConfig": {"env": {"GEMINI_API_KEY": "focal-fixture",
                                "GOOGLE_GEMINI_BASE_URL": "https://relay.invalid"}}}
                    def invoke(command, payload):
                        result = js("""
                            const [command, payload, done] = arguments;
                            window.__TAURI_INTERNALS__.invoke(command, payload)
                              .then(value => done({value}), error => done({error: String(error)}));
                        """, [command, payload], True)
                        if "error" in result:
                            raise RuntimeError(command + ": " + result["error"])
                        return result["value"]

                    invoke("add_provider", {"app": "agy", "provider": provider, "addToLive": False})
                    if provider["id"] not in invoke("get_providers", {"app": "agy"}):
                        raise RuntimeError("Provider did not survive an IPC round trip")
                    invoke("open_provider_terminal", {"app": "agy", "providerId": provider["id"],
                                                      "cwd": str(project)})
                    receipt = Path("/tmp/terminal.json")
                    wait_for(receipt.is_file, "the native GNOME Terminal to run agy")
                    got = json.loads(receipt.read_text())
                    if (got["cwd"] != str(project) or not got["vte"] or got["key_in_env"]
                            or got["key"] != "focal-fixture" or got["url"] != "https://relay.invalid"):
                        raise RuntimeError(f"Incorrect test terminal environment: {got}")
                    print("GNOME Terminal opened the selected folder and received the test provider.", flush=True)
                finally:
                    driver.terminate()
        finally:
            display.terminate()


def main():
    if sys.argv[1:] == ["--inside"]:
        inside()
        return
    if len(sys.argv) != 2:
        sys.exit("usage: python3 smoke.py /path/to/cc-switch")
    home = pwd.getpwuid(os.getuid()).pw_dir
    cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--ro-bind", "/usr", "/usr",
           "--symlink", "usr/bin", "/bin", "--symlink", "usr/sbin", "/sbin",
           "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
           "--ro-bind", "/etc", "/etc", "--proc", "/proc", "--dev", "/dev",
           "--tmpfs", "/tmp", "--tmpfs", "/run", "--tmpfs", "/var", "--dir", "/var/tmp",
           "--tmpfs", "/home", "--dir", home, "--ro-bind", str(Path(sys.argv[1]).resolve()), "/app/cc-switch",
           "--ro-bind", str(Path(__file__).resolve()), "/suite/smoke.py"]
    for program in ("Xvfb", "WebKitWebDriver"):
        path = os.environ.get(program.upper()) or shutil.which(program)
        if not path:
            sys.exit("Missing test tool: " + program)
        cmd.extend(["--ro-bind", path, "/tools/" + program])
    cmd += ["--chdir", "/tmp", "/usr/bin/env", "-i", "HOME=" + home, "LANG=C.UTF-8",
            "PATH=" + home + "/.local/bin:/usr/local/bin:/usr/bin:/bin", "SHELL=/bin/bash",
            "XDG_RUNTIME_DIR=/run/desktop", "DISPLAY=:91", "GDK_BACKEND=x11", "LIBGL_ALWAYS_SOFTWARE=1",
            "TAURI_WEBVIEW_AUTOMATION=true", "/bin/sh", "-ec",
            'install -d -m 700 "$XDG_RUNTIME_DIR"; install -d -m 1777 /tmp/.X11-unix; '
            'exec dbus-run-session -- /usr/bin/python3 /suite/smoke.py --inside']
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
