import pandas as pd
from lxml import etree

def get_structured_bs(pre_content, cal_content, facts_df):
    ns = {'link': 'http://www.xbrl.org/2003/linkbase', 'xlink': 'http://www.w3.org/1999/xlink'}
    
    # 1. Parse Calculation Linkbase (_cal.xml)
    cal_tree = etree.fromstring(cal_content)
    cal_map = {} # Child -> Parent
    for arc in cal_tree.xpath('//link:calculationArc', namespaces=ns):
        parent = arc.get('{http://www.w3.org/1999/xlink}from').split('_')[-1]
        child = arc.get('{http://www.w3.org/1999/xlink}to').split('_')[-1]
        weight = float(arc.get('weight') or 1.0)
        cal_map[child] = {'parent': parent, 'weight': weight}

    # 2. Parse Presentation Linkbase (_pre.xml)
    pre_tree = etree.fromstring(pre_content)
    pre_data = []
    # Focus on the Balance Sheet Role
    for link in pre_tree.xpath('//link:presentationLink', namespaces=ns):
        role = link.get('{http://www.w3.org/1999/xlink}role')
        if "StatementOfFinancialPosition" in role or "BalanceSheet" in role:
            for arc in link.xpath('./link:presentationArc', namespaces=ns):
                tag = arc.get('{http://www.w3.org/1999/xlink}to').split('_')[-1]
                order = float(arc.get('order') or 0)
                pre_data.append({'Tag': tag, 'Order': order, 'Role': role})

    df_pre = pd.DataFrame(pre_data)

    # 3. Calculate Indentation Level using cal_map
    def get_level(tag, current_level=0):
        if tag in cal_map:
            return get_level(cal_map[tag]['parent'], current_level + 1)
        return current_level

    df_pre['Level'] = df_pre['Tag'].apply(get_level)
    
    # 4. Merge with Fact Values
    df_final = pd.merge(df_pre, facts_df, on='Tag', how='left')
    
    # 5. Format for Tabular Output
    # Create a "Display Label" with spaces for indentation
    df_final['Label'] = df_final.apply(lambda x: ("  " * int(x['Level'])) + x['Tag'], axis=1)
    
    return df_final.sort_values(by=['Role', 'Order'])

def get_dynamic_financials(ticker, accession_number, cik, email):
    import requests
    headers = {'User-Agent': f"SEC-Extractor-Tool {email.strip()}"}
    acc_no_dash = accession_number.replace('-', '')
    base_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_no_dash}/"
    
    try:
        # 1. Get file list
        files = requests.get(f"{base_url}index.json", headers=headers).json()['directory']['item']
        pre_f = next(f['name'] for f in files if f['name'].endswith('_pre.xml'))
        cal_f = next(f['name'] for f in files if f['name'].endswith('_cal.xml'))
        ins_f = next(f['name'] for f in files if f['name'].endswith('_htm.xml') or f['name'].endswith('.xml'))

        # 2. Fetch contents
        pre_content = requests.get(base_url + pre_f, headers=headers).content
        cal_content = requests.get(base_url + cal_f, headers=headers).content
        ins_content = requests.get(base_url + ins_f, headers=headers).content

        # 3. Parse Facts (Placeholder: You need your existing fact-parsing logic here)
        # For now, we simulate a DataFrame of values
        facts_df = pd.DataFrame() 

        # 4. Generate Structured Report
        df_structured = get_structured_bs(pre_content, cal_content, facts_df)
        
        return pd.DataFrame(), df_structured, "✅ Success"
    except Exception as e:
        return pd.DataFrame(), pd.DataFrame(), f"❌ Error: {str(e)}"