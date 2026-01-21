import subprocess
import sys


def main() -> int:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onefile",
        "--windowed",
        "--icon",
        "Hub.png",
        "app.py",
    ]
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
