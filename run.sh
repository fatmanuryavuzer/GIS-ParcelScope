#!/usr/bin/env bash
# GIS-ParcelScope - start the web app on macOS / Linux:  bash run.sh
set -e
cd "$(dirname "$0")"
if [ ! -f src/features.py ] || [ ! -f data/rasters/ndvi.tif ]; then
  echo "This folder is not the complete GIS-ParcelScope repository (app, data, src, models are needed)."
  echo "Download the whole repository (GitHub: Code > Download ZIP) and run this script in its root."; exit 1
fi
PY=${PYTHON:-python3}
$PY -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' || {
  echo "Python 3.12 or newer is required."; exit 1; }
if [ ! -x .venv/bin/python ]; then $PY -m venv .venv; fi
if [ ! -f .venv/packages_installed.txt ]; then
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install --only-binary=:all: -r app/requirements.txt
  echo installed > .venv/packages_installed.txt
fi
echo "Open http://localhost:8501 in your browser (Ctrl+C stops the app)."
.venv/bin/python -m streamlit run app/streamlit_app.py --server.headless true --server.port 8501
