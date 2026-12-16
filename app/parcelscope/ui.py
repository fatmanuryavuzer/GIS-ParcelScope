"""Shared page layout: header with project and team, footer, styles, map helpers."""
from __future__ import annotations

import base64
import io
import json

import numpy as np
import pandas as pd
import streamlit as st
import folium
from matplotlib.colors import BoundaryNorm, ListedColormap
from PIL import Image

from . import config as C
from . import engine as E

# Colours of the interface (cream background, dark green accent)
T = {"bg": "#f7f3ea", "card": "#fffdf8", "border": "#e6dfcf", "text": "#1f2a1f", "muted": "#6b6f62",
     "accent": "#2f5d3a", "accent_dark": "#1f3d28", "accent_soft": "#e7efe2", "warn": "#c2410c",
     "warn_soft": "#fde9d7", "price": "#b4472b"}
SERIF = "Georgia, 'Times New Roman', serif"


def design() -> dict:
    return {"vars": T, "plotly": "plotly_white"}


ICONS = {
    "layers": '<path d="M3 9l9-4.5L21 9l-9 4.5z"/><path d="M3 13l9 4.5 9-4.5"/><path d="M3 17l9 4.5 9-4.5"/>',
    "tag": '<path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    "pin": '<path d="M12 21s-7-6.1-7-11.5A7 7 0 0 1 19 9.5C19 14.9 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "bars": '<path d="M5 20V11"/><path d="M12 20V5"/><path d="M19 20v-6"/>',
    "area": '<path d="M4 4h4M16 4h4v4M20 16v4h-4M8 20H4v-4"/><rect x="8" y="8" width="8" height="8" stroke-dasharray="2 2"/>',
    "home": '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/>',
    "target": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/>',
    "scale": '<path d="M12 3v18M5 21h14M4 7h16"/><path d="M4 7l-3 7a3 3 0 0 0 6 0zM20 7l-3 7a3 3 0 0 0 6 0z"/>',
}


def icon(name: str, size: int = 22, color: str | None = None) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color or T["accent"]}" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" style="flex:none">{ICONS[name]}</svg>')


