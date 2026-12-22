"""Historical Chrome import path for the shared observer."""
from pathlib import Path
from runpy import run_path

_shared = Path(__file__).resolve().parents[2] / "ui-test/scripts/observer/linked_case.py"
globals().update((k, v) for k, v in run_path(str(_shared)).items() if not k.startswith("__"))
