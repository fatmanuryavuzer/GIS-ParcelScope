"""
GIS-ParcelScope: web decision support system for land value in Gölbaşı (Ankara).

Run from the repository root:
    streamlit run app/streamlit_app.py
"""
import streamlit as st

from parcelscope import config as C
from parcelscope import ui

st.set_page_config(page_title=f"{C.APP_NAME} · Land value DSS", page_icon=str(C.ASSETS / "logo_icon.svg"),
                   layout="wide", initial_sidebar_state="collapsed")
st.logo(str(C.ASSETS / "logo.svg"), size="large", icon_image=str(C.ASSETS / "logo.svg"))

PAGES = {
    "Explore": [
        st.Page("views/home.py", title="Find land", icon=":material/search:", default=True),
        st.Page("views/explore.py", title="Value at any location", icon=":material/location_on:"),
        st.Page("views/index_map.py", title="Price index map", icon=":material/map:"),
    ],
    "Compare": [
        st.Page("views/fair_price.py", title="Fair-price check", icon=":material/balance:"),
        st.Page("views/compare.py", title="Compare listings", icon=":material/compare_arrows:"),
        st.Page("views/filter.py", title="Filter & visualise", icon=":material/filter_alt:"),
        st.Page("views/scenarios.py", title="Scenarios", icon=":material/science:"),
    ],
    "Data": [
        st.Page("views/upload.py", title="Upload data", icon=":material/upload:"),
        st.Page("views/update_model.py", title="Update model", icon=":material/model_training:"),
        st.Page("views/downloads.py", title="Download results", icon=":material/download:"),
        st.Page("views/about.py", title="Method & team", icon=":material/info:"),
    ],
}

pg = st.navigation(PAGES, position="top")
ui.sidebar()
pg.run()
ui.footer()
