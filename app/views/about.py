import pandas as pd
import plotly.express as px
import streamlit as st

from parcelscope import config as C, engine as E, ui

ui.header("Method & team",
          "How the valuation system was built, how accurate it is, and who built it.")

t1, t2, t3, t4 = st.tabs(["🧭 Workflow", "📈 Models & SHAP", "🌐 Spatial autocorrelation", "👥 Team"])

with t1:
    steps = [
        ("1 · Listings", "304 'Satılık Arsa' listings in Gölbaşı collected manually from publicly visible ads "
                         "(8 Nov – 4 Dec 2026); no scraping. Listing numbers and URLs are kept only in the private "
                         "report appendix. Outliers flagged, not removed."),
        ("2 · Coordinates & ad details", "Parcel centroid from the listing map; imar, m², price, emsal, gabari, "
                                         "tapu, seller type. Label: unit_tl_m2 = price / m²."),
        ("3 · Features (36)", "Sentinel-2 indices, VIIRS night lights, SRTM elevation/slope, WorldCover, Dynamic "
                              "World built-up and change (Google Earth Engine, exported once and stored in "
                              "data/rasters); distances to 8 OSM/Overture layers and 2 centres (data/osm)."),
        ("4 · Dataset & Moran's I", "regression_dataset.csv, value_points.gpkg/.shp; Global Moran's I and LISA."),
        ("5 · Models", "Random Forest, XGBoost, LightGBM tuned and compared with spatial block CV (3 km)."),
        ("6 · Value map", "Best model (LightGBM) predicts TL/m² on a 30 m grid for a reference parcel."),
        ("7 · This web DSS", "Streamlit + Folium. All processing (features, prediction, upload, retraining, maps) "
                             "runs on this server from stored layers; no GEE / Google Maps calls at run time."),
    ]
    for t, d in steps:
        st.markdown(f'<div class="ps-card" style="margin-bottom:8px"><b>{t}</b><br>'
                    f'<span style="color:var(--ps-muted)">{d}</span></div>', unsafe_allow_html=True)
    st.markdown("##### Feature layers stored in the backend")
    p = C.ROOT / "docs" / "features.md"
    if p.exists():
        with st.expander("Source, date and resolution of every feature (docs/features.md)"):
            st.markdown(p.read_text(encoding="utf-8"))

with t2:
    p = C.RESULTS_DIR / "model_comparison.csv"
    if p.exists():
        mc = pd.read_csv(p).drop(columns=["params"], errors="ignore")
        st.markdown("##### Model comparison (spatial block CV unless noted)")
        st.dataframe(mc, hide_index=True, width="stretch",
                     column_config={"r2": st.column_config.NumberColumn("R²", format="%.3f"),
                                    "rmse_tl_m2": st.column_config.NumberColumn("RMSE TL/m²", format="%.0f"),
                                    "mae_tl_m2": st.column_config.NumberColumn("MAE TL/m²", format="%.0f"),
                                    "r2_log": st.column_config.NumberColumn("R² (log)", format="%.3f")})
    c = st.columns(2)
    p = C.RESULTS_DIR / "shap_importance.csv"
    if p.exists():
        sh = pd.read_csv(p).head(15).iloc[::-1]
        fig = px.bar(sh, x="mean_abs_shap", y="feature", orientation="h", color_discrete_sequence=["#2f5d3a"],
                     title="Mean |SHAP| – best model (LightGBM)")
        fig.update_layout(height=460, margin=dict(l=10, r=10, t=40, b=10))
        c[0].plotly_chart(fig, width="stretch")
    for f in ["shap_summary.png", "observed_vs_predicted.png"]:
        p = C.FIGURES_DIR / f
        if p.exists():
            c[1].image(str(p), width="stretch")

with t3:
    p = C.RESULTS_DIR / "morans_i_global.csv"
    if p.exists():
        st.dataframe(pd.read_csv(p), hide_index=True, width="stretch")
    c = st.columns(2)
    for col, f in zip(c, ["moran_scatterplot.png", "lisa_cluster_map.png"]):
        p = C.FIGURES_DIR / f
        if p.exists():
            col.image(str(p), width="stretch")

with t4:
    rows = "".join(f"<tr><td style='padding:6px 18px 6px 0'>{n}</td><td>{no}</td></tr>" for n, no in C.MEMBERS)
    st.markdown(f"""<div class="ps-card">
        <div style="font-size:1.15rem;font-weight:700;color:var(--ps-accent)">{C.PROJECT_TITLE}</div>
        <div style="color:var(--ps-muted);margin-bottom:10px">{C.COURSE}</div>
        <table><tr><th style="text-align:left;padding-right:18px">Group member</th><th style="text-align:left">
        Student number</th></tr>{rows}</table>
        <div style="margin-top:12px"><b>Supervisor:</b> {C.SUPERVISOR}</div>
        <div style="margin-top:6px"><a href="{C.REPO_URL}" target="_blank">{C.REPO_URL}</a></div>
        </div>""", unsafe_allow_html=True)
