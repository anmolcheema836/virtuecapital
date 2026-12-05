import pandas as pd
from fpdf import FPDF
import os

import utils.transport
import utils.session
# --- CONFIGURATION ---
RESULT_FILE = "warder.xlsx"
MARKS_FILE = "numbersofwarder.xlsx"
OUTPUT_FILE = "Final_Selection_List_175_Clean.pdf"
TELEGRAM_LINK = "https://t.me/punjabjailwarder"

# --- SEAT DISTRIBUTION RULES ---
# (Display Name, Count, Internal Category Match Keywords)
SEAT_QUOTAS = [
    ("Open / General (Merit)", 75, ["ANY"]), 
    ("Economic Weaker Section", 17, ["ews"]),
    ("Scheduled Caste (M&B)", 18, ["s.c (m", "sc (m", "mazhbi"]),
    ("Scheduled Caste (R&O)", 17, ["s.c (r", "sc (r", "ramdasia"]),
    ("Backward Class", 18, ["b.c", "bc", "backward"]),
    ("Ex-Serviceman (General)", 13, ["esm gen", "esm (gen"]),
    ("Ex-Serviceman (SC M&B)", 4, ["esm sc (m", "esm sc(m"]),
    ("Ex-Serviceman (SC R&O)", 3, ["esm sc (r", "esm sc(r"]),
    ("Ex-Serviceman (BC)", 3, ["esm bc", "esm (bc"]),
    ("Sports (General)", 3, ["sports gen", "sports (gen"]),
    ("Sports (SC M&B)", 1, ["sports (sc-m", "sports sc (m"]),
    ("Sports (SC R&O)", 1, ["sports (sc-r", "sports sc (r"]),
    ("Freedom Fighter", 2, ["freedom"]),
]

class PDF(FPDF):
    def header(self):
        self.set_font('Arial', 'I', 10)
        self.set_text_color(0, 102, 204)
        self.cell(0, 6, f'Join Telegram: {TELEGRAM_LINK}', 0, 1, 'C', link=TELEGRAM_LINK)
        
        self.set_text_color(0, 0, 0)
        self.set_font('Arial', 'B', 14)
        self.cell(0, 10, 'FINAL SELECTION LIST (Top 175 Candidates)', 0, 1, 'C')
        self.set_font('Arial', 'I', 10)
        self.cell(0, 8, 'Post of Warder (Advt No. 08 of 2024)', 0, 1, 'C')
        self.ln(2)
        
        self.set_font('Arial', 'B', 8)
        self.set_fill_color(220, 220, 220)
        
        # Widths: Sr, Roll, Name, Father, Orig_Cat, Marks, Selection_Cat
        self.widths = [10, 18, 55, 55, 45, 15, 75]
        headers = ["Sr", "Roll No", "Candidate Name", "Father's Name", "Original Category", "Marks", "Selected Under Category"]
        
        for i, text in enumerate(headers):
            self.cell(self.widths[i], 10, text, border=1, align='C', fill=True)
        self.ln()

    def footer(self):
        self.set_y(-20)
        self.set_font('Arial', 'I', 9)
        self.set_text_color(0, 102, 204)
        self.cell(0, 10, f'Join for Updates: {TELEGRAM_LINK}', 0, 1, 'C', link=TELEGRAM_LINK)
        self.set_y(-15)
        self.set_text_color(128)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'R')

def find_header_row_fuzzy(df, k1, k2):
    for i, row in df.iterrows():
        vals = [str(v).lower() for v in row.values]
        if any(k1.lower() in x for x in vals) and any(k2.lower() in x for x in vals):
            return i
    return -1

def clean_roll_no(val):
    try:
        return str(int(float(val))).strip()
    except:
        return str(val).strip()

def normalize_category(raw_cat, quota_list):
    raw = str(raw_cat).lower().strip()
    for display_name, count, keywords in quota_list[1:]: 
        for k in keywords:
            if k in raw:
                return display_name
    
    if 'gen' in raw and 'ews' not in raw and 'esm' not in raw and 'sports' not in raw:
        return "General"
    return "Other"

