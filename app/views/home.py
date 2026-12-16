import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui

v = E.active_version()
df = E.listings_with_predictions(v)
grid = E.current_value_grid(version=v)

if "basket" not in st.session_state:
    st.session_state.basket = []
basket = st.session_state.basket

ui.header("Find the right land.",
          "Explore land listings in Gölbaşı, Ankara together with model values and the land value map, "
          "and check whether an asking price is in line with the model.",
          hero=True, strip_extra=f'<span class="ps-pill">{len(basket)} / 4 in compare basket</span>')

# ---------------------------------------------------------------------------
# Filters (left panel)
# ---------------------------------------------------------------------------
left, mid, right = st.columns([0.85, 2.05, 1.75], gap="medium")
with left:
    with st.container(border=True):
        st.markdown('<div class="ps-h">Filter</div>', unsafe_allow_html=True)
        with st.form("filters", border=False):
            mh = st.selectbox(":material/location_on: Mahalle", ["All"] + sorted(df.mahalle.dropna().unique()))
            bmax = float(np.ceil(df.fiyat_tl.quantile(0.98) / 1e6))
            budget = st.slider(":material/payments: Budget (million TL)", 0.0, bmax, (0.0, bmax), 0.5,
                               help="The top of the slider means \"and above\", so all listings are included.")
            amax = int(np.ceil(df.m2.quantile(0.98) / 100) * 100)
            area = st.slider(":material/crop_free: Area (m²)", 0, amax, (0, amax), 50,
                             help="The top of the slider means \"and above\", so all listings are included.")
            st.markdown("**:material/layers: İmar durumu**")
            imar = [o for o in C.IMAR_OPTIONS if st.checkbox(f"{o} ({(df.imar_durumu == o).sum()})", value=True,
                                                              key=f"f_{o}")]
            st.markdown("**:material/sell: Price vs model**")
            fair = [o for o in ["Underpriced", "Fair", "Overpriced"]
                    if st.checkbox(ui.FAIR_TEXT[o], value=True, key=f"fl_{o}")]
            st.form_submit_button(":material/search: Update results", type="primary", width="stretch")

sel = df[df.fiyat_tl.between(budget[0] * 1e6, budget[1] * 1e6 if budget[1] < bmax else 1e12)
         & df.m2.between(area[0], area[1] if area[1] < amax else 1e9)
         & df.imar_durumu.isin(imar) & df.fair_label.isin(fair)]
if mh != "All":
    sel = sel[sel.mahalle == mh]

# ---------------------------------------------------------------------------
# Listing cards (middle)
# ---------------------------------------------------------------------------
SORTS = {"Best value first (asking vs model)": ("price_ratio", True),
         "Asking price (low → high)": ("fiyat_tl", True), "Asking price (high → low)": ("fiyat_tl", False),
         "TL/m² (low → high)": ("unit_tl_m2", True), "Area (large → small)": ("m2", False)}
PAGE = 6


def toggle(lid: str):
    b = st.session_state.basket
    if lid in b:
        b.remove(lid)
    elif len(b) < 4:
        b.append(lid)
    else:
        st.toast("The compare basket holds up to 4 listings.")
    st.session_state[f"cmp_{lid}"] = lid in b


