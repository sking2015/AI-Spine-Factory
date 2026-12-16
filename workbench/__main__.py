import argparse
import threading
import time
import webbrowser
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn

from .server import HERE, app

URL = "http://127.0.0.1:8765/"


def ready():
    try:
        with urlopen(URL, timeout=0.4) as r:
            return b"Spine Factory" in r.read(1024)
    except URLError:
        return False


def launch():
    for _ in range(50):
        if ready():
            webbrowser.open(URL)
            return
        time.sleep(0.15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not (HERE / "dist/index.html").is_file():
        raise SystemExit("Run install.bat first")
    if ready():
        if not args.no_browser:
            webbrowser.open(URL)
    else:
        if not args.no_browser:
            threading.Thread(target=launch, daemon=True).start()
        uvicorn.run(app, host="127.0.0.1", port=8765, proxy_headers=False)