def process_selection_list():
    print("Reading files...")
    if not os.path.exists(RESULT_FILE) or not os.path.exists(MARKS_FILE):
        print("Error: Files not found.")
        return

    try:
        # Read Result File
        r_raw = pd.read_excel(RESULT_FILE, header=None)
        r_idx = find_header_row_fuzzy(r_raw, "Roll", "Result")
        df_res = pd.read_excel(RESULT_FILE, header=r_idx)
        df_res.columns = df_res.columns.str.strip()
        
        # Read Marks File
        m_raw = pd.read_excel(MARKS_FILE, header=None)
        m_idx = find_header_row_fuzzy(m_raw, "Roll", "MKS")
        df_mks = pd.read_excel(MARKS_FILE, header=m_idx)
        df_mks.columns = df_mks.columns.str.strip()
    except Exception as e:
        print(f"Error reading Excel: {e}")
        return

    # Identify Columns
    res_roll = next(c for c in df_res.columns if "Roll" in c)
    res_cat = next(c for c in df_res.columns if "Category" in c)
    res_name = next(c for c in df_res.columns if "Candidate" in c)
    res_father = next(c for c in df_res.columns if "Father" in c)
    res_status = next(c for c in df_res.columns if "Result" in c)
    
    mks_roll = next(c for c in df_mks.columns if "Roll" in c)
    mks_val = next(c for c in df_mks.columns if "MKS" in c)

    # --- CLEANING & DEDUPLICATION (The Fix) ---
    print("Cleaning and De-duplicating data...")
    
    # Clean Roll numbers to strings
    df_res['Match_Roll'] = df_res[res_roll].apply(clean_roll_no)
    df_mks['Match_Roll'] = df_mks[mks_roll].apply(clean_roll_no)
    
    # DROP DUPLICATES: Keep first occurrence of any Roll Number
    df_res = df_res.drop_duplicates(subset=['Match_Roll'], keep='first')
    df_mks = df_mks.drop_duplicates(subset=['Match_Roll'], keep='first')

    # Filter Qualified
    df_res[res_status] = df_res[res_status].astype(str)
    qualified = df_res[
        (df_res[res_status].str.contains("Qualified", case=False)) & 
        (~df_res[res_status].str.contains("Not", case=False))
    ].copy()

    # Merge
    merged = pd.merge(qualified, df_mks[['Match_Roll', mks_val]], on='Match_Roll', how='left')
    merged[mks_val] = merged[mks_val].fillna(0)
    
    # Normalize Category
    merged['Norm_Cat'] = merged[res_cat].apply(lambda x: normalize_category(x, SEAT_QUOTAS))

    # --- SELECTION ALGORITHM ---
    print("Running Selection Logic...")
    
    # Sort ALL candidates by Marks (Desc) -> Name (Asc)
    merged.sort_values(by=[mks_val, res_name], ascending=[False, True], inplace=True)
    
    final_selection = []
    selected_indices = []

    # 1. FILL OPEN MERIT (Top 75)
    open_quota = SEAT_QUOTAS[0][1]
    
    # Select Top 75
    open_candidates = merged.iloc[:open_quota].copy()
    
    for idx, row in open_candidates.iterrows():
        row['Allocated_Category'] = "Open / General (Merit)"
        final_selection.append(row)
        selected_indices.append(idx)
        
    print(f"Filled 75 Open Merit seats.")

    # 2. FILL RESERVED SEATS
    remaining_pool = merged.drop(selected_indices)

    for display_name, count, keywords in SEAT_QUOTAS[1:]:
        # Filter for this specific category
        eligible = remaining_pool[remaining_pool['Norm_Cat'] == display_name]
        
        # Take the top N available
        selected = eligible.head(count).copy()
        
        if not selected.empty:
            for idx, row in selected.iterrows():
                row['Allocated_Category'] = display_name
                final_selection.append(row)
                # Remove from pool immediately to prevent double selection (though unlikely with this logic)
                remaining_pool = remaining_pool.drop(idx)
        
        print(f"{display_name}: Filled {len(selected)}/{count}")

    # --- PDF GENERATION ---
    final_df = pd.DataFrame(final_selection)
    
    # Sort for Presentation
    cat_order = {item[0]: i for i, item in enumerate(SEAT_QUOTAS)}
    final_df['Sort_Order'] = final_df['Allocated_Category'].map(cat_order)
    final_df.sort_values(by=['Sort_Order', mks_val], ascending=[True, False], inplace=True)
    
    # Add Final Sr No
    final_df.reset_index(drop=True, inplace=True)
    final_df.index += 1
    
    print(f"Generating PDF for {len(final_df)} candidates...")
    pdf = PDF(orientation='L', unit='mm', format='A4')
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font('Arial', '', 8)

    widths = [10, 18, 55, 55, 45, 15, 75]
    previous_alloc = ""

    for index, row in final_df.iterrows():
        try:
            current_alloc = row['Allocated_Category']
            
            # Header
            if current_alloc != previous_alloc:
                pdf.set_font('Arial', 'B', 9)
                pdf.set_fill_color(0, 0, 0)
                pdf.set_text_color(255, 255, 255)
                
                count_in_cat = len(final_df[final_df['Allocated_Category'] == current_alloc])
                header_text = f"{current_alloc} (Selected: {count_in_cat})"
                pdf.cell(sum(widths), 8, header_text, border=1, align='L', fill=True)
                pdf.ln()
                
                pdf.set_font('Arial', '', 8)
                pdf.set_text_color(0, 0, 0)
                previous_alloc = current_alloc

            # Data
            sr = str(index)
            roll = str(row[res_roll])
            name = str(row[res_name])
            father = str(row[res_father])
            orig_cat = str(row[res_cat])
            mks = f"{float(row[mks_val]):.2f}"
            sel_cat = str(row['Allocated_Category'])

            data = [sr, roll, name, father, orig_cat, mks, sel_cat]
            
            if pdf.get_y() > 180:
                pdf.add_page()
                pdf.set_font('Arial', 'B', 9)
                pdf.set_fill_color(0, 0, 0)
                pdf.set_text_color(255, 255, 255)
                pdf.cell(sum(widths), 8, f"{current_alloc} (Cont.)", border=1, align='L', fill=True)
                pdf.ln()
                pdf.set_font('Arial', '', 8)
                pdf.set_text_color(0, 0, 0)

            for i, txt in enumerate(data):
                txt = txt.replace('\n', ' ')[:45]
                pdf.cell(widths[i], 8, txt, border=1, align='L')
            pdf.ln()

        except Exception as e:
            print(f"Row Error: {e}")

    pdf.output(OUTPUT_FILE)
    print(f"SUCCESS! Created {OUTPUT_FILE}")

if __name__ == "__main__":
    process_selection_list()