def _css() -> str:
    v = "".join(f"--ps-{k.replace('_', '-')}: {val};" for k, val in T.items())
    return f"""
<style>
:root {{{v}}}
.stApp {{background: var(--ps-bg);}}
.block-container {{padding-top: 3.6rem; padding-bottom: 1.5rem; max-width: 1500px;}}
h1, h2, h3, .ps-serif {{font-family: {SERIF}; color: var(--ps-accent-dark);}}
[data-testid="stHeader"] {{background: #f7f3ea; z-index: 999990; border-bottom: 1px solid var(--ps-border);}}
.ps-proj {{font-size: .78rem; color: var(--ps-muted); border-bottom: 1px dashed var(--ps-border);
  padding: 0 0 8px; margin-bottom: 14px; display: flex; flex-wrap: wrap; gap: 4px 14px; align-items: center;}}
.ps-proj b {{color: var(--ps-accent-dark);}}
.ps-proj .sup {{background: var(--ps-accent); color: #fff; border-radius: 999px; padding: 1px 10px; font-weight: 600;}}
.ps-hero {{display: flex; flex-wrap: wrap; gap: 18px; align-items: center; justify-content: space-between;
  margin-bottom: 16px;}}
.ps-hero .t {{font-family: {SERIF}; font-size: 2.15rem; font-weight: 700; color: var(--ps-accent-dark);
  line-height: 1.1; letter-spacing: -.01em;}}
.ps-hero .s {{color: var(--ps-muted); font-size: .95rem; margin-top: 6px; max-width: 560px;}}
.ps-strip {{display: flex; flex-wrap: wrap; align-items: center;}}
.ps-strip .it {{display: flex; gap: 10px; align-items: center; padding: 4px 20px; border-left: 1px solid var(--ps-border);}}
.ps-strip .v {{font-size: 1.15rem; font-weight: 700; color: var(--ps-text); line-height: 1.15;}}
.ps-strip .l {{font-size: .8rem; color: var(--ps-muted);}}
.ps-pill {{background: var(--ps-warn-soft); color: var(--ps-warn); border-radius: 10px; padding: 8px 14px;
  font-weight: 600; font-size: .9rem; margin-left: 12px;}}
.ps-page {{font-family: {SERIF}; font-size: 1.6rem; font-weight: 700; color: var(--ps-accent-dark); margin: 0;}}
.ps-lead {{color: var(--ps-muted); margin-bottom: 12px; max-width: 980px;}}
.ps-card, .ps-kpi {{background: var(--ps-card); border: 1px solid var(--ps-border); border-radius: 14px;
  padding: 14px 18px; color: var(--ps-text);}}
.ps-kpi {{height: 100%;}}
.ps-kpi .l {{font-size: .74rem; color: var(--ps-muted); text-transform: uppercase; letter-spacing: .05em; font-weight: 600;}}
.ps-kpi .v {{font-size: 1.5rem; font-weight: 700; color: var(--ps-text); line-height: 1.25;}}
.ps-kpi .d {{font-size: .8rem; color: var(--ps-muted);}}
.ps-kpi .bar {{display: none;}}
.ps-badge {{display: inline-block; border-radius: 8px; padding: 3px 10px; font-weight: 650; font-size: .8rem; white-space: nowrap; margin-top: 4px;}}
.ps-under {{background: #dff0dc; color: #2f6b2f;}}
.ps-fair {{background: #e7efe2; color: #2f5d3a;}}
.ps-over {{background: #fde4c8; color: #9a4a0c;}}
.ps-legend {{display: flex; border-radius: 8px; overflow: hidden; border: 1px solid var(--ps-border); margin-top: 4px;}}
.ps-legend div {{flex: 1; text-align: center; font-size: .74rem; padding: 3px 2px; color: #1b2a36;}}
.ps-foot {{margin-top: 22px; padding: 10px 16px; border-radius: 12px; background: var(--ps-card);
  border: 1px solid var(--ps-border); color: var(--ps-muted); font-size: .8rem;}}
.ps-foot b {{color: var(--ps-text);}}
.ps-team {{font-size: .82rem; line-height: 1.5; padding: 10px 12px; border-radius: 10px;
  background: var(--ps-card); border: 1px solid var(--ps-border); color: var(--ps-text);}}
.ps-h {{font-family: {SERIF}; font-size: 1.2rem; font-weight: 700; color: var(--ps-accent-dark); margin: 4px 0 8px;}}
.ps-lc .loc {{font-family: {SERIF}; font-size: 1.15rem; font-weight: 700; color: var(--ps-text);}}
.ps-lc .sub {{color: var(--ps-muted); font-size: .85rem; margin-bottom: 6px;}}
.ps-lc .row {{display: flex; gap: 7px; align-items: center; font-size: .88rem; margin: 3px 0; color: var(--ps-text); white-space: nowrap;}}
.ps-lc .price {{font-size: 1.2rem; white-space: nowrap; font-weight: 750; color: var(--ps-price);}}
[data-testid="stVerticalBlockBorderWrapper"] {{background: var(--ps-card); border-color: var(--ps-border) !important;
  border-radius: 14px !important;}}
[data-testid="stPageLink"] a {{background: var(--ps-card); border: 1px solid var(--ps-border); border-radius: 12px;
  padding: 10px 14px;}}
[data-testid="stPageLink"] a:hover {{border-color: var(--ps-accent); background: var(--ps-accent-soft);}}
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"] {{background: var(--ps-accent);
  border-color: var(--ps-accent); border-radius: 10px;}}
iframe[title*="streamlit_folium"] {{border-radius: 14px; border: 1px solid var(--ps-border) !important;}}
[data-testid="stImage"] img {{border-radius: 10px;}}
</style>
"""


def project_bar():
    names = ", ".join(n for n, _ in C.MEMBERS)
    st.markdown(f"""<div class="ps-proj"><b>{C.PROJECT_TITLE}</b><span>{C.COURSE}</span>
        <span>Group: {names}</span><span class="sup">Supervisor: {C.SUPERVISOR}</span></div>""",
                unsafe_allow_html=True)


