import folium
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from parcelscope import config as C, engine as E, ui

ui.header("Scenarios",
          "What-if analysis for planners and owners: change the emsal or zoning of a parcel, or add a new "
          "metro station, park, school or other facility and see how the predicted values change.")

v = E.active_version()
df = E.listings_with_predictions(v)
mode = st.segmented_control("Scenario type", ["🏗️ Change emsal / zoning of a parcel",
                                              "🚇 Add a new metro station, park …"],
                            default="🏗️ Change emsal / zoning of a parcel", key="sc_mode",
                            label_visibility="collapsed") or "🏗️ Change emsal / zoning of a parcel"
tab1 = True if mode.startswith("🏗️") else None
tab2 = True if mode.startswith("🚇") else None

# ---------------------------------------------------------------------------
if tab1 is not None:
    c = st.columns([1.2, 1])
    with c[0]:
        lid = st.selectbox("Parcel location", ["Gölbaşı town centre"] + df.listing_id.tolist(), key="sc_loc",
                           format_func=lambda i: i if i.startswith("Gölbaşı") else
                           f"{i} · {df.set_index('listing_id').loc[i, 'mahalle']}")
        if lid.startswith("Gölbaşı"):
            lat, lon = 39.7880, 32.8060
            base = dict(C.REFERENCE)
        else:
            r = df.loc[df.listing_id == lid].iloc[0]
            lat, lon = float(r.latitude), float(r.longitude)
            base = {"imar": r.imar_durumu, "m2": float(r.m2), "emsal": None if pd.isna(r.emsal) else float(r.emsal),
                    "gabari": None if pd.isna(r.gabari_raw) else r.gabari_raw, "tapu": r.tapu_durumu,
                    "kimden": r.kimden}
        st.markdown("**Current parcel**")
        st.caption(f"{base['imar']} · {ui.tl(base['m2'])} m² · emsal "
                   f"{'not stated' if base['emsal'] is None else base['emsal']} · gabari {base['gabari'] or '–'}")
        st.markdown("**Scenario**")
        cc = st.columns(2)
        new_emsal = cc[0].slider("New emsal (KAKS)", 0.05, 2.0, float(base["emsal"] or 0.20), 0.05)
        new_imar = cc[1].selectbox("New imar", C.IMAR_OPTIONS, index=C.IMAR_OPTIONS.index(base["imar"]))
    X0 = E.point_features(lat, lon, E.encode_ad(**base))
    before = float(E.predict_tl(X0, v)[0])
    scen = {**base, "emsal": new_emsal, "imar": new_imar}
    X1 = E.point_features(lat, lon, E.encode_ad(**scen))
    after = float(E.predict_tl(X1, v)[0])
    with c[1]:
        k = st.columns(2)
        ui.kpi(k[0], "Before", f"{ui.tl(before)}", f"TL/m² · {ui.tl(before * base['m2'] / 1e6, 1)} M TL")
        ui.kpi(k[1], "Scenario", f"{ui.tl(after)}", f"TL/m² · {(after / before - 1) * 100:+.1f} %")
        emsals = np.round(np.arange(0.05, 2.01, 0.05), 2)
        rows = []
        for e in emsals:
            ad = E.encode_ad(**{**scen, "emsal": float(e)})
            Xe = X1.copy()
            for kk, vv in ad.items():
                Xe[kk] = vv
            rows.append(float(E.predict_tl(Xe, v)[0]))
        fig = go.Figure(go.Scatter(x=emsals, y=rows, mode="lines", line=dict(color="#2f5d3a", width=3)))
        fig.add_trace(go.Scatter(x=[new_emsal], y=[after], mode="markers", marker=dict(size=12, color="#d2442d"),
                                 name="scenario"))
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=40, b=10), showlegend=False,
                          title=f"Predicted TL/m² vs emsal ({new_imar})", xaxis_title="emsal",
                          yaxis_title="TL/m²")
        st.plotly_chart(fig, width="stretch")
    st.caption("The curve shows what the model learned from the listings; flat parts mean the listings carry "
               "little information about that emsal range.")

