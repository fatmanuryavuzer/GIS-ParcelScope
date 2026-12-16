import json

import geopandas as gpd
import pandas as pd
import streamlit as st

from parcelscope import config as C, engine as E, ui

ui.header("Download results",
          "Valuation results of the active model as tables, GIS layers and rasters.")

v = E.active_version()
df = E.listings_with_predictions(v)
grid = E.current_value_grid(version=v)
cols = ["listing_id", "source", "mahalle", "ilan_tarihi", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2", "emsal",
        "gabari_raw", "tapu_durumu", "kimden", "latitude", "longitude", "pred_tl_m2", "value_index",
        "value_class", "price_ratio", "fair_label"]
out = df[cols].rename(columns={"gabari_raw": "gabari", "pred_tl_m2": "predicted_tl_m2"}).round(
    {"predicted_tl_m2": 1, "value_index": 1, "price_ratio": 3})
out["model_version"] = v["version"]

st.markdown(f"Active model: **LightGBM v{v['version']}** ({v['date']}) · {len(df)} listings")
c = st.columns(2)
with c[0]:
    with st.container(border=True):
        st.markdown("##### 🏷️ Listings with predictions")
        st.caption("Asking price, predicted TL/m², price index, value class and fair-price label.")
        st.download_button("CSV", out.to_csv(index=False).encode("utf-8-sig"), "valuation_listings.csv",
                           "text/csv", width="stretch")
        g = gpd.GeoDataFrame(out, geometry=gpd.points_from_xy(out.longitude, out.latitude), crs=C.CRS_WGS84)
        st.download_button("GeoJSON", g.to_json(drop_id=True).encode("utf-8"), "valuation_listings.geojson",
                           "application/geo+json", width="stretch")
with c[1]:
    with st.container(border=True):
        st.markdown("##### 🗺️ Value map (90 m grid, active model)")
        st.caption("Reference parcel: Villa, 1 000 m², emsal 0.20, gabari 6.5 m. EPSG:32636, nodata −9999.")
        st.download_button("Predicted TL/m² (GeoTIFF)", E.grid_to_geotiff_bytes(grid, "tl_m2"),
                           f"value_map_tl_m2_90m_v{v['version']}.tif", "image/tiff", width="stretch")
        st.download_button("Price index, median = 100 (GeoTIFF)",
                           E.grid_to_geotiff_bytes(E.index_of(grid, grid).astype("float32"), "price_index"),
                           f"price_index_90m_v{v['version']}.tif", "image/tiff", width="stretch")
c = st.columns(2)
with c[0]:
    with st.container(border=True):
        st.markdown("##### 🛰️ Full-resolution map of step 6 (30 m, model v1.0)")
        for f, lab in [("value_map_tl_m2.tif", "Predicted TL/m² 30 m (GeoTIFF)"),
                       ("price_index.tif", "Price index 30 m (GeoTIFF)")]:
            p = C.RESULTS_DIR / f
            if p.exists():
                st.download_button(lab, p.read_bytes(), f, "image/tiff", width="stretch")
with c[1]:
    with st.container(border=True):
        st.markdown("##### 📈 Model")
        info = {k: v[k] for k in v if k not in ("path", "oof_path")}
        info["features"] = E.feature_names()
        st.download_button("Model information (JSON)", json.dumps(info, indent=2).encode(),
                           f"model_info_v{v['version']}.json", "application/json", width="stretch")
        p = C.RESULTS_DIR / "model_comparison.csv"
        if p.exists():
            st.download_button("Model comparison table (CSV)", p.read_bytes(), "model_comparison.csv", "text/csv",
                               width="stretch")
st.markdown("##### Preview")
st.dataframe(out.head(50), hide_index=True, width="stretch")
