import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from sec_utils import get_cik, get_filing_links
from validation_utils import get_asset_tree_across_filings

# Set page configuration
st.set_page_config(page_title="SEC Balance Sheet Auditor", layout="wide")

# Session State Initialization
if 'filings_df' not in st.session_state:
    st.session_state.filings_df = None
if 'ticker_ready' not in st.session_state:
    st.session_state.ticker_ready = None

st.title("🌳 SEC Balance Sheet Hierarchy Auditor")
st.markdown("Comparing **Assets** vs **Liabilities & Equity** structures across multiple filings.")

# --- SIDEBAR ---
with st.sidebar:
    st.header("Search Parameters")
    user_email = st.text_input("User-Agent Email", placeholder="name@company.com")
    ticker = st.text_input("Ticker Symbol", value="TDG").upper().strip()
    
    today = datetime.now()
    date_range = st.date_input("Filing Range", value=[today - timedelta(days=1500), today])
    report_type = st.radio("Report Type", ["10-K", "10-Q"])
    run_btn = st.button("🔍 Run Full Audit", type="primary", use_container_width=True)

# --- PROCESSING LOGIC ---
if run_btn:
    if not user_email or "@" not in user_email or len(date_range) < 2:
        st.error("Please provide a valid email and date range.")
    else:
        with st.spinner(f"Fetching {ticker} records..."):
            all_f = get_filing_links(ticker, date_range[0], date_range[1], user_email)
            if all_f is not None and not all_f.empty:
                st.session_state.filings_df = all_f[all_f['form'] == report_type].copy()
                st.session_state.ticker_ready = ticker
            else:
                st.error("No filings found for the selected parameters.")

# --- TABS OUTPUT ---
if st.session_state.filings_df is not None:
    # Create Tabs
    tab1, tab2 = st.tabs(["📁 Source Filings", "📋 Structural Audit"])

    with tab1:
        st.subheader(f"Metadata for {st.session_state.ticker_ready} {report_type} Filings")
        st.dataframe(
            st.session_state.filings_df[['filingDate', 'form', 'accessionNumber', 'SEC Link']], 
            column_config={"SEC Link": st.column_config.LinkColumn("Filing URL")},
            hide_index=True, 
            use_container_width=True
        )
        st.info("These are the filings currently indexed for the comparison in the next tab.")

    with tab2:
        st.subheader(f"Hierarchy Validation: {st.session_state.ticker_ready}")
        
        try:
            cik = get_cik(st.session_state.ticker_ready, user_email)
            with st.status("Analyzing XML Linkbases... (Pre, Lab, Cal)"):
                # Use the optimized version of validation_utils that handles semantic anchoring
                tree_df = get_asset_tree_across_filings(
                    st.session_state.ticker_ready, 
                    st.session_state.filings_df, 
                    cik, 
                    user_email
                )
            
            if not tree_df.empty:
                # Custom column configurations for a cleaner look
                st.dataframe(
                    tree_df,
                    column_config={
                        "OrderNo": st.column_config.TextColumn("Path", width="small"),
                        "XBRL Coding": st.column_config.TextColumn("Coding Role", width="medium"),
                        "Item": st.column_config.TextColumn("Financial Item (Tag)", width="large")
                    },
                    use_container_width=True, 
                    height=800
                )
                
                # CSV Download option
                csv = tree_df.to_csv(index=False).encode('utf-8')
                st.download_button(
                    label="📥 Download Audit Results (CSV)",
                    data=csv,
                    file_name=f"{st.session_state.ticker_ready}_audit.csv",
                    mime='text/csv'
                )
            else:
                st.warning("No hierarchy data could be extracted from these filings.")
                
        except Exception as e:
            st.error(f"Analysis Error: {str(e)}")