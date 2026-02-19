import requests
from lxml import etree
import pandas as pd

def get_asset_tree_across_filings(ticker, filings_df, cik, email):
    headers = {'User-Agent': f"SEC-Structure-Validator {email.strip()}"}
    tag_data = {} 
    all_periods = []
    ns = {'link': 'http://www.xbrl.org/2003/linkbase', 'xlink': 'http://www.w3.org/1999/xlink'}

    # 1. DEFINITION OF VALID HIERARCHIES
    # We only care about these primary financial branches
    ANCHOR_TAGS = ["AssetsAbstract", "LiabilitiesAndStockholdersEquityAbstract"]
    # We explicitly exclude dimensional data that pollutes the root
    DIMENSIONAL_NOISE = ["Axis", "Member", "Domain", "LineItems", "Table"]

    for _, row in filings_df.sort_values(by='filingDate', ascending=False).iterrows():
        acc_no = row['accessionNumber'].replace('-', '')
        period = row['filingDate'].strftime('%Y-%m-%d')
        all_periods.append(period)
        base_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_no}/"
        
        try:
            dir_res = requests.get(f"{base_url}index.json", headers=headers).json()['directory']['item']
            
            # Label & Presentation Parsing
            lab_f = next(f['name'] for f in dir_res if f['name'].endswith('_lab.xml'))
            lab_tree = etree.fromstring(requests.get(base_url + lab_f, headers=headers).content)
            tag_to_label = {}
            for loc in lab_tree.xpath('//link:loc', namespaces=ns):
                t = loc.get('{http://www.w3.org/1999/xlink}href').split('#')[-1]
                l_id = loc.get('{http://www.w3.org/1999/xlink}label')
                l_arc = lab_tree.xpath(f"//link:labelArc[@xlink:from='{l_id}']/@xlink:to", namespaces=ns)
                if l_arc:
                    txt = lab_tree.xpath(f"//link:label[@xlink:label='{l_arc[0]}']/text()", namespaces=ns)
                    if txt: tag_to_label[t] = txt[0]

            pre_f = next(f['name'] for f in dir_res if f['name'].endswith('_pre.xml'))
            pre_tree = etree.fromstring(requests.get(base_url + pre_f, headers=headers).content)
            
            visited = set()

            def trace(parent_label, current_path="", depth=0, anchor_depth=None):
                if parent_label in visited or depth > 10: return
                visited.add(parent_label)
                
                arcs = pre_tree.xpath(f"//link:presentationArc[@xlink:from='{parent_label}']", namespaces=ns)
                for arc in sorted(arcs, key=lambda x: float(x.get('order', 0))):
                    child_label = arc.get('{http://www.w3.org/1999/xlink}to')
                    href = pre_tree.xpath(f"//link:loc[@xlink:label='{child_label}']/@xlink:href", namespaces=ns)
                    if not href: continue
                    tag = href[0].split('#')[-1]

                    # 2. FILTERING LOGIC
                    # Skip any dimensional axis/member structures entirely
                    if any(dim in tag for dim in DIMENSIONAL_NOISE):
                        # If it's a LineItem or Table, we traverse through it but don't record it
                        if "LineItems" in tag or "Table" in tag:
                            trace(child_label, current_path, depth + 1, anchor_depth)
                        continue

                    # Anchor logic: identify if we are entering the verified Assets/Liab branches
                    is_anchor = any(a in tag for a in ANCHOR_TAGS)
                    
                    # If we aren't in an anchor yet and this tag isn't an anchor, 
                    # and it's not the top-level Balance Sheet abstract, skip it.
                    if anchor_depth is None and not is_anchor and "FinancialPositionAbstract" not in tag:
                        continue

                    curr_anchor_depth = 0 if is_anchor else (anchor_depth + 1 if anchor_depth is not None else None)
                    
                    # Formatting Display
                    disp_depth = curr_anchor_depth if curr_anchor_depth is not None else depth
                    label = tag_to_label.get(tag, tag)
                    coding = arc.get('preferredLabel', '').split('/')[-1] if arc.get('preferredLabel') else "label"
                    order_path = f"{current_path}.{int(float(arc.get('order', 0))):02d}"

                    # 3. UNIFY BY TAG
                    if tag not in tag_data:
                        tag_data[tag] = {
                            'label': label,
                            'depth': disp_depth,
                            'coding': coding,
                            'order_no': order_path,
                            'values': {}
                        }
                    
                    tag_data[tag]['values'][period] = "✅"
                    trace(child_label, order_path, depth + 1, curr_anchor_depth)

            # Execution: Only start from the known Statement Abstract
            root_locs = pre_tree.xpath('//link:loc[contains(@xlink:href, "FinancialPositionAbstract")]/@xlink:label', namespaces=ns)
            if root_locs: 
                trace(root_locs[0])

        except Exception: continue

    # Build final DataFrame
    rows = []
    for tag, info in tag_data.items():
        indent = "   " * info['depth']
        row = {
            "OrderNo": info['order_no'],
            "XBRL Coding": info['coding'],
            "Item": f"{indent}{'↳ ' if info['depth'] > 0 else ''}{info['label']} ({tag})"
        }
        for p in all_periods:
            row[p] = info['values'].get(p, "❌")
        rows.append(row)

    df = pd.DataFrame(rows).sort_values(by="OrderNo")
    return df