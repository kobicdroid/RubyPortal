from contextlib import contextmanager
import hmac
import re
import streamlit as st
import pandas as pd
import numpy as np
from fpdf import FPDF
import os
import glob  
import random
from datetime import datetime
import qrcode 
import plotly.express as px 
import zipfile
from io import BytesIO
import base64
import gc
import plotly.graph_objects as go
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
import ast 
import time
import requests 
import streamlit.components.v1 as components 
from PIL import Image, ImageOps, ImageEnhance


# --- HELPER FUNCTION TO FIX NAMEERROR ---
def get_local_img(file_path):
    try:
        if os.path.exists(file_path):
            with open(file_path, "rb") as f:
                return base64.b64encode(f.read()).decode()
        return None
    except Exception:
        return None

# --- STEP 1: PAGE CONFIG ---
st.set_page_config(
    page_title="Ruby Springfield College | Official Portal",
    page_icon="🎓", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- SECURITY HELPERS (st.secrets, Constant-Time Auth, Rate Limit, Safe Filenames) ---
def get_secret(key_name: str, default: str = "") -> str:
    try:
        if key_name in st.secrets:
            return str(st.secrets[key_name]).strip()
    except Exception:
        pass
    return os.environ.get(key_name, default).strip()

def secure_compare(provided: str, expected: str) -> bool:
    if not expected:
        return False
    return hmac.compare_digest(str(provided).encode("utf-8"), str(expected).encode("utf-8"))

def safe_filename_part(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_\- ]+", "", str(name)).strip()
    return " ".join(cleaned.split()) or "unnamed"

def is_locked_out(scope: str, max_attempts: int = 5, lock_seconds: int = 300):
    state = st.session_state.setdefault("_auth_limits", {})
    rec = state.get(scope, {"fails": 0, "until": 0.0})
    now = time.time()
    if rec["until"] > now:
        remaining = int(rec["until"] - now)
        return True, remaining
    if rec["until"] != 0.0 and rec["until"] <= now:
        rec["fails"] = 0
        rec["until"] = 0.0
        state[scope] = rec
    return False, 0

def record_failed_attempt(scope: str, max_attempts: int = 5, lock_seconds: int = 300):
    state = st.session_state.setdefault("_auth_limits", {})
    rec = state.get(scope, {"fails": 0, "until": 0.0})
    rec["fails"] += 1
    if rec["fails"] >= max_attempts:
        rec["until"] = time.time() + lock_seconds
    state[scope] = rec

def reset_attempts(scope: str):
    state = st.session_state.setdefault("_auth_limits", {})
    state[scope] = {"fails": 0, "until": 0.0}

# --- ACCESSIBLE CSS LIQUID FILL LOADER ---
def inject_liquid_loader_css(primary="#1E3A8A", wave="#2563EB", track="#EFF6FF"):
    st.markdown(
        f"""
        <style>
        .rsc-liquid-loader-box {{
            display: flex;
            align-items: center;
            gap: 14px;
            padding: 12px 16px;
            border-radius: 12px;
            background: #ffffff;
            border: 1px solid #dbeafe;
            border-left: 5px solid {primary};
            box-shadow: 0 4px 12px rgba(30, 58, 138, 0.08);
            margin: 8px 0;
        }}
        .rsc-liquid-circle {{
            position: relative;
            width: 44px;
            height: 44px;
            flex: 0 0 44px;
            border-radius: 50%;
            overflow: hidden;
            background: {track};
            border: 2px solid {primary};
            isolation: isolate;
        }}
        .rsc-liquid-wave {{
            position: absolute;
            left: -50%;
            width: 200%;
            height: 200%;
            top: 56%;
            border-radius: 42%;
            background: linear-gradient(180deg, {wave} 0%, {primary} 100%);
            animation: rscWaveFill 1.4s linear infinite;
            will-change: transform;
        }}
        .rsc-liquid-wave::after {{
            content: "";
            position: absolute;
            inset: 0;
            border-radius: 46%;
            background: rgba(191, 219, 254, 0.35);
            transform: translate(-5%, -8%) rotate(22deg);
        }}
        @keyframes rscWaveFill {{
            0% {{ transform: translateY(22%) rotate(0deg); }}
            50% {{ transform: translateY(-4%) rotate(180deg); }}
            100% {{ transform: translateY(22%) rotate(360deg); }}
        }}
        .rsc-liquid-text {{
            color: #1e293b;
            font-weight: 600;
            font-size: 0.95rem;
            line-height: 1.3;
        }}
        .rsc-sr-only {{
            position: absolute;
            width: 1px;
            height: 1px;
            padding: 0;
            margin: -1px;
            overflow: hidden;
            clip: rect(0, 0, 0, 0);
            white-space: nowrap;
            border: 0;
        }}
        @media (prefers-reduced-motion: reduce) {{
            .rsc-liquid-wave {{
                animation: none;
                transform: translateY(0%);
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

def render_liquid_loader_html(message: str, subtext: str = "") -> str:
    sub_html = f"<div style='font-size:0.8rem;color:#475569;font-weight:500;'>{subtext}</div>" if subtext else ""
    return f"""
        <div class="rsc-liquid-loader-box" role="status" aria-live="polite" aria-busy="true">
            <div class="rsc-liquid-circle" aria-hidden="true">
                <div class="rsc-liquid-wave"></div>
            </div>
            <div>
                <div class="rsc-liquid-text">{message}</div>
                {sub_html}
            </div>
            <span class="rsc-sr-only">{message}</span>
        </div>
    """

@contextmanager
def liquid_spinner(message: str, subtext: str = ""):
    slot = st.empty()
    slot.markdown(render_liquid_loader_html(message, subtext), unsafe_allow_html=True)
    try:
        yield slot
    finally:
        slot.empty()

inject_liquid_loader_css()

# --- STEP 2: LOGO WATERMARK (MODERATE & PROFESSIONAL) ---
def add_logo_watermark(image_file):
    if os.path.exists(image_file):
        with open(image_file, "rb") as f:
            encoded_string = base64.b64encode(f.read()).decode()
        
        st.markdown(
            f"""
            <style>
            [data-testid="stAppViewContainer"] {{
                background: 
                    linear-gradient(rgba(255, 255, 255, 0.92), rgba(255, 255, 255, 0.92)), 
                    url("data:image/jpeg;base64,{encoded_string}") !important;
                background-attachment: fixed !important;
                background-size: 350px !important; 
                background-position: center !important;
                background-repeat: no-repeat !important;
            }}
            
            @media (max-width: 768px) {{
                [data-testid="stAppViewContainer"] {{
                    background-size: 250px !important; 
                }}
            }}

            .stApp {{
                background-color: transparent !important;
            }}
            </style>
            """,
            unsafe_allow_html=True
        )
    else:
        st.error(f"❌ DATABASE ERROR: File '{image_file}' not found.")

# --- CALL THE LOGO ---
add_logo_watermark("logo.jpg")

# --- DESIGN & FONT FEATURES ---
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Montserrat', sans-serif !important;
        background-color: #F3F4F6 !important;
    }

    .stApp {
        background: #F3F4F6;
    }

    .stTextInput input, .stSelectbox div[data-baseweb="select"] {
        border-radius: 8px !important;
        border: 1px solid #D1D5DB !important;
        padding: 10px !important;
    }

    div.stButton > button {
        background-color: #1E3A8A !important;
        color: white !important;
        border-radius: 25px !important;
        padding: 10px 25px !important;
        font-weight: 600 !important;
        width: 100% !important;
        border: none !important;
        transition: 0.2s ease;
    }

    div.stButton > button:hover {
        background-color: #2563EB !important;
        transform: translateY(-2px);
    }

    .portal-header {
        background-color: white;
        padding: 20px;
        border-radius: 15px;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
        text-align: center;
        margin-bottom: 30px;
        border-top: 5px solid #1E3A8A;
    }
    </style>
""", unsafe_allow_html=True)

# --- STEP 3: LOGIN LOGIC ---
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False

# --- SECRETS ---
TOKEN = get_secret("GITHUB_TOKEN")
REPO = get_secret("REPO_PATH")
if not TOKEN or not REPO:
    st.warning("Running in Local Mode: Secrets not detected.")

# --- GOOGLE VERIFICATION ---
verify_code = "lJuiVMz6tsO5tGGxk2wTWmFydMeB7gxsQyuUJger6cg"
st.markdown(f'<div style="display:none;">google-site-verification: {verify_code}</div>', unsafe_allow_html=True)

# --- VISIBLE SCHOOL BRANDING ---
st.markdown(
    """
    <div style="text-align: center; padding: 10px;">
        <h1 style="color: #1E3A8A; margin-bottom: 5px; font-weight: 700; font-size: 3em;">RUBY SPRINGFIELD COLLEGE</h1>
        <h3 style="color: #4B5563; margin-top: 0; font-weight: 400;">Official Academic Management & Result Portal</h3>
        <p style="font-weight: 600; color: #1E3A8A; letter-spacing: 1px;">MAIDUGURI, BORNO STATE, NIGERIA</p>
    </div>
    """, 
    unsafe_allow_html=True
)

st.markdown("""<h3 style='text-align:center; color:#2563eb; font-style:italic; margin-top:-15px;'>Motto: A Citadel of Supreme Excellence</h3>""", unsafe_allow_html=True)
st.markdown('<div style="text-align:center; color: #374151; font-weight: 500; margin-bottom: 20px;">"We are building global leaders with integrity and academic brilliance."</div>', unsafe_allow_html=True)

def upload_notice_to_github(file_bytes, file_name):
    if not TOKEN or not REPO:
        return 0
    url = f"https://api.github.com/repos/{REPO}/contents/notices/{file_name}"
    headers = {
        "Authorization": f"token {TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }
    encoded_content = base64.b64encode(file_bytes).decode("utf-8")
    data = {
        "message": f"New Notice: {file_name}",
        "content": encoded_content,
        "branch": "main"
    }
    response = requests.put(url, headers=headers, json=data)
    return response.status_code

# --- CACHED EXCEL & STAMP HELPERS FOR FAST LOGIN / BULK OPS ---
@st.cache_data(show_spinner=False)
def _read_excel_sheets_cached(file_path: str, mtime: float, sheet_names_tuple: tuple):
    xl = pd.ExcelFile(file_path)
    selected = [s for s in xl.sheet_names if any(k in s.lower() for k in sheet_names_tuple)]
    return {s: xl.parse(s, header=None) for s in selected}

def load_workbook_sheets_fast(file_path: str, keys=('bsheet', 'scoresheet', 'behaviour', 'skill', 'comment', 'data')):
    mtime = os.path.getmtime(file_path)
    return _read_excel_sheets_cached(file_path, mtime, tuple(keys))

def build_meta_lookup(sheet_df):
    lookup = {}
    if sheet_df is None or sheet_df.empty:
        return lookup
    df_m = sheet_df.copy()
    df_m.columns = [str(c).strip() for c in df_m.iloc[0]]
    for _, row in df_m.iloc[1:].iterrows():
        key = normalize_adm_id(row.iloc[0])
        if key and key not in lookup:
            lookup[key] = row.to_dict()
    return lookup

# --- STEP 4: PERMANENT STORAGE ENGINE & GLOBAL DATA LOADING ---
def load_portal_data():
    storage_path = "portal_data.xlsx"
    defaults = {
        'news_title': "Ruby Springfield College Portal", 
        'news_desc': "Welcome to the official academic management system.",
        'calendar': "Welcome to the 2026 Academic Session",
        'exams': "Valid ID and Uniform required.",
        'contact': "Principal: +234 813 103 2577",
        'notices_data': "[]"
    }
    
    if os.path.exists(storage_path):
        try:
            df_storage = pd.read_excel(storage_path, engine='openpyxl')
            return dict(zip(df_storage['Key'].astype(str), df_storage['Value'].astype(str)))
        except Exception:
            return defaults
    return defaults 

@st.cache_data(show_spinner=False)
def _load_main_database_cached(file_path: str, mtime: float):
    temp_df = pd.read_excel(file_path, sheet_name="Data")
    temp_df.columns = [str(c).strip() for c in temp_df.columns]
    col_map = {col.lower(): col for col in temp_df.columns}
    if 'class' in col_map:
        temp_df = temp_df.rename(columns={col_map['class']: 'Class'})
    return temp_df, list(temp_df.columns)

def load_main_database():
    """ Automatically finds and loads the Report file, fixing column naming issues """
    report_files = glob.glob("Report *.xlsx")
    if report_files:
        target = report_files[0]
        try:
            temp_df, cols = _load_main_database_cached(target, os.path.getmtime(target))
            if 'Class' in cols:
                return temp_df
            else:
                st.error(f"❌ DATA ERROR: The column 'Class' was not found in {target}. Please check your Excel headers!")
                return temp_df
        except Exception as e:
            st.error(f"❌ LOAD ERROR: {e}")
            return pd.DataFrame()
    return pd.DataFrame()

# Initialize Global Data
df = load_main_database()

if 'portal_storage' not in st.session_state:
    st.session_state.portal_storage = load_portal_data()

# --- HELPER FUNCTION FOR DYNAMIC MAX POSSIBLE SCORE CALCULATION ---
def calculate_max_possible_score(s_class, active_subs_count):
    class_str = str(s_class).upper().replace(" ", "")
    if "JSS3" in class_str or "JSS 3" in str(s_class).upper():
        return 1600
    elif "SS3" in class_str or "SS 3" in str(s_class).upper():
        return 900
    elif "SS1" in class_str or "SS 1" in str(s_class).upper():
        return max(1000, active_subs_count * 100)
    elif "SS" in class_str:
        return 1000
    else:
        return 1700

def ordinal_suffix(n):
    try:
        num = int(float(n))
        if num <= 0:
            return ""
        if 11 <= (num % 100) <= 13:
            suf = "th"
        else:
            suf = {1: "st", 2: "nd", 3: "rd"}.get(num % 10, "th")
        return f"{num}{suf}"
    except Exception:
        s = str(n).strip()
        return "" if s.lower() in ["", "nan", "none", "n/a", "-"] else s

def normalize_adm_id(val):
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return ""
    s = str(val).strip()
    if s.endswith(".0"):
        s = s[:-2]
    return " ".join(s.split()).strip().upper()

def build_student_name_map(data_sheet_df):
    """Maps normalized admission numbers from the Data sheet to student names."""
    name_map = {}
    if data_sheet_df is None or data_sheet_df.empty:
        return name_map

    df_d = data_sheet_df.copy()
    header_row_idx = 0
    for r_i in range(min(5, len(df_d))):
        row_strs = [str(x).strip().lower() for x in df_d.iloc[r_i].tolist()]
        if any("admission" in x or "name" in x for x in row_strs):
            header_row_idx = r_i
            break

    df_d.columns = [str(c).strip() for c in df_d.iloc[header_row_idx]]
    df_body = df_d.iloc[header_row_idx + 1:].copy()

    cols = list(df_body.columns)
    adm_col = next((c for c in cols if "admission" in str(c).lower() or "adm" in str(c).lower() or "reg" in str(c).lower()), cols[0] if cols else None)
    name_priority = [
        c for c in cols
        if any(k in str(c).lower() for k in ["names", "name", "student", "pupil", "full_name", "fullname"])
        and "parent" not in str(c).lower()
        and "email" not in str(c).lower()
    ]
    if not name_priority and len(cols) > 1:
        name_priority = [cols[1]]

    for _, row in df_body.iterrows():
        adm_key = normalize_adm_id(row.get(adm_col)) if adm_col else ""
        resolved = ""
        for nc in name_priority:
            raw_v = row.get(nc)
            if raw_v is not None and not (isinstance(raw_v, float) and np.isnan(raw_v)):
                s_v = " ".join(str(raw_v).strip().split())
                if s_v and s_v.lower() not in ["nan", "none", "n/a", "-", "student"]:
                    resolved = s_v.upper()
                    break
        if adm_key and resolved:
            name_map[adm_key] = resolved

    return name_map

def resolve_student_name(adm_clean, data_tab_info=None, fallback_name="", name_map=None):
    """Resolves the student's display name accurately from Data sheet first, then fallback."""
    adm_key = normalize_adm_id(adm_clean)
    if isinstance(name_map, dict) and adm_key in name_map and name_map[adm_key]:
        return str(name_map[adm_key]).strip().upper()

    if isinstance(data_tab_info, dict) and data_tab_info:
        preferred_keys = [k for k in data_tab_info.keys() if "name" in str(k).strip().lower() and "parent" not in str(k).strip().lower()]
        for k in preferred_keys:
            v = data_tab_info.get(k)
            if v is not None and not (isinstance(v, float) and np.isnan(v)):
                val_str = " ".join(str(v).strip().split())
                if val_str and val_str.lower() not in ["nan", "none", "n/a", "-", "student"]:
                    return val_str.upper()

    if fallback_name is not None and not (isinstance(fallback_name, float) and np.isnan(fallback_name)):
        fb = " ".join(str(fallback_name).strip().split())
        if fb and fb.lower() not in ["nan", "none", "n/a", "-"]:
            return fb.upper()

    return f"STUDENT {adm_key}" if adm_key else "STUDENT"

@st.cache_data(show_spinner=False)
def _build_bold_black_stamp_cached(src_path: str, mtime: float, out_path: str):
    im = Image.open(src_path).convert("RGBA")
    arr = np.array(im, dtype=np.float32)
    r, g, b, a = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    dark_mask = (luminance < 215) & (a > 20)
    out_arr = np.zeros_like(arr, dtype=np.uint8)
    out_arr[dark_mask, 0] = 0
    out_arr[dark_mask, 1] = 0
    out_arr[dark_mask, 2] = 0
    strength = np.clip((215.0 - luminance[dark_mask]) / 120.0, 0.0, 1.0)
    out_arr[dark_mask, 3] = np.clip(strength * 255.0, 160, 255).astype(np.uint8)
    Image.fromarray(out_arr, mode="RGBA").save(out_path)
    return out_path

def get_bold_black_transparent_stamp():
    """Returns a cached transparent, bold-black stamp PNG path if available or generated from Stamp.jpg."""
    out_path = "stamp_bold_black_active.png"
    source_candidates = ["Stamp.jpg", "stamp.jpg", "Stamp.png", "stamp.png"]
    if 'STAMP_PATH' in globals() and STAMP_PATH:
        source_candidates.insert(0, STAMP_PATH)

    for src in source_candidates:
        if src and os.path.exists(src) and os.path.abspath(src) != os.path.abspath(out_path):
            try:
                return _build_bold_black_stamp_cached(src, os.path.getmtime(src), out_path)
            except Exception:
                pass

    return None

def extract_subject_positions_from_bsheet(bsheet_df, adm_clean, scoresheet_df=None, header_idx=1):
    pos_map = {}
    adm_target = normalize_adm_id(adm_clean)

    if bsheet_df is not None and not bsheet_df.empty:
        df_b = bsheet_df.copy()
        df_b.columns = [str(c).strip() for c in df_b.iloc[0]]
        df_b = df_b[1:].copy()

        adm_col = df_b.columns[0]
        match = df_b[df_b[adm_col].apply(normalize_adm_id) == adm_target]

        if not match.empty:
            row_b = match.iloc[0]
            for col_name in df_b.columns:
                c_low = col_name.lower().strip()
                if any(k in c_low for k in ["pos", "position", "rank"]) and c_low not in ["position", "overall position", "class position", "pos"]:
                    fmt_val = ordinal_suffix(row_b.get(col_name, ""))
                    if fmt_val:
                        sub_guess = col_name
                        for token in ["position", "pos", "rank", "_", "-"]:
                            sub_guess = sub_guess.replace(token, " ").replace(token.upper(), " ")
                        sub_clean = " ".join(sub_guess.split()).strip().lower()
                        pos_map[sub_clean] = fmt_val

            for col_name in df_b.columns[1:]:
                c_low = col_name.lower().strip()
                if c_low in ["names", "name", "student", "admission_no", "admission no", "total", "average", "avg", "position", "pos", "grade", "remark", "remarks", "class"]:
                    continue
                vals = pd.to_numeric(df_b[col_name], errors='coerce')
                s_val = pd.to_numeric(pd.Series([row_b.get(col_name)]), errors='coerce').iloc[0]
                if pd.notna(s_val) and not vals.dropna().empty:
                    rank_num = int((vals > s_val).sum()) + 1
                    sub_clean = " ".join(col_name.split()).strip().lower()
                    if sub_clean not in pos_map:
                        pos_map[sub_clean] = ordinal_suffix(rank_num)

    if scoresheet_df is not None and not scoresheet_df.empty:
        r1 = scoresheet_df.iloc[header_idx - 1]
        r2 = scoresheet_df.iloc[header_idx]
        s_rows = scoresheet_df[scoresheet_df.iloc[:, 0].apply(normalize_adm_id) == adm_target]
        if not s_rows.empty:
            for i, col_val in enumerate(r2):
                if str(col_val).strip().lower() == "total":
                    sub_name = "Unknown"
                    for j in range(i, -1, -1):
                        val = str(r1.iloc[j]).strip()
                        if val.lower() != "nan" and val != "":
                            sub_name = val
                            break
                    sub_clean = " ".join(sub_name.split()).strip().lower()
                    if sub_clean not in pos_map and sub_clean != "unknown":
                        all_sub_scores = pd.to_numeric(scoresheet_df.iloc[header_idx + 1:, i], errors='coerce').dropna()
                        my_sc = pd.to_numeric(pd.Series([s_rows.iloc[0, i]]), errors='coerce').iloc[0]
                        if pd.notna(my_sc) and not all_sub_scores.empty:
                            rank_num = int((all_sub_scores > my_sc).sum()) + 1
                            pos_map[sub_clean] = ordinal_suffix(rank_num)

    return pos_map

def get_top_pass_fail_remark(avg_score, subs_passed=0, subs_offered=0):
    try:
        avg_val = float(avg_score)
    except Exception:
        return "Failed"
    if avg_val >= 40.0 and (subs_offered == 0 or subs_passed >= max(1, subs_offered // 2)):
        return "Passed"
    return "Failed"

def get_auto_house_and_form_comments(avg_score, beh_dict=None, sk_dict=None):
    try:
        avg_val = float(avg_score)
    except Exception:
        avg_val = 0.0

    ratings = []
    for d in [beh_dict or {}, sk_dict or {}]:
        for k, v in d.items():
            if str(k).strip().lower() in ["admission_no", "admission no", "names", "name", "class", "id", "sn", "s/n"]:
                continue
            try:
                num = float(v)
                if 1.0 <= num <= 5.0:
                    ratings.append(num)
            except Exception:
                pass
    avg_rating = sum(ratings) / len(ratings) if ratings else 3.5

    if avg_val >= 75:
        form_comm = "Commendable academic performance and strong focus; keep up the high standard."
    elif avg_val >= 60:
        form_comm = "Good effort across subjects; steady improvement will yield even higher grades."
    elif avg_val >= 40:
        form_comm = "Fair performance; needs greater consistency and extra study in weaker subjects."
    else:
        form_comm = "Below expected standard; requires close monitoring, remedial work, and stronger commitment."

    if avg_rating >= 4.0:
        house_comm = "Well-behaved, neat, and punctual in house duties; a positive role model."
    elif avg_rating >= 3.0:
        house_comm = "Satisfactory conduct and house participation; encouraged to maintain discipline and neatness."
    else:
        house_comm = "Needs closer guidance on punctuality, neatness, and adherence to house rules."

    return house_comm, form_comm
    
# --- STEP 5: EMAIL FUNCTIONS (CREDENTIALS FROM st.secrets) ---
def _get_smtp_creds():
    sender_email = get_secret("SMTP_SENDER")
    sender_password = get_secret("SMTP_PASSWORD")
    return sender_email, sender_password

def send_email_notification(receiver_email, student_name, class_name, reg_number, access_key):
    sender_email, sender_password = _get_smtp_creds()
    if not sender_email or not sender_password:
        return False
    portal_link = "https://rubyspringfield-college.streamlit.app/" 

    message = MIMEMultipart()
    message["From"] = f"Ruby Springfield College Admin <{sender_email}>"
    message["To"] = receiver_email
    message["Subject"] = f"OFFICIAL: Academic Result Notification - {student_name}"

    body = f"""
    <html>
    <body>
        <div style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <h2 style="color: #2e7d32;">Ruby Springfield College, Maiduguri</h2>
            <p>Dear Parent/Guardian,</p>
            <p>This is an official notification regarding the release of the academic performance report for <strong>{student_name}</strong> in <strong>{class_name}</strong>.</p>
            
            <div style="background-color: #f4f4f4; padding: 15px; border-radius: 5px; border-left: 5px solid #2e7d32;">
                <h3 style="margin-top: 0;">Portal Access Credentials</h3>
                <p style="margin-bottom: 5px;"><strong>Portal Link:</strong> <a href="{portal_link}">{portal_link}</a></p>
                <p style="margin-bottom: 5px;"><strong>Admission Number:</strong> {reg_number}</p>
                <p style="margin-top: 0;"><strong>Access Key/Password:</strong> {access_key}</p>
            </div>

            <p>Please log in to the portal to view the full terminal report and performance analysis.</p>
            <br>
            <p>Best Regards,</p>
            <hr style="border: 0; border-top: 1px solid #ccc; width: 200px; margin-left: 0;">
            <p><strong>School Management</strong><br>
            Ruby Springfield College</p>
        </div>
    </body>
    </html>
    """
    message.attach(MIMEText(body, "html"))

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, receiver_email, message.as_string())
        server.quit()
        return True
    except Exception as e:
        return False      

def send_email_with_pdf_attachment(receiver_email, student_name, class_name, reg_number, access_key, pdf_bytes, filename):
    sender_email, sender_password = _get_smtp_creds()
    if not sender_email or not sender_password:
        return False
    portal_link = "https://rubyspringfield-college.streamlit.app/" 

    message = MIMEMultipart()
    message["From"] = f"Ruby Springfield College Admin <{sender_email}>"
    message["To"] = receiver_email
    message["Subject"] = f"OFFICIAL REPORT CARD: {student_name} - {class_name}"

    body = f"""
    <html>
    <body>
        <div style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <h2 style="color: #1e3a8a;">Ruby Springfield College, Maiduguri</h2>
            <p>Dear Parent/Guardian,</p>
            <p>Please find attached the official termly academic performance report card for <strong>{student_name}</strong> in <strong>{class_name}</strong>.</p>
            
            <div style="background-color: #f4f4f4; padding: 15px; border-radius: 5px; border-left: 5px solid #2563eb;">
                <h3 style="margin-top: 0;">Portal Access Credentials</h3>
                <p style="margin-bottom: 5px;"><strong>Portal Link:</strong> <a href="{portal_link}">{portal_link}</a></p>
                <p style="margin-bottom: 5px;"><strong>Admission Number:</strong> {reg_number}</p>
                <p style="margin-top: 0;"><strong>Access Key/Password:</strong> {access_key}</p>
            </div>

            <p>You can also log in to the portal at any time using the credentials above to check history and updates.</p>
            <br>
            <p>Best Regards,</p>
            <hr style="border: 0; border-top: 1px solid #ccc; width: 200px; margin-left: 0;">
            <p><strong>School Management</strong><br>
            Ruby Springfield College</p>
        </div>
    </body>
    </html>
    """
    message.attach(MIMEText(body, "html"))

    pdf_attachment = MIMEApplication(pdf_bytes, Name=filename)
    pdf_attachment['Content-Disposition'] = f'attachment; filename="{filename}"'
    message.attach(pdf_attachment)

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, receiver_email, message.as_string())
        server.quit()
        return True
    except Exception as e:
        return False

def send_newsletter_email(receiver_email, notice_title, pdf_bytes, filename):
    sender_email, sender_password = _get_smtp_creds()
    if not sender_email or not sender_password:
        return False
    portal_link = "https://rubyspringfield-college.streamlit.app/" 

    message = MIMEMultipart()
    message["From"] = f"Ruby Springfield College Admin <{sender_email}>"
    message["To"] = receiver_email
    message["Subject"] = f"OFFICIAL NOTICE / NEWSLETTER: {notice_title}"

    body = f"""
    <html>
    <body>
        <div style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <h2 style="color: #1e3a8a;">Ruby Springfield College, Maiduguri</h2>
            <p>Dear Parent/Guardian,</p>
            <p>Please find attached an official circular / newsletter from school management: <strong>{notice_title}</strong>.</p>
            
            <div style="background-color: #f4f4f4; padding: 15px; border-radius: 5px; border-left: 5px solid #2563eb;">
                <p style="margin: 0;"><strong>Portal Link:</strong> <a href="{portal_link}">{portal_link}</a></p>
            </div>

            <p>You can review the attached document for full details and announcements.</p>
            <br>
            <p>Best Regards,</p>
            <hr style="border: 0; border-top: 1px solid #ccc; width: 200px; margin-left: 0;">
            <p><strong>School Management</strong><br>
            Ruby Springfield College</p>
        </div>
    </body>
    </html>
    """
    message.attach(MIMEText(body, "html"))

    pdf_attachment = MIMEApplication(pdf_bytes, Name=filename)
    pdf_attachment['Content-Disposition'] = f'attachment; filename="{filename}"'
    message.attach(pdf_attachment)

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, receiver_email, message.as_string())
        server.quit()
        return True
    except Exception as e:
        return False

# --- STEP 6: CONFIGURATION & DIRECTORIES (KEYS FROM st.secrets) ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(BASE_DIR, "logo.jpg") 
SIG_PATH = os.path.join(BASE_DIR, "signature.png") 
STAMP_PATH = os.path.join(BASE_DIR, "Stamp.jpg") 

STAFF_MASTER_KEY = get_secret("STAFF_MASTER_KEY")
SECRET_EXPORT_KEY = get_secret("SECRET_EXPORT_KEY")
EXAM_OFFICE_KEY = get_secret("EXAM_OFFICE_KEY")
CONTENT_EDITOR_KEY = get_secret("CONTENT_EDITOR_KEY")

def log_activity(user_type, action, details):
    try:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {user_type.upper()} | {action} | {details}\n"
        with open("system_audit.log", "a", encoding="utf-8") as f:
            f.write(log_entry)
    except Exception:
        pass 

@st.cache_data(show_spinner=False)
def _get_available_classes_cached(signature: tuple):
    files = [item[0] for item in signature]
    classes = []
    for f in files:
        filename = os.path.basename(f)
        class_name = filename.replace("Report ", "").replace(".xlsx", "").strip()
        if class_name:
            classes.append(class_name)
    return sorted(list(set(classes))) if classes else ["JSS 1A", "SS 1A"]

def get_available_classes():
    files = sorted(glob.glob("Report *.xlsx"))
    sig = tuple((f, os.path.getmtime(f)) for f in files if os.path.exists(f))
    return _get_available_classes_cached(sig)

def build_all_reports_zip():
    live_files = sorted(glob.glob("Report *.xlsx"))
    zip_buffer = BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in live_files:
            if os.path.exists(file_path):
                with open(file_path, "rb") as f:
                    zf.writestr(os.path.basename(file_path), f.read())
    return zip_buffer.getvalue(), live_files

def show_analytics(selected_class):
    file_path = f"Report {selected_class}.xlsx"
    if os.path.exists(file_path):
        data_sheets = pd.read_excel(file_path, sheet_name=None, header=None)
        
        sc_n = next((s for s in data_sheets.keys() if 'scoresheet' in s.lower()), None)
        if sc_n:
            df_sc = data_sheets[sc_n]
            header_mask = df_sc.apply(lambda row: row.astype(str).str.contains('Total', case=False).any(), axis=1)
            header_idx = df_sc[header_mask].index[0] if any(header_mask) else 1
            
            r1 = df_sc.iloc[header_idx-1] 
            r2 = df_sc.iloc[header_idx]   
            
            subjects = []
            averages = []
            
            for i in range(len(r2)):
                if str(r2.iloc[i]).strip().lower() == "total":
                    sub_name = str(r1.iloc[i]).strip()
                    if sub_name.lower() == 'nan' or sub_name == '':
                        for look_back in range(i-1, max(-1, i-10), -1):
                            val = str(r1.iloc[look_back]).strip()
                            if val.lower() != 'nan' and val != '':
                                sub_name = val
                                break
                    
                    if sub_name.lower() == 'nan': sub_name = f"Sub_{i}"
                    
                    score_col = pd.to_numeric(df_sc.iloc[header_idx+1:, i], errors='coerce').dropna()
                    if not score_col.empty:
                        subjects.append(sub_name)
                        averages.append(round(score_col.mean(), 1))
            st.markdown(f"### 📊 Performance Overview: {selected_class}")
            
            data_rows = df_sc.iloc[header_idx+1:, :]
            at_risk_list = []
            
            total_cols = [i for i in range(len(r2)) if str(r2.iloc[i]).strip().lower() == "total"]
            
            for _, row in data_rows.iterrows():
                student_name = row.iloc[1]
                fail_count = sum(1 for c in total_cols if pd.to_numeric(row.iloc[c], errors='coerce') < 50)
                if fail_count >= 3:
                    at_risk_list.append({"Student": student_name, "Failing Subjects": fail_count})

            class_avg = sum(averages) / len(averages) if averages else 0
            
            m1, m2, m3 = st.columns(3)
            m1.metric("Class Average", f"{round(class_avg, 1)}%")
            m2.metric("Total Students", len(data_rows))
            m3.metric("At-Risk Students", len(at_risk_list), delta_color="inverse")

            col1, col2 = st.columns([2, 1])
            with col1:
                fig_bar = px.bar(
                    x=subjects, y=averages, 
                    labels={'x': 'Subjects', 'y': 'Avg Score'},
                    title="Average Subject Performance",
                    color=averages, color_continuous_scale='Viridis',
                    text_auto=True
                )
                st.plotly_chart(fig_bar, use_container_width=True)
            
            with col2:
                st.markdown("🏆 **Top 3 Students**")
                grand_total_idx = total_cols[-1] if total_cols else 1
                df_leader = df_sc.iloc[header_idx+1:, [0, 1, grand_total_idx]].copy()
                df_leader.columns = ['ID', 'Name', 'Total']
                df_leader['Total'] = pd.to_numeric(df_leader['Total'], errors='coerce')
                top_3 = df_leader.nlargest(3, 'Total')
                for i, row in top_3.iterrows():
                    st.success(f"{row['Name']} - {row['Total']}")

            if at_risk_list:
                with st.expander("⚠️ View At-Risk Students (Failing 3+ Subjects)"):
                    st.table(pd.DataFrame(at_risk_list))

            log_activity("Admin", "Analytics", f"Generated dashboard for {selected_class}")

        else:
            st.warning("Could not find 'Scoresheet' tab for analysis.")
    else:
        st.error(f"Excel file for {selected_class} not found.")

def get_master_remarks(avg):
    if avg >= 75: return "A1", "EXCELLENT", "An Outstanding performance, keep up the standard."
    elif avg >= 70: return "B2", "V-GOOD", "An impressive result, there is room for more improvement."
    elif avg >= 65: return "B3", "GOOD", "A very good result, but you can do better."
    elif avg >= 60: return "C4", "CREDIT", "Demonstrated partial knowledge by struggling with complex tasks."
    elif avg >= 55: return "C5", "CREDIT", "Fell short of expectations due to incomplete understanding or inconsistent effort."
    elif avg >= 50: return "C6", "CREDIT", "Urgent attention needed to address critical skill deficits."
    elif avg >= 45: return "D7", "PASS", "This performance indicates significant gaps in understanding."
    elif avg >= 40: return "E8", "PASS", "Performance is below average, you need to work harder."
    else: return "F9", "FAIL", "There is an urgent need for academic intervention and serious study."

def get_base64_of_bin_file(bin_file):
    with open(bin_file, 'rb') as f:
        data = f.read()
    return base64.b64encode(data).decode()

if 'news_content' not in st.session_state:
    storage = st.session_state.get('portal_storage', {})
    
    st.session_state.news_content = {
        "title": storage.get("news_title", "🌍 THE GRAND CULTURAL FESTIVAL"),
        "desc": storage.get("news_desc", "Darlings, let your heritage shine! Wear your patterns with pride."),
        "img": "https://images.unsplash.com/photo-1533174072545-7a4b6ad7a6c3?q=80&w=800&auto=format&fit=crop"
    }

if 'protocols' not in st.session_state:
    storage = st.session_state.get('portal_storage', {})
    
    st.session_state.protocols = {
        "calendar": storage.get("calendar", "• **Feb 14-17:** Mid-term Break\n• **March 25:** Exam Commencement"),
        "exams": storage.get("exams", "1. Hall closes 15m before start.\n2. Zero tolerance for devices."),
        "contact": storage.get("contact", "• **Phone:** 08131032577\n• **Location:** Old GRA, Maiduguri")
    }

for key in ['show_students', 'show_subjects', 'show_cal', 'show_exam', 'show_contact']:
    if key not in st.session_state:
        st.session_state[key] = False

# --- PROFESSIONAL THEME ---
st.markdown("""
    <style>
    .stApp { 
        background-color: #ffffff !important; 
        color: #1e293b !important; 
    }
    
    [data-testid="stSidebar"] {
        background-color: #f8fafc !important;
        border-right: 3px solid #2563eb !important;
    }

    [data-testid="stSidebar"] * {
        color: #1e293b !important;
    }

    [data-testid="stSidebarNav"] span {
        color: #1e293b !important;
        font-weight: 600 !important;
    }

    .logo-container {
        display: flex;
        justify-content: center;
        padding: 20px 0;
    }

    .school-logo-border {
        width: 130px;
        height: 130px;
        border-radius: 50%;
        border: 4px double #2563eb;
        padding: 5px;
        background: white;
        object-fit: cover;
        box-shadow: 0px 4px 15px rgba(37, 99, 235, 0.2);
    }
    
    .principal-quote {
        background: #eff6ff !important;
        border-left: 5px solid #2563eb !important;
        padding: 20px;
        margin: 10px 0 25px 0;
        border-radius: 0 15px 15px 0;
        font-family: 'Georgia', serif;
        color: #1e3a8a !important;
    }

    .ticker-wrap {
        width: 100%; overflow: hidden; height: 40px; 
        background-color: #2563eb !important; 
        border-bottom: 2px solid #1e40af;
        border-top: 2px solid #1e40af;
        display: flex; align-items: center; margin-bottom: 20px;
    }
    .ticker {
        display: inline-block; white-space: nowrap; padding-right: 100%;
        animation: ticker 60s linear infinite; font-weight: bold; color: #ffffff !important;
    }
    @keyframes ticker {
        0% { transform: translate3d(0, 0, 0); }
        100% { transform: translate3d(-100%, 0, 0); }
    }
    .ticker-item { display: inline-block; padding: 0 50px; }

    .statement-box {
        background: #ffffff !important;
        border: 2px solid #2563eb !important;
        border-radius: 15px; padding: 25px; margin-bottom: 20px;
        box-shadow: 0 4px 10px rgba(0,0,0,0.05);
        color: #1e293b !important;
    }

    .core-value-card {
        background: #f1f5f9 !important;
        border: 1px solid #2563eb !important;
        padding: 10px; border-radius: 10px; text-align: center;
        font-weight: bold; color: #1e3a8a !important; transition: 0.3s;
    }
    .core-value-card:hover { 
        background: #2563eb !important; 
        color: #ffffff !important;
        box-shadow: 0 0 15px rgba(37, 99, 235, 0.4);
    }
    
    .school-bio {
        text-align: center; max-width: 900px; margin: 0 auto 40px auto;
        font-style: italic; color: #475569 !important; font-size: 1.2em; line-height: 1.6;
    }

    .history-card {
        background: #f8fafc !important;
        border-radius: 20px; padding: 35px; border: 1px solid rgba(37, 99, 235, 0.2);
        margin-bottom: 25px; line-height: 1.8; color: #1e293b !important;
    }

    .protocol-box {
        background: #eff6ff !important; border-left: 5px solid #2563eb !important;
        padding: 20px; border-radius: 12px; margin-top: 10px; margin-bottom: 10px;
        color: #1e3a8a !important;
        border: 1px solid #e2e8f0;
    }

    .footer-section {
        margin-top: 60px; padding: 40px; background: #020617 !important;
        border-radius: 40px 40px 0 0; text-align: center; border-top: 3px solid #2563eb;
    }
    
    .footer-section p {
        color: #cbd5e1 !important; font-size: 0.9em; margin-bottom: 15px; line-height: 1.5;
    }

    .watermark-text {
        color: rgba(37, 99, 235, 0.6) !important; font-size: 0.8em; letter-spacing: 2px; margin-top: 10px; font-weight: bold;
    }

    div.stButton > button {
        background-color: #2563eb !important;
        color: white !important;
        border: 1px solid #ffffff !important;
    }

    .metric-container {
        display: flex;
        justify-content: space-between;
        gap: 10px;
        margin-bottom: 20px;
    }
    .metric-card {
        background: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-top: 3px solid #2563eb !important;
        border-radius: 10px;
        padding: 10px;
        text-align: center;
        flex: 1;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
    .metric-label {
        color: #2563eb !important;
        font-size: 0.8rem;
        text-transform: uppercase;
        font-weight: bold;
        margin-bottom: 2px;
    }
    .metric-value {
        color: #1e293b !important;
        font-size: 1.2rem;
        font-weight: 700;
    }
    </style>
""", unsafe_allow_html=True)


# ==============================================================================
# UPDATED ResultPDF: ALL FONTS/TEXT INCREASED BY +2 + BOLD BLACK TRANSPARENT BIG STAMP
# ==============================================================================
PDF_FONT_BUMP = 2.0

class ResultPDF(FPDF):
    def __init__(self, orientation='P', unit='mm', format='A4'):
        super().__init__(orientation=orientation, unit=unit, format=format)
        self.set_margins(5, 4, 5)
        self.set_auto_page_break(auto=False, margin=4)
        self.is_test = False
        self._curr_student_name = ""
        self._curr_adm = ""
        self._curr_class = ""
        self._curr_term = ""
        self._curr_summary = {}

    def _safe_txt(self, text):
        if text is None:
            return ""
        return str(text).encode("latin-1", errors="replace").decode("latin-1")

    def _sz(self, base_size):
        return float(base_size) + PDF_FONT_BUMP

    def _set_thin(self):
        self.set_line_width(0.2)
        self.set_draw_color(0, 0, 0)

    def _set_med(self):
        self.set_line_width(0.6)
        self.set_draw_color(0, 0, 0)

    def _draw_outer_frame(self):
        self._set_med()
        self.rect(5, 4, 200, 289)
        self._set_thin()

    def _draw_logo_box(self, x, y, w, h):
        self._set_thin()
        self.set_fill_color(255, 255, 255)
        self.rect(x, y, w, h, 'DF')
        if 'LOGO_PATH' in globals() and LOGO_PATH and os.path.exists(LOGO_PATH):
            try:
                self.image(LOGO_PATH, x + 0.8, y + 0.8, w - 1.6, h - 1.6)
            except Exception:
                self.set_font('Arial', 'B', self._sz(5.5))
                self.set_text_color(120, 120, 120)
                self.set_xy(x, y + h / 2 - 2)
                self.cell(w, 4, "LOGO", 0, 0, 'C')
        else:
            self.set_font('Arial', 'B', self._sz(5.5))
            self.set_text_color(120, 120, 120)
            self.set_xy(x, y + h / 2 - 2)
            self.cell(w, 4, "LOGO", 0, 0, 'C')

    def header(self):
        self.set_fill_color(255, 255, 255)
        self.rect(0, 0, 210, 297, 'F')
        self._draw_outer_frame()

        self._draw_logo_box(6.5, 5.5, 20.5, 20.5)

        ruby_x = 28.5
        self.set_xy(ruby_x, 6.2)
        self.set_font('Times', 'B', self._sz(19.0))
        self.set_text_color(0, 0, 0)
        ruby_w = self.get_string_width("RUBY")
        self.cell(ruby_w, 11.5, "RUBY", 0, 0, 'L')

        # Single space gap between RUBY and SPRINGFIELD COLLEGE
        space_w = self.get_string_width(" ")
        springfield_x = ruby_x + ruby_w + space_w
        self.set_xy(springfield_x, 7.6)
        self.set_font('Times', 'B', self._sz(13.0))
        self.set_text_color(0, 0, 0)
        self.cell(205.0 - springfield_x, 7.0, "SPRINGFIELD COLLEGE", 0, 1, 'L')

        self.set_xy(springfield_x, 14.4)
        self.set_font('Arial', '', self._sz(5.5))
        self.set_text_color(0, 0, 0)
        self.cell(205.0 - springfield_x, 4.5, "Circular Road Before Polofield, old G.R.A. P.O. Box2205, Maiduguri, Borno State", 0, 1, 'L')

        self.set_xy(28.5, 20.2)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.set_text_color(0, 0, 0)
        self.cell(175.0, 5.0, "Motto: The Citadel of Supreme Excellence", 0, 1, 'C')

        self._set_thin()
        self.line(5, 27.2, 205, 27.2)
        self.set_y(28.0)

    def footer(self):
        self.set_y(-4.0)
        self.set_font('Arial', 'I', self._sz(5.5))
        self.set_text_color(0, 0, 0)
        footer_note = "Copyright @2026 Ruby Springfield College (A Citadel of Supreme Excellence) Powered by SumiLogics(NJA)"
        self.cell(160, 3.5, footer_note, 0, 0, 'L')
        self.cell(40, 3.5, f'Page {self.page_no()}', 0, 0, 'R')
        self._draw_outer_frame()

    def student_info_box(self, student_name, adm, s_class, term, summary):
        resolved_name = self._safe_txt(student_name).strip().upper()
        if not resolved_name:
            resolved_name = f"STUDENT {normalize_adm_id(adm)}" if adm else "STUDENT"
        self._curr_student_name = resolved_name
        self._curr_adm = adm
        self._curr_class = s_class
        self._curr_term = term
        self._curr_summary = summary or {}

        self._set_thin()
        start_y = self.get_y()
        clean_adm = normalize_adm_id(adm)

        age_val = str(self._curr_summary.get('age', '')).split('.')[0].strip() if self._curr_summary.get('age') not in [None, '', 'N/A'] else ''
        state_val = self._safe_txt(self._curr_summary.get('state', '')).strip() if self._curr_summary.get('state') not in [None, '', 'N/A'] else ''
        lga_val = self._safe_txt(self._curr_summary.get('lga', '')).strip() if self._curr_summary.get('lga') not in [None, '', 'N/A'] else ''
        subs_offered = str(self._curr_summary.get('subs_offered', self._curr_summary.get('subs_reg', 0))) if not self.is_test else "0"
        subs_passed = str(self._curr_summary.get('subs_passed', 0)) if not self.is_test else "0"
        next_term_val = self._safe_txt(self._curr_summary.get('next_term_begins', '')).strip().upper() if not self.is_test else ""

        remarks_val = ""
        if not self.is_test and self._curr_summary.get('avg') not in ["N/A", 0, "0", None]:
            remarks_val = get_top_pass_fail_remark(
                self._curr_summary.get('avg', 0),
                self._curr_summary.get('subs_passed', 0),
                self._curr_summary.get('subs_offered', 0)
            )

        left_items = [
            ("Name of student:", resolved_name, True),
            ("Age:", age_val, False),
            ("State of Origin:", state_val, False),
            ("Local Gov't Area:", lga_val, False),
            ("Student ID", clean_adm, False),
            ("No. Subject Offered", subs_offered, True),
            ("No. Subject Passed", subs_passed, True),
        ]

        row_step = 4.4
        for idx, (lbl, val, is_bold) in enumerate(left_items):
            ry = start_y + idx * row_step
            self.set_xy(6.5, ry)
            self.set_font('Arial', 'B', self._sz(5.5))
            self.set_text_color(0, 0, 0)
            self.cell(42, row_step, lbl, 0, 0, 'L')

            self.set_font('Arial', 'B' if is_bold else '', self._sz(5.5))
            self.cell(76, row_step, f" {self._safe_txt(val)}", 0, 0, 'L')
            self._set_thin()
            self.line(48.5, ry + row_step - 0.5, 124.5, ry + row_step - 0.5)

        right_items = [
            ("Term:", self._safe_txt(term) if term and str(term).upper() != "N/A" else ""),
            ("Class:", self._safe_txt(s_class) if s_class else ""),
            ("Next Term Begins:", next_term_val),
            ("Remarks:", remarks_val),
        ]

        for idx, (lbl, val) in enumerate(right_items):
            ry = start_y + idx * row_step
            self.set_xy(128.5, ry)
            self.set_font('Arial', 'B', self._sz(5.5))
            self.set_text_color(0, 0, 0)
            self.cell(38, row_step, lbl, 0, 0, 'L')

            self.set_font('Arial', 'B' if idx in [0, 1, 3] else '', self._sz(5.5))
            self.cell(37, row_step, f" {self._safe_txt(val)}", 0, 0, 'L')
            self._set_thin()
            self.line(166.5, ry + row_step - 0.5, 203.5, ry + row_step - 0.5)

        banner_w = 94
        banner_h = 5.2
        banner_x = 105 - banner_w / 2
        banner_y = start_y + 7 * row_step + 0.4
        self._set_thin()
        self.set_fill_color(242, 244, 248)
        self.rect(banner_x, banner_y, banner_w, banner_h, 'DF')
        self.set_xy(banner_x, banner_y)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.set_text_color(0, 0, 0)
        self.cell(banner_w, banner_h, "TERMINAL REPORT SHEET", 0, 0, 'C')

        bio_bottom = banner_y + banner_h + 1.2
        self._set_med()
        self.line(5, bio_bottom, 205, bio_bottom)
        self._set_thin()
        self.set_y(bio_bottom + 1.0)

    def draw_scores_table(self, subject_data, s_class, summary=None):
        self._set_thin()
        summary = summary or self._curr_summary or {}
        subject_pos_map = summary.get('subject_positions', {}) or {}
        top_y = self.get_y()

        col_w = [40.0, 9.2, 9.2, 9.2, 9.2, 11.2, 9.2, 10.2, 10.2, 10.2]
        hdr_rows = 8
        unit_h = 3.55
        top8_h = 7 * unit_h
        pct_h = unit_h
        hdr_h = hdr_rows * unit_h
        num_rows = 24
        row_h = 4.35
        table_bottom = top_y + hdr_h + num_rows * row_h

        self.set_fill_color(255, 255, 255)
        self.rect(6.5, top_y, col_w[0], hdr_h, 'DF')
        self.set_xy(6.5, top_y + hdr_h / 2 - 2.2)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.set_text_color(0, 0, 0)
        self.cell(col_w[0], 4.4, "SUBJECT", 0, 0, 'C')

        cols_meta = [
            ("1st CA", "10%", self._sz(5.5), self._sz(5.5)),
            ("2nd CA", "10%", self._sz(5.5), self._sz(5.5)),
            ("3rd CA", "10%", self._sz(5.5), self._sz(5.5)),
            ("4th CA", "10%", self._sz(5.5), self._sz(5.5)),
            ("CA Tot", "40%", self._sz(5.5), self._sz(5.5)),
            ("Exam", "60%", self._sz(5.5), self._sz(5.5)),
            ("Total", "100%", self._sz(5.5), self._sz(5.5)),
            ("Pos", "Pos", self._sz(5.5), self._sz(5.5)),
            ("Grade", "Grade", self._sz(5.5), self._sz(5.5)),
        ]

        curr_x = 6.5 + col_w[0]
        for idx, (h_lbl, sub_lbl, f_sz, sub_sz) in enumerate(cols_meta):
            cw = col_w[idx + 1]
            self.set_fill_color(255, 255, 255)
            self.rect(curr_x, top_y, cw, top8_h, 'DF')

            ax_mm = curr_x + cw * 0.56
            ay_mm = top_y + top8_h - 2.0
            ax_pt = ax_mm * self.k
            ay_pt = (self.h - ay_mm) * self.k
            y_off_pt = -(f_sz * 0.35)
            safe_lbl = h_lbl.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            self.set_text_color(0, 0, 0)
            self._out(f"q 0 0 0 rg 0 0 0 RG 0 1 -1 0 {ax_pt:.3f} {ay_pt:.3f} cm BT /F2 {f_sz:.2f} Tf 0 {y_off_pt:.2f} Td ({safe_lbl}) Tj ET Q")

            self.rect(curr_x, top_y + top8_h, cw, pct_h, 'DF')
            if sub_lbl:
                self.set_xy(curr_x - 0.3, top_y + top8_h + 0.15)
                self.set_font('Arial', 'B', sub_sz)
                self.set_text_color(0, 0, 0)
                self.cell(cw + 0.6, pct_h - 0.3, sub_lbl, 0, 0, 'C')

            curr_x += cw

        active_entries = []
        for sub, scores in (subject_data or {}).items():
            tot_val = scores.get('Total', 0)
            if tot_val > 0:
                active_entries.append((sub, scores))

        for r_idx in range(num_rows):
            ry = top_y + hdr_h + r_idx * row_h
            cx = 6.5
            has_data = r_idx < len(active_entries)
            sub_name, sc_dict = active_entries[r_idx] if has_data else ("", {})
            sub_key = " ".join(str(sub_name).split()).strip().lower()

            for c_idx, cw in enumerate(col_w):
                self.rect(cx, ry, cw, row_h)
                if has_data:
                    self.set_xy(cx, ry + 0.35)
                    if c_idx == 0:
                        self.set_font('Arial', 'B', self._sz(5.5))
                        self.cell(cw, row_h - 0.7, f" {self._safe_txt(sub_name)[:22]}", 0, 0, 'L')
                    elif c_idx in [1, 2, 3, 4]:
                        key_map = {1: 'T1', 2: 'T2', 3: 'T3', 4: 'T4'}
                        v = sc_dict.get(key_map[c_idx], '')
                        v_s = str(v).split('.')[0] if v not in [None, '', 0, 0.0, '0'] else ''
                        self.set_font('Arial', '', self._sz(5.5))
                        self.cell(cw, row_h - 0.7, v_s, 0, 0, 'C')
                    elif c_idx == 5:
                        v_s = str(sc_dict.get('CA', '')).split('.')[0]
                        self.set_font('Arial', '', self._sz(5.5))
                        self.cell(cw, row_h - 0.7, v_s, 0, 0, 'C')
                    elif c_idx == 6:
                        v_s = str(sc_dict.get('Exam', '')).split('.')[0]
                        self.set_font('Arial', '', self._sz(5.5))
                        self.cell(cw, row_h - 0.7, v_s, 0, 0, 'C')
                    elif c_idx == 7:
                        t_num = float(sc_dict.get('Total', 0) or 0)
                        v_s = str(int(t_num)) if t_num.is_integer() else str(t_num)
                        self.set_font('Arial', 'B', self._sz(5.5))
                        self.cell(cw, row_h - 0.7, v_s, 0, 0, 'C')
                    elif c_idx == 8:
                        raw_pos = sc_dict.get('Pos', '') or subject_pos_map.get(sub_key, '')
                        p_s = ordinal_suffix(raw_pos)
                        self.set_font('Arial', 'B', self._sz(5.5))
                        self.cell(cw, row_h - 0.7, p_s, 0, 0, 'C')
                    elif c_idx == 9:
                        t_num = float(sc_dict.get('Total', 0) or 0)
                        if t_num >= 75: g = "A1"
                        elif t_num >= 70: g = "B2"
                        elif t_num >= 65: g = "B3"
                        elif t_num >= 60: g = "C4"
                        elif t_num >= 55: g = "C5"
                        elif t_num >= 50: g = "C6"
                        elif t_num >= 45: g = "D7"
                        elif t_num >= 40: g = "E8"
                        else: g = "F9"
                        self.set_font('Arial', 'B', self._sz(5.5))
                        self.cell(cw, row_h - 0.7, g, 0, 0, 'C')
                cx += cw

        sb_x = 136.0
        sb_w = 67.5
        sb_lbl_w = 34.5
        sb_val_w = sb_w - sb_lbl_w

        has_summary = summary.get('avg') not in ["N/A", 0, "0", None]
        max_sc_txt = str(summary.get('max_possible', '')) if has_summary else ""
        obt_sc_txt = str(summary.get('obtained', '')).split('.')[0] if has_summary else ""
        avg_sc_txt = f"{summary.get('avg', '')}%" if has_summary else ""
        pos_sc_txt = ordinal_suffix(summary.get('pos', '')) if has_summary else ""
        _, _, t_comment_txt = get_master_remarks(float(summary.get('avg', 0) or 0)) if has_summary else ("", "", "")

        top2_lbls = [("Max Score:", max_sc_txt), ("Obtained Score:", obt_sc_txt)]
        for i, (slbl, sval) in enumerate(top2_lbls):
            ry = top_y + i * unit_h
            self.rect(sb_x, ry, sb_lbl_w, unit_h)
            self.rect(sb_x + sb_lbl_w, ry, sb_val_w, unit_h)
            self.set_xy(sb_x + 0.5, ry + 0.25)
            self.set_font('Arial', 'B', self._sz(5.5))
            self.cell(sb_lbl_w - 1, unit_h - 0.5, slbl, 0, 0, 'L')
            self.set_xy(sb_x + sb_lbl_w, ry + 0.25)
            self.set_font('Arial', 'B', self._sz(5.5))
            self.cell(sb_val_w, unit_h - 0.5, sval, 0, 0, 'C')

        avg_ry = top_y + 2 * unit_h
        self.rect(sb_x, avg_ry, sb_lbl_w, unit_h)
        self.rect(sb_x + sb_lbl_w, avg_ry, sb_val_w, unit_h)
        self.set_xy(sb_x + 0.5, avg_ry + 0.25)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.cell(sb_lbl_w - 1, unit_h - 0.5, "Grand Average:", 0, 0, 'L')
        self.set_xy(sb_x + sb_lbl_w, avg_ry + 0.25)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.cell(sb_val_w, unit_h - 0.5, avg_sc_txt, 0, 0, 'C')

        box3_y = top_y + 3 * unit_h
        box3_h = 3 * unit_h
        self.rect(sb_x, box3_y, sb_lbl_w, box3_h)
        self.rect(sb_x + sb_lbl_w, box3_y, sb_val_w, box3_h)

        pos_ry = top_y + 6 * unit_h
        self.rect(sb_x, pos_ry, sb_lbl_w, unit_h)
        self.rect(sb_x + sb_lbl_w, pos_ry, sb_val_w, unit_h)
        self.set_xy(sb_x + 0.5, pos_ry + 0.25)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.cell(sb_lbl_w - 1, unit_h - 0.5, "Position:", 0, 0, 'L')
        self.set_xy(sb_x + sb_lbl_w, pos_ry + 0.25)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.cell(sb_val_w, unit_h - 0.5, pos_sc_txt, 0, 0, 'C')

        tc_ry = top_y + 7 * unit_h
        self.rect(sb_x, tc_ry, sb_w, unit_h)
        self.set_xy(sb_x, tc_ry + 0.25)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.cell(sb_w, unit_h - 0.5, "Teacher's Comment", 0, 0, 'C')

        comment_lines = []
        if t_comment_txt:
            words = t_comment_txt.split()
            line_buf = ""
            for w in words:
                test_buf = f"{line_buf} {w}".strip()
                if len(test_buf) <= 38:
                    line_buf = test_buf
                else:
                    comment_lines.append(line_buf)
                    line_buf = w
            if line_buf:
                comment_lines.append(line_buf)

        for r_idx in range(num_rows):
            ry = top_y + hdr_h + r_idx * row_h
            self.line(sb_x, ry, sb_x + sb_w, ry)
            self.line(sb_x, ry + row_h, sb_x + sb_w, ry + row_h)
            if r_idx < len(comment_lines):
                self.set_xy(sb_x + 1.0, ry + 0.35)
                self.set_font('Arial', 'I', self._sz(5.5))
                self.cell(sb_w - 2.0, row_h - 0.7, self._safe_txt(comment_lines[r_idx]), 0, 0, 'L')

        self._set_med()
        self.line(5, table_bottom, 205, table_bottom)
        self._set_thin()
        self.set_y(table_bottom + 1.0)

    def draw_footer_sections(self, beh, sk, comm, summary, s_class, term):
        self._set_thin()
        summary = summary or self._curr_summary or {}
        bs_top = self.get_y()

        b_row_h = 3.7
        beh_x = 6.5
        beh_w_lbl = 38.0
        beh_w_r = 6.5
        beh_traits = [
            "Punctuality ",
            "Attendance in class",
            "Neatness",
            "Politeness",
            "Honesty",
            "Attentiveness",
            "Obedience",
            "Self Control",
        ]

        beh_dict_lower = {str(k).strip().lower(): v for k, v in (beh or {}).items()}
        beh_vals_list = list((beh or {}).values())[1:]

        self.rect(beh_x, bs_top, beh_w_lbl, b_row_h)
        self.rect(beh_x + beh_w_lbl, bs_top, beh_w_r, b_row_h)
        self.rect(beh_x + beh_w_lbl + beh_w_r, bs_top, beh_w_r, b_row_h)
        self.set_xy(beh_x + 0.5, bs_top + 0.3)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.cell(beh_w_lbl - 1, b_row_h - 0.6, "Behaviour (A)", 0, 0, 'L')

        for idx, trait in enumerate(beh_traits):
            ry = bs_top + (idx + 1) * b_row_h
            self.rect(beh_x, ry, beh_w_lbl, b_row_h)
            self.rect(beh_x + beh_w_lbl, ry, beh_w_r, b_row_h)
            self.rect(beh_x + beh_w_lbl + beh_w_r, ry, beh_w_r, b_row_h)

            self.set_xy(beh_x + 0.5, ry + 0.3)
            self.set_font('Arial', '', self._sz(5.5))
            self.cell(beh_w_lbl - 1, b_row_h - 0.6, trait, 0, 0, 'L')

            raw_v = None
            for cand in [trait.strip().lower(), trait.strip().lower().replace(" ", "_")]:
                if cand in beh_dict_lower:
                    raw_v = beh_dict_lower[cand]
                    break
            if raw_v is None and idx < len(beh_vals_list):
                raw_v = beh_vals_list[idx]
            v_clean = str(raw_v).split('.')[0].strip() if raw_v not in [None, '', 'nan', 'None'] else ''
            if v_clean:
                self.set_xy(beh_x + beh_w_lbl, ry + 0.3)
                self.cell(beh_w_r, b_row_h - 0.6, v_clean, 0, 0, 'C')

        sk_x = 59.5
        sk_w_lbl = 33.0
        sk_w_r = 7.5
        sk_traits = [
            "Handwriting",
            "Musical Skill ",
            "Craft",
            "Games",
            "Fluency",
        ]

        sk_dict_lower = {str(k).strip().lower(): v for k, v in (sk or {}).items()}
        sk_vals_list = list((sk or {}).values())[1:]

        self.rect(sk_x, bs_top, sk_w_lbl, b_row_h)
        self.rect(sk_x + sk_w_lbl, bs_top, sk_w_r, b_row_h)
        self.set_xy(sk_x + 0.5, bs_top + 0.3)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.cell(sk_w_lbl - 1, b_row_h - 0.6, "SKILLS (B)", 0, 0, 'L')

        for idx, trait in enumerate(sk_traits):
            ry = bs_top + (idx + 1) * b_row_h
            self.rect(sk_x, ry, sk_w_lbl, b_row_h)
            self.rect(sk_x + sk_w_lbl, ry, sk_w_r, b_row_h)

            self.set_xy(sk_x + 0.5, ry + 0.3)
            self.set_font('Arial', '', self._sz(5.5))
            self.cell(sk_w_lbl - 1, b_row_h - 0.6, trait, 0, 0, 'L')

            raw_sv = None
            for cand in [trait.strip().lower(), trait.strip().lower().replace(" ", "_")]:
                if cand in sk_dict_lower:
                    raw_sv = sk_dict_lower[cand]
                    break
            if raw_sv is None and idx < len(sk_vals_list):
                raw_sv = sk_vals_list[idx]
            sv_clean = str(raw_sv).split('.')[0].strip() if raw_sv not in [None, '', 'nan', 'None'] else ''
            if sv_clean:
                self.set_xy(sk_x + sk_w_lbl, ry + 0.3)
                self.cell(sk_w_r, b_row_h - 0.6, sv_clean, 0, 0, 'C')

        rk_x = 102.0
        rk_w = 101.5
        rk_h = 21.8
        self.rect(rk_x, bs_top, rk_w, rk_h)

        key_rows = [
            ("Key for Rating of A & B", True),
            ("5. Maintains an excellent degree of observable traits", False),
            ("4. Maintains a high level of Observable trait", False),
            ("3. Acceptable level of observable trait", False),
            ("2. Shows minimum trait for observable trait", False),
            ("1. Has no regard for observable trait", False),
        ]
        for idx, (k_txt, is_b) in enumerate(key_rows):
            ky = bs_top + 0.4 + idx * 3.5
            self.set_xy(rk_x + 1.0, ky)
            self.set_font('Arial', 'B' if is_b else '', self._sz(5.5))
            self.cell(rk_w - 2.0, 3.2, k_txt, 0, 0, 'L')

        et_y = bs_top + rk_h + 0.8
        self.set_xy(rk_x, et_y)
        self.set_font('Arial', 'B', self._sz(5.5))
        self.cell(rk_w, 3.6, "Consider Extra Tutoring in:", 0, 0, 'L')

        extra_subs = summary.get('extra_tutoring', []) if summary.get('avg') not in ["N/A", 0, "0", None] else []
        for idx in range(6):
            ly = et_y + 4.0 + idx * 3.1
            self.line(rk_x, ly + 2.8, rk_x + rk_w, ly + 2.8)
            if idx < len(extra_subs):
                self.set_xy(rk_x + 1.0, ly)
                self.set_font('Arial', '', self._sz(5.5))
                self.cell(rk_w - 2.0, 2.8, self._safe_txt(extra_subs[idx]), 0, 0, 'L')

        footer_top = 266.0
        f_row_h = 6.5
        comm = comm or {}

        has_avg = summary.get('avg') not in ["N/A", 0, "0", None]
        avg = float(summary.get('avg', 0) or 0) if has_avg else 0.0
        auto_house_comm, auto_form_comm = get_auto_house_and_form_comments(avg, beh, sk) if has_avg else ("", "")

        if not has_avg:
            p_remark = ""
        elif avg >= 70:
            p_remark = "EXCELLENT RESULT"
        elif avg >= 60:
            p_remark = "VERY GOOD PERFORMANCE"
        elif avg >= 50:
            p_remark = "SATISFACTORY RESULT"
        elif avg >= 47:
            p_remark = "FAIR RESULT"
        elif avg == 46:
            p_remark = "AVERAGE PERFORMANCE."
        else:
            p_remark = "BELOW AVERAGE / NEEDS SERIOUS IMPROVEMENT."

        f_rows_spec = [
            ("Position of Responsibility", self._safe_txt(comm.get('Position', '') if comm.get('Position') not in [None, 'nan'] else ''), None, False),
            ("House Master/Mistress' Report", auto_house_comm, None, False),
            ("Form Master's Comment", auto_form_comm, (216, 216, 216), False),
            ("Principal's Comment", p_remark, (191, 191, 191), False),
        ]

        self._set_thin()
        self.line(5, footer_top, 205, footer_top)

        for idx, (flbl, fval, fill_c, has_box) in enumerate(f_rows_spec):
            ry = footer_top + idx * f_row_h
            if fill_c is not None:
                self.set_fill_color(*fill_c)
                self.rect(5.3, ry, 199.4, f_row_h, 'F')

            self.set_text_color(0, 0, 0)
            self.set_xy(6.5, ry + 1.0)
            self.set_font('Arial', 'B', self._sz(5.5))
            self.cell(56.0, f_row_h - 2.0, flbl, 0, 0, 'L')

            self.set_xy(62.5, ry + 1.0)
            self.set_font('Arial', 'B', self._sz(5.5))
            self.cell(4.0, f_row_h - 2.0, ":", 0, 0, 'C')

            val_end_x = 154.0 if idx == 3 else 203.5
            self.set_xy(67.0, ry + 1.0)
            self.set_font('Arial', 'BI' if idx == 3 else ('I' if idx in [1, 2] else ''), self._sz(5.5))
            self.cell(val_end_x - 67.5, f_row_h - 2.0, self._safe_txt(fval), 0, 0, 'L')

            if idx < len(f_rows_spec) - 1:
                self._set_thin()
                self.line(5.3, ry + f_row_h, 204.7, ry + f_row_h)

        stamp_x = 155.0
        stamp_y = 266.5
        stamp_w = 48.5
        stamp_h = 24.5

        if 'SIG_PATH' in globals() and SIG_PATH and os.path.exists(SIG_PATH):
            try:
                self.image(SIG_PATH, 166.0, footer_top + 2.0, 22.0, 10.5)
            except Exception:
                pass

        bold_stamp_img = get_bold_black_transparent_stamp()
        if bold_stamp_img and os.path.exists(bold_stamp_img):
            try:
                self.image(bold_stamp_img, stamp_x, stamp_y, stamp_w, stamp_h)
            except Exception:
                pass
        else:
            self.set_draw_color(0, 0, 0)
            self.set_line_width(1.1)
            self.rect(stamp_x, stamp_y, stamp_w, stamp_h)
            self.set_line_width(0.5)
            self.rect(stamp_x + 1.2, stamp_y + 1.2, stamp_w - 2.4, stamp_h - 2.4)
            self.set_text_color(0, 0, 0)
            self.set_font('Arial', 'B', self._sz(7.5))
            self.set_xy(stamp_x + 1.5, stamp_y + 4.5)
            self.cell(stamp_w - 3.0, 4.0, "PRINCIPAL'S OFFICE", 0, 0, 'C')
            self.set_font('Arial', 'B', self._sz(6.0))
            self.set_xy(stamp_x + 1.5, stamp_y + 10.0)
            self.cell(stamp_w - 3.0, 3.5, "RUBY SPRINGFIELD COLLEGE", 0, 0, 'C')
            self.set_xy(stamp_x + 1.5, stamp_y + 15.0)
            self.cell(stamp_w - 3.0, 3.5, "OFFICIAL STAMP", 0, 0, 'C')
            self._set_thin()

        self._set_med()
        self.line(5, footer_top + 4 * f_row_h, 205, footer_top + 4 * f_row_h)
        self._draw_outer_frame()

    def draw_test_table(self, test_results):
        self._set_thin()
        top_y = self.get_y()
        col_w = [60.0, 22.8, 22.8, 22.8, 22.8, 28.6]
        headers = ['SUBJECT', '1st CA', '2nd CA', '3rd CA', '4th CA', 'CA Tot']
        hdr_h = 6.8
        row_h = 5.4

        curr_x = 10.0
        self.set_font('Arial', 'B', self._sz(5.5))
        self.set_text_color(0, 0, 0)
        self.set_fill_color(242, 244, 248)
        for i, h in enumerate(headers):
            self.rect(curr_x, top_y, col_w[i], hdr_h, 'DF')
            self.set_xy(curr_x, top_y + 1.0)
            self.cell(col_w[i], hdr_h - 2.0, h, 0, 0, 'C')
            curr_x += col_w[i]

        r_idx = 0
        for sub, scores in (test_results or {}).items():
            ry = top_y + hdr_h + r_idx * row_h
            if ry + row_h > 258:
                break
            vals = [
                f" {self._safe_txt(sub)}",
                str(scores.get('CA1', 0)).split('.')[0],
                str(scores.get('CA2', 0)).split('.')[0],
                str(scores.get('CA3', 0)).split('.')[0],
                str(scores.get('CA4', 0)).split('.')[0],
                str(scores.get('Total_CA', 0)).split('.')[0],
            ]
            cx = 10.0
            for c_i, v_str in enumerate(vals):
                self.rect(cx, ry, col_w[c_i], row_h)
                self.set_xy(cx, ry + 0.8)
                self.set_font('Arial', 'B' if c_i in [0, 5] else '', self._sz(5.5))
                self.cell(col_w[c_i], row_h - 1.6, v_str, 0, 0, 'L' if c_i == 0 else 'C')
                cx += col_w[c_i]
            r_idx += 1

        for extra_i in range(r_idx, 24):
            ry = top_y + hdr_h + extra_i * row_h
            if ry + row_h > 260:
                break
            cx = 10.0
            for cw in col_w:
                self.rect(cx, ry, cw, row_h)
                cx += cw

        end_y = min(264.0, top_y + hdr_h + 24 * row_h)
        self._set_med()
        self.line(5, end_y, 205, end_y)
        self._set_thin()
        self.set_y(end_y + 1.0)
        self.draw_footer_sections({}, {}, {}, {'avg': 0}, self._curr_class, self._curr_term)


#--- SIDEBAR ---#
with st.sidebar:
    if os.path.exists(LOGO_PATH):
        logo_base64 = get_base64_of_bin_file(LOGO_PATH)
        st.markdown(f'<div class="logo-container"><img src="data:image/jpeg;base64,{logo_base64}" class="school-logo-border"></div>', unsafe_allow_html=True)
    st.markdown("<h3 style='text-align:center; color:#fbbf24;'>🔐 ACCESS PORTAL</h3>", unsafe_allow_html=True)
    user_role = st.selectbox("Select Access Type", ["Student Portal", "Staff Portal (Shutdown)"])
    page = st.radio("Navigation", ["📊 Dashboard", "🎓 Result Portal"] if user_role == "Student Portal" else ["🛠️ Staff Management"])

login_btn = False

# --- STUDENT LOGIN & PORTAL ---
if page == "🎓 Result Portal":
    st.sidebar.markdown("---")
    st.sidebar.subheader("🎓 Student Login")

    portal_type = st.sidebar.radio(
        "Select Portal Type",
        ["📊 Full Term Results", "📝 Test Results (C.A)"],
        index=0
    )

    adm_no = st.sidebar.text_input("Admission Number").strip()
    
    if adm_no == "SUMI":
        st.balloons()
        st.title("MUM's Portal")
        st.success("Access Granted for Shutdown & Babe") 
        st.write("**Dedication:** I dedicate the project to my beloved Chikito👸 once.")
        st.info("Who Am I!?, Adam.")
        st.stop()

    pwd = st.sidebar.text_input("Access Key", type="password").strip()
    selected_class = st.sidebar.selectbox("Class", get_available_classes())
    
    btn_label = "Generate Full Report" if portal_type == "📊 Full Term Results" else "View Test Scores"
    login_btn = st.sidebar.button(btn_label)

    @st.dialog("📥 Report Ready")
    def show_download_popup(pdf_bytes, filename):
        st.success("Your PDF has been generated successfully!")
        st.download_button(
            label="Click here to Download PDF", 
            data=pdf_bytes, 
            file_name=filename, 
            mime="application/pdf",
            use_container_width=True,
            key="pdf_download_final"
        )
        if st.button("Close"):
            st.rerun()

    if login_btn:
        locked, rem_s = is_locked_out("student_login")
        if locked:
            st.sidebar.error(f"⏳ Too many failed attempts. Try again in {rem_s}s.")
            st.stop()

        file_path = f"Report {selected_class}.xlsx"
        if os.path.exists(file_path):
            try:
                with liquid_spinner("Authenticating & loading report...", selected_class):
                    data_sheets = load_workbook_sheets_fast(file_path)
                    if 'Data' in data_sheets:
                        df_data_raw = data_sheets['Data']
                        student_name_map = build_student_name_map(df_data_raw)
                        df_data = df_data_raw.copy()
                        df_data.columns = [str(c).strip() for c in df_data.iloc[0]]
                        df_data = df_data[1:]
                        
                        adm_clean, pwd_clean = normalize_adm_id(adm_no), str(pwd).strip()
                        cols = df_data.columns.tolist()
                        adm_col = next((c for c in cols if "admission" in c.lower()), "Admission_No")
                        pwd_col = next((c for c in cols if "pass" in c.lower() or "key" in c.lower()), "Password")
                        name_col = next((c for c in cols if "name" in c.lower() and "parent" not in c.lower()), "Name")

                        user = df_data[(df_data[adm_col].apply(normalize_adm_id) == adm_clean) & 
                                       (df_data[pwd_col].astype(str).str.strip() == pwd_clean)]

                        if not user.empty:
                            reset_attempts("student_login")
                            student = user.iloc[0]
                            student_name = resolve_student_name(adm_clean, student.to_dict(), student.get(name_col, 'Student'), student_name_map)
                            term = str(student.get('Term', student.get('TERM', 'N/A'))).strip()

                            def find_s(key):
                                for s in data_sheets.keys():
                                    if key.lower() in s.lower(): return s
                                return None

                            def clean_score(val):
                                try:
                                    if pd.isna(val) or str(val).strip() in ["-", "None", ""]: return 0.0
                                    return float(val)
                                except: return 0.0

                            sc_n = find_s('Scoresheet')
                            
                            if portal_type == "📝 Test Results (C.A)":
                                st.title(f"📝 Test Records: {student_name}")
                                test_results = {}
                                if sc_n:
                                    df_sc = data_sheets[sc_n]
                                    header_mask = df_sc.apply(lambda row: row.astype(str).str.contains('Total', case=False).any(), axis=1)
                                    header_idx = df_sc[header_mask].index[0] if any(header_mask) else 1
                                    r1, header_row = df_sc.iloc[header_idx-1], df_sc.iloc[header_idx]
                                    s_row = df_sc[df_sc.iloc[:,0].apply(normalize_adm_id) == adm_clean]
                                    
                                    if not s_row.empty:
                                        s_vals = s_row.iloc[0]
                                        for i, col_val in enumerate(header_row):
                                            if str(col_val).strip().lower() == 'total':
                                                sub = "Unknown"
                                                for j in range(i, -1, -1):
                                                    val = str(r1.iloc[j]).strip()
                                                    if val.lower() != 'nan' and val != '': sub = val; break
                                                try:
                                                    test_results[sub] = {
                                                        "CA1": clean_score(s_vals.iloc[i-6]),
                                                        "CA2": clean_score(s_vals.iloc[i-5]),
                                                        "CA3": clean_score(s_vals.iloc[i-4]),
                                                        "CA4": clean_score(s_vals.iloc[i-3]),
                                                        "Total_CA": clean_score(s_vals.iloc[i-2])
                                                    }
                                                except: continue
                                
                                is_ss_class = "SS" in str(selected_class).upper() and "JSS" not in str(selected_class).upper()
                                if is_ss_class:
                                    test_results = {k: v for k, v in test_results.items() if v['Total_CA'] > 0 or len(test_results) <= 11}

                                st.table(pd.DataFrame(test_results).T)
                                pdf = ResultPDF()
                                pdf.is_test = True 
                                pdf.add_page()
                                pdf.student_info_box(student_name, adm_clean, selected_class, term, {'avg': 0})
                                pdf.draw_test_table(test_results)
                                pdf_bytes = pdf.output(dest='S').encode('latin-1', errors='replace')
                                show_download_popup(pdf_bytes, f"Test_{student_name.replace(' ', '_')}.pdf")

                            else:
                                bs_n, beh_n, sk_n, com_n = find_s('Bsheet'), find_s('Behaviour'), find_s('Skill'), find_s('Comment')
                                pos_val = "N/A"
                                subject_pos_map = {}
                                df_sc_ref = data_sheets[sc_n] if sc_n else None
                                header_idx_ref = 1
                                if df_sc_ref is not None and not df_sc_ref.empty:
                                    h_mask = df_sc_ref.apply(lambda row: row.astype(str).str.contains('Total', case=False).any(), axis=1)
                                    header_idx_ref = df_sc_ref[h_mask].index[0] if any(h_mask) else 1

                                if bs_n:
                                    df_bs = data_sheets[bs_n].copy()
                                    subject_pos_map = extract_subject_positions_from_bsheet(df_bs, adm_clean, df_sc_ref, header_idx_ref)
                                    df_bs.columns = [str(c).strip() for c in df_bs.iloc[0]]
                                    match = df_bs[df_bs.iloc[:, 0].apply(normalize_adm_id) == adm_clean]
                                    if not match.empty: 
                                        pos_val = str(match.iloc[0].get('Position', 'N/A')).strip()
                                elif df_sc_ref is not None and not df_sc_ref.empty:
                                    subject_pos_map = extract_subject_positions_from_bsheet(None, adm_clean, df_sc_ref, header_idx_ref)

                                processed_results, total_sum = {}, 0
                                total_class_subjects = 0
                                
                                if sc_n:
                                    df_sc = data_sheets[sc_n]
                                    header_mask = df_sc.apply(lambda row: row.astype(str).str.contains('Total', case=False).any(), axis=1)
                                    header_idx = df_sc[header_mask].index[0] if any(header_mask) else 1
                                    r1, header_row = df_sc.iloc[header_idx-1], df_sc.iloc[header_idx]
                                    s_row = df_sc[df_sc.iloc[:,0].apply(normalize_adm_id) == adm_clean]
                                    total_class_subjects = sum(1 for col_val in header_row if str(col_val).strip().lower() == 'total')

                                    if not s_row.empty:
                                        s_vals = s_row.iloc[0]
                                        for i, col_val in enumerate(header_row):
                                            if str(col_val).strip().lower() == 'total':
                                                sub = "Unknown"
                                                for j in range(i, -1, -1):
                                                    val = str(r1.iloc[j]).strip()
                                                    if val.lower() != 'nan' and val != '': sub = val; break
                                                t1_v = clean_score(s_vals.iloc[i-6]) if i >= 6 else 0.0
                                                t2_v = clean_score(s_vals.iloc[i-5]) if i >= 5 else 0.0
                                                t3_v = clean_score(s_vals.iloc[i-4]) if i >= 4 else 0.0
                                                t4_v = clean_score(s_vals.iloc[i-3]) if i >= 3 else 0.0
                                                ca, ex, tot = clean_score(s_vals.iloc[i-2]), clean_score(s_vals.iloc[i-1]), clean_score(s_vals.iloc[i])
                                                sub_pos = subject_pos_map.get(" ".join(str(sub).split()).strip().lower(), "")
                                                processed_results[sub] = {
                                                    "T1": t1_v, "T2": t2_v, "T3": t3_v, "T4": t4_v,
                                                    "CA": ca, "Exam": ex, "Total": tot, "Pos": sub_pos
                                                }
                                                total_sum += tot

                                active_subs = [v for k, v in processed_results.items() if v['Total'] > 0]
                                active_subs_count = len(active_subs) if len(active_subs) > 0 else len(processed_results)
                                subs_passed_count = sum(1 for v in active_subs if v['Total'] >= 40)
                                extra_tutoring_subs = [k for k, v in processed_results.items() if v['Total'] > 0 and v['Total'] < 50]

                                max_possible = calculate_max_possible_score(selected_class, active_subs_count)

                                def get_row(sn):
                                    if not sn: return {}
                                    df_r = data_sheets[sn].copy()
                                    df_r.columns = [str(c).strip() for c in df_r.iloc[0]]
                                    m = df_r[df_r.iloc[:,0].apply(normalize_adm_id) == adm_clean]
                                    return m.iloc[0].to_dict() if not m.empty else {}

                                beh, sk, comm = get_row(beh_n), get_row(sk_n), get_row(com_n)
                                
                                s_age = student.get('Age', student.get('AGE', 'N/A'))
                                s_state = student.get('State_of_Origin', student.get('State of Origin', student.get('State', student.get('Origin', 'N/A'))))
                                s_lga = student.get('LGA', student.get('L.G.A', 'N/A'))
                                next_term_date = student.get('Next_Term_Begins', student.get('Next Term Begins', student.get('Next Term', '7TH SEPTEMBER, 2026')))

                                summary = {
                                    'obtained': total_sum, 
                                    'avg': round(total_sum/max(1, active_subs_count), 2), 
                                    'pos': pos_val, 
                                    'max_possible': max_possible,
                                    'age': s_age,
                                    'state': s_state,
                                    'lga': s_lga,
                                    'subs_offered': active_subs_count,
                                    'subs_reg': active_subs_count,
                                    'subs_passed': subs_passed_count,
                                    'extra_tutoring': extra_tutoring_subs,
                                    'next_term_begins': next_term_date,
                                    'subject_positions': subject_pos_map
                                }
                                
                                st.title(f"👋 Welcome, {student_name}")
                                st.table(pd.DataFrame(processed_results).T)

                                pdf = ResultPDF()
                                pdf.add_page()
                                pdf.student_info_box(student_name, adm_clean, selected_class, term, summary)
                                pdf.draw_scores_table(processed_results, selected_class, summary)
                                pdf.draw_footer_sections(beh, sk, comm, summary, selected_class, term)
                                
                                pdf_bytes = pdf.output(dest='S').encode('latin-1', errors='replace')
                                show_download_popup(pdf_bytes, f"{student_name.replace(' ', '_')}_Result.pdf")
                        else:
                            record_failed_attempt("student_login")
                            log_activity("Student", "Failed Login", f"ADM={adm_clean} Class={selected_class}")
                            st.sidebar.error("❌ Invalid Login Credentials")
                    else:
                        st.error("❌ 'Data' sheet not found in the file.")
            except Exception as e:
                st.error(f"System Error: {e}")
        else:
            st.error(f"❌ Record for {selected_class} not found.")

# --- STAFF MANAGEMENT LOGIC (SPLIT INTO TWO SEPARATE PANELS) ---
elif page == "🛠️ Staff Management":
    import io  
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    st.title("🛠️ Staff Administrative Console")
    
    st.sidebar.markdown("### 🔐 Admin Access")
    master_auth = st.sidebar.text_input("Enter Master Authentication Key", type="password")
    
    if not master_auth:
        st.info("👋 Welcome. Please enter the Master Key in the sidebar to access the console.")
        st.stop() 

    locked, rem_s = is_locked_out("staff_login")
    if locked:
        st.error(f"⏳ Too many failed attempts. Staff login locked for {rem_s}s.")
        st.stop()

    if secure_compare(master_auth, SECRET_EXPORT_KEY):
        reset_attempts("staff_login")
        log_activity("Admin", "Secret Export Access", "Secret export key unlocked live database download panel")
        st.success("🔓 Secret Database Export Key Authenticated.")
        st.markdown("### 🗄️ Secret Live Databases Export Panel")
        st.info("Download all live class report databases (`Report *.xlsx`) currently in the system.")

        with liquid_spinner("Packaging live databases...", "Building ZIP archive"):
            zip_data, available_reports = build_all_reports_zip()
        if available_reports:
            st.download_button(
                label=f"📦 DOWNLOAD ALL LIVE DATABASES ({len(available_reports)} Files - ZIP)",
                data=zip_data,
                file_name=f"All_Live_Databases_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip",
                mime="application/zip",
                use_container_width=True
            )
            st.markdown("#### Individual Report Files in 📂 Live Databases:")
            for idx, rep_file in enumerate(available_reports):
                with open(rep_file, "rb") as rf:
                    st.download_button(
                        label=f"📥 Download {rep_file}",
                        data=rf.read(),
                        file_name=os.path.basename(rep_file),
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        key=f"secret_dl_{idx}_{rep_file}",
                        use_container_width=True
                    )
        else:
            st.warning("No `Report *.xlsx` files found in 📂 Live Databases.")
        st.stop()

    if not secure_compare(master_auth, STAFF_MASTER_KEY):
        record_failed_attempt("staff_login")
        log_activity("Unauthorized", "Login Attempt", "Failed Master Key entry")
        st.error("❌ Invalid Master Authentication Key. Access Denied.")
        st.stop() 

    reset_attempts("staff_login")
    if 'logged_in' not in st.session_state:
        log_activity("Admin", "Login", "Shutdown accessed the Staff Console")
        st.session_state['logged_in'] = True

    st.sidebar.markdown("---")
    st.sidebar.subheader("🏢 Select Admin Section")
    admin_section = st.sidebar.radio("Choose Section", ["📝 Exam Office Panel", "📢 Content Editing Panel"])

    # -------------------------------------------------------------
    # SECTION A: EXAM OFFICE PANEL
    # -------------------------------------------------------------
    if admin_section == "📝 Exam Office Panel":
        exam_passkey = st.sidebar.text_input("Enter Exam Office Passkey", type="password")
        if not exam_passkey:
            st.warning("🔒 Please enter the Exam Office Passkey in the sidebar to unlock academic controls.")
            st.stop()
            
        if not secure_compare(exam_passkey, EXAM_OFFICE_KEY):
            record_failed_attempt("exam_office")
            st.error("❌ Invalid Exam Office Passkey. Access Denied.")
            st.stop()

        reset_attempts("exam_office")
        st.success("✅ Exam Office Credentials Authenticated. Welcome.")

        tab_up, tab_db, tab_analytics, tab_bulk = st.tabs([
            "📤 Upload/Update", "📂 Database & Logs", "📈 Class Insights", "📦 Bulk & Notifications"
        ])

        # --- 1. UPLOAD TAB ---
        with tab_up:
            st.subheader("📤 Results Management")
            st.info("Upload class results here. Format: 'Report ClassName.xlsx' (e.g. Report SS 1A.xlsx)")
            target_class = st.text_input("Target Class Name (e.g., JSS 1A, SS 1A, SS 2B)", key="upload_target")
            new_file = st.file_uploader("Select Excel Spreadsheet", type=['xlsx'])
            
            if st.button("Deploy to System") and new_file and target_class:
                safe_class = safe_filename_part(target_class)
                save_filename = f"Report {safe_class}.xlsx"
                file_bytes = new_file.getvalue()
                try:
                    with pd.ExcelFile(BytesIO(file_bytes), engine="openpyxl") as xl:
                        sheet_names = [s.lower() for s in xl.sheet_names]
                        if not any("data" in s for s in sheet_names) or not any("scoresheet" in s for s in sheet_names):
                            st.error("❌ Missing required 'Data' or 'Scoresheet' tab.")
                            st.stop()
                except Exception as e:
                    st.error(f"❌ Invalid or corrupted Excel XML in {new_file.name}: {e}")
                    st.stop()
                with open(save_filename, "wb") as f:
                    f.write(file_bytes)
                
                with liquid_spinner(f"Syncing {save_filename} with GitHub...", "Uploading workbook"):
                    status = upload_notice_to_github(file_bytes, save_filename)
                
                if status in [200, 201]:
                    st.balloons()
                    st.success(f"✅ {save_filename} is now live!")
                else:
                    st.warning(f"⚠️ Sync Error: {status}")

        # --- 2. DATABASE TAB ---
        with tab_db:
            col_db, col_log = st.columns(2)
            
            with col_db:
                st.subheader("📂 Live Databases")
                live_files = glob.glob("Report *.xlsx")
                
                if not live_files:
                    st.info("No active databases found.")
                
                for file in live_files:
                    db_col1, db_col2 = st.columns([3, 1])
                    with db_col1:
                        st.code(file)
                    with db_col2:
                        if st.button(f"🗑️ Delete", key=f"del_{file}", use_container_width=True):
                            try:
                                os.remove(file)
                                st.toast(f"🔥 {file} removed successfully!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error: {e}")

            with col_log:
                st.subheader("🕵️ Security Audit")
                log_file = "system_audit.log"
                
                if os.path.exists(log_file):
                    with open(log_file, "r") as f:
                        logs = f.readlines()
                    
                    st.text_area("Recent Activity", "".join(logs[-15:]), height=200)
                    
                    if st.button("🧨 Clear Audit Log", use_container_width=True):
                        with open(log_file, "w") as f:
                            f.write(f"[{datetime.now()}] LOG CLEARED BY ADMIN\n")
                        st.success("Audit log wiped clean.")
                        st.rerun()
                else:
                    st.info("No audit log found.")

        # --- 3. ANALYTICS TAB ---
        with tab_analytics:
            st.subheader("📈 Professional Performance Analytics")
            
            analysis_target = st.selectbox("Select Database for Analysis", glob.glob("Report *.xlsx"), key="analysis_selector")
            
            if analysis_target and os.path.exists(analysis_target):
                with liquid_spinner("Loading analytics workbook...", analysis_target):
                    xl = pd.ExcelFile(analysis_target)
                    sc_sheet = next((s for s in xl.sheet_names if 'scoresheet' in s.lower()), None)
                
                if sc_sheet:
                    df_analysis = xl.parse(sc_sheet, header=None)
                    header_mask = df_analysis.apply(lambda row: row.astype(str).str.contains('Total', case=False).any(), axis=1)
                    header_idx = df_analysis[header_mask].index[0] if any(header_mask) else 1
                    
                    subject_labels = df_analysis.iloc[header_idx - 1]
                    data_rows = df_analysis.iloc[header_idx + 1:]
                    
                    col1, col2, col3 = st.columns(3)
                    total_students = len(data_rows.iloc[:, 0].dropna())
                    
                    all_totals = []
                    for i, label in enumerate(df_analysis.iloc[header_idx]):
                        if str(label).strip().lower() == 'total':
                            all_totals.extend(pd.to_numeric(data_rows.iloc[:, i], errors='coerce').dropna().tolist())
                    
                    class_avg = round(sum(all_totals)/len(all_totals), 2) if all_totals else 0
                    
                    with col1:
                        st.metric("Total Enrollment", f"{total_students} Students", border=True)
                    with col2:
                        st.metric("Class Mean Score", f"{class_avg}%", delta=f"{round(class_avg - 50, 1)}% vs Pass", border=True)
                    with col3:
                        st.metric("Current Term", "3RD TERM", border=True)

                    st.divider()

                    chart_col, list_col = st.columns([2, 1])
                    
                    with chart_col:
                        st.markdown("#### 📊 Grade Distribution")
                        grades = {"A (75+)": 0, "B (65-74)": 0, "C (50-64)": 0, "P (40-49)": 0, "F (<40)": 0}
                        for score in all_totals:
                            if score >= 75: grades["A (75+)"] += 1
                            elif score >= 65: grades["B (65-74)"] += 1
                            elif score >= 50: grades["C (50-64)"] += 1
                            elif score >= 40: grades["P (40-49)"] += 1
                            else: grades["F (<40)"] += 1
                        
                        st.bar_chart(pd.Series(grades), color="#1E3A8A")

                    with list_col:
                        st.markdown("#### 🏆 Subject Ranking")
                        subject_performance = {}
                        for i, label in enumerate(df_analysis.iloc[header_idx]):
                            if str(label).strip().lower() == 'total':
                                sub_name = str(subject_labels.iloc[i-1]).strip()
                                if sub_name == 'nan' or sub_name == '': 
                                    sub_name = str(subject_labels.iloc[i]).strip()
                                
                                sub_scores = pd.to_numeric(data_rows.iloc[:, i], errors='coerce').dropna()
                                if not sub_scores.empty:
                                    subject_performance[sub_name] = round(sub_scores.mean(), 1)
                        
                        perf_df = pd.DataFrame(list(subject_performance.items()), columns=['Subject', 'Avg %'])
                        st.dataframe(perf_df.sort_values(by='Avg %', ascending=False), hide_index=True, use_container_width=True)

                    st.divider()
                    
                    st.markdown("#### 🔍 Quick Student Insight")
                    search_name = st.text_input("Enter Student Name to see Trend")
                    if search_name:
                        student_match = data_rows[data_rows.iloc[:, 1].astype(str).str.contains(search_name, case=False)]
                        if not student_match.empty:
                            st.success(f"Student Found: {student_match.iloc[0, 1]}")
                        else:
                            st.warning("No student matches that name.")
                else:
                    st.error("No Scoresheet detected in this file.")
            else:
                st.info("Please select a database file from the dropdown above to begin analysis.")

        # --- 4. BULK GENERATOR & NOTIFICATIONS ---
        with tab_bulk:
            st.subheader("📦 Bulk Action Suite")
            bulk_class = st.selectbox("Select Class for Mass Action", get_available_classes(), key="bulk_action_selector")
            col_pdf, col_notif = st.columns(2)

            with col_pdf:
                st.markdown("#### 📄 Document Export")
                
                if st.button("🚀 GENERATE & PACKAGE ALL PDFs", use_container_width=True):
                    target_file = f"Report {bulk_class}.xlsx"
                    
                    if os.path.exists(target_file):
                        with liquid_spinner(f"Loading {bulk_class} sheets...", "Pre-indexing student records"):
                            data_sheets = load_workbook_sheets_fast(target_file)
                        
                        def find_s(key):
                            return next((s for s in data_sheets.keys() if key.lower() in s.lower()), None)

                        sc_n = find_s('Scoresheet')
                        bs_n = find_s('Bsheet')
                        data_n = find_s('Data')
                        if not sc_n:
                            st.error("❌ 'Scoresheet' not found.")
                        else:
                            df_sc_raw = data_sheets[sc_n]
                            df_bs_raw = data_sheets[bs_n] if bs_n else None
                            student_name_map = build_student_name_map(data_sheets[data_n]) if data_n else {}

                            bsheet_lookup = build_meta_lookup(data_sheets[bs_n]) if bs_n else {}
                            data_lookup = build_meta_lookup(data_sheets[data_n]) if data_n else {}
                            beh_lookup = build_meta_lookup(data_sheets[find_s('Behaviour')]) if find_s('Behaviour') else {}
                            sk_lookup = build_meta_lookup(data_sheets[find_s('Skill')]) if find_s('Skill') else {}
                            com_lookup = build_meta_lookup(data_sheets[find_s('Comment')]) if find_s('Comment') else {}

                            get_bold_black_transparent_stamp()

                            header_mask = df_sc_raw.apply(lambda row: row.astype(str).str.contains('Total', case=False).any(), axis=1)
                            header_idx = df_sc_raw[header_mask].index[0] if any(header_mask) else 1

                            sc_rows_by_adm = {}
                            adm_list = []
                            for _, r_sc in df_sc_raw.iloc[header_idx + 1:].iterrows():
                                norm_a = normalize_adm_id(r_sc.iloc[0])
                                if norm_a:
                                    if norm_a not in sc_rows_by_adm:
                                        sc_rows_by_adm[norm_a] = r_sc
                                        adm_list.append(norm_a)
                            if not adm_list and student_name_map:
                                adm_list = list(student_name_map.keys())

                            status_window = st.empty() 
                            progress_bar = st.progress(0)
                            button_placeholder = st.empty() 
                            
                            zip_buffer = BytesIO()
                            with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_STORED) as zf:
                                subject_row = df_sc_raw.iloc[header_idx - 1]
                                label_row = df_sc_raw.iloc[header_idx] 
                                total_cols_meta = [
                                    (i, next((str(subject_row.iloc[j]).strip() for j in range(i, -1, -1) if str(subject_row.iloc[j]).strip().lower() != 'nan' and str(subject_row.iloc[j]).strip() != ''), "Unknown"))
                                    for i, label in enumerate(label_row) if str(label).strip().lower() == 'total'
                                ]

                                for index, adm_clean in enumerate(adm_list):
                                    try:
                                        student_vals = sc_rows_by_adm.get(adm_clean)
                                        has_sc_row = student_vals is not None
                                        bsheet_data = bsheet_lookup.get(adm_clean, {})
                                        data_tab_info = data_lookup.get(adm_clean, {})
                                        sc_fallback_name = student_vals.iloc[1] if (has_sc_row and len(student_vals) > 1) else ""
                                        student_name = resolve_student_name(adm_clean, data_tab_info, sc_fallback_name, student_name_map)

                                        if index % 4 == 0 or index == len(adm_list) - 1:
                                            status_window.markdown(
                                                render_liquid_loader_html(
                                                    f"Generating PDFs ({index + 1}/{len(adm_list)})",
                                                    f"Current: <b>{student_name}</b>"
                                                ),
                                                unsafe_allow_html=True,
                                            )

                                        pdf = ResultPDF()
                                        pdf.set_margins(left=5, top=4, right=5)
                                        pdf.set_auto_page_break(auto=False, margin=4)
                                        pdf.add_page()

                                        subject_pos_map = extract_subject_positions_from_bsheet(df_bs_raw, adm_clean, df_sc_raw, header_idx)

                                        processed_results = {}
                                        total_marks = 0
                                        if has_sc_row:
                                            for i, subject_name in total_cols_meta:
                                                try:
                                                    t1_v = float(student_vals.iloc[i-6]) if i >= 6 and pd.notna(student_vals.iloc[i-6]) else 0
                                                    t2_v = float(student_vals.iloc[i-5]) if i >= 5 and pd.notna(student_vals.iloc[i-5]) else 0
                                                    t3_v = float(student_vals.iloc[i-4]) if i >= 4 and pd.notna(student_vals.iloc[i-4]) else 0
                                                    t4_v = float(student_vals.iloc[i-3]) if i >= 3 and pd.notna(student_vals.iloc[i-3]) else 0
                                                    ca = float(student_vals.iloc[i-2]) if pd.notna(student_vals.iloc[i-2]) else 0
                                                    ex = float(student_vals.iloc[i-1]) if pd.notna(student_vals.iloc[i-1]) else 0
                                                    tot = float(student_vals.iloc[i]) if pd.notna(student_vals.iloc[i]) else 0
                                                    if subject_name != "Unknown":
                                                        sub_pos = subject_pos_map.get(" ".join(str(subject_name).split()).strip().lower(), "")
                                                        processed_results[subject_name] = {
                                                            "T1": t1_v, "T2": t2_v, "T3": t3_v, "T4": t4_v,
                                                            "CA": ca, "Exam": ex, "Total": tot, "Pos": sub_pos
                                                        }
                                                        total_marks += tot
                                                except: continue

                                        active_subs = [v for k, v in processed_results.items() if v['Total'] > 0]
                                        active_subs_count = len(active_subs) if len(active_subs) > 0 else len(processed_results)
                                        subs_passed_count = sum(1 for v in active_subs if v['Total'] >= 40)
                                        extra_tutoring_subs = [k for k, v in processed_results.items() if v['Total'] > 0 and v['Total'] < 50]

                                        max_possible = calculate_max_possible_score(bulk_class, active_subs_count)
                                        pos_val = str(bsheet_data.get('Position', 'N/A')).strip()
                                        student_class = bsheet_data.get('Class', bulk_class)
                                        current_term = str(data_tab_info.get('Term', data_tab_info.get('TERM', 'N/A'))).strip()
                                        raw_avg = bsheet_data.get('Average', (total_marks/max(1, active_subs_count)))
                                        avg_val = round(float(raw_avg), 2)

                                        s_age = data_tab_info.get('Age', data_tab_info.get('AGE', 'N/A'))
                                        s_state = data_tab_info.get('State_of_Origin', data_tab_info.get('State of Origin', data_tab_info.get('State', data_tab_info.get('Origin', 'N/A'))))
                                        s_lga = data_tab_info.get('LGA', data_tab_info.get('L.G.A', 'N/A'))
                                        next_term_date = data_tab_info.get('Next_Term_Begins', data_tab_info.get('Next Term Begins', data_tab_info.get('Next Term', '7TH SEPTEMBER, 2026')))

                                        summary = {
                                            'obtained': total_marks, 
                                            'avg': avg_val, 
                                            'pos': pos_val, 
                                            'max_possible': max_possible,
                                            'age': s_age,
                                            'state': s_state,
                                            'lga': s_lga,
                                            'subs_offered': active_subs_count,
                                            'subs_reg': active_subs_count,
                                            'subs_passed': subs_passed_count,
                                            'extra_tutoring': extra_tutoring_subs,
                                            'next_term_begins': next_term_date,
                                            'subject_positions': subject_pos_map
                                        }
                                        
                                        pdf.student_info_box(student_name, adm_clean, student_class, current_term, summary)
                                        pdf.draw_scores_table(processed_results, student_class, summary)
                                        pdf.draw_footer_sections(
                                            beh_lookup.get(adm_clean, {}),
                                            sk_lookup.get(adm_clean, {}),
                                            com_lookup.get(adm_clean, {}),
                                            summary, student_class, current_term
                                        )
                                        
                                        pdf_bytes = pdf.output(dest='S').encode('latin-1', errors='replace')
                                        safe_name = "_".join(student_name.split())
                                        zf.writestr(f"{safe_name}.pdf", pdf_bytes)

                                    except Exception as e:
                                        st.error(f"Error for {adm_clean}: {e}")

                                    progress_bar.progress((index + 1) / max(1, len(adm_list)))

                            status_window.success(f"✅ READY! All {len(adm_list)} reports formatted.")
                            st.balloons()
                            
                            button_placeholder.download_button(
                                label="📥 DOWNLOAD ZIP PACKAGE NOW",
                                data=zip_buffer.getvalue(),
                                file_name=f"Reports_{bulk_class}.zip",
                                mime="application/zip",
                                use_container_width=True
                            )
                    else:
                        st.error(f"❌ File {target_file} not found.")

            with col_notif:
                st.markdown("#### 🔔 Parent Notifications")
                
                st.markdown("##### 🧪 EMAIL TEST STATION")
                test_email = st.text_input("Test Email Address", placeholder="yourname@gmail.com", key="test_email_input")
                
                test_col1, test_col2 = st.columns(2)
                with test_col1:
                    if st.button("🧪 Send Test Email (Text Only)"):
                        if not test_email or "@" not in test_email:
                            st.error("❌ Enter valid email!")
                        else:
                            with liquid_spinner("Sending test email...", test_email):
                                success = send_email_notification(test_email, "Test Student", bulk_class, "RSC-TEST-001", "1234")
                            if success: st.success("✅ Text Email Sent!")
                            else: st.error("❌ Email Failed.")

                with test_col2:
                    if st.button("📄 SEND SAMPLE RESULT PDF TO MY MAIL"):
                        if not test_email or "@" not in test_email:
                            st.error("❌ Enter valid email!")
                        else:
                            f_path = f"Report {bulk_class}.xlsx"
                            if os.path.exists(f_path):
                                with liquid_spinner("Generating sample PDF & emailing...", test_email):
                                    try:
                                        data_sheets = load_workbook_sheets_fast(f_path)
                                        def find_s(key):
                                            return next((s for s in data_sheets.keys() if key.lower() in s.lower()), None)

                                        sc_n = find_s('Scoresheet')
                                        bs_n = find_s('Bsheet')
                                        data_sheet_name = find_s('Data')

                                        if sc_n and data_sheet_name:
                                            df_sc_raw = data_sheets[sc_n]
                                            df_bs_raw = data_sheets[bs_n] if bs_n else None
                                            student_name_map = build_student_name_map(data_sheets[data_sheet_name])
                                            bsheet_lookup = build_meta_lookup(data_sheets[bs_n]) if bs_n else {}
                                            data_lookup = build_meta_lookup(data_sheets[data_sheet_name])
                                            beh_lookup = build_meta_lookup(data_sheets[find_s('Behaviour')]) if find_s('Behaviour') else {}
                                            sk_lookup = build_meta_lookup(data_sheets[find_s('Skill')]) if find_s('Skill') else {}
                                            com_lookup = build_meta_lookup(data_sheets[find_s('Comment')]) if find_s('Comment') else {}

                                            header_mask = df_sc_raw.apply(lambda row: row.astype(str).str.contains('Total', case=False).any(), axis=1)
                                            header_idx = df_sc_raw[header_mask].index[0] if any(header_mask) else 1
                                            
                                            subject_row = df_sc_raw.iloc[header_idx - 1]
                                            label_row = df_sc_raw.iloc[header_idx] 

                                            sample_row_data = df_sc_raw.iloc[header_idx + 1]
                                            adm_clean = normalize_adm_id(sample_row_data.iloc[0])

                                            pdf = ResultPDF()
                                            pdf.set_margins(left=5, top=4, right=5)
                                            pdf.set_auto_page_break(auto=False, margin=4)
                                            pdf.add_page()

                                            subject_pos_map = extract_subject_positions_from_bsheet(df_bs_raw, adm_clean, df_sc_raw, header_idx)

                                            processed_results = {}
                                            total_marks = 0
                                            for i, label in enumerate(label_row):
                                                if str(label).strip().lower() == 'total':
                                                    subject_name = "Unknown"
                                                    for j in range(i, -1, -1):
                                                        val = str(subject_row.iloc[j]).strip()
                                                        if val.lower() != 'nan' and val != '':
                                                            subject_name = val
                                                            break
                                                    try:
                                                        t1_v = float(sample_row_data.iloc[i-6]) if i >= 6 and pd.notna(sample_row_data.iloc[i-6]) else 0
                                                        t2_v = float(sample_row_data.iloc[i-5]) if i >= 5 and pd.notna(sample_row_data.iloc[i-5]) else 0
                                                        t3_v = float(sample_row_data.iloc[i-4]) if i >= 4 and pd.notna(sample_row_data.iloc[i-4]) else 0
                                                        t4_v = float(sample_row_data.iloc[i-3]) if i >= 3 and pd.notna(sample_row_data.iloc[i-3]) else 0
                                                        ca = float(sample_row_data.iloc[i-2]) if pd.notna(sample_row_data.iloc[i-2]) else 0
                                                        ex = float(sample_row_data.iloc[i-1]) if pd.notna(sample_row_data.iloc[i-1]) else 0
                                                        tot = float(sample_row_data.iloc[i]) if pd.notna(sample_row_data.iloc[i]) else 0
                                                        if subject_name != "Unknown":
                                                            sub_pos = subject_pos_map.get(" ".join(str(subject_name).split()).strip().lower(), "")
                                                            processed_results[subject_name] = {
                                                                "T1": t1_v, "T2": t2_v, "T3": t3_v, "T4": t4_v,
                                                                "CA": ca, "Exam": ex, "Total": tot, "Pos": sub_pos
                                                            }
                                                            total_marks += tot
                                                    except: continue

                                            active_subs = [v for k, v in processed_results.items() if v['Total'] > 0]
                                            active_subs_count = len(active_subs) if len(active_subs) > 0 else len(processed_results)
                                            subs_passed_count = sum(1 for v in active_subs if v['Total'] >= 40)
                                            extra_tutoring_subs = [k for k, v in processed_results.items() if v['Total'] > 0 and v['Total'] < 50]

                                            max_possible = calculate_max_possible_score(bulk_class, active_subs_count)
                                            bsheet_data = bsheet_lookup.get(adm_clean, {})
                                            data_tab_info = data_lookup.get(adm_clean, {})
                                            sc_fb = sample_row_data.iloc[1] if len(sample_row_data) > 1 else ""
                                            student_name = resolve_student_name(adm_clean, data_tab_info, sc_fb, student_name_map)
                                            pos_val = str(bsheet_data.get('Position', '1st')).strip()
                                            student_class = bsheet_data.get('Class', bulk_class)
                                            sample_term = str(data_tab_info.get('Term', data_tab_info.get('TERM', 'N/A'))).strip()
                                            raw_avg = bsheet_data.get('Average', (total_marks/max(1, active_subs_count)))
                                            avg_val = round(float(raw_avg), 2)

                                            s_age = data_tab_info.get('Age', data_tab_info.get('AGE', '15'))
                                            s_state = data_tab_info.get('State_of_Origin', data_tab_info.get('State of Origin', data_tab_info.get('State', data_tab_info.get('Origin', 'Borno'))))
                                            s_lga = data_tab_info.get('LGA', data_tab_info.get('L.G.A', 'Maiduguri'))
                                            next_term_date = data_tab_info.get('Next_Term_Begins', data_tab_info.get('Next Term Begins', data_tab_info.get('Next Term', '7TH SEPTEMBER, 2026')))

                                            summary = {
                                                'obtained': total_marks, 
                                                'avg': avg_val, 
                                                'pos': pos_val, 
                                                'max_possible': max_possible,
                                                'age': s_age,
                                                'state': s_state,
                                                'lga': s_lga,
                                                'subs_offered': active_subs_count,
                                                'subs_reg': active_subs_count,
                                                'subs_passed': subs_passed_count,
                                                'extra_tutoring': extra_tutoring_subs,
                                                'next_term_begins': next_term_date,
                                                'subject_positions': subject_pos_map
                                            }
                                            
                                            pdf.student_info_box(student_name, adm_clean, student_class, sample_term, summary)
                                            pdf.draw_scores_table(processed_results, student_class, summary)
                                            pdf.draw_footer_sections(
                                                beh_lookup.get(adm_clean, {}),
                                                sk_lookup.get(adm_clean, {}),
                                                com_lookup.get(adm_clean, {}),
                                                summary, student_class, sample_term
                                            )
                                            
                                            pdf_bytes = pdf.output(dest='S').encode('latin-1', errors='replace')
                                            pdf_filename = f"{student_name.replace(' ', '_')}_Result.pdf"

                                            if send_email_with_pdf_attachment(test_email, student_name, student_class, adm_clean, "1234", pdf_bytes, pdf_filename):
                                                st.success(f"✅ Sample Result PDF sent to {test_email}!")
                                                st.balloons()
                                            else:
                                                st.error("❌ Failed to send email.")
                                        else:
                                            st.error("❌ Required sheets not found.")
                                    except Exception as e:
                                        st.error(f"❌ Error: {e}")
                            else:
                                st.error("❌ Report file not found.")

                st.markdown("---")
                if st.button("📢 BLAST NOTIFY ALL PARENTS (TEXT ONLY)"):
                    f_path = f"Report {bulk_class}.xlsx"
                    if os.path.exists(f_path):
                        with liquid_spinner(f"Reading {bulk_class} parent list...", "Preparing text blast"):
                            try:
                                xls = pd.ExcelFile(f_path)
                                target_sheet = next((s for s in xls.sheet_names if 'data' in s.lower()), None)
                                if target_sheet:
                                    df_bulk = pd.read_excel(f_path, sheet_name=target_sheet)
                                    df_bulk.columns = [str(c).strip() for c in df_bulk.columns]
                                    name_map_txt = build_student_name_map(xls.parse(target_sheet, header=None))
                                    
                                    st.info(f"🚀 Found {len(df_bulk)} parents. Starting text blast...")
                                    p_bar = st.progress(0)
                                    success_count = 0
                                    for i, row in df_bulk.iterrows():
                                        try:
                                            p_email = str(row.get('Email', '')).strip()
                                            p_reg = normalize_adm_id(row.get('Admission_No', ''))
                                            p_name = resolve_student_name(p_reg, row.to_dict(), row.get('Names', row.get('Name', 'Student')), name_map_txt)
                                            p_class = str(row.get('Class', row.get('Class ', bulk_class))).strip()
                                            p_pass = str(row.get('Password', '')).split('.')[0].strip()
                                            
                                            if "@" in p_email:
                                                if send_email_notification(p_email, p_name, p_class, p_reg, p_pass):
                                                    success_count += 1
                                        except: pass
                                        p_bar.progress((i + 1) / max(1, len(df_bulk)))
                                    st.success(f"🏁 Text blast complete! {success_count} emails sent.")
                                else: st.error("❌ Sheet 'Data' not found.")
                            except Exception as e: st.error(f"❌ Error during text blast: {e}")
                    else:
                        st.error("❌ File not found.")

                st.markdown("---")
                if st.button("📧 BLAST EXACT RESULT PDFs TO ALL PARENTS"):
                    f_path = f"Report {bulk_class}.xlsx"
                    if os.path.exists(f_path):
                        with liquid_spinner(f"Reading {bulk_class} data...", "Pre-indexing sheets & stamp"):
                            try:
                                data_sheets = load_workbook_sheets_fast(f_path)
                                def find_s(key):
                                    return next((s for s in data_sheets.keys() if key.lower() in s.lower()), None)

                                sc_n = find_s('Scoresheet')
                                bs_n = find_s('Bsheet')
                                data_sheet_name = find_s('Data')

                                if not sc_n or not data_sheet_name:
                                    st.error("❌ Required sheets ('Scoresheet' or 'Data') not found in the spreadsheet.")
                                else:
                                    df_data_raw = data_sheets[data_sheet_name].copy()
                                    student_name_map = build_student_name_map(df_data_raw)
                                    df_data_raw.columns = [str(c).strip() for c in df_data_raw.iloc[0]]
                                    df_data_students = df_data_raw[1:]

                                    df_sc_raw = data_sheets[sc_n]
                                    df_bs_raw = data_sheets[bs_n] if bs_n else None
                                    bsheet_lookup = build_meta_lookup(data_sheets[bs_n]) if bs_n else {}
                                    data_lookup = build_meta_lookup(data_sheets[data_sheet_name])
                                    beh_lookup = build_meta_lookup(data_sheets[find_s('Behaviour')]) if find_s('Behaviour') else {}
                                    sk_lookup = build_meta_lookup(data_sheets[find_s('Skill')]) if find_s('Skill') else {}
                                    com_lookup = build_meta_lookup(data_sheets[find_s('Comment')]) if find_s('Comment') else {}
                                    get_bold_black_transparent_stamp()

                                    header_mask = df_sc_raw.apply(lambda row: row.astype(str).str.contains('Total', case=False).any(), axis=1)
                                    header_idx = df_sc_raw[header_mask].index[0] if any(header_mask) else 1
                                    
                                    subject_row = df_sc_raw.iloc[header_idx - 1]
                                    label_row = df_sc_raw.iloc[header_idx] 
                                    total_cols_meta = [
                                        (i, next((str(subject_row.iloc[j]).strip() for j in range(i, -1, -1) if str(subject_row.iloc[j]).strip().lower() != 'nan' and str(subject_row.iloc[j]).strip() != ''), "Unknown"))
                                        for i, label in enumerate(label_row) if str(label).strip().lower() == 'total'
                                    ]
                                    sc_rows_by_adm = {}
                                    for _, r_sc in df_sc_raw.iloc[header_idx + 1:].iterrows():
                                        norm_a = normalize_adm_id(r_sc.iloc[0])
                                        if norm_a and norm_a not in sc_rows_by_adm:
                                            sc_rows_by_adm[norm_a] = r_sc

                                    status_window = st.empty()
                                    p_bar = st.progress(0)
                                    success_emails = 0
                                    total_students_count = len(df_data_students)

                                    cols_d = df_data_students.columns.tolist()
                                    adm_col = next((c for c in cols_d if "admission" in c.lower()), "Admission_No")
                                    pwd_col = next((c for c in cols_d if "pass" in c.lower() or "key" in c.lower()), "Password")
                                    name_col = next((c for c in cols_d if "name" in c.lower() and "parent" not in c.lower()), "Name")
                                    email_col = next((c for c in cols_d if "email" in c.lower()), "Email")

                                    for index, (_, student_row) in enumerate(df_data_students.iterrows()):
                                        try:
                                            adm_clean = normalize_adm_id(student_row.get(adm_col, ''))
                                            p_email = str(student_row.get(email_col, '')).strip()
                                            p_pass = str(student_row.get(pwd_col, '')).split('.')[0].strip()
                                            student_term = str(student_row.get('Term', student_row.get('TERM', 'N/A'))).strip()

                                            if not adm_clean or "@" not in p_email:
                                                continue

                                            student_vals = sc_rows_by_adm.get(adm_clean)
                                            has_sc_row = student_vals is not None
                                            sc_fb_name = student_vals.iloc[1] if (has_sc_row and len(student_vals) > 1) else ""
                                            student_name = resolve_student_name(
                                                adm_clean,
                                                student_row.to_dict(),
                                                student_row.get(name_col, sc_fb_name),
                                                student_name_map
                                            )

                                            if index % 3 == 0 or index == total_students_count - 1:
                                                status_window.markdown(
                                                    render_liquid_loader_html(
                                                        f"Emailing Result PDFs ({index + 1}/{total_students_count})",
                                                        f"<b>{student_name}</b> &rarr; {p_email}"
                                                    ),
                                                    unsafe_allow_html=True,
                                                )

                                            pdf = ResultPDF()
                                            pdf.set_margins(left=5, top=4, right=5)
                                            pdf.set_auto_page_break(auto=False, margin=4)
                                            pdf.add_page()

                                            subject_pos_map = extract_subject_positions_from_bsheet(df_bs_raw, adm_clean, df_sc_raw, header_idx)

                                            processed_results = {}
                                            total_marks = 0
                                            if has_sc_row:
                                                for i, subject_name in total_cols_meta:
                                                    try:
                                                        t1_v = float(student_vals.iloc[i-6]) if i >= 6 and pd.notna(student_vals.iloc[i-6]) else 0
                                                        t2_v = float(student_vals.iloc[i-5]) if i >= 5 and pd.notna(student_vals.iloc[i-5]) else 0
                                                        t3_v = float(student_vals.iloc[i-4]) if i >= 4 and pd.notna(student_vals.iloc[i-4]) else 0
                                                        t4_v = float(student_vals.iloc[i-3]) if i >= 3 and pd.notna(student_vals.iloc[i-3]) else 0
                                                        ca = float(student_vals.iloc[i-2]) if pd.notna(student_vals.iloc[i-2]) else 0
                                                        ex = float(student_vals.iloc[i-1]) if pd.notna(student_vals.iloc[i-1]) else 0
                                                        tot = float(student_vals.iloc[i]) if pd.notna(student_vals.iloc[i]) else 0
                                                        if subject_name != "Unknown":
                                                            sub_pos = subject_pos_map.get(" ".join(str(subject_name).split()).strip().lower(), "")
                                                            processed_results[subject_name] = {
                                                                "T1": t1_v, "T2": t2_v, "T3": t3_v, "T4": t4_v,
                                                                "CA": ca, "Exam": ex, "Total": tot, "Pos": sub_pos
                                                            }
                                                            total_marks += tot
                                                    except: continue

                                            active_subs = [v for k, v in processed_results.items() if v['Total'] > 0]
                                            active_subs_count = len(active_subs) if len(active_subs) > 0 else len(processed_results)
                                            subs_passed_count = sum(1 for v in active_subs if v['Total'] >= 40)
                                            extra_tutoring_subs = [k for k, v in processed_results.items() if v['Total'] > 0 and v['Total'] < 50]

                                            max_possible = calculate_max_possible_score(bulk_class, active_subs_count)
                                            bsheet_data = bsheet_lookup.get(adm_clean, {})
                                            data_tab_info = data_lookup.get(adm_clean, {})
                                            pos_val = str(bsheet_data.get('Position', 'N/A')).strip()
                                            
                                            student_class = bsheet_data.get('Class', bulk_class)
                                            raw_avg = bsheet_data.get('Average', (total_marks/max(1, active_subs_count)))
                                            avg_val = round(float(raw_avg), 2)

                                            s_age = student_row.get('Age', data_tab_info.get('Age', data_tab_info.get('AGE', 'N/A')))
                                            s_state = student_row.get('State_of_Origin', student_row.get('State of Origin', data_tab_info.get('State_of_Origin', data_tab_info.get('State of Origin', data_tab_info.get('State', data_tab_info.get('Origin', 'N/A'))))))
                                            s_lga = student_row.get('LGA', student_row.get('L.G.A', data_tab_info.get('LGA', data_tab_info.get('L.G.A', 'N/A'))))
                                            next_term_date = student_row.get('Next_Term_Begins', student_row.get('Next Term Begins', data_tab_info.get('Next_Term_Begins', data_tab_info.get('Next Term Begins', data_tab_info.get('Next Term', '7TH SEPTEMBER, 2026')))))

                                            summary = {
                                                'obtained': total_marks, 
                                                'avg': avg_val, 
                                                'pos': pos_val, 
                                                'max_possible': max_possible,
                                                'age': s_age,
                                                'state': s_state,
                                                'lga': s_lga,
                                                'subs_offered': active_subs_count,
                                                'subs_reg': active_subs_count,
                                                'subs_passed': subs_passed_count,
                                                'extra_tutoring': extra_tutoring_subs,
                                                'next_term_begins': next_term_date,
                                                'subject_positions': subject_pos_map
                                            }
                                            
                                            pdf.student_info_box(student_name, adm_clean, student_class, student_term, summary)
                                            pdf.draw_scores_table(processed_results, student_class, summary)
                                            pdf.draw_footer_sections(
                                                beh_lookup.get(adm_clean, {}),
                                                sk_lookup.get(adm_clean, {}),
                                                com_lookup.get(adm_clean, {}),
                                                summary, student_class, student_term
                                            )
                                            
                                            pdf_bytes = pdf.output(dest='S').encode('latin-1', errors='replace')
                                            pdf_filename = f"{student_name.replace(' ', '_')}_Result.pdf"

                                            if send_email_with_pdf_attachment(p_email, student_name, student_class, adm_clean, p_pass, pdf_bytes, pdf_filename):
                                                success_emails += 1

                                        except Exception as e:
                                            pass

                                        p_bar.progress((index + 1) / max(1, total_students_count))

                                    status_window.success(f"🏁 PDF Email Blast Complete! Successfully emailed {success_emails} report cards to parents.")
                                    st.balloons()
                            except Exception as e:
                                st.error(f"❌ Error during PDF email blast: {e}")
                    else:
                        st.error("❌ File not found.")

    # -------------------------------------------------------------
    # SECTION B: CONTENT EDITING PANEL
    # -------------------------------------------------------------
    elif admin_section == "📢 Content Editing Panel":
        content_passkey = st.sidebar.text_input("Enter Content Manager Passkey", type="password")
        if not content_passkey:
            st.warning("🔒 Please enter the Content Manager Passkey in the sidebar to unlock site content controls.")
            st.stop()
            
        if not secure_compare(content_passkey, CONTENT_EDITOR_KEY):
            record_failed_attempt("content_editor")
            st.error("❌ Invalid Content Manager Passkey. Access Denied.")
            st.stop()

        reset_attempts("content_editor")
        st.success("✅ Content Manager Credentials Authenticated. Welcome.")

        st.markdown("### 📰 News & Protocol Control")
        if os.path.exists("news_event.jpg"):
            st.image("news_event.jpg", width=400)
        
        with st.form("news_update_form"):
            st.subheader("✍️ Update Dashboard News")
            new_title = st.text_input("Headline", value=st.session_state.news_content['title'])
            new_desc = st.text_area("Content", value=st.session_state.news_content['desc'])
            uploaded_news_img = st.file_uploader("Change Image", type=['jpg', 'png', 'jpeg'])
            
            if st.form_submit_button("🚀 Publish & Save"):
                st.session_state.news_content.update({'title': new_title.upper(), 'desc': new_desc})
                pd.DataFrame(list(st.session_state.portal_storage.items()), columns=['Key', 'Value']).to_excel("portal_data.xlsx", index=False)
                if uploaded_news_img:
                    with open("news_event.jpg", "wb") as f: f.write(uploaded_news_img.getbuffer())
                st.success("✅ News updated!")
                st.rerun()

        with st.form("protocol_updates_form"):
            st.subheader("📅 School Protocol & Contact Info")
            current_storage = st.session_state.get('portal_storage', {})
            
            col1, col2 = st.columns(2)
            with col1:
                new_calendar = st.text_area("School Calendar", value=current_storage.get('calendar', ''))
                new_contact = st.text_area("Contact Information", value=current_storage.get('contact', ''))
            with col2:
                new_guidelines = st.text_area("Exam Guidelines", value=current_storage.get('exams', ''))

            btn_col1, btn_col2 = st.columns(2)
            if btn_col1.form_submit_button("💾 Save Protocols"):
                st.session_state.portal_storage.update({'calendar': new_calendar, 'exams': new_guidelines, 'contact': new_contact})
                pd.DataFrame(list(st.session_state.portal_storage.items()), columns=['Key', 'Value']).to_excel("portal_data.xlsx", index=False)
                st.success("✅ Dashboard updated!")
                st.rerun()
            
            if btn_col2.form_submit_button("🗑️ Clear All Protocol"):
                st.session_state.portal_storage.update({'calendar': '', 'exams': '', 'contact': ''})
                pd.DataFrame(list(st.session_state.portal_storage.items()), columns=['Key', 'Value']).to_excel("portal_data.xlsx", index=False)
                st.warning("🚨 Protocol text cleared!")
                st.rerun()

        st.markdown("---")
        with st.form("notice_board_form"):
            st.subheader("📌 Pin to Notice Board")
            notice_name = st.text_input("Notice Title")
            uploaded_pdf = st.file_uploader("Upload PDF", type=['pdf'])
            
            if st.form_submit_button("📢 Upload & Pin"):
                if uploaded_pdf and notice_name:
                    target_dir = os.path.abspath("notices")
                    os.makedirs(target_dir, exist_ok=True)
                    safe_notice = safe_filename_part(notice_name).replace(' ', '_').lower()
                    clean_filename = f"notice_{safe_notice}.pdf"
                    final_path = os.path.join(target_dir, clean_filename)
                    file_bytes = uploaded_pdf.getvalue()
                    
                    try:
                        with open(final_path, "wb") as f: f.write(file_bytes)
                        if 'upload_notice_to_github' in globals():
                            with liquid_spinner("Pinning notice to GitHub...", clean_filename):
                                upload_notice_to_github(file_bytes, clean_filename)
                        st.success(f"✅ '{notice_name}' pinned!")
                        st.rerun()
                    except Exception as e: st.error(f"Upload failed: {e}")

        st.subheader("🗑️ Delete Pinned Notices")
        notice_dir = os.path.abspath("notices")
        if os.path.exists(notice_dir):
            files = [f for f in os.listdir(notice_dir) if f.endswith('.pdf')]
            if files:
                to_delete = st.selectbox("Select notice to remove:", files)
                if st.button("🔥 Delete Selected Notice"):
                    os.remove(os.path.join(notice_dir, to_delete))
                    st.success(f"Successfully deleted {to_delete}")
                    st.rerun()
            else:
                st.info("No notices found to delete.")

        st.markdown("---")
        st.subheader("📧 Broadcast Newsletter / Notice PDF to Parents")
        st.info("Select any pinned notice or newsletter PDF below and test or blast it to parents.")

        notice_dir = os.path.abspath("notices")
        if os.path.exists(notice_dir):
            pdf_notices = [f for f in os.listdir(notice_dir) if f.endswith('.pdf')]
            if pdf_notices:
                selected_notice_file = st.selectbox("Select Notice / Newsletter PDF", pdf_notices)
                
                st.markdown("##### 🧪 TEST NEWSLETTER EMAIL")
                test_newsletter_email = st.text_input("Enter Test Email Address for Newsletter", placeholder="yourname@gmail.com", key="test_newsletter_email_input")
                if st.button("🧪 SEND TEST NEWSLETTER TO MY MAIL"):
                    if not test_newsletter_email or "@" not in test_newsletter_email:
                        st.error("❌ Please enter a valid test email address!")
                    else:
                        notice_path = os.path.join(notice_dir, selected_notice_file)
                        if os.path.exists(notice_path):
                            with open(notice_path, "rb") as nf:
                                notice_bytes = nf.read()
                            clean_notice_title = selected_notice_file.replace("notice_", "").replace(".pdf", "").replace("_", " ").upper()
                            
                            with liquid_spinner("Sending test newsletter...", test_newsletter_email):
                                ok = send_newsletter_email(test_newsletter_email, clean_notice_title, notice_bytes, selected_notice_file)
                            if ok:
                                st.success(f"✅ Test newsletter sent successfully to {test_newsletter_email}!")
                                st.balloons()
                            else:
                                st.error("❌ Failed to send test newsletter.")
                        else:
                            st.error("❌ Notice PDF file not found.")

                st.markdown("---")
                newsletter_target_class = st.selectbox("Select Target Class for Newsletter Blast", get_available_classes(), key="newsletter_class_select")

                if st.button("🚀 BLAST NEWSLETTER PDF TO ALL PARENTS"):
                    target_file = f"Report {newsletter_target_class}.xlsx"
                    if os.path.exists(target_file):
                        with liquid_spinner(f"Broadcasting newsletter to {newsletter_target_class}...", selected_notice_file):
                            try:
                                xls = pd.ExcelFile(target_file)
                                target_sheet = next((s for s in xls.sheet_names if 'data' in s.lower()), None)
                                if target_sheet:
                                    df_parents = pd.read_excel(target_file, sheet_name=target_sheet)
                                    df_parents.columns = [str(c).strip() for c in df_parents.columns]

                                    notice_path = os.path.join(notice_dir, selected_notice_file)
                                    with open(notice_path, "rb") as nf:
                                        notice_bytes = nf.read()

                                    clean_notice_title = selected_notice_file.replace("notice_", "").replace(".pdf", "").replace("_", " ").upper()

                                    p_bar = st.progress(0)
                                    sent_count = 0
                                    total_p = len(df_parents)

                                    for i, row in df_parents.iterrows():
                                        try:
                                            p_email = str(row.get('Email', '')).strip()
                                            if "@" in p_email:
                                                if send_newsletter_email(p_email, clean_notice_title, notice_bytes, selected_notice_file):
                                                    sent_count += 1
                                        except:
                                            pass
                                        p_bar.progress((i + 1) / max(1, total_p))

                                    st.success(f"🏁 Newsletter successfully blasted! Emailed to {sent_count} parents.")
                                    st.balloons()
                                else:
                                    st.error("❌ 'Data' sheet not found in the class file.")
                            except Exception as e:
                                st.error(f"❌ Error during newsletter blast: {e}")
                    else:
                        st.error(f"❌ Database file for {newsletter_target_class} not found.")
            else:
                st.info("No PDF notices available on the notice board to broadcast.")
        else:
            st.info("Notice board directory is empty.")

