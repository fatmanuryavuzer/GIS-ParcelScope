import folium
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui

ui.header("Fair-price check",
          "Enter a parcel (location, m², imar, asking price) or pick a collected listing. "
          "The asking price is compared with the model prediction and labelled underpriced, fair or overpriced.")

v = E.active_version()
df = E.listings_with_predictions(v)
grid = E.current_value_grid(version=v)
band = st.slider("Fair band (± % around the predicted value)", 5, 30, int(C.FAIR_BAND * 100), 1) / 100

mode = st.radio("Parcel to check", ["Enter a new parcel", "Select a collected listing"], horizontal=True)

if "fp_pt" not in st.session_state:
    st.session_state.fp_pt = (39.7880, 32.8060)

left, right = st.columns([1.25, 1])
with left:
    if mode == "Select a collected listing":
        lid = st.selectbox("Listing", df.listing_id, format_func=lambda i: f"{i} · "
                           f"{df.set_index('listing_id').loc[i, 'mahalle']} · "
                           f"{df.set_index('listing_id').loc[i, 'imar_durumu']}")
        r = df.loc[df.listing_id == lid].iloc[0]
        lat, lon = float(r.latitude), float(r.longitude)
        ad = {"imar": r.imar_durumu, "m2": float(r.m2), "emsal": None if pd.isna(r.emsal) else r.emsal,
              "gabari": None if pd.isna(r.gabari_raw) else r.gabari_raw, "tapu": r.tapu_durumu, "kimden": r.kimden}
        asking = float(r.fiyat_tl)
        pred = float(r.pred_tl_m2)
        st.caption("For collected listings the prediction is the spatial cross-validation (out-of-fold) "
                   "prediction, so the listing's own price was not used to predict it.")
    else:
        st.markdown("**1 · Location** – click the map (or type coordinates)")
        cc = st.columns(2)
        lat = cc[0].number_input("Latitude", 39.30, 39.95, float(st.session_state.fp_pt[0]), format="%.6f")
        lon = cc[1].number_input("Longitude", 32.40, 33.05, float(st.session_state.fp_pt[1]), format="%.6f")
        st.markdown("**2 · Parcel details**")
        ad = ui.ad_inputs("fp")
        asking = st.number_input("**3 · Asking price (TL, total)**", 10_000.0, 5e9, 12_000_000.0, step=100_000.0,
                                 format="%.0f")
        pred = None

    m = ui.base_map(zoom=12, center=[lat, lon])
    ui.add_grid_overlay(m, E.index_of(grid, grid), "Price index (90 m)", show=False)
    fg = folium.FeatureGroup(name="Parcel")
    folium.Marker([lat, lon], icon=folium.Icon(color="red", icon="home", prefix="fa")).add_to(fg)
    ui.finish_map(m)
    out = st_folium(m, height=360, width="stretch", feature_group_to_add=fg,
                    returned_objects=["last_clicked"], key="fp_map")
    if mode == "Enter a new parcel" and out and out.get("last_clicked"):
        p = (round(out["last_clicked"]["lat"], 6), round(out["last_clicked"]["lng"], 6))
        if p != st.session_state.fp_pt:
            st.session_state.fp_pt = p
            st.rerun()

with right:
    if not E.inside_study_area([lon], [lat])[0]:
        st.error("The location is outside the study area. Choose a point inside the dashed boundary.")
        st.stop()
    if pred is None:
        pred = float(E.predict_tl(E.point_features(lat, lon, E.encode_ad(**ad)), v)[0])
    unit = asking / ad["m2"]
    ratio = unit / pred
    label = E.fair_label(ratio, band)
    css = {"Underpriced": "ps-under", "Fair": "ps-fair", "Overpriced": "ps-over"}[label]
    st.markdown(f"""<div class="ps-card" style="text-align:center">
        <div style="color:var(--ps-muted);font-size:.8rem">RESULT</div>
        <div style="margin:6px 0"><span class="ps-badge {css}" style="font-size:1.4rem">{label}</span></div>
        <div>Asking <b>{ui.tl(unit)} TL/m²</b> vs predicted <b>{ui.tl(pred)} TL/m²</b></div>
        <div style="font-size:1.3rem;font-weight:700;margin-top:4px">{(ratio - 1) * 100:+.1f} %</div>
        <div style="color:var(--ps-muted)">Predicted parcel value ≈ {ui.tl(pred * ad['m2'])} TL
        (fair range {ui.tl(pred * ad['m2'] * (1 - band))} – {ui.tl(pred * ad['m2'] * (1 + band))} TL)</div>
        </div>""", unsafe_allow_html=True)
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=(ratio - 1) * 100, number={"suffix": " %", "valueformat": "+.0f"},
        gauge={"axis": {"range": [-100, 150]}, "bar": {"color": "rgba(0,0,0,0)"},
               "threshold": {"line": {"color": "#e11d48", "width": 6}, "thickness": 0.9,
                             "value": float(np.clip((ratio - 1) * 100, -100, 150))},
               "steps": [{"range": [-100, -band * 100], "color": "#bfe8d2"},
                         {"range": [-band * 100, band * 100], "color": "#cddcf4"},
                         {"range": [band * 100, 150], "color": "#f6c6bd"}]},
        title={"text": "Asking price vs predicted value"}))
    fig.update_layout(height=260, margin=dict(l=20, r=20, t=50, b=10))
    st.plotly_chart(fig, width="stretch")
    rmse = v["rmse"]
    st.info(f"Typical model error (spatial CV RMSE) is about {ui.tl(rmse)} TL/m² and MAE {ui.tl(v['mae'])} TL/m². "
            "Treat results close to the band edges with care.")

st.markdown("##### All collected listings")
tab = df.assign(fair=[E.fair_label(x, band) for x in df.price_ratio])
counts = tab.fair.value_counts()
c = st.columns(3)
for col, k in zip(c, ["Underpriced", "Fair", "Overpriced"]):
    ui.kpi(col, k, f"{counts.get(k, 0)}", f"{counts.get(k, 0) / len(tab) * 100:.0f} % of listings")
st.dataframe(tab[["listing_id", "mahalle", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2", "pred_tl_m2",
                  "price_ratio", "fair"]].assign(price_ratio=lambda d: (d.price_ratio - 1) * 100),
             hide_index=True, width="stretch", height=300,
             column_config={"fiyat_tl": st.column_config.NumberColumn("asking TL", format="%.0f"),
                            "unit_tl_m2": st.column_config.NumberColumn("asking TL/m²", format="%.0f"),
                            "pred_tl_m2": st.column_config.NumberColumn("predicted TL/m²", format="%.0f"),
                            "price_ratio": st.column_config.NumberColumn("difference %", format="%+.0f"),
                            "imar_durumu": "imar"})
