"""Paths, project information and constants used by the web app."""
from __future__ import annotations

import os
from pathlib import Path

# Look of the app: "a" light dashboard, "b" dark GIS console, "c" friendly portal
DESIGN = os.environ.get("PARCELSCOPE_DESIGN", "a")

ROOT = Path(__file__).resolve().parents[2]          # repository root
APP_DIR = ROOT / "app"
DATA = ROOT / "data"
RASTER_DIR = DATA / "rasters"
OSM_DIR = DATA / "osm"
BOUNDARY_DIR = DATA / "boundary"
MODELS_DIR = ROOT / "models"
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"
ASSETS = APP_DIR / "assets"
TEMPLATES = APP_DIR / "templates"

# Everything the app writes at run time (uploads, retrained models) goes here.
RUNTIME = ROOT / "app_runtime"
UPLOAD_DIR = RUNTIME / "uploads"
VERSIONS_DIR = RUNTIME / "models"

PROJECT_TITLE = "A GIS and ML-Based Land Parcel Valuation System for Decision Support"
APP_NAME = "GIS-ParcelScope"
STUDY_AREA = "Gölbaşı, Ankara, Türkiye"
COURSE = "CME434 Geographic Information Systems · Karabük University"
MEMBERS = [
    ("Fatma Nur Yavuzer", "2210213059"),
    ("Afra Ataman", "2210213038"),
    ("Simen Arslan", "2210213270"),
]
SUPERVISOR = "Dr. Öğr. Üyesi Sohaib K. M. Abujayyab"
REPO_URL = "https://github.com/fatmanuryavuzer/GIS-ParcelScope"

DISCLAIMER = ("The results are guidance only and are not an official appraisal "
              "by a licensed valuation expert.")

CRS_WGS84 = "EPSG:4326"
CRS_UTM = "EPSG:32636"
NODATA = -9999.0

# Coarser grid used by the app for maps that are recomputed on the fly
# (scenarios, retrained models). 3 x 3 cells of the 30 m feature grid = 90 m.
GRID_STEP = 3

# Fair-price check: asking price within ±15 % of the prediction is "fair"
FAIR_BAND = 0.15

IMAR_OPTIONS = ["Villa", "Konut", "Toplu Konut", "Ticari", "Ticari + Konut", "Sanayi"]
IMAR_GROUPS = {"Villa": "villa", "Konut": "konut", "Toplu Konut": "toplu_konut",
               "Ticari": "ticari", "Ticari + Konut": "ticari", "Sanayi": "sanayi"}
TAPU_OPTIONS = ["Müstakil Tapulu", "Hisseli Tapu", "Kooperatif Hisseli Tapu", "Tapu Kaydı Yok"]
KIMDEN_OPTIONS = ["Emlak Ofisinden", "Sahibinden", "İnşaat Firmasından", "Bankadan"]

# Reference parcel of the value map (same as src/value_map.py)
REFERENCE = {"imar": "Villa", "m2": 1000.0, "emsal": 0.20, "gabari": 6.5,
             "tapu": "Müstakil Tapulu", "kimden": "Emlak Ofisinden"}

# Price index classes (study-area median = 100)
INDEX_BINS = [0, 50, 75, 100, 150, 250, 500, 1000, 1e9]
INDEX_LABELS = ["< 50", "50–75", "75–100", "100–150", "150–250", "250–500", "500–1000", "> 1000"]
INDEX_COLORS = ["#8fb87c", "#bcd59a", "#e6e6ad", "#f6dc9c", "#f3bd82", "#e8996a", "#cf6a4a", "#9c3b2b"]

# Value classes used for filtering listings (index of the predicted value)
VALUE_CLASSES = {
    "Low (< 100)": (0, 100),
    "Moderate (100–250)": (100, 250),
    "High (250–500)": (250, 500),
    "Very high (500–1000)": (500, 1000),
    "Premium (> 1000)": (1000, 1e9),
}

# Vector layers a user can add features to (scenarios and uploads)
FACILITY_LAYERS = {
    "public_transport": "Metro / bus station",
    "parks": "Park",
    "schools": "School",
    "hospitals": "Hospital / clinic",
    "shops": "Shop / market",
    "main_roads": "Main road (point on a new road)",
}
