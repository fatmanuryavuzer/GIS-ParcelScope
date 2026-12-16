import folium
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui

ui.header("Filter & visualise",
          "Filter listings and predictions by zoning (imar durumu) and value class. "
          "Value classes use the price index of the predicted value (study-area median = 100).")

v = E.active_version()
df = E.listings_with_predictions(v)
grid = E.current_value_grid(version=v)

c = st.columns([1.4, 1.6, 1, 1])
imar = c[0].multiselect("İmar durumu", C.IMAR_OPTIONS, default=C.IMAR_OPTIONS)
classes = c[1].multiselect("Value class", list(C.VALUE_CLASSES), default=list(C.VALUE_CLASSES))
color_by = c[2].radio("Colour points by", ["Value class", "Fair-price label"])
show_grid = c[3].toggle("Show prediction grid", value=True)
fair = st.multiselect("Fair-price label", ["Underpriced", "Fair", "Overpriced"],
                      default=["Underpriced", "Fair", "Overpriced"])

sel = df[df.imar_durumu.isin(imar) & df.value_class.isin(classes) & df.fair_label.isin(fair)]

left, right = st.columns([1.6, 1])
with left:
    m = ui.base_map(zoom=10)
    if show_grid:
        idx = E.index_of(grid, grid)
        # show only the grid cells of the selected value classes
        keep = np.zeros_like(idx, dtype=bool)
        for k in classes:
            lo, hi = C.VALUE_CLASSES[k]
            keep |= (idx >= lo) & (idx < hi)
        ui.add_grid_overlay(m, np.where(keep, idx, np.nan), "Prediction grid (selected classes)")
    ui.add_listings(m, sel, color_by="index" if color_by == "Value class" else "fair", radius=5)
    ui.finish_map(m)
    st_folium(m, height=560, width="stretch", returned_objects=[], key="filter_map")
    ui.index_legend() if color_by == "Value class" else ui.fair_legend()
with right:
    c = st.columns(2)
    ui.kpi(c[0], "Selected listings", f"{len(sel)}", f"of {len(df)}")
    ui.kpi(c[1], "Median asking", f"{ui.tl(sel.unit_tl_m2.median()) if len(sel) else '–'}", "TL/m²")
    if len(sel):
        cnt = sel.groupby(["value_class", "imar_durumu"]).size().reset_index(name="listings")
        fig = px.bar(cnt, x="value_class", y="listings", color="imar_durumu",
                     category_orders={"value_class": list(C.VALUE_CLASSES), "imar_durumu": C.IMAR_OPTIONS},
                     labels={"value_class": "", "imar_durumu": "imar"}, title="Listings per value class")
        fig.update_layout(height=330, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.35))
        st.plotly_chart(fig, width="stretch")
        fig = px.scatter(sel, x="pred_tl_m2", y="unit_tl_m2", color="fair_label", color_discrete_map=ui.FAIR_COLORS,
                         log_x=True, log_y=True, hover_data=["listing_id", "mahalle", "imar_durumu"],
                         labels={"pred_tl_m2": "predicted TL/m²", "unit_tl_m2": "asking TL/m²", "fair_label": ""},
                         title="Asking vs predicted")
        lo, hi = sel[["pred_tl_m2", "unit_tl_m2"]].min().min(), sel[["pred_tl_m2", "unit_tl_m2"]].max().max()
        fig.add_shape(type="line", x0=lo, y0=lo, x1=hi, y1=hi, line=dict(dash="dash", color="#6b7f8c"))
        fig.update_layout(height=330, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.3))
        st.plotly_chart(fig, width="stretch")

st.dataframe(sel[["listing_id", "mahalle", "imar_durumu", "m2", "unit_tl_m2", "pred_tl_m2", "value_index",
                  "value_class", "fair_label"]], hide_index=True, width="stretch", height=280,
             column_config={"unit_tl_m2": st.column_config.NumberColumn("asking TL/m²", format="%.0f"),
                            "pred_tl_m2": st.column_config.NumberColumn("predicted TL/m²", format="%.0f"),
                            "value_index": st.column_config.NumberColumn("index", format="%.0f")})
