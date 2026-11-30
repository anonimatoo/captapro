import argparse
import json
import os
import secrets
import threading
import urllib.request
import webbrowser
from time import sleep

import uvicorn

from .db import path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    directory = path().parent
    directory.mkdir(parents=True, exist_ok=True)
    state = directory / "process.json"
    stop = directory / "stop"
    token = secrets.token_hex(20)
    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=8765, access_log=False))

    def manage():
        while not server.started and not server.should_exit:
            sleep(0.1)
        if not server.started:
            return
        temporary = state.with_name(f"process-{os.getpid()}.tmp")
        temporary.write_text(json.dumps({"pid": os.getpid(), "token": token}), encoding="utf-8")
        temporary.replace(state)
        if args.open:
            try:
                with urllib.request.urlopen("http://127.0.0.1:8765/api/health", timeout=5) as response:
                    if json.load(response)["status"] == "ok":
                        webbrowser.open("http://127.0.0.1:8765")
            except OSError:
                pass
        while not server.should_exit:
            if stop.exists() and stop.read_text(encoding="ascii").strip() == token:
                server.should_exit = True
                break
            sleep(0.25)

    watcher = threading.Thread(target=manage, daemon=True)
    watcher.start()
    try:
        server.run()
    finally:
        server.should_exit = True
        watcher.join(timeout=6)
        if state.exists() and json.loads(state.read_text(encoding="utf-8"))["token"] == token:
            state.unlink()
            stop.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
