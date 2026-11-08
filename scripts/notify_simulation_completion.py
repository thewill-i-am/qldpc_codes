"""Detached, retrying ntfy watcher; notification bodies contain generic status only."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time

MESSAGES = {
    "test": "Notification test: completion alerts are configured. Simulations are still running.",
    "complete": "Simulation campaign finished. Results and reports are ready for review.",
    "export_failed": "Simulation campaign finished, but report export needs attention.",
    "stopped": "Simulation campaign stopped before completion. Please check the local logs.",
}


def identity(pid):
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return None if fields[0] == "Z" else fields[19]
    except (OSError, IndexError):
        return None


def save(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2)+"\n")
    os.replace(temporary, path)


def publish(topic, kind):
    # --disable prevents curlrc from silently adding headers or other local data.
    result = subprocess.run(["curl", "--disable", "--silent", "--show-error", "--fail-with-body",
        "--connect-timeout", "10", "--max-time", "30", "--header", "Title: Simulation update",
        "--header", "Priority: high", "--data-binary", MESSAGES[kind], f"https://ntfy.sh/{topic}"],
        capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"curl failed with exit code {result.returncode}")
    response = json.loads(result.stdout)
    if response.get("event") != "message" or response.get("message") != MESSAGES[kind] or not response.get("id"):
        raise RuntimeError("ntfy did not acknowledge the expected message")
    return dict(id=response["id"], time=response.get("time"), kind=kind, message=MESSAGES[kind])


def outcome(run, record, alive):
    if (run / "closure.json").exists():
        if (record / "EXPORT_MANIFEST.json").exists():
            return "complete"
        if not alive:
            return "export_failed"
    elif not alive:
        return "stopped"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    run = Path(config["run"])
    record = Path(config["record"])
    topic = config["topic"]
    import uuid
    if str(uuid.UUID(topic)) != topic:
        raise ValueError("Expected the supplied UUID topic")
    if args.test:
        receipt = publish(topic, "test")
        save(run / "notification_test_receipt.json", receipt)
        print("Test notification acknowledged by ntfy.", flush=True)
        return
    with (run / "notification.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (run / "notification_receipt.json").exists():
            return
        save(run / "notification_watcher.json", dict(pid=os.getpid(), status="WATCHING",
             controller_pid=config["controller_pid"], source=str(Path(__file__).resolve())))
        while True:
            alive = identity(config["controller_pid"]) == config["controller_start_ticks"]
            kind = outcome(run, record, alive)
            if kind is not None:
                break
            time.sleep(10)
        attempts = 0
        while True:
            attempts += 1
            try:
                receipt = publish(topic, kind)
                save(run / "notification_receipt.json", dict(**receipt, attempts=attempts))
                save(run / "notification_watcher.json", dict(pid=os.getpid(), status="DELIVERED", kind=kind, attempts=attempts))
                print(f"Notification acknowledged by ntfy: {kind}", flush=True)
                return
            except Exception as error:
                save(run / "notification_watcher.json", dict(pid=os.getpid(), status="RETRYING", kind=kind,
                     attempts=attempts, error=str(error)))
                time.sleep(min(300, 15*attempts))


if __name__ == "__main__":
    main()