def kpi_strip(df=None, grid=None, version=None, extra: str = "") -> str:
    v = version or E.active_version()
    df = df if df is not None else E.listings_with_predictions(v)
    grid = grid if grid is not None else E.current_value_grid(version=v)
    items = [("layers", f"{len(df)}", "listings"),
             ("tag", f"{tl(df.unit_tl_m2.median())} TL/m²", "listing median"),
             ("pin", f"{tl(np.nanmedian(grid))} TL/m²", "map median (index 100)"),
             ("bars", f"R² {v['r2']:.2f}", f"model fit · v{v['version']}")]
    html = "".join(f'<div class="it">{icon(i, 26)}<div><div class="v">{a}</div><div class="l">{b}</div></div></div>'
                   for i, a, b in items)
    return f'<div class="ps-strip">{html}{extra}</div>'


def header(page_title: str, lead: str = "", hero: bool = False, strip_extra: str = ""):
    """Project title, group members and supervisor (shown on every page) + page title."""
    import plotly.io as pio
    pio.templates.default = "plotly_white"
    st.markdown(_css(), unsafe_allow_html=True)
    project_bar()
    if hero:
        st.markdown(f"""<div class="ps-hero"><div><div class="t">{page_title}</div>
            <div class="s">{lead}</div></div>{kpi_strip(extra=strip_extra)}</div>""", unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="ps-page">{page_title}</div>', unsafe_allow_html=True)
        if lead:
            st.markdown(f'<div class="ps-lead">{lead}</div>', unsafe_allow_html=True)


def footer():
    st.markdown(
        f"""<div class="ps-foot"><b>Disclaimer.</b> {C.DISCLAIMER}
        Predictions come from a machine-learning model trained on asking prices of
        listings collected 8 Nov – 4 Dec 2026, so they describe asking prices, not sale prices.
        · {C.APP_NAME} · {C.COURSE} · Supervisor: {C.SUPERVISOR}</div>""",
        unsafe_allow_html=True)


def sidebar():
    v = E.active_version()
    if "basemap" not in st.session_state:
        # ?basemap=offline opens the app with the offline Sentinel-2 background
        st.session_state.basemap = ("Sentinel-2 image 2026-10-09 (offline)"
                                    if st.query_params.get("basemap") == "offline" else "Light gray (Esri)")
    with st.sidebar:
        st.markdown(
            f"""<div class="ps-team"><b>Active model</b><br>LightGBM v{v['version']} · {v['date']}<br>
            Spatial-CV R² {v['r2']:.2f} · RMSE {v['rmse']:,.0f} TL/m²</div>""", unsafe_allow_html=True)
        st.markdown("")
        rows = "<br>".join(f"{n} · {no}" for n, no in C.MEMBERS)
        st.markdown(
            f"""<div class="ps-team"><b>Group members</b><br>{rows}<br><br>
            <b>Supervisor</b><br>{C.SUPERVISOR}<br><br>
            <a href="{C.REPO_URL}" target="_blank">GitHub repository</a></div>""", unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def _thumb_zip():
    import zipfile
    p = C.ASSETS / "listing_thumbnails.zip"
    return zipfile.ZipFile(p) if p.exists() else None


def thumb(listing_id: str) -> bytes | None:
    """Sentinel-2 thumbnail (600 m window) of a collected listing, or None."""
    z = _thumb_zip()
    try:
        return z.read(f"{listing_id}.jpg") if z else None
    except KeyError:
        return None


def kpi(col, label, value, detail=""):
    col.markdown(f'<div class="ps-kpi"><div class="bar"></div><div class="l">{label}</div><div class="v">{value}</div>'
                 f'<div class="d">{detail}</div></div>', unsafe_allow_html=True)


def tl(v: float, digits: int = 0) -> str:
    return f"{v:,.{digits}f}".replace(",", " ")


# ---------------------------------------------------------------------------
# Maps
# ---------------------------------------------------------------------------
# The map libraries (Leaflet, jQuery, Bootstrap, Font Awesome, Awesome Markers)
# are served from app/static, so the maps work without internet access.
# The path is relative to the map component's frame (<app>/component/streamlit_folium.st_folium/index.html),
# so it also works when the app runs under a URL prefix (e.g. Streamlit Community Cloud).
_S = "../../app/static"
folium.Map.default_js = [
    ("leaflet", f"{_S}/leaflet/leaflet.js"),
    ("jquery", f"{_S}/jquery.min.js"),
    ("bootstrap", f"{_S}/bootstrap.bundle.min.js"),
    ("awesome_markers", f"{_S}/awesome-markers/leaflet.awesome-markers.min.js"),
]
folium.Map.default_css = [
    ("leaflet_css", f"{_S}/leaflet/leaflet.css"),
    ("bootstrap_css", f"{_S}/bootstrap.min.css"),
    ("awesome_markers_font_css", f"{_S}/fontawesome/css/all.min.css"),
    ("awesome_markers_css", f"{_S}/awesome-markers/leaflet.awesome-markers.css"),
    ("awesome_rotate_css", f"{_S}/awesome-markers/leaflet.awesome.rotate.min.css"),
]

CENTER = [39.72, 32.80]

BASEMAPS = {
    # keyless tile services only (CARTO tiles now show an "API key required" watermark)
    "Light gray (Esri)": ("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
                          "Esri, HERE, Garmin, © OpenStreetMap contributors"),
    "OpenStreetMap": ("OpenStreetMap", None),
    "Satellite (Esri)": ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                         "Esri World Imagery"),
    "Sentinel-2 image 2026-10-09 (offline)": (None, None),
    "None (offline)": (None, None),
}


@st.cache_data(show_spinner=False)
def _s2_overlay():
    meta = json.loads((C.ASSETS / "sentinel2_rgb_2026-10-09.json").read_text())
    data = base64.b64encode((C.ASSETS / "sentinel2_rgb_2026-10-09.png").read_bytes()).decode()
    return f"data:image/png;base64,{data}", [[meta["south"], meta["west"]], [meta["north"], meta["east"]]]


def base_map(zoom: int = 10, center=None, height_hint: int = 0) -> folium.Map:
    """Leaflet map; background maps can be switched in the map's layer control.
    Online basemaps are optional; the Sentinel-2 image and 'no basemap' work offline."""
    offline = st.query_params.get("basemap") == "offline"
    m = folium.Map(location=center or CENTER, zoom_start=zoom, tiles=None, control_scale=True,
                   prefer_canvas=True)
    first = True
    for name, (tiles, attr) in BASEMAPS.items():
        if tiles:
            folium.TileLayer(tiles, attr=attr, name=name, overlay=False, control=True,
                             show=first and not offline).add_to(m)
            first = False
    url, bounds = _s2_overlay()
    folium.raster_layers.ImageOverlay(url, bounds, name="Sentinel-2 image 2026-10-09 (offline)", opacity=1,
                                      show=offline, zindex=1).add_to(m)
    district, _ = E.boundary_wgs84()
    folium.GeoJson(district.__geo_interface__, name="Gölbaşı district",
                   style_function=lambda f: {"color": "#1f3d28", "weight": 2, "fill": False, "dashArray": "5 4"}
                   ).add_to(m)
    return m


def satellite_map(lat: float, lon: float, zoom: int = 17) -> folium.Map:
    """Close-up map with the (online, optional) Esri satellite basemap; offline Sentinel-2 as fallback layer."""
    m = folium.Map(location=[lat, lon], zoom_start=zoom, tiles=None, control_scale=True, max_zoom=19)
    tiles, attr = BASEMAPS["Satellite (Esri)"]
    folium.TileLayer(tiles, attr=attr, name="Satellite (Esri, online)", overlay=False, max_zoom=19).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap (online)", overlay=False, show=False).add_to(m)
    url, bounds = _s2_overlay()
    folium.raster_layers.ImageOverlay(url, bounds, name="Sentinel-2 2026-10-09 (offline)", show=False).add_to(m)
    folium.CircleMarker([lat, lon], radius=8, color="#ffffff", weight=2, fill=True, fill_color="#c0392b",
                        fill_opacity=0.9, tooltip="Listing location").add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    return m


def finish_map(m: folium.Map):
    folium.LayerControl(collapsed=True, position="topright").add_to(m)
    return m


def index_cmap():
    return ListedColormap(C.INDEX_COLORS), BoundaryNorm(C.INDEX_BINS, len(C.INDEX_COLORS))


@st.cache_data(show_spinner=False, max_entries=16)
def _png_overlay(arr_bytes: bytes, shape: tuple, kind: str, vmax: float):
    arr = np.frombuffer(arr_bytes, dtype="float32").reshape(shape)
    web, bounds = E.grid_to_web(arr)
    if kind == "index":
        cmap, norm = index_cmap()
        rgba = cmap(norm(np.nan_to_num(web, nan=0)))
    else:  # diverging change in %
        from matplotlib import colormaps
        from matplotlib.colors import TwoSlopeNorm
        norm = TwoSlopeNorm(vmin=-max(vmax, 1e-6), vcenter=0, vmax=max(vmax, 1e-6))
        rgba = colormaps["RdBu_r"](norm(np.nan_to_num(web, nan=0)))
    rgba[..., 3] = np.where(np.isnan(web), 0, 0.62)
    img = Image.fromarray((rgba * 255).astype("uint8"))
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), bounds