with mid:
    with st.container(border=True):
        tab = st.segmented_control("view", [f"Listings ({len(sel)})", "Map values", "Model results"],
                                   default=f"Listings ({len(sel)})", label_visibility="collapsed", key="mid_tab") \
            or f"Listings ({len(sel)})"
        if tab.startswith("Listings"):
            c = st.columns([1, 1.6])
            c[0].markdown(f"**{len(sel)}** listings found")
            sort = c[1].selectbox("Sort", list(SORTS), label_visibility="collapsed")
            col, asc = SORTS[sort]
            sel = sel.sort_values(col, ascending=asc)
            n_pages = max(1, int(np.ceil(len(sel) / PAGE)))
            page = min(st.session_state.get("page", 1), n_pages)
            shown = sel.iloc[(page - 1) * PAGE: page * PAGE]
            for num, r in enumerate(shown.itertuples(), 1):
                with st.container(border=True):
                    cc = st.columns([0.12, 0.85, 1.3, 1.5], vertical_alignment="center")
                    cc[0].checkbox("compare", value=r.listing_id in basket, key=f"cmp_{r.listing_id}",
                                   on_change=toggle, args=(r.listing_id,), label_visibility="collapsed")
                    th = ui.thumb(r.listing_id)
                    if th:
                        cc[1].image(th, width="stretch")
                    else:
                        cc[1].markdown(ui.icon("pin", 60), unsafe_allow_html=True)
                    loc = str(r.mahalle).replace(" Mh.", "") if pd.notna(r.mahalle) else "Gölbaşı"
                    cc[2].markdown(f"""<div class="ps-lc">
                        <div class="row">{ui.icon('pin', 18, '#b4472b')}<span class="loc">{loc}</span></div>
                        <div class="sub">{ui.pin_badge(num)}Gölbaşı · {r.listing_id}</div>
                        <div class="row">{ui.icon('area', 18, '#1f2a1f')}{ui.tl(r.m2)} m²</div>
                        <div class="row">{ui.icon('layers', 18, '#1f2a1f')}{r.imar_durumu}</div></div>""",
                                   unsafe_allow_html=True)
                    css = {"Underpriced": "ps-under", "Fair": "ps-fair", "Overpriced": "ps-over"}[r.fair_label]
                    mark = {"Underpriced": "↓", "Fair": "✓", "Overpriced": "↑"}[r.fair_label]
                    cc[3].markdown(f"""<div class="ps-lc">
                        <div class="price">{ui.tl(r.fiyat_tl)} TL</div>
                        <div class="row">{ui.icon('tag', 17, '#b4472b')}<b>{ui.tl(r.unit_tl_m2)}</b>&nbsp;TL/m² listing</div>
                        <div class="row">{ui.icon('target', 17, '#1f2a1f')}<b>{ui.tl(r.pred_tl_m2)}</b>&nbsp;TL/m² model</div>
                        <span class="ps-badge {css}">{mark} {ui.FAIR_TEXT[r.fair_label]}
                        {(r.price_ratio - 1) * 100:+.0f} %</span></div>""", unsafe_allow_html=True)
            if len(sel) == 0:
                st.info("No listing matches the filters. Widen the budget or area range.")
            pc = st.columns([1, 2, 1], vertical_alignment="center")
            if pc[0].button("← Previous", disabled=page <= 1, width="stretch"):
                st.session_state.page = page - 1
                st.rerun()
            pc[1].markdown(f"<div style='text-align:center;color:#6b6f62'>Page {page} of {n_pages}</div>",
                           unsafe_allow_html=True)
            if pc[2].button("Next →", disabled=page >= n_pages, width="stretch"):
                st.session_state.page = page + 1
                st.rerun()
        elif tab == "Map values":
            idx = E.index_of(grid, grid)
            k = st.columns(2)
            ui.kpi(k[0], "Map median (index 100)", f"{ui.tl(np.nanmedian(grid))} TL/m²", "reference parcel")
            ui.kpi(k[1], "Top 5 % of the area", f"> {ui.tl(np.nanpercentile(grid, 95))} TL/m²",
                   f"index > {np.nanpercentile(idx, 95):.0f}")
            vals = idx[np.isfinite(idx)]
            shares = pd.cut(vals, C.INDEX_BINS, labels=C.INDEX_LABELS).value_counts().reindex(C.INDEX_LABELS)
            fig = px.bar(x=shares.index.astype(str), y=shares.values * 0.0081, color=shares.index.astype(str),
                         color_discrete_sequence=C.INDEX_COLORS, labels={"x": "price index class", "y": "area (km²)"},
                         title="Area per price index class")
            fig.update_layout(height=300, showlegend=False, margin=dict(l=10, r=10, t=40, b=10),
                              paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch")
            mt = (df.groupby("mahalle").agg(listings=("listing_id", "size"), model=("pred_tl_m2", "median"),
                                            asking=("unit_tl_m2", "median"))
                  .sort_values("model", ascending=False).reset_index())
            st.dataframe(mt, hide_index=True, width="stretch", height=300,
                         column_config={"model": st.column_config.NumberColumn("model TL/m²", format="%.0f"),
                                        "asking": st.column_config.NumberColumn("asking TL/m²", format="%.0f")})
            st.page_link("views/index_map.py", label="Open the full price index map", icon=":material/map:")
        else:
            p = C.RESULTS_DIR / "model_comparison.csv"
            mc = pd.read_csv(p)
            mc = mc[(mc.cv == "spatial")][["model", "setting", "r2", "rmse_tl_m2", "mae_tl_m2"]]
            st.markdown(f"Best model: **LightGBM**, spatial block cross-validation (3 km blocks, 5 folds). "
                        f"Active version **v{v['version']}**: R² {v['r2']:.2f}, RMSE {ui.tl(v['rmse'])} TL/m².")
            st.dataframe(mc, hide_index=True, width="stretch",
                         column_config={"r2": st.column_config.NumberColumn("R²", format="%.3f"),
                                        "rmse_tl_m2": st.column_config.NumberColumn("RMSE TL/m²", format="%.0f"),
                                        "mae_tl_m2": st.column_config.NumberColumn("MAE TL/m²", format="%.0f")})
            sh = pd.read_csv(C.RESULTS_DIR / "shap_importance.csv").head(10).iloc[::-1]
            fig = px.bar(sh, x="mean_abs_shap", y="feature", orientation="h",
                         color_discrete_sequence=[ui.T["accent"]], title="What drives the value (mean |SHAP|)")
            fig.update_layout(height=340, margin=dict(l=10, r=10, t=40, b=10), paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch")
            st.page_link("views/about.py", label="Method, Moran's I and SHAP details", icon=":material/info:")

# ---------------------------------------------------------------------------
# Map (right)
# ---------------------------------------------------------------------------
with right:
    layer = st.selectbox("Map layer", ["Model unit value (TL/m²)", "Price index (median = 100)", "No value layer"],
                         label_visibility="collapsed")
    m = ui.base_map(zoom=11, center=[39.80, 32.79])
    if not layer.startswith("No"):
        ui.add_grid_overlay(m, E.index_of(grid, grid), layer)
        ui.add_index_legend(m, grid, as_tl=layer.startswith("Model"))
    ui.add_listings(m, sel, color_by="fair", radius=4, name="Listings")
    if tab.startswith("Listings") and len(sel):
        ui.add_price_labels(m, shown)
    ui.add_basket_marks(m, df[df.listing_id.isin(basket)])
    if len(sel):
        m.fit_bounds([[sel.latitude.min(), sel.longitude.min()], [sel.latitude.max(), sel.longitude.max()]],
                     padding=(20, 20))
    ui.finish_map(m)
    st_folium(m, height=720, width="stretch", returned_objects=[], key="home_map")
    ui.fair_legend()
    st.markdown('<div style="font-size:.85rem;color:var(--ps-muted)">Numbered pins = the cards on this page. '
                '<span style="display:inline-block;width:12px;height:12px;border:3px solid #e0a100;border-radius:50%;'
                'vertical-align:-2px"></span> Gold ring = listing in the compare basket.</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Compare basket (bottom)
# ---------------------------------------------------------------------------
with st.container(border=True):
    cols = st.columns([1.3, 1, 1, 1, 1, 1.2], vertical_alignment="center")
    cols[0].markdown(f"""<div style="display:flex;gap:12px;align-items:center">{ui.icon('scale', 34)}
        <div><div class="ps-h" style="margin:0">Compare basket ({len(basket)})</div>
        <div style="color:#6b6f62;font-size:.85rem">Tick listings to compare them side by side.</div></div></div>""",
                     unsafe_allow_html=True)
    for i in range(4):
        if i < len(basket):
            r = df.loc[df.listing_id == basket[i]].iloc[0]
            with cols[i + 1]:
                cc = st.columns([1, 1.6, 0.5], vertical_alignment="center")
                th = ui.thumb(r.listing_id)
                if th:
                    cc[0].image(th, width="stretch")
                cc[1].markdown(f"**{str(r.mahalle).replace(' Mh.', '')}**<br><span style='font-size:.82rem'>"
                               f"{ui.tl(r.m2)} m² · {ui.tl(r.fiyat_tl / 1e6, 2)} M TL</span>", unsafe_allow_html=True)
                cc[2].button("✕", key=f"rm_{r.listing_id}", on_click=toggle, args=(r.listing_id,))
    cols[5].page_link("views/compare.py", label=f"Compare ({len(basket)}) →", icon=":material/balance:",
                      width="stretch", disabled=len(basket) < 2)
