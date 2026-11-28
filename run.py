"""
Direct shortcut to run ScholarlyKG Dashboard:
  python run.py
"""
import os
import sys

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from run_dashboard import main

if __name__ == "__main__":
    main()
