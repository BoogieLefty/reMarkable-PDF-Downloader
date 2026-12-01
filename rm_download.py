"""
Download all documents from a reMarkable via its USB web interface as PDFs.

Before running:
  - Connect the tablet with USB
  - Enable Settings -> Storage -> USB web interface
  - pip install requests
"""
import os
import re
import sys

import requests

DEFAULT_IP = "10.11.99.1"  # fixed address of the USB web interface


def safe(name):
    """Make a string safe to use as a Windows file/folder name."""
    name = re.sub(r'[<>:"/\\|?*]', "_", name).strip().rstrip(".")
    return name or "unnamed"


def unique_path(path):
    """Add (2), (3), ... if a file with this name already exists."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{base} ({n}){ext}"):
        n += 1
    return f"{base} ({n}){ext}"


def ask_settings():
    print("reMarkable PDF downloader\n")

    out = input("Output folder (will be created if needed): ").strip().strip('"')
    while not out:
        out = input("Please enter an output folder: ").strip().strip('"')
    out = os.path.abspath(out)

    ip = input(f"reMarkable IP address [{DEFAULT_IP}]: ").strip()
    if not ip:
        ip = DEFAULT_IP
    ip = ip.replace("http://", "").replace("https://", "").rstrip("/")

    return out, f"http://{ip}"


def check_connection(base):
    try:
        r = requests.get(f"{base}/documents/", timeout=10)
        r.raise_for_status()
        r.json()
        return True
    except Exception as e:
        print(f"\nCould not reach the reMarkable at {base}")
        print(f"Reason: {e}")
        print("Check that the USB cable is connected, the USB web interface")
        print("is enabled (Settings -> Storage), and the IP address is correct.")
        return False


def walk(base, folder_id, path, stats):
    try:
        items = requests.get(f"{base}/documents/{folder_id}", timeout=30).json()
    except Exception as e:
        print(f"FAIL listing folder {folder_id}: {e}")
        stats["failed"] += 1
        return

    for it in items:
        # The tablet's own spelling is "VissibleName"; fall back just in case.
        raw_name = it.get("VissibleName") or it.get("VisibleName") or it["ID"]
        name = safe(raw_name)

        if it.get("Type") == "CollectionType":
            walk(base, it["ID"], os.path.join(path, name), stats)
            continue

        os.makedirs(path, exist_ok=True)
        target = unique_path(os.path.join(path, name + ".pdf"))
        try:
            r = requests.get(f"{base}/download/{it['ID']}/placeholder", timeout=300)
            if r.ok:
                with open(target, "wb") as f:
                    f.write(r.content)
                print("ok  ", target)
                stats["ok"] += 1
            else:
                print("FAIL", target, r.status_code)
                stats["failed"] += 1
        except Exception as e:
            print("FAIL", target, e)
            stats["failed"] += 1


def main():
    out, base = ask_settings()
    if not check_connection(base):
        sys.exit(1)

    os.makedirs(out, exist_ok=True)
    stats = {"ok": 0, "failed": 0}
    walk(base, "", out, stats)
    print(f"\nDone. {stats['ok']} downloaded, {stats['failed']} failed.")
    print(f"Output: {out}")


if __name__ == "__main__":
    main()