def add_grid_overlay(m: folium.Map, arr: np.ndarray, name: str, kind: str = "index", vmax: float = 0,
                     show: bool = True):
    a = np.ascontiguousarray(arr, dtype="float32")
    url, bounds = _png_overlay(a.tobytes(), a.shape, kind, vmax)
    folium.raster_layers.ImageOverlay(url, bounds, name=name, opacity=0.85, show=show,
                                      interactive=False, zindex=2).add_to(m)


class MapLegend(folium.MacroElement):
    """Legend drawn inside the Leaflet map (bottom-left)."""
    def __init__(self, title: str, items: list[tuple[str, str]]):
        super().__init__()
        from jinja2 import Template
        rows = "".join(f"<div style='display:flex;align-items:center;gap:8px;margin:2px 0'>"
                       f"<span style='width:22px;height:13px;border-radius:3px;background:{c};display:inline-block'></span>"
                       f"{lab}</div>" for c, lab in items)
        html = (f"<div style='background:#fffdf8;border:1px solid #e6dfcf;border-radius:12px;padding:10px 14px;"
                f"font:13px Segoe UI,system-ui,sans-serif;color:#1f2a1f;box-shadow:0 2px 8px rgba(0,0,0,.08)'>"
                f"<div style='font-weight:700;margin-bottom:4px'>{title}</div>{rows}</div>").replace("`", "'")
        self._template = Template("""{% macro script(this, kwargs) %}
            var legend = L.control({position: 'bottomleft'});
            legend.onAdd = function () { var d = L.DomUtil.create('div'); d.innerHTML = `""" + html + """`; return d; };
            legend.addTo({{ this._parent.get_name() }});
        {% endmacro %}""")


