import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui

ui.header("Update model",
          "Retrain the LightGBM model with the collected and uploaded listings (same tuned hyper-parameters), "
          "evaluate it with the same spatial block cross-validation (3 km blocks, 5 folds), predict the map "
          "again and compare accuracy, maps and price index before and after the update.")

versions = E.list_versions()
active = E.active_version()
data = E.all_listings()
n_up = int((data.source == "uploaded").sum())

c = st.columns(4)
ui.kpi(c[0], "Active model", f"v{active['version']}", active["date"])
ui.kpi(c[1], "Training listings", f"{len(data)}", f"{n_up} uploaded")
ui.kpi(c[2], "Spatial-CV R²", f"{active['r2']:.3f}", "active model")
ui.kpi(c[3], "Spatial-CV RMSE", f"{ui.tl(active['rmse'])}", "TL/m², active model")
st.markdown("")

with st.container(border=True):
    st.markdown("##### Retrain")
    if n_up == 0 and E.layers_version() == "base":
        st.info("No uploaded data yet: retraining now reproduces the current model. Add listings or feature data "
                "on the **Upload data** page first to see a change.")
    note = st.text_input("Version note (optional)", placeholder="e.g. added 20 listings from January 2027")
    if st.button("🔁 Retrain, evaluate and update the maps", type="primary"):
        prog = st.progress(0, text="Computing features ...")
        msgs = []

        def log(m):
            msgs.append(m)
            prog.progress(min(0.1 + 0.15 * len(msgs), 0.9), text=f"Spatial cross-validation: {m}")

        info = E.retrain(data, note=note, log=log)
        prog.progress(1.0, text="Done")
        st.session_state.compare = (active["version"], info["version"])
        E.set_active_version(info["version"])
        st.rerun()

cmp = st.session_state.get("compare")
if cmp:
    old = next(v for v in E.list_versions() if v["version"] == cmp[0])
    new = next(v for v in E.list_versions() if v["version"] == cmp[1])
    st.success(f"Model v{new['version']} trained on {new['n_listings']} listings ({new['date']}) and set active.")
    st.markdown("##### Accuracy before and after the update (spatial block CV)")
    k = st.columns(3)
    for col, key, lab, fmt, better in [(k[0], "r2", "R²", "{:.3f}", 1), (k[1], "rmse", "RMSE (TL/m²)", "{:,.0f}", -1),
                                       (k[2], "mae", "MAE (TL/m²)", "{:,.0f}", -1)]:
        d = new[key] - old[key]
        col.metric(lab, fmt.format(new[key]), f"{d:+.3f}" if key == "r2" else f"{d:+,.0f}",
                   delta_color="normal" if better > 0 else "inverse",
                   help=f"v{old['version']}: {fmt.format(old[key])}")
    g_old = E.current_value_grid(version=old)
    g_new = E.current_value_grid(version=new)
    k = st.columns(2)
    k[0].metric("Map median (index 100), TL/m²", ui.tl(np.nanmedian(g_new)),
                f"{np.nanmedian(g_new) - np.nanmedian(g_old):+,.0f}")
    diff = 100 * (g_new / g_old - 1)
    k[1].metric("Mean change of predicted TL/m²", f"{np.nanmean(diff):+.1f} %")
    mc = st.columns(2)
    for col, g, title, key in [(mc[0], g_old, f"Before: v{old['version']}", "m_old"),
                               (mc[1], g_new, f"After: v{new['version']}", "m_new")]:
        with col:
            st.markdown(f"**{title}** – price index")
            m = ui.base_map(zoom=9)
            ui.add_grid_overlay(m, E.index_of(g, g), title)
            ui.finish_map(m)
            st_folium(m, height=380, width="stretch", returned_objects=[], key=key)
    ui.index_legend()

st.markdown("##### Model versions")
vt = pd.DataFrame(E.list_versions())[["version", "date", "n_listings", "r2", "rmse", "mae", "note"]]
vt["active"] = vt.version == E.active_version()["version"]
st.dataframe(vt, hide_index=True, width="stretch",
             column_config={"r2": st.column_config.NumberColumn("R² (spatial CV)", format="%.3f"),
                            "rmse": st.column_config.NumberColumn("RMSE TL/m²", format="%.0f"),
                            "mae": st.column_config.NumberColumn("MAE TL/m²", format="%.0f")})
if len(vt) > 1:
    fig = go.Figure()
    fig.add_trace(go.Bar(x="v" + vt.version, y=vt.r2, marker_color="#2f5d3a", name="R²"))
    fig.update_layout(height=240, margin=dict(l=10, r=10, t=30, b=10), title="Spatial-CV R² per version")
    st.plotly_chart(fig, width="stretch")
c = st.columns([2, 1])
choice = c[0].selectbox("Use model version", vt.version.tolist(), index=vt.index[vt.active][0])
if c[1].button("Set as active", disabled=choice == E.active_version()["version"]):
    E.set_active_version(choice)
    st.session_state.pop("compare", None)
    st.rerun()