# ==========================================
# --- 📊 DASHBOARD PAGE ---
# ==========================================
elif page == "📊 Dashboard":
    founder_path, lab_path, news_path = "founder.jpg", "lab.jpg", "news_event.jpg"
    lab_img_base64 = get_local_img(lab_path)

    quotes = [
        "Education is the most powerful weapon which you can use to change the world.",
        "The beautiful thing about learning is that no one can take it away from you.",
        "Success is not final; failure is not fatal: it is the courage to continue that counts.",
        "The mind is not a vessel to be filled, but a fire to be kindled."
    ]
    
    selected_quote = random.choice(quotes)
    st.markdown(f"> *{selected_quote}*")
     
    st.markdown(f"""
        <div class="principal-quote">
            <small style="color:#2563eb; text-transform:uppercase; letter-spacing:1px;"><b>Principal's Quote of the Day</b></small><br>
            <span style="font-size:1.3em; color:#1e293b;">{random.choice(quotes)}</span>
        </div>
    """, unsafe_allow_html=True)

    announcement = st.session_state.news_content['title']
    st.markdown(f"""
        <div class="ticker-wrap">
            <div class="ticker">
                <span class="ticker-item">🌟 VISION: To produce highly qualified and potential leaders of tomorrow.</span>
                <span class="ticker-item">🎯 MISSION: To bridge the gap between the rich and the poor.</span>
                <span class="ticker-item">💎 VALUES: Hard work • Integrity • Moral Standard • Discipline • Honesty • Excellence • Team Spirit</span>
                <span class="ticker-item" style="color:#fbbf24;">📢 LATEST: {announcement}</span>
            </div>
        </div>
    """, unsafe_allow_html=True)

    v_col, m_col = st.columns(2)
    with v_col:
        st.markdown(f"""<div class="statement-box"><h3 style="color:#2563eb; text-align:center;">🔭 VISION STATEMENT</h3><p style="text-align:justify; line-height:1.6; color:#334155;">TO PROVIDE QUALITATIVE EDUCATION IN A SERENE AND SAFE LEARNING ENVIRONMENT, ENABLING US TO PRODUCE HIGHLY QUALIFIED AND POTENTIAL LEADERS OF TOMORROW.</p></div>""", unsafe_allow_html=True)
    with m_col:
        st.markdown(f"""<div class="statement-box"><h3 style="color:#2563eb; text-align:center;">🎯 MISSION STATEMENT</h3><p style="text-align:justify; line-height:1.6; color:#334155;">TO BRIDGE THE GAP BETWEEN THE RICH AND THE POOR. TO DEMONSTRATE ACHIEVEMENTS ACROSS THE RANGE OF STUDENTS, SO THAT OUR GRADUATES ARE WELL NURTURED IN LOVE TO EXCEL AND FIT IN ANY WHERE.</p></div>""", unsafe_allow_html=True)

    st.markdown("<h2 style='text-align:center; color:#1e3a8a;'>💎 OUR CORE VALUES</h2>", unsafe_allow_html=True)
    cv_cols = st.columns(4)
    values = ["Hard work", "Integrity", "High moral standard", "Discipline", "Honesty", "Excellence", "Team spirit"]
    for idx, val in enumerate(values):
        cv_cols[idx % 4].markdown(f'<div class="core-value-card">{val.upper()}</div>', unsafe_allow_html=True)
    
    st.divider()

    st.markdown("""
        <div class="metric-container">
            <div class="metric-card">
                <div class="metric-label">Students</div>
                <div class="metric-value">2.4k</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">System</div>
                <div class="metric-value">100%</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Subjects</div>
                <div class="metric-value">18</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Performance</div>
                <div class="metric-value">92%</div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    col_hist, col_img = st.columns([2, 1])
    with col_hist:
        st.markdown('<div class="history-card"><h2 style="color:#1e3a8a;">A Heritage of Leadership</h2><p style="color:#334155;"> I give God all the Glory for Ruby Springfield College. Ruby Springfield started modestly as a standard bearer, introducing Secondary Education in a package completely different from what obtains in this part of the world. The school took off in 1998. Like a child it grew and waxed strong progressively to the fancy and admiration of all and sundry. Our watch words in this highly esteemed college is SUPREME EXCELLENCE.</p></div>', unsafe_allow_html=True)
    with col_img:
        if os.path.exists(founder_path):
            st.image(founder_path, use_container_width=True) 
        else:
            st.error("Founder Image Missing")

    st.markdown(f"""
        <div class="practical-gallery" style="background-image: url('data:image/jpeg;base64,{lab_img_base64}'); height: 250px; background-size: cover; border-radius: 15px; position: relative;">
            <div class="overlay-content" style="background: rgba(30, 58, 138, 0.7); position: absolute; bottom: 0; width: 100%; padding: 20px; border-radius: 0 0 15px 15px; color: white;">
                <h4 style="margin:0;">🧪 Advanced Chemical Research Lab</h4>
                <p style="margin:0;">Precision and discovery in every experiment.</p>
            </div>
        </div>
    """, unsafe_allow_html=True)

    col_l, col_r = st.columns([2, 1])
    with col_l:
        st.markdown("<h3 style='color:#1e3a8a;'>🔔 RSC News Feed</h3>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown(f"<h4 style='color:#2563eb;'>{st.session_state.news_content['title']}</h4>", unsafe_allow_html=True)
            if os.path.exists(news_path):
                with open(news_path, "rb") as f:
                    st.image(BytesIO(f.read()), use_container_width=True)
            st.markdown(f"<div style='margin-top:10px; color:#334155;'>{st.session_state.news_content['desc']}</div>", unsafe_allow_html=True)
    
    with col_r:
        st.markdown("<h3 style='color:#1e3a8a;'>🛠️ Official Protocol</h3>", unsafe_allow_html=True)
        st.markdown("""<style>.protocol-box {background-color: #eff6ff; color: #1e3a8a; padding: 15px; border-radius: 10px; margin-bottom: 10px; border-left: 5px solid #2563eb; border: 1px solid #e2e8f0; white-space: pre-wrap;}</style>""", unsafe_allow_html=True)

        storage = st.session_state.get('portal_storage', {})

        if st.button("📅 School Calendar", use_container_width=True): 
            st.session_state.show_cal = not st.session_state.get('show_cal', False)
        if st.session_state.get('show_cal', False):
            cal_data = storage.get('calendar', 'Calendar update pending.')
            st.markdown(f'<div class="protocol-box"><b>🗓️ ACADEMIC CALENDAR:</b><br>{cal_data}</div>', unsafe_allow_html=True)

        if st.button("📜 Exam Guidelines", use_container_width=True): 
            st.session_state.show_exam = not st.session_state.get('show_exam', False)
        if st.session_state.get('show_exam', False):
            exam_data = storage.get('exams', 'Proper uniform and ID card required for entry.')
            st.markdown(f'<div class="protocol-box"><b style="color:#2563eb;">EXAM PROTOCOL:</b><br>{exam_data}</div>', unsafe_allow_html=True)

        if st.button("📞 Contact Info", use_container_width=True): 
            st.session_state.show_contact = not st.session_state.get('show_contact', False)
        if st.session_state.get('show_contact', False):
            contact_data = storage.get('contact', 'School Office: Maiduguri, Borno State.')
            st.markdown(f'<div class="protocol-box"><b>📞 OFFICIAL CONTACT:</b><br>{contact_data}</div>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("<h3 style='color:#1e3a8a;'>📂 School Notice Board</h3>", unsafe_allow_html=True)
    
    if os.path.exists("notices"):
        notice_files = [f for f in os.listdir("notices") if f.endswith('.pdf')]
        if notice_files:
            n_cols = st.columns(3)
            for idx, filename in enumerate(notice_files):
                with n_cols[idx % 3]:
                    with st.container(border=True):
                        clean_title = filename.replace("notice_", "").replace(".pdf", "").replace("_", " ").upper()
                        st.markdown(f"<b style='color:#1e293b;'>📄 {clean_title}</b>", unsafe_allow_html=True)
                        file_path = os.path.join("notices", filename)
                        with open(file_path, "rb") as f:
                            st.download_button(label="📥 View PDF", data=f, file_name=filename, mime="application/pdf", key=f"pub_dl_{idx}", use_container_width=True)
        else:
            st.info("The notice board is currently empty.")
    
    st.markdown('<div class="footer-section"><p>© 2026 Ruby Springfield College • Developed by Adam Usman</p><div class="watermark-text">Powered by SumiLogics(NJA)</div></div>', unsafe_allow_html=True)
