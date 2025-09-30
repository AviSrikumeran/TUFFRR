#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import csv
import os
import re
import sys
from collections import Counter, defaultdict
from xml.etree.ElementTree import iterparse

# Optional XLSX export if pandas is available
try:
    import pandas as pd
    HAS_PANDAS = True
except Exception:
    HAS_PANDAS = False

# ---------- URL + Social Detection ----------
URL_RE = re.compile(
    r"https?://[^\s\"'<>]+",
    flags=re.IGNORECASE
)

SOCIAL_PATTERNS = {
    "instagram": re.compile(r"https?://(?:www\.)?instagram\.com/[^\s\"'<>]+", re.I),
    "tiktok":    re.compile(r"https?://(?:www\.)?tiktok\.com/[^\s\"'<>]+", re.I),
    "twitter":   re.compile(r"https?://(?:www\.)?(?:twitter\.com|x\.com)/[^\s\"'<>]+", re.I),
    "linkedin":  re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/[^\s\"'<>]+", re.I),
    "facebook":  re.compile(r"https?://(?:www\.)?facebook\.com/[^\s\"'<>]+", re.I),
    "youtube":   re.compile(r"https?://(?:www\.|m\.)?youtube\.com/[^\s\"'<>]+|https?://youtu\.be/[^\s\"'<>]+", re.I),
}

# Domains we consider "website" candidates (not socials/CDNs).
# We’ll pick the first non-social URL as the primary Website.
def is_social(url: str) -> bool:
    for pat in SOCIAL_PATTERNS.values():
        if pat.search(url):
            return True
    return False

# ---------- Heuristics ----------
COMMON_NAME_TAGS = {
    "name","companyname","company_name","company","firm","organization","orgname",
    "legalname","businessname","entityname","tradingname"
}
COMMON_WEBSITE_TAGS = {"website","url","homepage","site","web","webpage"}

def normalize_tag(tag: str) -> str:
    """
    Return the local tag name without namespaces, lowercased.
    Example: '{urn:ns}CompanyName' -> 'companyname'
    """
    if "}" in tag:
        tag = tag.split("}", 1)[1]
    return tag.strip().lower()

def textify(elem) -> str:
    """
    Flatten text from element and all children.
    """
    parts = []
    if elem.text:
        parts.append(elem.text)
    for e in elem.iter():
        if e is not elem and e.text:
            parts.append(e.text)
        if e.tail:
            parts.append(e.tail)
    return " ".join(parts)

def detect_record_tag(xml_path, sample=5000):
    """
    Pass 1: scan a subset of tags and choose a likely repeating 'record' tag.
    We pick the most frequent leaf-ish tag with >1 occurrence and with children.
    """
    counts = Counter()
    child_counts = Counter()

    context = iterparse(xml_path, events=("start", "end"))
    _, root = next(context)  # get root
    stack = []
    n = 0

    for event, elem in context:
        if event == "start":
            stack.append(elem)
        else:  # end
            tag = normalize_tag(elem.tag)
            counts[tag] += 1
            # track if it has children
            child_counts[tag] += sum(1 for _ in elem)
            # clear to free memory
            elem.clear()
            if stack:
                stack.pop()
            n += 1
            if n >= sample:
                break

    # Candidate tags: frequent and with children (records usually have fields under them)
    candidates = [
        (tag, counts[tag], child_counts[tag])
        for tag in counts
        if counts[tag] > 1 and child_counts[tag] > 0
    ]
    if not candidates:
        return None
    # Sort by frequency first, then by child count
    candidates.sort(key=lambda x: (x[1], x[2]), reverse=True)
    return candidates[0][0]

