import streamlit as st
import pandas as pd
from datetime import datetime
import io
from sec_utils import get_cik, get_filing_links

# --- UI CONFIG ---
st.set_page_config(page_title="SEC Filing Finder", layout="wide")
st.title("📂 SEC 10-K & 10-Q Link Extractor")

# --- SIDEBAR INPUTS ---
with st.sidebar:
    st.header("Search Criteria")
    # Mandatory Email Input
    user_email = st.text_input("Your Email (Required by SEC)", placeholder="email@example.com")
    
    st.divider()
    ticker = st.text_input("Ticker Symbol", value="TDG").upper().strip()
    
    col_a, col_b = st.columns(2)
    with col_a:
        start_date = st.date_input("Start Date", value=datetime(2023, 1, 1))
    with col_b:
        end_date = st.date_input("End Date", value=datetime.today())
    
    run_btn = st.button("🔍 Get Filings", use_container_width=True, type="primary")

# --- MAIN LOGIC ---
if run_btn:
    if not user_email or "@" not in user_email:
        st.error("Please enter a valid email address. The SEC requires this for API access.")
    elif not ticker:
        st.error("Please enter a ticker symbol.")
    else:
        with st.spinner(f"Querying SEC for {ticker}..."):
            # Step 1: Resolve Ticker (Passing email now)
            cik = get_cik(ticker, user_email)
            
            if not cik:
                st.error(f"Could not find CIK for ticker: {ticker}. Check the ticker or email.")
            else:
                st.success(f"CIK for {ticker}: {cik}")
                
                # Step 2: Get Links (Passing email now)
                df = get_filing_links(ticker, start_date, end_date, user_email)
                
                if df is not None and not df.empty:
                    st.write(f"### Found {len(df)} Filings")
                    
                    st.dataframe(
                        df, 
                        column_config={
                            "SEC Link": st.column_config.LinkColumn("View Index Page"),
                            "filingDate": st.column_config.DateColumn("Filing Date"),
                            "form": "Form Type",
                            "primaryDocument": "Document Name"
                        },
                        use_container_width=True,
                        hide_index=True
                    )
                    
                    buffer = io.BytesIO()
                    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                        df.to_excel(writer, index=False, sheet_name='Filing_Links')
                    
                    st.download_button(
                        label="📥 Download Results as Excel",
                        data=buffer.getvalue(),
                        file_name=f"{ticker}_SEC_Links.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
                else:
                    st.warning(f"No 10-K or 10-Q filings found for {ticker} in this date range.")