import streamlit as st
import json
import time
import urllib.request
import pandas as pd
from pydantic import BaseModel
from google import genai
from google.genai import types

# ==========================================
# KONFIGURASI HALAMAN WEB
# ==========================================
st.set_page_config(
    page_title="Global B2B Lead & Contact Finder AI",
    page_icon="🌐",
    layout="wide"
)

# Ambil API Key dari brankas Secrets server
GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
SERPER_API_KEY = st.secrets.get("SERPER_API_KEY", "")

# Daftar Kode Lisensi Valid
VALID_LICENSES = ["PRO-2026-GLOBAL", "VIP-INVESTOR-99", "DEMO-FREE"]

# Struktur Data Output AI
class KontakBisnis(BaseModel):
    nama_entitas: str
    kategori: str
    nama_pic_atau_jabatan: str
    email_publik: str
    telepon_kantor: str
    website: str
    ringkasan_spesialisasi: str

class DaftarKontak(BaseModel):
    hasil: list[KontakBisnis]

# ==========================================
# FUNGSI MESIN AI & SCRAPER
# ==========================================
def cari_google(query: str, jumlah: int) -> list[dict]:
    url = "https://serper.dev"
    payload = json.dumps({"q": query, "num": jumlah}).encode("utf-8")
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    req = urllib.request.Request(url, data=payload, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("organic", [])

def baca_halaman_web(target_url: str) -> str:
    try:
        jina_url = f"https://jina.ai{target_url}"
        req = urllib.request.Request(jina_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8")[:12000]
    except Exception:
        return ""

def ekstrak_kontak_ai(teks_web: str, url_sumber: str, kategori: str) -> list[dict]:
    if not teks_web.strip() or not GEMINI_API_KEY:
        return []
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"""
    Extract publicly available B2B business contact details from the web page text below.
    Target Category: '{kategori}'.
    Rules:
    - Only extract official business emails, sales/PR contacts, or public investor contacts.
    - If email or phone is not found, write "Not available".
    - Source URL: {url_sumber}

    Web Text:
    {teks_web}
    """
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=DaftarKontak,
                temperature=0.1,
            ),
        )
        return json.loads(response.text).get("hasil", [])
    except Exception:
        return []

# ==========================================
# TAMPILAN ANTARMUKA WEB (UI)
# ==========================================
st.title("🌐 Global B2B Lead & Contact Finder AI")
st.markdown("Discover verified public business contacts for **Angel Investors, Export-Import Companies, Garment Manufacturers, and Global Suppliers** in seconds.")

# Sidebar untuk Akses Lisensi
with st.sidebar:
    st.header("🔑 License Activation")
    license_input = st.text_input("Enter License Key", type="password", placeholder="e.g., DEMO-FREE")
    st.caption("Don't have a key? Purchase a Pro License on our store to unlock unlimited searches.")
    
    is_licensed = license_input.strip() in VALID_LICENSES
    if is_licensed:
        st.success("✅ License Active!")
    elif license_input:
        st.error("❌ Invalid License Key")

# Area Pencarian Utama
col1, col2 = st.columns([1, 2])
with col1:
    kategori_pilihan = st.selectbox(
        "Select Target Sector",
        [
            "Angel Investors & Venture Capital",
            "Export & Import Companies",
            "Garment & Textile Manufacturers (Konveksi)",
            "Industrial & OEM Factories",
            "Custom B2B Sector"
        ]
    )
    jumlah_web = st.slider("Number of Web Sources to Scan", min_value=3, max_value=15, value=5)

with col2:
    kata_kunci = st.text_input(
        "Search Keywords & Location",
        placeholder="e.g., sportswear garment manufacturer Vietnam contact email"
    )
    st.caption("Tip: Use English keywords for global results (e.g., 'angel investor AI Singapore email').")

tombol_cari = st.button("🚀 Start AI Contact Discovery", type="primary", use_container_width=True)

if tombol_cari:
    if not is_licensed:
        st.warning("⚠️ Please enter a valid License Key in the sidebar first (use `DEMO-FREE` to test).")
    elif not GEMINI_API_KEY or not SERPER_API_KEY:
        st.error("⚠️ Server API Keys are not configured yet.")
    elif not kata_kunci.strip():
        st.warning("⚠️ Please enter your search keywords.")
    else:
        query_lengkap = f'{kata_kunci} "contact" OR "email"'
        with st.spinner("🔍 Scanning global web sources and extracting public contacts..."):
            hasil_google = cari_google(query_lengkap, jumlah_web)
            semua_kontak = []
            progress_bar = st.progress(0)

            for idx, item in enumerate(hasil_google):
                link = item.get("link", "")
                teks = baca_halaman_web(link)
                kontak_list = ekstrak_kontak_ai(teks, link, kategori_pilihan)
                for k in kontak_list:
                    if not k.get("website") or k["website"] == "Not available":
                        k["website"] = link
                    semua_kontak.append(k)
                progress_bar.progress((idx + 1) / max(len(hasil_google), 1))
                time.sleep(0.5)

        if semua_kontak:
            st.success(f"✅ Found {len(semua_kontak)} public business contacts!")
            df = pd.DataFrame(semua_kontak)
            st.dataframe(df, use_container_width=True)

            csv_data = df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="📥 Download Contacts as CSV (Excel Ready)",
                data=csv_data,
                file_name="b2b_leads_contacts.csv",
                mime="text/csv",
                type="primary"
            )
        else:
            st.info("No public contacts found for this query. Try broadening your keywords.")
                 
