import io
import multiprocessing
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

HOST = "127.0.0.1"
DEFAULT_PORT = 8100
SERVER_ERROR = []


class SafeStream(io.TextIOBase):
    def write(self, s):
        return len(s) if s else 0
    def flush(self):
        pass
    def isatty(self):
        return False


if sys.stdout is None:
    sys.stdout = SafeStream()
if sys.stderr is None:
    sys.stderr = SafeStream()


def _is_port_bindable(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((HOST, port))
            return True
        except OSError:
            return False


def get_available_port(preferred_port: int = DEFAULT_PORT) -> int:
    for p in range(preferred_port, preferred_port + 30):
        if _is_port_bindable(p):
            return p
    return preferred_port


def run_server(port: int):
    try:
        import uvicorn
        from backend.server import app
        uvicorn.run(app, host=HOST, port=port, log_level="warning", access_log=False)
    except Exception as e:
        SERVER_ERROR.append(str(e))


def wait_for_server(base_url: str, timeout: int = 20) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if SERVER_ERROR:
            return False
        try:
            with urllib.request.urlopen(f"{base_url}/api/health", timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def launch_window(base_url: str) -> bool:
    try:
        import webview
        webview.create_window(
            title="StreamMix Multi-Platform Downloader (YT / Twitch / IG / FB / X)",
            url=base_url,
            width=1200,
            height=820,
            min_size=(920, 620),
            background_color="#0b0f19",
            text_select=True,
        )
        webview.start(gui="edgechromium", debug=False)
        return True
    except Exception as e:
        print(f"WebView2 note: {e}")

    profile = os.path.join(os.path.expanduser("~"), ".streammix_dl", "app_profile")
    os.makedirs(profile, exist_ok=True)
    for exe in (
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
    ):
        if os.path.exists(exe):
            proc = subprocess.Popen([
                exe, f"--app={base_url}", f"--user-data-dir={profile}",
                "--no-first-run", "--no-default-browser-check", "--window-size=1200,820"
            ])
            proc.wait()
            return True

    webbrowser.open(base_url)
    return False


def main():
    port = get_available_port(DEFAULT_PORT)
    base_url = f"http://{HOST}:{port}"
    t = threading.Thread(target=run_server, args=(port,), daemon=True)
    t.start()

    if not wait_for_server(base_url):
        print(f"Downloader server failed to start: {SERVER_ERROR}", file=sys.stderr)
        sys.exit(1)

    blocking = launch_window(base_url)
    if not blocking:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass

    try:
        from backend.manager import download_manager
        download_manager.cancel_all()
    except Exception:
        pass
    sys.exit(0)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
