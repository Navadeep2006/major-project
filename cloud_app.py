"""Streamlit Community Cloud entry point for the Python 3.12 deployment."""
from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).with_name("streamlit_app.py")), run_name="__main__")
