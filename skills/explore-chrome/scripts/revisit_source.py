"""Historical command and import path."""
from pathlib import Path
from runpy import run_path

_shared = Path(__file__).resolve().parents[2] / "ui-test/scripts/observer/revisit_source.py"
globals().update((k, v) for k, v in run_path(str(_shared), run_name=__name__).items() if not k.startswith("__"))
