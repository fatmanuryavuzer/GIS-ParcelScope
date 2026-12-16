import folium
import geopandas as gpd
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui
from parcelscope import uploads as U

ui.header("Upload data",
          "Add new listings (labels) or new feature data (e.g. a new metro station, school or park) as CSV or "
          "GeoJSON. Files are checked against the template; valid rows are stored on this server and used by "
          "the 'Update model' page.")

t1, t2, t3 = st.tabs(["🏷️ New listings", "🧭 New feature data", "🗂️ Stored uploads"])

with t1:
    st.markdown("**1 · Download a template** and fill one row per parcel. Coordinates are decimal degrees "
                "(WGS 84). Do not include listing numbers, URLs or seller details.")
    c = st.columns(3)
    c[0].download_button("⬇️ CSV template", (C.TEMPLATES / "listings_template.csv").read_bytes(),
                         "listings_template.csv", "text/csv")
    c[1].download_button("⬇️ GeoJSON template", (C.TEMPLATES / "listings_template.geojson").read_bytes(),
                         "listings_template.geojson", "application/geo+json")
    with c[2].popover("Column rules"):
        st.markdown(f"""
| column | rule |
|---|---|
| `imar_durumu` | required: {', '.join(C.IMAR_OPTIONS)} |
| `m2` | required, parcel area in m² |
| `fiyat_tl` | required, total asking price in TL |
| `latitude`, `longitude` | required, inside the study area |
| `emsal` | number 0–5 or empty |
| `gabari` | metres, `Serbest` or empty |
| `tapu_durumu` | {', '.join(C.TAPU_OPTIONS)} (empty = Müstakil Tapulu) |
| `kimden` | {', '.join(C.KIMDEN_OPTIONS)} (empty = Emlak Ofisinden) |
| `listing_id`, `ilan_tarihi`, `mahalle` | optional |
""")
    st.markdown("**2 · Upload the file**")
    f = st.file_uploader("Listings file", type=["csv", "geojson", "json"], key="up_list")
    if f:
        df, gdf, error = U.read_table(f)
        if error:
            st.error(error)
        else:
            valid, errs, msgs = U.validate_listings(df, gdf)
            for msg in msgs:
                (st.error if valid is None else st.warning)(msg)
            if valid is not None:
                k = st.columns(3)
                ui.kpi(k[0], "Rows in file", f"{len(df)}")
                ui.kpi(k[1], "Valid rows", f"{len(valid)}")
                ui.kpi(k[2], "Rows with errors", f"{errs.row.nunique()}")
                if len(errs):
                    st.error("Some rows have problems and will not be stored. Fix them and upload again:")
                    st.dataframe(errs, hide_index=True, width="stretch")
                if len(valid):
                    st.success(f"{len(valid)} row(s) passed all checks. Features will be computed locally.")
                    prev = E.listing_features(valid.assign(gabari=valid.gabari.replace("", None)))
                    prev["unit_tl_m2"] = prev.fiyat_tl / prev.m2
                    prev["pred_tl_m2"] = E.predict_tl(prev)
                    st.dataframe(prev[["listing_id", "mahalle", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2",
                                       "pred_tl_m2", "dist_golbasi_centre", "ndvi", "viirs"]],
                                 hide_index=True, width="stretch",
                                 column_config={"unit_tl_m2": st.column_config.NumberColumn(format="%.0f"),
                                                "pred_tl_m2": st.column_config.NumberColumn(
                                                    "predicted TL/m² (current model)", format="%.0f")})
                    m = ui.base_map(zoom=11, center=[valid.latitude.mean(), valid.longitude.mean()])
                    for r in valid.itertuples():
                        folium.Marker([r.latitude, r.longitude], tooltip=r.listing_id,
                                      icon=folium.Icon(color="green", icon="plus", prefix="fa")).add_to(m)
                    ui.finish_map(m)
                    st_folium(m, height=380, width="stretch", returned_objects=[], key="up_map")
                    if st.button(f"💾 Store {len(valid)} valid listing(s)", type="primary"):
                        U.save_listings(valid)
                        st.success("Stored. Open **Update model** to retrain with the new listings.")

with t2:
    st.markdown("Feature data adds objects to the stored vector layers, so the distance features of every "
                "location (listings and the grid) are recomputed locally. Allowed `layer` values: "
                + ", ".join(f"`{x}`" for x in E.OSM_LAYERS) + ".")
    c = st.columns(3)
    c[0].download_button("⬇️ CSV template (points)", (C.TEMPLATES / "feature_layers_template.csv").read_bytes(),
                         "feature_layers_template.csv", "text/csv")
    c[1].download_button("⬇️ GeoJSON template (any geometry)",
                         (C.TEMPLATES / "feature_layers_template.geojson").read_bytes(),
                         "feature_layers_template.geojson", "application/geo+json")
    f2 = st.file_uploader("Feature data file", type=["csv", "geojson", "json"], key="up_feat")
    if f2:
        df, gdf, error = U.read_table(f2)
        if error:
            st.error(error)
        else:
            valid, errs, msgs = U.validate_features(df, gdf)
            for msg in msgs:
                st.error(msg)
            if valid is not None:
                if len(errs):
                    st.error("Some rows have problems and will not be stored:")
                    st.dataframe(errs, hide_index=True, width="stretch")
                if len(valid):
                    st.success(f"{len(valid)} feature(s) passed all checks.")
                    st.dataframe(pd.DataFrame(valid.drop(columns="geometry")).assign(
                        geometry=valid.geom_type.values), hide_index=True, width="stretch")
                    m = ui.base_map(zoom=11)
                    folium.GeoJson(valid.to_crs(C.CRS_WGS84).__geo_interface__, name="New features",
                                   marker=folium.CircleMarker(radius=7, color="#7b5ea7", fill=True),
                                   style_function=lambda _: {"color": "#7b5ea7", "weight": 3}).add_to(m)
                    ui.finish_map(m)
                    st_folium(m, height=380, width="stretch", returned_objects=[], key="up_fmap")
                    if st.button(f"💾 Store {len(valid)} feature(s)", type="primary"):
                        U.save_features(valid)
                        st.cache_data.clear()
                        st.success("Stored. Distances are recomputed; open **Update model** to retrain.")

with t3:
    up = E.uploaded_listings()
    st.markdown(f"**Uploaded listings:** {len(up)}")
    if len(up):
        st.dataframe(up, hide_index=True, width="stretch")
    fp = E.uploaded_features_path()
    feats = gpd.read_file(fp) if fp.exists() else None
    st.markdown(f"**Uploaded feature objects:** {0 if feats is None else len(feats)}")
    if feats is not None and len(feats):
        st.dataframe(pd.DataFrame(feats.drop(columns="geometry")), hide_index=True, width="stretch")
    if len(up) or feats is not None:
        if st.button("🗑️ Delete all uploaded data"):
            E.uploaded_listings_path().unlink(missing_ok=True)
            fp.unlink(missing_ok=True)
            st.cache_data.clear()
            st.rerun()
