import requests
import pandas as pd
from datetime import datetime

def get_headers(email):
    """Generates the mandatory SEC User-Agent header."""
    # The SEC prefers: 'Company/Name ContactEmail'
    return {'User-Agent': f"SEC-Extractor-Tool {email.strip()}"}

def get_cik(ticker, email):
    ticker = ticker.upper().strip()
    headers = get_headers(email)
    try:
        response = requests.get("https://www.sec.gov/files/company_tickers.json", headers=headers)
        response.raise_for_status()
        data = response.json()
        for entry in data.values():
            if entry['ticker'] == ticker:
                return str(entry['cik_str']).zfill(10)
    except Exception:
        return None
    return None

def get_filing_links(ticker, start_date, end_date, email):
    cik = get_cik(ticker, email)
    if not cik: return None

    headers = get_headers(email)
    url = f"https://data.sec.gov/submissions/CIK{cik}.json"
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
        
        recent_data = data.get('filings', {}).get('recent', {})
        if not recent_data: return None
        
        df = pd.DataFrame(recent_data)
        df = df[df['form'].isin(['10-K', '10-Q'])]
        df['filingDate'] = pd.to_datetime(df['filingDate'])
        
        start_dt = pd.to_datetime(start_date)
        end_dt = pd.to_datetime(end_date)
        
        mask = (df['filingDate'] >= start_dt) & (df['filingDate'] <= end_dt)
        df = df.loc[mask].copy()

        if df.empty: return pd.DataFrame()

        def create_link(row):
            acc_nodash = row['accessionNumber'].replace('-', '')
            return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_nodash}/{row['accessionNumber']}-index.html"

        df['SEC Link'] = df.apply(create_link, axis=1)

        cols_to_keep = ['filingDate', 'form', 'accessionNumber', 'primaryDocument', 'SEC Link']
        if 'description' in df.columns:
            cols_to_keep.insert(2, 'description')
            
        return df[cols_to_keep].sort_values('filingDate', ascending=False)

    except Exception as e:
        print(f"Detailed Error: {e}")
        return None