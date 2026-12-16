import folium
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui

ui.header("Land price index map",
          "Predicted TL/m² for every 90 m grid cell, expressed as an index (study-area median = 100). "
          "The map shows the value of the same reference parcel everywhere, so differences come from location. "
          "Change the reference parcel to see the map for another zoning or size.")

v = E.active_version()
with st.expander("Reference parcel (default: Villa, 1 000 m², emsal 0.20, gabari 6.5 m)", expanded=False):
    ref = ui.ad_inputs("ix")
grid = E.current_value_grid(reference=ref, version=v)
idx = E.index_of(grid, grid)

show = st.radio("Show", ["Price index", "TL/m² classes"], horizontal=True, label_visibility="collapsed")
left, right = st.columns([2.2, 1])
with left:
    m = ui.base_map(zoom=10)
    ui.add_grid_overlay(m, idx, "Price index (90 m)")
    df = E.listings_with_predictions(v)
    if st.toggle("Show listing points", value=False):
        ui.add_listings(m, df, color_by="index", radius=3)
    ui.finish_map(m)
    st_folium(m, height=600, width="stretch", returned_objects=[], key="ix_map")
    med = np.nanmedian(grid)
    if show == "Price index":
        ui.index_legend()
    else:
        labels = [f"{ui.tl(b * med / 100)}" for b in C.INDEX_BINS[1:-1]]
        ui.index_legend(f"Predicted TL/m² (median {ui.tl(med)} TL/m²) – class limits: " + " · ".join(labels))
with right:
    med = np.nanmedian(grid)
    c = st.columns(2)
    ui.kpi(c[0], "Median = 100", f"{ui.tl(med)}", "TL/m²")
    ui.kpi(c[1], "Top 5 % cells", f"> {np.nanpercentile(idx, 95):.0f}", "index")
    vals = idx[np.isfinite(idx)]
    shares = pd.cut(vals, C.INDEX_BINS, labels=C.INDEX_LABELS).value_counts().reindex(C.INDEX_LABELS)
    fig = px.bar(x=shares.index.astype(str), y=shares.values * 0.0081, color=shares.index.astype(str),
                 color_discrete_sequence=C.INDEX_COLORS, labels={"x": "index class", "y": "area (km²)"},
                 title="Area per index class")
    fig.update_layout(height=300, showlegend=False, margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig, width="stretch")
    st.markdown("##### Index by mahalle (listing locations)")
    mh = (df.groupby("mahalle").agg(listings=("listing_id", "size"), index=("value_index", "median"),
                                     asking=("unit_tl_m2", "median"))
          .sort_values("index", ascending=False).reset_index())
    st.dataframe(mh, hide_index=True, width="stretch", height=300,
                 column_config={"index": st.column_config.ProgressColumn("median index", format="%.0f",
                                                                         min_value=0, max_value=float(mh["index"].max())),
                                "asking": st.column_config.NumberColumn("median asking TL/m²", format="%.0f")})
