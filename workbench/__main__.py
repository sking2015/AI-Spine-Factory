import argparse
import json
import socket
import threading
import time
import webbrowser

from .lifecycle import HOST, PORT, ROOT, URL, bind, call, publish, remove, running


def launch(record):
    for _ in range(50):
        try:
            if running() == record:
                webbrowser.open(URL)
                return
        except RuntimeError:
            return
        time.sleep(0.15)


def serve(browser):
    import uvicorn

    from .server import app

    if not (ROOT / "dist/index.html").is_file():
        raise RuntimeError("Run install.bat first")
    server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT, proxy_headers=False))
    with socket.socket() as sock:
        bind(sock)
        sock.listen()
        record = publish()
        app.state.instance = record
        app.state.server = server
        try:
            if browser:
                threading.Thread(target=launch, args=(record,), daemon=True).start()
            server.run(sockets=[sock])
        finally:
            remove(json.dumps(record).encode())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", nargs="?", default="start", choices=["start", "stop", "restart", "status"]
    )
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    record = running()
    if args.action == "status":
        print(f"Workbench running at {URL} (PID {record['pid']})" if record else "Workbench stopped.")
        return
    if args.action in ("stop", "restart"):
        if record:
            call("shutdown", record["key"])
            for _ in range(100):
                time.sleep(0.1)
                try:
                    if not running():
                        break
                except RuntimeError:
                    # The old listener may be between shutdown and socket close.
                    continue
            else:
                raise RuntimeError("Shutdown timed out. No forced termination was attempted.")
        print("Workbench stopped.")
        if args.action == "stop":
            return
    elif record:
        print(f"Workbench already running at {URL} (PID {record['pid']})")
        if not args.no_browser:
            webbrowser.open(URL)
        return
    serve(not args.no_browser)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as e:
        raise SystemExit(str(e)) from e
