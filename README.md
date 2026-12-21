# Run Major Project

Extract the ZIP to a short writable path. Use 64-bit Python 3.12. Internet is needed for first-time dependency installation.

**Windows x64** — Double-click Start.bat. Keep the terminal open.

**Linux x64 / macOS** — Open a terminal in the extracted Major Project folder and run

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:8765 if the browser does not open automatically. Stop with Ctrl+C.

Optional commands from the activated environment

    python -m unittest
    python rank.py
    python glossary.py

The second command retrains the ranker and runs held-out evaluation. The third refreshes MedlinePlus data online. Restart Major Project after either command.

## Streamlit deployment

Use Python 3.12 and streamlit_app.py. Use synthetic inputs only. The cloud service processes text and scans remotely. The handwriting model downloads from microsoft/trocr-small-handwritten on first use. Run python setup_handwriting.py before offline handwriting recognition.

For local mode, open Start.bat. The local server uses the browser directly.
For the Python 3.12 Community Cloud deployment, select cloud_app.py and choose Python 3.12 in Advanced settings before deploying. The default Python 3.14 cannot install torch 2.6.0.
