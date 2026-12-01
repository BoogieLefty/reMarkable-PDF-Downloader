# reMarkable PDF Downloader

A small Windows tool that downloads **all documents from a reMarkable tablet as PDFs**, keeping your folder structure. It uses the tablet's built-in USB web interface, so handwritten notebooks are rendered by the tablet itself (including older and newer note formats) and no cloud account is needed.

> Unofficial tool. Not affiliated with or endorsed by reMarkable AS.

## Features

- Downloads every document and folder as PDF, preserving the folder tree
- Simple GUI: choose an output folder, press Start
- Progress bar, live log and a Stop button
- Configurable IP address (default `10.11.99.1`, the fixed USB address)
- Duplicate names get `(2)`, `(3)`, ... instead of being overwritten
- Failed downloads are logged and skipped; a summary is shown at the end

## Quick start (exe)

1. Connect the tablet to your PC with the USB cable.
2. On the tablet, enable **Settings → Storage → USB web interface**.
3. Download `RemarkableDownloader.exe` from the [Releases](../../releases) page and run it.
4. Choose an output folder, leave the IP address as `10.11.99.1`, and click **Start download**.

If Windows SmartScreen or your antivirus warns about the file, see [Troubleshooting](#troubleshooting).

## Run from source

Requires Python 3.9 or newer.

```
pip install requests
python rm_download_gui.py
```

A command-line version that asks for the output folder and IP is included as `rm_download.py`.

## Build the exe yourself

```
pip install pyinstaller requests
pyinstaller --onefile --windowed --name RemarkableDownloader rm_download_gui.py
```

The exe is created in the `dist` folder. You can delete the `build` folder and the `.spec` file afterwards.

## How it works

The tablet serves a small web interface over USB at `http://10.11.99.1`. The tool:

1. Lists all folders and documents through that interface.
2. Downloads each document as a PDF rendered by the tablet.
3. Saves it in the matching folder under your chosen output directory.

## Important notes

- **This is an export, not a full backup.** The PDFs are a rendering of your notes. For a lossless backup of the raw data (notebooks, metadata, templates), copy the `xochitl` folder from the device over SSH/SFTP:
  ```
  scp -r root@10.11.99.1:/home/root/.local/share/remarkable/xochitl <backup-folder>
  ```
  The root password is shown on the tablet under **Settings → Help → About → Copyrights and licenses**.
- Developed for the reMarkable 2 with software 3.x. Other models and firmware versions are untested.
- The tablet must stay awake and connected during the download.
- Deleted items in the trash may not be exported by the web interface.

## Troubleshooting

**"Could not reach the reMarkable"**
Check that the USB cable is connected, the USB web interface is enabled (**Settings → Storage**), and that `http://10.11.99.1` opens in your browser. If it does not, the IP address may differ on your setup, so enter it in the IP field.

**WSL cannot connect**
`10.11.99.1` is the address of the USB network adapter in Windows and is usually not reachable from inside WSL. Run the tool from Windows.

**Antivirus or SmartScreen warning**
Unsigned PyInstaller executables are sometimes flagged as false positives. If you do not trust the exe, run the Python source directly or build the exe yourself using the steps above.

**Some documents fail**
They are listed as `FAIL` in the log. Try opening them in the web interface in your browser, and re-run the tool; existing files are not overwritten, they get a numbered copy.

## License

Add the license of your choice here (for example MIT).
