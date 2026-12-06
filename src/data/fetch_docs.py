import os
import re
import csv
import urllib3
import requests
from urllib.parse import urljoin

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
os.makedirs("data/docs", exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36"}

DIRECT_URLS = [
    ("pm_kisan_operational_guidelines.pdf", "PM-KISAN Operational Guidelines", "https://pmkisan.gov.in/Documents/OPERATIONAL%20GUIDELINES.pdf"),
    ("pm_kisan_faq.pdf", "PM-KISAN Scheme FAQs", "https://pmkisan.gov.in/Documents/PM-Kisan_FAQ.pdf"),
    ("pmfby_operational_guidelines.pdf", "PMFBY Operational Guidelines", "https://pmfby.gov.in/pdf/Oprational_Guidelines.pdf"),
    ("pmfby_revised_guidelines.pdf", "PMFBY Revised Operational Guidelines", "https://pmfby.gov.in/pdf/Revised_Operational_Guidelines.pdf"),
    ("smam_guidelines.pdf", "Sub-Mission on Agricultural Mechanization (SMAM)", "https://agrimachinery.nic.in/Files/Guidelines/SMAM.pdf"),
    ("kcc_rbi_master_direction.pdf", "Kisan Credit Card (KCC) RBI Master Circular", "https://rbidocs.rbi.org.in/rdocs/notification/PDFs/68MCKCC04072018A462739C90084E43A9975E6E749860D2.PDF"),
    ("enam_guidelines_2016.pdf", "e-NAM Operational Guidelines", "https://dmi.gov.in/Documents/enam_guidelines.pdf"),
    ("midh_guidelines.pdf", "Mission for Integrated Development of Horticulture (MIDH)", "https://midh.gov.in/PDF/midh(English).pdf"),
    ("nfsm_guidelines.pdf", "National Food Security Mission (NFSM) Operational Guidelines", "https://www.nfsm.gov.in/Guidelines/NFSM12thPlan.pdf"),
    ("soil_health_card_manual.pdf", "Soil Health Card Scheme Guidelines", "https://agriwelfare.gov.in/Documents/SHC_Guidelines.pdf"),
    ("aif_guidelines.pdf", "Agriculture Infrastructure Fund (AIF) Scheme Guidelines", "https://agriwelfare.gov.in/Documents/AIF_Guidelines.pdf"),
    ("fpo_guidelines.pdf", "Formation & Promotion of 10,000 FPOs Operational Guidelines", "https://agriwelfare.gov.in/Documents/FPO_Guidelines.pdf"),
    ("rkvy_guidelines.pdf", "Rashtriya Krishi Vikas Yojana (RKVY) Guidelines", "https://agriwelfare.gov.in/Documents/RKVY_Guidelines.pdf"),
    ("pm_kusum_guidelines.pdf", "PM-KUSUM Solar Pump Scheme Guidelines", "https://mnre.gov.in/img/documents/uploads/file_f-1635935291529.pdf"),
]

SEED_PAGES = [
    ("PM-KISAN Portal", "https://pmkisan.gov.in/"),
    ("e-NAM Resources", "https://enam.gov.in/web/resources/operational-guidelines"),
    ("AgriWelfare Guidelines", "https://agriwelfare.gov.in/en/Major"),
    ("NABARD Farm Sector", "https://www.nabard.org/content1.aspx?id=23&catid=23&mid=530"),
    ("PMFBY Documents", "https://pmfby.gov.in/"),
]

records = []
seen_urls = set()

def try_save_pdf(filename, title, url):
    if url in seen_urls:
        return False
    seen_urls.add(url)
    out_path = os.path.join("data/docs", filename)
    if os.path.exists(out_path) and os.path.getsize(out_path) > 5000:
        size_kb = round(os.path.getsize(out_path) / 1024, 1)
        records.append({"filename": filename, "scheme_title": title, "source_url": url, "status": "already_exists", "size_kb": size_kb})
        return True
    try:
        r = requests.get(url, headers=HEADERS, timeout=20, verify=False, allow_redirects=True)
        if r.status_code == 200 and r.content[:4] == b"%PDF" and len(r.content) > 5000:
            with open(out_path, "wb") as f:
                f.write(r.content)
            size_kb = round(len(r.content) / 1024, 1)
            records.append({"filename": filename, "scheme_title": title, "source_url": url, "status": "downloaded", "size_kb": size_kb})
            print(f"downloaded   | {size_kb:7.1f} KB | {filename}")
            return True
    except Exception:
        pass
    return False

for fname, title, url in DIRECT_URLS:
    try_save_pdf(fname, title, url)

# Crawl official scheme pages for additional PDF links until we reach 18 PDFs
for label, page_url in SEED_PAGES:
    if sum(1 for r in records if r["status"] in ("downloaded", "already_exists")) >= 18:
        break
    try:
        html = requests.get(page_url, headers=HEADERS, timeout=15, verify=False).text
        pdf_links = re.findall(r'href=["\']([^"\']+\.pdf[^"\']*)["\']', html, re.I)
        for idx, link in enumerate(pdf_links):
            if sum(1 for r in records if r["status"] in ("downloaded", "already_exists")) >= 18:
                break
            full_url = urljoin(page_url, link)
            clean_name = re.sub(r'[^a-zA-Z0-9_]+', '_', os.path.basename(full_url.split("?")[0]).replace(".pdf", "")).strip("_").lower()
            if not clean_name or len(clean_name) < 3:
                clean_name = f"scheme_doc_{idx}"
            fname = f"{clean_name[:45]}.pdf"
            try_save_pdf(fname, f"{label} - {clean_name}", full_url)
    except Exception:
        pass

with open("data/docs/sources.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["filename", "scheme_title", "source_url", "status", "size_kb"])
    writer.writeheader()
    writer.writerows(records)

total = sum(1 for r in records if r["status"] in ("downloaded", "already_exists"))
print(f"\nTotal verified PDFs in data/docs/: {total} (logged in data/docs/sources.csv)")
