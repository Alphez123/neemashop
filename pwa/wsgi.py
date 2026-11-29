# WSGI entrypoint for PythonAnywhere
import sys
import os
from pathlib import Path

# Add project path to sys.path
PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from app import app as application
