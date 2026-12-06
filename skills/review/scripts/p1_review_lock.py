"""Hold the suite's advisory lock until the reviewing Node process closes its pipe."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ui-test" / "scripts"))
from ui_test_core.file_lock import FileLockBusy, exclusive_file_lock

if __name__ == "__main__":
    try:
        with exclusive_file_lock(sys.argv[1], blocking=False):
            print("READY", flush=True)
            sys.stdin.buffer.read()  # Parent exit also closes the pipe and releases ownership.
    except FileLockBusy:
        sys.exit(3)
