"""Start the installed backend with the local reminder service."""
import runpy
from pathlib import Path
import sys

backend = Path(__file__).resolve().parent / "vtuber"
sys.path.insert(0, str(backend))
runpy.run_path(str(backend / "run_server.py"), run_name="__main__")