def add_index_legend(m: folium.Map, grid: np.ndarray | None = None, as_tl: bool = True):
    """Legend inside the map; in TL/m² when grid is given (class limits = index limits x median / 100)."""
    items = []
    bins = C.INDEX_BINS
    for k in range(len(C.INDEX_COLORS) - 1, -1, -1):
        lo, hi = bins[k], bins[k + 1]
        if grid is not None and as_tl:
            med = np.nanmedian(grid)
            lab = (f"≥ {tl(lo * med / 100)}" if hi > 1e8 else
                   f"< {tl(hi * med / 100)}" if lo == 0 else f"{tl(lo * med / 100)} – {tl(hi * med / 100)}")
        else:
            lab = C.INDEX_LABELS[k]
        items.append((C.INDEX_COLORS[k], lab))
    title = "Model unit value (TL/m²)" if grid is not None and as_tl else "Price index (median = 100)"
    MapLegend(title, items).add_to(m)


def pin_badge(n: int) -> str:
    """Small numbered badge, the same as the numbered pin on the map."""
    return (f'<span style="display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;'
            f'border-radius:50%;background:#1f3d28;color:#fff;font:700 12px sans-serif;margin-right:6px">{n}</span>')


def add_price_labels(m: folium.Map, df: pd.DataFrame, col: str = "pred_tl_m2"):
    """Numbered pins (1, 2, ...) for the listings shown as cards; the number matches the card.
    The TL/m² value is in the tooltip, so labels never overlap each other."""
    fg = folium.FeatureGroup(name="Numbered listings (cards)")
    what = "model" if col == "pred_tl_m2" else "asking"
    for i, r in enumerate(df.itertuples(), 1):
        html = (f'<div style="position:absolute;left:-14px;top:-34px;width:28px;height:28px;'
                f'border-radius:50% 50% 50% 0;transform:rotate(-45deg);background:#1f3d28;border:2px solid #fff;'
                f'box-shadow:0 2px 5px rgba(0,0,0,.35)"></div>'
                f'<div style="position:absolute;left:-14px;top:-32px;width:28px;text-align:center;color:#fff;'
                f'font:700 13px/24px sans-serif">{i}</div>')
        folium.Marker([r.latitude, r.longitude],
                      tooltip=f"{i}. {r.listing_id}: {tl(getattr(r, col))} TL/m² ({what})",
                      icon=folium.DivIcon(icon_size=(0, 0), icon_anchor=(0, 0), class_name="ps-pin", html=html)
                      ).add_to(fg)
    fg.add_to(m)


