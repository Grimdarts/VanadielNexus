"""Self-update from GitHub Releases. Only the exe is replaced; data/ is never touched."""
import json
import os
import re
import subprocess
import time
import urllib.request

GITHUB_REPO = "Grimdarts/VanadielNexus"
ASSET_NAME = "vanadielnexus.exe"
MIN_EXE_BYTES = 1_000_000
CHUNK_BYTES = 256 * 1024


def version_tuple(ver: str) -> tuple:
    return tuple(int(p) for p in re.findall(r"\d+", ver or "")[:3]) or (0,)


def is_newer(latest: str, current: str) -> bool:
    return version_tuple(latest) > version_tuple(current)


def pick_asset(release: dict):
    return next((a for a in release.get("assets", []) if a.get("name", "").lower() == ASSET_NAME), None)


def fetch_latest_release(timeout: float = 10) -> dict:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "VanadielNexus"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def check(current_version: str):
    """Returns {'version', 'url', 'notes', 'page'} when a newer release with an exe exists, else None.

    'page' is the release's GitHub page, or '' when GitHub didn't give one."""
    release = fetch_latest_release()
    latest = release.get("tag_name", "").lstrip("vV")
    asset = pick_asset(release)
    if asset and is_newer(latest, current_version):
        page = release.get("html_url") or ""
        if not page.startswith(f"https://github.com/{GITHUB_REPO}/"):
            page = ""   # only ever open this repo's own release page
        return {"version": latest, "url": asset["browser_download_url"], "notes": release.get("body") or "",
                "page": page}
    return None


def swap_script(new_path: str, exe_path: str) -> str:
    """Windows can't overwrite a running exe: this waits for the app to exit, swaps, and relaunches."""
    return (
        "@echo off\r\n"
        "set n=0\r\n"
        ":retry\r\n"
        f'move /Y "{new_path}" "{exe_path}" >nul 2>&1 && goto done\r\n'
        "set /a n+=1\r\n"
        "if %n% geq 60 goto done\r\n"
        "timeout /t 1 /nobreak >nul\r\n"
        "goto retry\r\n"
        ":done\r\n"
        f'start "" "{exe_path}"\r\n'
        'del "%~f0"\r\n'
    )


class UpdateCancelled(Exception):
    """The player pressed Cancel while the update downloaded."""


def _total_size(resp, start: int):
    """Full file size from a 200 or 206 response, or None when the server didn't say."""
    if resp.status == 206:
        m = re.search(r"/(\d+)\s*$", resp.headers.get("Content-Range", ""))
        return int(m.group(1)) if m else None
    length = resp.headers.get("Content-Length")
    return int(length) if length and length.isdigit() else None


def _download(url: str, path: str, progress, cancelled, attempts: int, timeout: float, wait) -> None:
    """Downloads url into path. A dropped connection resumes where it stopped (HTTP Range), up to
    `attempts` tries in a row without progress. Raises the last error when every try fails."""
    total = None
    failures = 0
    while True:
        done = os.path.getsize(path) if os.path.exists(path) else 0
        if total is not None and done >= total:
            return
        headers = {"User-Agent": "VanadielNexus"}
        if done:
            headers["Range"] = f"bytes={done}-"
        before = done
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as resp:
                if done and resp.status != 206:   # server ignored the Range: start the file over
                    done = 0
                total = _total_size(resp, done) or total
                with open(path, "ab" if done else "wb") as out:
                    while True:
                        if cancelled():
                            raise UpdateCancelled()
                        chunk = resp.read(CHUNK_BYTES)
                        if not chunk:
                            break
                        out.write(chunk)
                        done += len(chunk)
                        progress(done, total)
            if total is None or done >= total:
                return
            raise ConnectionError(f"The download stopped at {done:,} of {total:,} bytes.")
        except UpdateCancelled:
            raise
        except Exception:
            if cancelled():
                raise UpdateCancelled()
            failures = 0 if done > before else failures + 1
            if failures >= attempts:
                raise
            for _ in range(min(2 ** failures, 10) * 4):   # wait before retrying, still answering Cancel
                if cancelled():
                    raise UpdateCancelled()
                wait(0.25)


def download_and_stage(url: str, exe_path: str, progress=None, cancelled=None,
                       attempts: int = 4, timeout: float = 30, wait=time.sleep) -> str:
    """Downloads the new exe next to the current one and writes the swap script. Returns the script path.

    progress(done_bytes, total_bytes_or_None) is called as the file comes in; cancelled() returning True
    stops the download with UpdateCancelled. A dropped connection picks up where it stopped."""
    new_path = exe_path + ".new"
    progress = progress or (lambda done, total: None)
    cancelled = cancelled or (lambda: False)
    try:
        if os.path.exists(new_path):
            os.remove(new_path)   # never resume onto a file left by an older app
        _download(url, new_path, progress, cancelled, attempts, timeout, wait)
        if os.path.getsize(new_path) < MIN_EXE_BYTES:
            raise RuntimeError("Downloaded file is too small; update cancelled.")
    except Exception:
        if os.path.exists(new_path):
            os.remove(new_path)
        raise
    cmd_path = os.path.join(os.path.dirname(exe_path), "_vn_update.cmd")
    with open(cmd_path, "w", encoding="utf-8") as f:
        f.write(swap_script(new_path, exe_path))
    return cmd_path


def clean_child_env(env=None) -> dict:
    """Environment for the relaunched exe without the running app's PyInstaller state.

    A onefile exe passes _PYI_*/_MEIPASS2 variables to its children. If the new exe inherits them it
    thinks it is a child of the old one and looks for python3XX.dll in the old app's temp folder, which
    is gone once the old app exits ("Failed to load Python DLL").
    """
    env = dict(os.environ if env is None else env)
    for key in list(env):
        if key.upper().startswith("_PYI_") or key.upper() == "_MEIPASS2":
            del env[key]
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def launch_swap(cmd_path: str) -> None:
    subprocess.Popen(
        ["cmd", "/c", cmd_path],
        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS,
        close_fds=True,
        env=clean_child_env(),
    )