def extract_company_record(elem, args):
    """
    Given a record element, extract fields:
      - Name
      - Website
      - Socials (Instagram, TikTok, Twitter, LinkedIn, Facebook, YouTube)
      - Email, Phone (best-effort), plus AllURLs (semicolon-joined)
    """
    # Flatten text of the whole record to scan URLs quickly
    blob = textify(elem)

    # Pull every URL we can see
    urls = URL_RE.findall(blob) if blob else []
    urls = list(dict.fromkeys(urls))  # unique, keep order

    # Socials bucket
    socials = {k: "" for k in SOCIAL_PATTERNS.keys()}
    for url in urls:
        for k, pat in SOCIAL_PATTERNS.items():
            if pat.search(url):
                if not socials[k]:  # first match wins
                    socials[k] = url

    # Website: pick first non-social URL
    website = ""
    for u in urls:
        if not is_social(u):
            website = u
            break

    # Name: try dedicated tag; fallback to attributes; else heuristic from blob
    name = ""
    best_name = None
    
    # First, look for BusNm or LegalNm attributes in child elements (RIA-specific)
    for child in elem:
        for k, v in child.attrib.items():
            if k.lower() in ["busnm", "legalnm"] and v.strip():
                best_name = v.strip()
                break
        if best_name:
            break
    
    # If not found, try standard name tags
    if not best_name:
        for child in elem:
            tag = normalize_tag(child.tag)
            if tag in COMMON_NAME_TAGS:
                txt = (child.text or "").strip()
                if txt:
                    best_name = txt
                    break
    
    if not best_name:
        # try attributes 'name' on the record
        for k, v in elem.attrib.items():
            if normalize_tag(k) in COMMON_NAME_TAGS and v.strip():
                best_name = v.strip()
                break

    # If still nothing, try OTHER plausible child tags containing 'name'
    if not best_name:
        for child in elem:
            tag = normalize_tag(child.tag)
            if "name" in tag:
                txt = (child.text or "").strip()
                if txt and 2 <= len(txt) <= 200:
                    best_name = txt
                    break

    name = best_name or ""

    # Try website-specific child tags if we didn't find one from URLs
    if not website:
        for child in elem:
            tag = normalize_tag(child.tag)
            if tag in COMMON_WEBSITE_TAGS:
                txt = (child.text or "").strip()
                if txt and URL_RE.search(txt) and not is_social(txt):
                    website = URL_RE.search(txt).group(0)
                    break

    # Email / phone (heuristic)
    EMAIL_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)
    PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-.])?(?:\(?\d{3}\)?[\s\-.]?)\d{3}[\s\-.]?\d{4}")

    email = ""
    phone = ""
    m = EMAIL_RE.search(blob or "")
    if m:
        email = m.group(0)
    m = PHONE_RE.search(blob or "")
    if m:
        phone = m.group(0)

    # Optional geographic fields (enhanced for RIA format)
    geo = defaultdict(str)
    
    # Look for MainAddr attributes (RIA-specific)
    for child in elem:
        if normalize_tag(child.tag) == "mainaddr":
            for k, v in child.attrib.items():
                k_norm = k.lower()
                v_clean = v.strip() if v else ""
                if k_norm in ["strt1", "street1"] and not geo["address"]:
                    geo["address"] = v_clean
                elif k_norm in ["strt2", "street2"] and not geo["address2"]:
                    geo["address2"] = v_clean
                elif k_norm == "city" and not geo["city"]:
                    geo["city"] = v_clean
                elif k_norm == "state" and not geo["state"]:
                    geo["state"] = v_clean
                elif k_norm in ["postlcd", "postalcode", "zip"] and not geo["zip"]:
                    geo["zip"] = v_clean
                elif k_norm in ["cntry", "country"] and not geo["country"]:
                    geo["country"] = v_clean
                elif k_norm in ["phnb", "phone"] and not phone:
                    phone = v_clean
    
    # Fallback to standard geo extraction
    geo_keys = {
        "address": {"address","street","street1","address1","line1"},
        "address2": {"address2","line2","street2"},
        "city": {"city","town"},
        "state": {"state","province","region"},
        "zip": {"zip","zipcode","postalcode","postal"},
        "country": {"country"}
    }
    for child in elem:
        tag = normalize_tag(child.tag)
        txt = (child.text or "").strip() if child.text else ""
        for field, tagset in geo_keys.items():
            if tag in tagset and txt and not geo[field]:
                geo[field] = txt

    # Build row
    row = {
        "Name": name,
        "Website": website,
        "Instagram": socials["instagram"],
        "TikTok": socials["tiktok"],
        "Twitter_X": socials["twitter"],
        "LinkedIn": socials["linkedin"],
        "Facebook": socials["facebook"],
        "YouTube": socials["youtube"],
        "Email": email,
        "Phone": phone,
        "Address": geo["address"],
        "Address2": geo["address2"],
        "City": geo["city"],
        "State_Province": geo["state"],
        "PostalCode": geo["zip"],
        "Country": geo["country"],
        "AllURLs": ";".join(urls)
    }
    return row

