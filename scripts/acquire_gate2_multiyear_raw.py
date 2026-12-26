"""Gate 2.1: Persist raw multi-year (2016-2022) public datasets into data/raw/ WITHOUT overwriting
any frozen Gate 1.5 raw files, validate OECD SDMX fail-closed, and build GATE2_SOURCE_LOCK.json.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd
import requests

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from scripts.gate1_1_provenance_and_gate0_check import sha256_file, validate_oecd_rev_sdmx

RAW = BASE / "data" / "raw"
OUT = BASE / "outputs"
RAW.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

YEARS = list(range(2016, 2023))


def download_if_missing(url: str, dest: Path, accept: str | None = None) -> dict:
    if dest.exists() and dest.stat().st_size > 0:
        return {
            "file": f"data/raw/{dest.name}",
            "url": url,
            "status": "EXISTING_PRESERVED",
            "size_bytes": dest.stat().st_size,
            "sha256": sha256_file(dest),
            "http_headers": {"Accept": accept} if accept else {},
            "retrieved_utc": dt.datetime.fromtimestamp(dest.stat().st_mtime, tz=dt.timezone.utc).isoformat(),
        }
    headers = {"User-Agent": "GlobalVAT-GVC-Research/2.0"}
    if accept:
        headers["Accept"] = accept
    r = requests.get(url, headers=headers, timeout=120)
    r.raise_for_status()
    dest.write_bytes(r.content)
    return {
        "file": f"data/raw/{dest.name}",
        "url": url,
        "status": "DOWNLOADED_NEW",
        "size_bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
        "http_headers": {"Accept": accept, "Content-Type": r.headers.get("Content-Type", "")},
        "retrieved_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
    }


def main():
    records = []

    # 1. Extract 2016..2021_SML.csv from persisted 2016-2022_SML.zip (NEVER overwrite frozen 2022_SML.csv)
    zip_path = RAW / "2016-2022_SML.zip"
    if not zip_path.exists():
        raise FileNotFoundError(f"Missing persisted ICIO archive: {zip_path}")
    with zipfile.ZipFile(zip_path) as zf:
        for yr in range(2016, 2022):
            member = f"{yr}_SML.csv"
            dest = RAW / member
            if not dest.exists():
                print(f"Extracting {member} from {zip_path.name}...")
                zf.extract(member, path=RAW)
            records.append({
                "file": f"data/raw/{member}",
                "url": "https://www.oecd.org/content/dam/oecd/en/data/datasets/inter-country-input-output-tables/2016-2022_SML.zip",
                "extraction_command": f"unzip -n data/raw/2016-2022_SML.zip {member} -d data/raw/",
                "license": "OECD Terms and Conditions (non-redistributed raw; local persisted copy)",
                "size_bytes": dest.stat().st_size,
                "sha256": sha256_file(dest),
                "retrieved_utc": dt.datetime.fromtimestamp(dest.stat().st_mtime, tz=dt.timezone.utc).isoformat(),
                "excluded_from_git_and_zip": True,
            })

    # Include frozen 2022_SML.csv by referencing its existing lock entry
    g15_lock = json.loads((OUT / "SOURCE_LOCK.json").read_text(encoding="utf-8"))
    g15_by_file = {x["file"]: x for x in g15_lock["files"]}
    for frozen_rel in ("data/raw/2016-2022_SML.zip", "data/raw/2022_SML.csv", "data/raw/ReadMe_ICIO2025_small.xlsx", "data/raw/ReadMe_ICIO2026_small.xlsx", "data/raw/OGHIST.xlsx"):
        rec = dict(g15_by_file[frozen_rel])
        records.append(rec)

    # 2. Acquire OECD Global Revenue Statistics T_5111 S13 for 2016-2022 (USD and PT_B1GQ)
    url_usd = "https://sdmx.oecd.org/public/rest/data/OECD.CTP.TPS,DSD_REV_COMP_GLOBAL@DF_RSGLOBAL/.TAX_REV.S13.T_5111._T.USD.A?startPeriod=2016&endPeriod=2022&format=csvfilewithlabels"
    url_pct = "https://sdmx.oecd.org/public/rest/data/OECD.CTP.TPS,DSD_REV_COMP_GLOBAL@DF_RSGLOBAL/.TAX_REV.S13.T_5111._T.PT_B1GQ.A?startPeriod=2016&endPeriod=2022&format=csvfilewithlabels"

    p_usd = RAW / "oecd_rev_global_5111_s13_usd_2016_2022.csv"
    p_pct = RAW / "oecd_rev_global_5111_s13_pctgdp_2016_2022.csv"
    r_usd = download_if_missing(url_usd, p_usd)
    r_pct = download_if_missing(url_pct, p_pct)

    # Fail-closed SDMX validation across 2016-2022
    df_usd = pd.read_csv(p_usd)
    df_pct = pd.read_csv(p_pct)
    validate_oecd_rev_sdmx(df_usd, "USD", expected_year=None, allowed_years=set(YEARS))
    validate_oecd_rev_sdmx(df_pct, "PT_B1GQ", expected_year=None, allowed_years=set(YEARS))
    print(f"Validated OECD 5111 USD 2016-2022: {len(df_usd)} rows, years={sorted(df_usd['TIME_PERIOD'].unique().tolist())}")
    print(f"Validated OECD 5111 PT_B1GQ 2016-2022: {len(df_pct)} rows, years={sorted(df_pct['TIME_PERIOD'].unique().tolist())}")

    for rec in (r_usd, r_pct):
        rec["license"] = "OECD Terms and Conditions (public SDMX API)"
        rec["excluded_from_git_and_zip"] = True
        records.append(rec)

    # 3. Acquire World Bank WDI GDP and Population for 2016-2022 (single page per_page=20000; verify pages==1)
    url_gdp = "https://api.worldbank.org/v2/country/all/indicator/NY.GDP.MKTP.CD?date=2016:2022&format=json&per_page=20000"
    url_pop = "https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?date=2016:2022&format=json&per_page=20000"
    p_gdp = RAW / "wdi_gdp_2016_2022.json"
    p_pop = RAW / "wdi_pop_2016_2022.json"
    r_gdp = download_if_missing(url_gdp, p_gdp)
    r_pop = download_if_missing(url_pop, p_pop)

    for p, label in ((p_gdp, "WDI GDP"), (p_pop, "WDI POP")):
        payload = json.loads(p.read_text(encoding="utf-8"))
        meta = payload[0]
        if int(meta.get("pages", 0)) != 1:
            raise RuntimeError(f"{label} response was truncated across {meta.get('pages')} pages!")
        print(f"Validated {label} 2016-2022: {len(payload[1])} records (pages=1, complete)")

    for rec in (r_gdp, r_pop):
        rec["license"] = "CC BY 4.0 (World Bank WDI)"
        rec["excluded_from_git_and_zip"] = True
        records.append(rec)

    # Write Gate 2 dedicated source lock and manifest (Gate 1.5 SOURCE_LOCK.json stays untouched)
    lock_obj = {
        "lock_schema": "gate2_source_lock_v1",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "note": "Gate 2 multi-year (2016-2022) source lock. Preserves frozen Gate 1.5 SOURCE_LOCK.json untouched.",
        "files": records,
    }
    (OUT / "GATE2_SOURCE_LOCK.json").write_text(json.dumps(lock_obj, indent=2) + "\n", encoding="utf-8")
    pd.DataFrame([
        {
            "file": r["file"],
            "size_bytes": r["size_bytes"],
            "sha256": r["sha256"],
            "retrieved_utc": r.get("retrieved_utc", "unknown"),
            "url": r.get("url", ""),
            "excluded_from_git_and_zip": r.get("excluded_from_git_and_zip", True),
        }
        for r in records
    ]).to_csv(OUT / "GATE2_DATA_MANIFEST.csv", index=False)
    print(f"Wrote outputs/GATE2_SOURCE_LOCK.json and GATE2_DATA_MANIFEST.csv ({len(records)} files).")


if __name__ == "__main__":
    main()
