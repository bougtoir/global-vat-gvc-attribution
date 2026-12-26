"""Gate 1.0: Verify prior literature via Crossref and OpenAlex APIs and log queries."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import time
from pathlib import Path
import requests

BASE = Path(__file__).resolve().parent.parent
RAW_DIR = BASE / "data" / "raw" / "lit_api"
RAW_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR = BASE / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "GlobalVAT-GVC-Gate1/1.0 (mailto:bougtoir@gmail.com)"}

DOIS = [
    ("oecd_2017_vat_guidelines", "10.1787/9789264271401-en"),
    ("lockwood_1994", "10.1007/BF00874086"),
    ("keen_lahiri_1998", "10.1016/S0022-1996(98)00005-1"),
    ("genser_haufler_1996", "10.1007/BF00925008"),
    ("behrens_2009", "10.1016/j.regsciurbeco.2009.01.008"),
    ("li_whalley_2017", "10.1093/cesifo/ifw013"),
    ("keen_smith_1996", "10.2307/1344708"),
    ("mclure_2000", "10.1023/A:1008785511498"),
    ("chandra_long_2013", "10.1016/j.jpubeco.2013.03.005"),
    ("koopman_wang_wei_2014", "10.1257/aer.104.2.459"),
    ("johnson_noguera_2012", "10.1016/j.jinteco.2011.10.003"),
    ("herrera_michelena_elosegui_2026", "10.21203/rs.3.rs-10921806/v1"),
    ("imf_cis_1996_wp", "10.5089/9781451978551.001"),
    ("imf_cis_1996_journal", "10.1007/BF02430965"),
    ("imf_shome_1995", "10.5089/9781557754905.071.ch003"),
    ("imf_keen_2000_vivat", "10.5089/9781451850536.001"),
    ("imf_2019_formula_apportionment", "10.5089/9781513516257.001"),
    ("bird_gendron_2000_cvat", "10.1023/A:1017326512406"),
    ("upstream_monopolist_2025", "10.1007/s10797-025-09915-7"),
]

OPENALEX_QUERIES = [
    ("oa_q1_vat_mrio_redistribution", "value added tax revenue redistribution multi-regional input-output global value chains"),
    ("oa_q2_origin_vat_gvc", "origin principle VAT revenue allocation global value chains"),
    ("oa_q3_vat_revenue_recycling", "cross-border VAT revenue recycling producer countries"),
    ("oa_q4_upstream_vat_allocation", "upstream value added tax revenue sharing international trade"),
    ("oa_q5_destination_origin_fiscal_clearing", "destination origin VAT fiscal clearing international trade balance"),
]


def fetch_crossref(doi: str) -> dict:
    url = f"https://api.crossref.org/works/{requests.utils.quote(doi, safe='')}"
    r = requests.get(url, headers=HEADERS, timeout=30)
    if r.status_code != 200:
        return {"status_code": r.status_code, "url": url, "error": r.text[:300]}
    data = r.json()["message"]
    authors = []
    for a in data.get("author", []):
        authors.append(f"{a.get('family', '')}, {a.get('given', '')}".strip(", "))
    year = None
    for k in ("published-print", "published-online", "issued", "created"):
        parts = data.get(k, {}).get("date-parts", [[]])
        if parts and parts[0]:
            year = parts[0][0]
            break
    return {
        "status_code": 200,
        "url": url,
        "doi": data.get("DOI"),
        "title": (data.get("title") or [""])[0],
        "authors": authors,
        "year": year,
        "container": (data.get("container-title") or [""])[0],
        "volume": data.get("volume"),
        "issue": data.get("issue"),
        "page": data.get("page"),
        "publisher": data.get("publisher"),
        "is_referenced_by_count": data.get("is-referenced-by-count"),
        "type": data.get("type"),
    }


def fetch_openalex_search(query: str, per_page: int = 10) -> dict:
    url = "https://api.openalex.org/works"
    params = {"search": query, "per-page": per_page}
    r = requests.get(url, params=params, headers=HEADERS, timeout=30)
    if r.status_code != 200:
        return {"status_code": r.status_code, "url": r.url, "error": r.text[:300]}
    js = r.json()
    items = []
    for w in js.get("results", []):
        items.append({
            "id": w.get("id"),
            "doi": w.get("doi"),
            "title": w.get("title"),
            "year": w.get("publication_year"),
            "cited_by_count": w.get("cited_by_count"),
            "venue": (w.get("primary_location") or {}).get("source", {}).get("display_name") if (w.get("primary_location") or {}).get("source") else None,
            "authors": [a.get("author", {}).get("display_name") for a in w.get("authorships", [])[:5]],
        })
    return {"status_code": 200, "url": r.url, "total_count": js.get("meta", {}).get("count"), "results": items}


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Acquire raw Crossref/OpenAlex bibliographic verification snapshot.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing snapshot (default: preserve persisted raw snapshot).")
    args = parser.parse_args()

    out_path = RAW_DIR / "literature_verification_raw.json"
    if out_path.exists() and not args.overwrite:
        h = hashlib.sha256(out_path.read_bytes()).hexdigest()
        print(f"Preserving existing raw snapshot {out_path} (sha256={h}); pass --overwrite to re-fetch.")
        return

    ts = dt.datetime.now(dt.timezone.utc).isoformat()
    crossref_results = {}
    for key, doi in DOIS:
        res = fetch_crossref(doi)
        crossref_results[key] = res
        print(f"[CR] {key}: HTTP {res['status_code']} | {res.get('year')} | {res.get('title', '')[:70]} | cites={res.get('is_referenced_by_count')}")
        time.sleep(1.2)

    oa_results = {}
    for key, q in OPENALEX_QUERIES:
        res = fetch_openalex_search(q, per_page=10)
        oa_results[key] = res
        print(f"[OA] {key}: HTTP {res['status_code']} | total={res.get('total_count')} | top={len(res.get('results', []))}")
        time.sleep(0.5)

    # Also check forward citations of Li & Whalley (2017) in OpenAlex
    r_lw = requests.get("https://api.openalex.org/works/https://doi.org/10.1093/cesifo/ifw013", headers=HEADERS, timeout=30)
    lw_cites = {"status_code": r_lw.status_code}
    if r_lw.status_code == 200:
        lw_id = r_lw.json().get("id", "").split("/")[-1]
        r_c = requests.get("https://api.openalex.org/works", params={"filter": f"cites:{lw_id}", "per-page": 50}, headers=HEADERS, timeout=30)
        if r_c.status_code == 200:
            js = r_c.json()
            lw_cites["citing_count"] = js.get("meta", {}).get("count")
            lw_cites["works"] = [
                {"title": w.get("title"), "year": w.get("publication_year"), "doi": w.get("doi"), "cited_by_count": w.get("cited_by_count")}
                for w in js.get("results", [])
            ]
            print(f"[OA-CITES] Li & Whalley (2017): {lw_cites['citing_count']} citing works")

    payload = {
        "retrieved_utc": ts,
        "crossref": crossref_results,
        "openalex_queries": oa_results,
        "li_whalley_forward_citations": lw_cites,
    }
    out_path = RAW_DIR / "literature_verification_raw.json"
    raw_bytes = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
    out_path.write_bytes(raw_bytes)
    print(f"Saved {out_path} ({len(raw_bytes)} bytes, sha256={hashlib.sha256(raw_bytes).hexdigest()})")


if __name__ == "__main__":
    main()