# ---------------------------------------------------------------------------
if tab2 is not None:
    if "facilities" not in st.session_state:
        st.session_state.facilities = []
    c = st.columns([1.5, 1])
    with c[1]:
        kind = st.selectbox("Facility type", list(C.FACILITY_LAYERS), format_func=C.FACILITY_LAYERS.get)
        st.caption("Click the map at the place of the new facility, then press **Add**.")
        last = st.session_state.get("sc_last")
        cc = st.columns(2)
        if cc[0].button("➕ Add at clicked point", disabled=last is None, type="primary"):
            if E.inside_study_area([last[1]], [last[0]])[0]:
                st.session_state.facilities.append({"layer": kind, "lat": last[0], "lon": last[1]})
            else:
                st.error("The point is outside the study area.")
        if cc[1].button("🗑️ Clear all", disabled=not st.session_state.facilities):
            st.session_state.facilities = []
        if st.session_state.facilities:
            st.dataframe(pd.DataFrame(st.session_state.facilities).assign(
                layer=lambda d: d.layer.map(C.FACILITY_LAYERS)), hide_index=True, width="stretch")
        with st.expander("Reference parcel for the change map", expanded=False):
            ref = ui.ad_inputs("sc2", show_extra=False, cols=st.columns(1) * 3)

    extra = {}
    for f in st.session_state.facilities:
        x, y = E.to_utm([f["lon"]], [f["lat"]])
        extra.setdefault(f["layer"], []).append((float(x[0]), float(y[0])))

    with c[0]:
        m = ui.base_map(zoom=11)
        change = None
        if extra:
            g0 = E.current_value_grid(reference=ref, version=v)
            g1 = E.predict_grid(ref, v, extra=extra)
            change = 100 * (g1 / g0 - 1)
            vmax = float(np.nanpercentile(np.abs(change[change != 0]), 99)) if np.any(change != 0) else 1.0
            ui.add_grid_overlay(m, np.where(np.abs(change) > 0.05, change, np.nan), "Change (%)", kind="change",
                                vmax=vmax)
        fg = folium.FeatureGroup(name="New facilities")
        icons = {"public_transport": "train", "parks": "tree", "schools": "school", "hospitals": "hospital",
                 "shops": "cart-shopping", "main_roads": "road"}
        for f in st.session_state.facilities:
            folium.Marker([f["lat"], f["lon"]], tooltip=C.FACILITY_LAYERS[f["layer"]],
                          icon=folium.Icon(color="purple", icon=icons[f["layer"]], prefix="fa")).add_to(fg)
        if st.session_state.get("sc_last"):
            folium.CircleMarker(st.session_state.sc_last, radius=7, color="#d2442d", fill=True).add_to(fg)
        ui.finish_map(m)
        out = st_folium(m, height=520, width="stretch", feature_group_to_add=fg,
                        returned_objects=["last_clicked"], key="sc_map")
        if out and out.get("last_clicked"):
            p = (round(out["last_clicked"]["lat"], 6), round(out["last_clicked"]["lng"], 6))
            if p != st.session_state.get("sc_last"):
                st.session_state.sc_last = p
                st.rerun()
        if change is not None:
            ui.change_legend(vmax)

    if change is not None:
        affected = np.isfinite(change) & (np.abs(change) > 0.05)
        k = st.columns(4)
        ui.kpi(k[0], "Cells affected", f"{affected.sum():,}", f"≈ {affected.sum() * 0.0081:,.1f} km²")
        ui.kpi(k[1], "Mean change", f"{np.nanmean(change[affected]) if affected.any() else 0:+.1f} %",
               "in affected cells")
        ui.kpi(k[2], "Max increase", f"{np.nanmax(change) if affected.any() else 0:+.1f} %", "")
        g0m, g1m = np.nanmedian(g0), np.nanmedian(g1)
        ui.kpi(k[3], "Study-area median", f"{ui.tl(g1m)}", f"TL/m² (before {ui.tl(g0m)})")
        # listings
        d1 = E.distance_features(df.x.to_numpy(), df.y.to_numpy(), extra)
        X = df.copy()
        for col in d1.columns:
            X[col] = d1[col].values
        new = E.predict_tl(X, v)
        lt = df.assign(scenario_tl_m2=new, change_pct=100 * (new / df.pred_fit_tl_m2 - 1))
        lt = lt[lt.change_pct.abs() > 0.05].sort_values("change_pct", ascending=False)
        st.markdown(f"##### Listings whose predicted value changes ({len(lt)})")
        if lt.empty:
            st.caption("No collected listing is close enough to the new facilities to change its predicted value.")
        else:
          st.dataframe(lt[["listing_id", "mahalle", "imar_durumu", "pred_fit_tl_m2", "scenario_tl_m2", "change_pct"]],
                     hide_index=True, width="stretch", height=260,
                     column_config={"pred_fit_tl_m2": st.column_config.NumberColumn("before TL/m²", format="%.0f"),
                                    "scenario_tl_m2": st.column_config.NumberColumn("scenario TL/m²", format="%.0f"),
                                    "change_pct": st.column_config.NumberColumn("change %", format="%+.1f")})
        st.download_button("⬇️ Download scenario change map (GeoTIFF, % change)",
                           E.grid_to_geotiff_bytes(change.astype("float32"), "change_pct"),
                           "scenario_change_pct.tif", "image/tiff")
    else:
        st.info("No new facility yet. Pick a type, click the map and press **Add**.")
