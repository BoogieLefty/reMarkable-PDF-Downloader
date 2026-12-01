"""
reMarkable PDF Downloader (GUI)

Downloads all documents from a reMarkable via its USB web interface as PDFs.

Before running:
  - Connect the tablet with USB
  - Enable Settings -> Storage -> USB web interface
  - pip install requests
"""
import os
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("reMarkable PDF Downloader")
        self.geometry("720x500")
        self.minsize(560, 380)

        self.msgs = queue.Queue()
        self.stop_event = threading.Event()
        self.worker = None

        self.out_var = tk.StringVar()
        self.ip_var = tk.StringVar(value=DEFAULT_IP)

        self._build_ui()
        self.after(100, self._poll)

    # ---------- UI ----------
    def _build_ui(self):
        pad = {"padx": 10, "pady": 5}
        frm = ttk.Frame(self)
        frm.pack(fill="both", expand=True, padx=5, pady=5)
        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(4, weight=1)

        ttk.Label(frm, text="Output folder:").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(frm, textvariable=self.out_var).grid(row=0, column=1, sticky="ew", **pad)
        ttk.Button(frm, text="Browse...", command=self._browse).grid(row=0, column=2, **pad)

        ttk.Label(frm, text="reMarkable IP:").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(frm, textvariable=self.ip_var, width=20).grid(row=1, column=1, sticky="w", **pad)
        ttk.Button(frm, text="Reset", command=lambda: self.ip_var.set(DEFAULT_IP)).grid(
            row=1, column=2, **pad
        )

        btns = ttk.Frame(frm)
        btns.grid(row=2, column=0, columnspan=3, sticky="w", **pad)
        self.start_btn = ttk.Button(btns, text="Start download", command=self._start)
        self.start_btn.pack(side="left", padx=(0, 8))
        self.stop_btn = ttk.Button(btns, text="Stop", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left")

        self.progress = ttk.Progressbar(frm, mode="determinate")
        self.progress.grid(row=3, column=0, columnspan=2, sticky="ew", **pad)
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(frm, textvariable=self.status_var).grid(row=3, column=2, sticky="e", **pad)

        log_frame = ttk.Frame(frm)
        log_frame.grid(row=4, column=0, columnspan=3, sticky="nsew", **pad)
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)
        self.log = tk.Text(log_frame, wrap="none", state="disabled", height=12)
        self.log.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(log_frame, command=self.log.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=sb.set)

    def _browse(self):
        folder = filedialog.askdirectory(title="Choose output folder")
        if folder:
            self.out_var.set(os.path.normpath(folder))

    def _log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ---------- control ----------
    def _start(self):
        out = self.out_var.get().strip().strip('"')
        ip = self.ip_var.get().strip().replace("http://", "").replace("https://", "").rstrip("/")
        if not out:
            messagebox.showwarning("Output folder", "Please choose an output folder first.")
            return
        if not ip:
            ip = DEFAULT_IP
            self.ip_var.set(ip)

        self.stop_event.clear()
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.progress.configure(value=0, maximum=1)
        self.status_var.set("Connecting...")
        self._log(f"--- Starting: {ip} -> {os.path.abspath(out)}")

        self.worker = threading.Thread(
            target=self._run, args=(os.path.abspath(out), f"http://{ip}"), daemon=True
        )
        self.worker.start()

    def _stop(self):
        self.stop_event.set()
        self.status_var.set("Stopping...")

    # ---------- worker thread ----------
    def _run(self, out, base):
        put = self.msgs.put
        try:
            try:
                r = requests.get(f"{base}/documents/", timeout=10)
                r.raise_for_status()
                r.json()
            except Exception as e:
                put(("log", f"Could not reach the reMarkable at {base}: {e}"))
                put(("log", "Check the USB cable, that the USB web interface is enabled "
                            "(Settings -> Storage), and the IP address."))
                put(("done", "Connection failed"))
                return

            put(("status", "Scanning documents..."))
            docs = []
            self._collect(base, "", out, docs)
            if self.stop_event.is_set():
                put(("done", "Stopped"))
                return

            total = len(docs)
            put(("log", f"Found {total} documents."))
            put(("progress", 0, max(total, 1)))

            ok = failed = 0
            for i, (doc_id, folder, name) in enumerate(docs, 1):
                if self.stop_event.is_set():
                    put(("done", f"Stopped. {ok} downloaded, {failed} failed."))
                    return
                put(("status", f"{i}/{total}"))
                os.makedirs(folder, exist_ok=True)
                target = unique_path(os.path.join(folder, name + ".pdf"))
                try:
                    r = requests.get(f"{base}/download/{doc_id}/placeholder", timeout=300)
                    if r.ok:
                        with open(target, "wb") as f:
                            f.write(r.content)
                        put(("log", f"ok    {target}"))
                        ok += 1
                    else:
                        put(("log", f"FAIL  {target} (HTTP {r.status_code})"))
                        failed += 1
                except Exception as e:
                    put(("log", f"FAIL  {target} ({e})"))
                    failed += 1
                put(("progress", i, total))

            put(("done", f"Done. {ok} downloaded, {failed} failed."))
        except Exception as e:
            put(("log", f"Unexpected error: {e}"))
            put(("done", "Error"))

    def _collect(self, base, folder_id, path, docs):
        if self.stop_event.is_set():
            return
        try:
            items = requests.get(f"{base}/documents/{folder_id}", timeout=30).json()
        except Exception as e:
            self.msgs.put(("log", f"FAIL listing folder {folder_id or '(root)'}: {e}"))
            return
        for it in items:
            raw = it.get("VissibleName") or it.get("VisibleName") or it["ID"]
            name = safe(raw)
            if it.get("Type") == "CollectionType":
                self._collect(base, it["ID"], os.path.join(path, name), docs)
            else:
                docs.append((it["ID"], path, name))

    # ---------- queue polling (main thread) ----------
    def _poll(self):
        try:
            while True:
                msg = self.msgs.get_nowait()
                kind = msg[0]
                if kind == "log":
                    self._log(msg[1])
                elif kind == "status":
                    self.status_var.set(msg[1])
                elif kind == "progress":
                    self.progress.configure(maximum=msg[2], value=msg[1])
                elif kind == "done":
                    self.status_var.set(msg[1])
                    self._log(f"--- {msg[1]}")
                    self.start_btn.configure(state="normal")
                    self.stop_btn.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(100, self._poll)


if __name__ == "__main__":
    App().mainloop()
