"""Compatibility launcher for the original desktop entry point."""
from pathlib import Path
import sys,runpy
if __name__=='__main__':
    base=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(base))
    runpy.run_path(str(base/'run.py'),run_name='__main__')
