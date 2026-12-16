import folium
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui

ui.header("Value at any location",
          "Click anywhere on the map, or choose a collected listing, to see the predicted land value. "
          "All features are computed on this server from the stored raster and vector layers.")

v = E.active_version()
df = E.listings_with_predictions(v)
grid = E.current_value_grid(version=v)

if "pick" not in st.session_state:
    st.session_state.pick = {"lat": 39.7880, "lon": 32.8060, "listing": None}

with st.expander("Parcel details used for the prediction (change them to value a different parcel)", expanded=False):
    ad = ui.ad_inputs("ex")

left, right = st.columns([1.6, 1])
with left:
    sel = st.selectbox("…or select a listing point", ["(click on the map)"] + df.listing_id.tolist(),
                       key="ex_listing")
    if sel != "(click on the map)" and sel != st.session_state.pick.get("listing"):
        r = df.loc[df.listing_id == sel].iloc[0]
        st.session_state.pick = {"lat": float(r.latitude), "lon": float(r.longitude), "listing": sel}

    m = ui.base_map(zoom=11, center=[st.session_state.pick["lat"], st.session_state.pick["lon"]])
    ui.add_grid_overlay(m, E.index_of(grid, grid), "Price index (90 m)")
    ui.add_listings(m, df, color_by="index", radius=4)
    fg = folium.FeatureGroup(name="Selected location")
    folium.Marker([st.session_state.pick["lat"], st.session_state.pick["lon"]],
                  icon=folium.Icon(color="red", icon="map-marker", prefix="fa")).add_to(fg)
    ui.finish_map(m)
    out = st_folium(m, height=560, width="stretch", feature_group_to_add=fg,
                    returned_objects=["last_clicked", "last_object_clicked"], key="explore_map")
    ui.index_legend()
    click = (out or {}).get("last_object_clicked") or (out or {}).get("last_clicked")
    if click:
        lat, lon = round(click["lat"], 6), round(click["lng"], 6)
        if (lat, lon) != (round(st.session_state.pick["lat"], 6), round(st.session_state.pick["lon"], 6)):
            d = np.hypot(df.latitude - lat, df.longitude - lon)
            near = df.listing_id.iloc[int(d.argmin())] if d.min() < 1e-5 else None
            st.session_state.pick = {"lat": lat, "lon": lon, "listing": near}
            st.rerun()

with right:
    p = st.session_state.pick
    lat, lon = p["lat"], p["lon"]
    if not E.inside_study_area([lon], [lat])[0]:
        st.error("This location is outside the study area (Gölbaşı district + listing area). "
                 "Please click inside the dashed boundary.")
    else:
        if p["listing"]:
            r = df.loc[df.listing_id == p["listing"]].iloc[0]
            ad_used = {"imar": r.imar_durumu, "m2": r.m2, "emsal": None if pd.isna(r.emsal) else r.emsal,
                       "gabari": None if pd.isna(r.gabari_raw) else r.gabari_raw,
                       "tapu": r.tapu_durumu, "kimden": r.kimden}
        else:
            ad_used = ad
        X = E.point_features(lat, lon, E.encode_ad(**ad_used))
        pred = float(E.predict_tl(X, v)[0])
        idx = float(E.index_of(np.array([pred]), grid)[0])
        st.markdown(f"""<div class="ps-card">
            <div style="color:var(--ps-muted);font-size:.8rem">PREDICTED LAND VALUE · {lat:.5f}, {lon:.5f}</div>
            <div style="font-size:2.1rem;font-weight:800;color:var(--ps-accent)">{ui.tl(pred)} TL/m²</div>
            <div>Price index <b>{idx:.0f}</b> (study-area median = 100) ·
            <span style="color:var(--ps-muted)">{ad_used['imar']}, {ui.tl(ad_used['m2'])} m²</span></div>
            <div style="margin-top:6px">Estimated parcel value: <b>{ui.tl(pred * ad_used['m2'])} TL</b></div>
            </div>""", unsafe_allow_html=True)
        if p["listing"]:
            r = df.loc[df.listing_id == p["listing"]].iloc[0]
            badge = {"Underpriced": "ps-under", "Fair": "ps-fair", "Overpriced": "ps-over"}[r.fair_label]
            st.markdown(f"""<div class="ps-card" style="margin-top:10px">
                <b>Listing {r.listing_id}</b> · {r.mahalle}<br>
                İmar {r.imar_durumu} · {ui.tl(r.m2)} m² · emsal {'–' if pd.isna(r.emsal) else f'{r.emsal:g}'}
                · gabari {'–' if pd.isna(r.gabari_raw) else r.gabari_raw} · {r.tapu_durumu} · {r.kimden}<br>
                Listed {r.ilan_tarihi} · asking <b>{ui.tl(r.fiyat_tl)} TL</b> = <b>{ui.tl(r.unit_tl_m2)} TL/m²</b><br>
                Spatial-CV prediction {ui.tl(r.pred_tl_m2)} TL/m² →
                <span class="ps-badge {badge}">{r.fair_label} {(r.price_ratio - 1) * 100:+.0f} %</span>
                </div>""", unsafe_allow_html=True)

        st.markdown("##### Location features at this point")
        feats = X.iloc[0]
        dist_cols = [c for c in X.columns if c.startswith("dist_")]
        dd = pd.DataFrame({"feature": [c.replace("dist_", "").replace("_", " ") for c in dist_cols],
                           "km": [feats[c] / 1000 for c in dist_cols]})
        fig = go.Figure(go.Bar(x=dd.km, y=dd.feature, orientation="h", marker_color="#2f5d3a",
                               text=[f"{k:.1f} km" for k in dd.km], textposition="outside"))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="distance (km)")
        st.plotly_chart(fig, width="stretch")
        rs = {"NDVI": feats.ndvi, "NDBI": feats.ndbi, "MNDWI": feats.mndwi, "Night lights (VIIRS)": feats.viirs,
              "Elevation (m)": feats.elevation, "Slope (°)": feats.slope, "Built-up share": feats.lc_built,
              "Built-up 2026 (DW)": feats.built_2026, "Built-up change 2019→26": feats.built_change}
        st.dataframe(pd.DataFrame({"value": rs}).style.format("{:.3f}"), width="stretch")

        near = df.assign(d_km=np.hypot(df.x - X.x[0], df.y - X.y[0]) / 1000).nsmallest(5, "d_km")
        st.markdown("##### Nearest collected listings")
        st.dataframe(near[["listing_id", "mahalle", "imar_durumu", "m2", "unit_tl_m2", "d_km"]]
                     .rename(columns={"unit_tl_m2": "TL/m²", "imar_durumu": "imar", "d_km": "km"}),
                     hide_index=True, width="stretch",
                     column_config={"TL/m²": st.column_config.NumberColumn(format="%.0f"),
                                    "km": st.column_config.NumberColumn(format="%.2f")})