def add_basket_marks(m: folium.Map, df: pd.DataFrame):
    """Gold rings with a "Compare" tag for the listings in the compare basket."""
    fg = folium.FeatureGroup(name="Compare basket")
    for r in df.itertuples():
        folium.CircleMarker([r.latitude, r.longitude], radius=14, color="#e0a100", weight=4, fill=True,
                            fill_color="#e0a100", fill_opacity=0.18,
                            tooltip=f"In compare basket: {r.listing_id}").add_to(fg)
        folium.Marker([r.latitude, r.longitude], icon=folium.DivIcon(
            icon_size=(0, 0), icon_anchor=(0, 0), class_name="ps-pin",
            html=('<div style="position:absolute;left:16px;top:-10px;white-space:nowrap;background:#e0a100;'
                  'color:#1f2a1f;border-radius:10px;padding:1px 7px;font:700 11px/16px sans-serif;'
                  f'box-shadow:0 1px 4px rgba(0,0,0,.3)">Compare · {r.listing_id}</div>'))).add_to(fg)
    fg.add_to(m)


def index_legend(title="Land price index (study-area median = 100)"):
    cells = "".join(f'<div style="background:{c}">{l}</div>' for c, l in zip(C.INDEX_COLORS, C.INDEX_LABELS))
    st.markdown(f'<div style="font-size:.85rem;font-weight:600;color:var(--ps-text)">{title}</div>'
                f'<div class="ps-legend">{cells}</div>', unsafe_allow_html=True)


def change_legend(vmax: float):
    st.markdown(
        f"""<div style="font-size:.85rem;font-weight:600;color:var(--ps-text)">Change in predicted TL/m² (%)</div>
        <div style="height:14px;border-radius:7px;background:linear-gradient(90deg,#053061,#4393c3,#f7f7f7,#d6604d,#67001f);"></div>
        <div style="display:flex;justify-content:space-between;font-size:.75rem;color:#4a5d6b">
        <span>−{vmax:.0f} %</span><span>0</span><span>+{vmax:.0f} %</span></div>""", unsafe_allow_html=True)


FAIR_COLORS = {"Underpriced": "#3d8b3d", "Fair": "#4f6d8f", "Overpriced": "#d9822b"}
FAIR_TEXT = {"Underpriced": "Below model", "Fair": "In line with model", "Overpriced": "Above model"}


def index_color(idx: float) -> str:
    i = int(np.clip(np.searchsorted(C.INDEX_BINS, idx, side="right") - 1, 0, len(C.INDEX_COLORS) - 1))
    return C.INDEX_COLORS[i]


def listing_popup(r) -> str:
    emsal = "–" if pd.isna(r.emsal) else f"{r.emsal:g}"
    return (f"<div style='font-family:sans-serif;font-size:12px;min-width:210px'>"
            f"<b>{r.listing_id}</b> · {r.mahalle}<br>"
            f"İmar: <b>{r.imar_durumu}</b> · {tl(r.m2)} m² · emsal {emsal}<br>"
            f"Asking: <b>{tl(r.unit_tl_m2)} TL/m²</b> ({tl(r.fiyat_tl)} TL)<br>"
            f"Predicted: <b>{tl(r.pred_tl_m2)} TL/m²</b> · index {r.value_index:.0f}<br>"
            f"<span style='color:{FAIR_COLORS[r.fair_label]}'><b>{r.fair_label}</b></span> "
            f"({(r.price_ratio - 1) * 100:+.0f} %)</div>")