def stream_records(xml_path, record_tag=None, limit=None, progress_every=1000):
    """
    Iterate over the XML streaming the target record elements by tag.
    If record_tag is None, try to auto-detect first, then re-parse.
    """
    if record_tag is None:
        sys.stderr.write("Auto-detecting record tag (quick pass)…\n")
        rt = detect_record_tag(xml_path)
        if not rt:
            sys.stderr.write("Could not auto-detect a record tag. "
                             "Provide --record-tag explicitly.\n")
            sys.exit(2)
        sys.stderr.write(f"Detected record tag: '{rt}'\n")
        record_tag = rt

    record_tag = record_tag.lower()

    context = iterparse(xml_path, events=("start", "end"))
    _, root = next(context)  # root element
    count = 0

    for event, elem in context:
        if event == "end":
            tag = normalize_tag(elem.tag)
            if tag == record_tag:
                yield elem
                count += 1
                if count % progress_every == 0:
                    sys.stderr.write(f"Processed {count} records…\n")
                # clear element to free memory
                elem.clear()
                # try to keep memory low
                if limit and count >= limit:
                    break

def main():
    parser = argparse.ArgumentParser(
        description="Stream-parse a large XML of companies into a spreadsheet with websites & social links."
    )
    parser.add_argument("xml_path", help="Path to the large XML file")
    parser.add_argument("--out", default="companies",
                        help="Output file prefix (default: companies). Produces .csv (and .xlsx if pandas is installed)")
    parser.add_argument("--record-tag", default=None,
                        help="XML tag name for each company record (local name, no namespace). If omitted, auto-detect.")
    parser.add_argument("--limit", type=int, default=None,
                        help="Limit number of records (useful for testing)")
    parser.add_argument("--progress-every", type=int, default=2000,
                        help="Progress print interval (records)")
    args = parser.parse_args()

    xml_path = args.xml_path
    out_prefix = args.out

    if not os.path.exists(xml_path):
        sys.stderr.write(f"Input not found: {xml_path}\n")
        sys.exit(1)

    # Output CSV first (always)
    csv_path = f"{out_prefix}.csv"
    headers = [
        "Name","Website","Instagram","TikTok","Twitter_X","LinkedIn","Facebook","YouTube",
        "Email","Phone","Address","Address2","City","State_Province","PostalCode","Country","AllURLs"
    ]

    rows_buffer = []
    buffer_size = 2000  # write in chunks
    total = 0

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()

        for elem in stream_records(xml_path, record_tag=args.record_tag, limit=args.limit, progress_every=args.progress_every):
            row = extract_company_record(elem, args)
            writer.writerow(row)
            total += 1

    print(f"✅ Wrote {total} records to {csv_path}")

    # Optional XLSX if pandas available
    if HAS_PANDAS:
        try:
            df = pd.read_csv(csv_path, dtype=str).fillna("")
            xlsx_path = f"{out_prefix}.xlsx"
            with pd.ExcelWriter(xlsx_path, engine="xlsxwriter") as xw:
                df.to_excel(xw, index=False, sheet_name="Companies")
                # set reasonable column widths
                ws = xw.sheets["Companies"]
                for i, col in enumerate(df.columns):
                    width = min(max(df[col].astype(str).map(len).max(), len(col)) + 2, 80)
                    ws.set_column(i, i, width)
            print(f"✅ Also wrote {xlsx_path}")
        except Exception as e:
            print(f"⚠️ Could not create XLSX (pandas/xlsxwriter issue): {e}")

if __name__ == "__main__":
    main()
