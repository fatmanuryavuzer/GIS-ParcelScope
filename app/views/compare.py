import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui

ui.header("Compare listings",
          "Side-by-side comparison of the listings in the compare basket: ad details, asking price, model value "
          "and the location features behind the model value.")

v = E.active_version()
df = E.listings_with_predictions(v)
basket = st.session_state.get("basket", [])
if "cmp_pick" not in st.session_state:
    st.session_state.cmp_pick = [b for b in basket if b in set(df.listing_id)]
pick = st.multiselect("Listings to compare (2–4)", df.listing_id.tolist(), max_selections=4, key="cmp_pick",
                      format_func=lambda i: f"{i} · {df.set_index('listing_id').loc[i, 'mahalle']}")
st.session_state.basket = list(pick)
if len(pick) < 2:
    st.info("Choose at least two listings here, or tick listings on the **Find land** page.")
    st.stop()

sub = df.set_index("listing_id").loc[pick].reset_index()
cols = st.columns(len(sub))
for num, (col, r) in enumerate(zip(cols, sub.itertuples()), 1):
    with col, st.container(border=True):
        st_folium(ui.satellite_map(r.latitude, r.longitude), height=230, width="stretch",
                  returned_objects=[], key=f"sat_{r.listing_id}")
        css = {"Underpriced": "ps-under", "Fair": "ps-fair", "Overpriced": "ps-over"}[r.fair_label]
        st.markdown(f"""<div class="ps-lc"><div class="loc">{str(r.mahalle).replace(' Mh.', '')}</div>
            <div class="sub">{ui.pin_badge(num)}{r.listing_id} · {r.imar_durumu} · {ui.tl(r.m2)} m²</div>
            <div class="price">{ui.tl(r.fiyat_tl)} TL</div>
            <div class="row">{ui.tl(r.unit_tl_m2)} TL/m² (listing)</div>
            <div class="row">{ui.tl(r.pred_tl_m2)} TL/m² (model)</div>
            <span class="ps-badge {css}">{ui.FAIR_TEXT[r.fair_label]} {(r.price_ratio - 1) * 100:+.0f} %</span>
            </div>""", unsafe_allow_html=True)

rows = {
    "Mahalle": sub.mahalle, "İmar durumu": sub.imar_durumu, "Area (m²)": sub.m2.map(ui.tl),
    "Asking price (TL)": sub.fiyat_tl.map(ui.tl), "Asking TL/m²": sub.unit_tl_m2.map(ui.tl),
    "Model TL/m²": sub.pred_tl_m2.map(ui.tl), "Asking vs model": ((sub.price_ratio - 1) * 100).map("{:+.0f} %".format),
    "Price index": sub.value_index.map("{:.0f}".format), "Emsal": sub.emsal.map(lambda x: "–" if pd.isna(x) else f"{x:g}"),
    "Gabari": sub.gabari_raw.fillna("–").astype(str), "Tapu": sub.tapu_durumu, "Seller": sub.kimden,
    "Listing date": sub.ilan_tarihi,
    "To Gölbaşı centre (km)": (sub.dist_golbasi_centre / 1000).map("{:.1f}".format),
    "To Kızılay (km)": (sub.dist_ankara_centre / 1000).map("{:.1f}".format),
    "To main road (km)": (sub.dist_main_roads / 1000).map("{:.2f}".format),
    "To public transport (km)": (sub.dist_public_transport / 1000).map("{:.2f}".format),
    "To school (km)": (sub.dist_schools / 1000).map("{:.2f}".format),
    "To hospital (km)": (sub.dist_hospitals / 1000).map("{:.2f}".format),
    "To park (km)": (sub.dist_parks / 1000).map("{:.2f}".format),
    "To lake (km)": (sub.dist_lakes / 1000).map("{:.2f}".format),
    "NDVI (green)": sub.ndvi.map("{:.2f}".format), "Night lights": sub.viirs.map("{:.1f}".format),
}
table = pd.DataFrame(rows).T
table.columns = sub.listing_id
st.markdown('<div class="ps-h">Details</div>', unsafe_allow_html=True)
st.dataframe(table, width="stretch", height=min(40 + 35 * len(table), 820))

c = st.columns(2)
with c[0]:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=sub.listing_id, y=sub.unit_tl_m2, name="Asking TL/m²", marker_color="#b4472b"))
    fig.add_trace(go.Bar(x=sub.listing_id, y=sub.pred_tl_m2, name="Model TL/m²", marker_color=ui.T["accent"]))
    fig.update_layout(barmode="group", height=340, margin=dict(l=10, r=10, t=40, b=10),
                      title="Asking vs model value", paper_bgcolor="rgba(0,0,0,0)", legend=dict(orientation="h"))
    st.plotly_chart(fig, width="stretch")
with c[1]:
    m = ui.base_map(zoom=11, center=[sub.latitude.mean(), sub.longitude.mean()])
    ui.add_price_labels(m, sub, col="unit_tl_m2")
    ui.finish_map(m)
    st_folium(m, height=340, width="stretch", returned_objects=[], key="cmp_map")