def add_listings(m: folium.Map, df: pd.DataFrame, color_by: str = "fair", name: str = "Listings",
                 radius: float = 5, highlight: set | None = None):
    fg = folium.FeatureGroup(name=name)
    for r in df.itertuples():
        if color_by == "fair":
            col = FAIR_COLORS[r.fair_label]
        elif color_by == "index":
            col = index_color(r.value_index)
        else:
            col = "#0b2f3a"
        hl = highlight and r.listing_id in highlight
        folium.CircleMarker([r.latitude, r.longitude], radius=radius + (3 if hl else 0),
                            color="#111" if hl else "#ffffff", weight=2 if hl else 1,
                            fill=True, fill_color=col, fill_opacity=0.95,
                            tooltip=f"{r.listing_id} · {r.imar_durumu} · {tl(r.unit_tl_m2)} TL/m²",
                            popup=folium.Popup(listing_popup(r), max_width=280)).add_to(fg)
    fg.add_to(m)
    return fg


def fair_legend():
    items = "".join(f'<span style="margin-right:14px"><span style="display:inline-block;width:11px;height:11px;'
                    f'border-radius:50%;background:{c};margin-right:5px"></span>{k}</span>'
                    for k, c in FAIR_COLORS.items())
    st.markdown(f'<div style="font-size:.82rem;color:var(--ps-muted)">Listing colour (asking vs predicted, ±15 %): '
                f'{items}</div>', unsafe_allow_html=True)


def ad_inputs(prefix: str, defaults: dict | None = None, cols=None, show_extra=True) -> dict:
    """Widgets for the ad details of a parcel; returns kwargs for engine.encode_ad."""
    d = {**C.REFERENCE, **(defaults or {})}
    c = cols or st.columns(3)
    imar = c[0].selectbox("İmar durumu (zoning)", C.IMAR_OPTIONS,
                          index=C.IMAR_OPTIONS.index(d["imar"]), key=f"{prefix}_imar")
    m2 = c[1].number_input("Parcel area (m²)", 50.0, 100000.0, float(d["m2"]), step=50.0, key=f"{prefix}_m2")
    emsal_known = c[2].checkbox("Emsal (KAKS) known", value=d["emsal"] is not None and not pd.isna(d["emsal"]),
                                key=f"{prefix}_ek")
    emsal = None
    if emsal_known:
        emsal = c[2].number_input("Emsal", 0.05, 5.0, float(d["emsal"] if d["emsal"] is not None
                                                            and not pd.isna(d["emsal"]) else 0.2),
                                  step=0.05, key=f"{prefix}_emsal")
    gabari = d["gabari"]
    tapu, kimden = d["tapu"], d["kimden"]
    if show_extra:
        c2 = st.columns(3)
        g_opts = ["Not stated", "Serbest", "3.5", "6.5", "7.5", "9.5", "12.5", "15.5", "17.5", "24.5"]
        g_def = "Not stated" if gabari is None or pd.isna(gabari) else str(gabari)
        g = c2[0].selectbox("Gabari (m)", g_opts, index=g_opts.index(g_def) if g_def in g_opts else 0,
                            key=f"{prefix}_gab")
        gabari = None if g == "Not stated" else g
        tapu = c2[1].selectbox("Tapu durumu", C.TAPU_OPTIONS, index=C.TAPU_OPTIONS.index(d["tapu"]),
                               key=f"{prefix}_tapu")
        kimden = c2[2].selectbox("Seller (kimden)", C.KIMDEN_OPTIONS, index=C.KIMDEN_OPTIONS.index(d["kimden"]),
                                 key=f"{prefix}_kim")
    return {"imar": imar, "m2": m2, "emsal": emsal, "gabari": gabari, "tapu": tapu, "kimden": kimden}
