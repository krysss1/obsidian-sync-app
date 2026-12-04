import json
import os
import platform
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

API_URL = "https://api.github.com/repos/desktop/dugite-native/releases/latest"


def pick_suffix() -> str:
    sys_name = platform.system().lower()
    machine = platform.machine().lower()
    if sys_name == "windows":
        return "windows-x64.tar.gz"
    if sys_name == "linux":
        return "ubuntu-arm64.tar.gz" if machine in ("aarch64", "arm64") else "ubuntu-x64.tar.gz"
    if sys_name == "darwin":
        return "macOS-arm64.tar.gz" if machine == "arm64" else "macOS-x64.tar.gz"
    raise RuntimeError(f"Unsupported platform: {sys_name} {machine}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/fetch_git.py <target_dir>")
        sys.exit(1)

    target = Path(sys.argv[1]).resolve()
    target.mkdir(parents=True, exist_ok=True)
    suffix = pick_suffix()

    headers = {"User-Agent": "obsidian-sync-builder"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(API_URL, headers=headers)
    with urllib.request.urlopen(req) as resp:
        release = json.loads(resp.read().decode("utf-8"))

    asset_url = next(
        (
            asset["browser_download_url"]
            for asset in release["assets"]
            if asset["name"].endswith(suffix)
        ),
        None,
    )
    if not asset_url:
        raise RuntimeError(f"Не найден архив {suffix} в последнем релизе dugite-native")

    print(f"Downloading {asset_url}...")
    with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as tmp:
        tmp_path = Path(tmp.name)

    try:
        dl_req = urllib.request.Request(
            asset_url, headers={"User-Agent": "obsidian-sync-builder"}
        )
        with urllib.request.urlopen(dl_req) as r, tmp_path.open("wb") as f:
            while chunk := r.read(256 * 1024):
                f.write(chunk)

        tar_cmd = "tar.exe" if platform.system().lower() == "windows" else "tar"
        subprocess.run([tar_cmd, "-xzf", str(tmp_path), "-C", str(target)], check=True)
        print(f"Portable Git extracted to {target}")
    finally:
        tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
