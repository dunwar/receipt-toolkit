"""PyInstaller entry point for the receipt-toolkit desktop app.

The GUI itself lives in ``receipt_toolkit.gui`` (installed with the package);
this thin wrapper exists so PyInstaller has a top-level script to freeze:

    pip install . pyinstaller
    pyinstaller --onefile --windowed --name receipt-toolkit-desktop desktop_main.py

On macOS ``--windowed`` produces ``dist/receipt-toolkit-desktop.app``; on Windows
``dist/receipt-toolkit-desktop.exe``; on Linux ``dist/receipt-toolkit-desktop``.
"""

from receipt_toolkit.gui import main

if __name__ == "__main__":
    raise SystemExit(main())
