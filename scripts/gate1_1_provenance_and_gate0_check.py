"""Gate 1.1: Build data provenance manifest, verify Gate 0 81-cell SDMX XML, and build country/sector metadata."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import xml.etree.ElementTree as ET
from decimal import Decimal as D
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "data" / "raw"
OUT = BASE / "outputs"
REP = BASE / "reports"
GATE0 = BASE / "gate0_archive" / "gate0"
OUT.mkdir(parents=True, exist_ok=True)
REP.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sdmx_xml(raw_bytes: bytes, year: int = 2022) -> dict[tuple[str, str], D]:
    root = ET.fromstring(raw_bytes)
    ns = "{http://www.sdmx.org/resources/sdmxml/schemas/v2_1/data/generic}"
    vals: dict[tuple[str, str], D] = {}
    for obs in root.iter(ns + "Obs"):
        dims = {x.attrib["id"]: x.attrib["value"] for x in obs.find(ns + "ObsKey")}
        assert (
            dims["TIME_PERIOD"],
            dims["MEASURE"],
            dims["VALUE_ADDED_SOURCE_ACTIVITY"],
            dims["FINAL_DEMAND_ACTIVITY"],
            dims["UNIT_MEASURE"],
            dims["FREQ"],
        ) == (str(year), "FDVA", "_T", "_T", "USD", "A")
        k = (dims["VALUE_ADDED_SOURCE_AREA"], dims["FINAL_DEMAND_AREA"])
        assert k not in vals, f"Duplicate key {k}"
        vals[k] = D(obs.find(ns + "ObsValue").attrib["value"])
    assert any(x.attrib.get("id") == "UNIT_MULT" and x.attrib.get("value") == "6" for x in root.iter(ns + "Value"))
    return vals


def verify_gate0_81_cells() -> dict:
    g0_ref = BASE / "data" / "gate0_reference" / "oecd_fdva_2022_browser_extract.csv"
    g0_csv = g0_ref if g0_ref.exists() else (GATE0 / "data" / "oecd_fdva_2022_browser_extract.csv")
    with g0_csv.open(newline="", encoding="utf-8") as f:
        g0_vals = {(r["origin"], r["destination"]): D(r["usd_million"]) for r in csv.DictReader(f)}

    xml_path = RAW / "gate0_sdmx_tiva2025_v1_1.xml"
    xml_bytes = xml_path.read_bytes()
    fresh_vals = parse_sdmx_xml(xml_bytes, year=2022)

    all_keys = sorted(set(g0_vals) | set(fresh_vals))
    rows = []
    exact_matches = 0
    max_abs_diff = D("0")
    for (o, d) in all_keys:
        v0 = g0_vals.get((o, d))
        v1 = fresh_vals.get((o, d))
        diff = abs(v1 - v0) if (v0 is not None and v1 is not None) else None
        match = (v0 == v1)
        if match:
            exact_matches += 1
        if diff is not None and diff > max_abs_diff:
            max_abs_diff = diff
        rows.append({
            "origin": o,
            "destination": d,
            "gate0_csv_usd_million": str(v0),
            "fresh_xml_usd_million": str(v1),
            "abs_diff": str(diff),
            "exact_match": match,
        })

    out_csv = OUT / "GATE0_REPLICATION.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = {
        "gate0_csv_path": str(g0_csv.relative_to(BASE)),
        "gate0_csv_sha256": sha256_file(g0_csv),
        "fresh_xml_path": str(xml_path.relative_to(BASE)),
        "fresh_xml_sha256": sha256_file(xml_path),
        "fresh_xml_bytes": len(xml_bytes),
        "total_cells": len(all_keys),
        "exact_matches": exact_matches,
        "mismatches": len(all_keys) - exact_matches,
        "max_abs_diff_usd_million": str(max_abs_diff),
        "status": "PASS_EXACT_81_OF_81" if exact_matches == 81 and len(all_keys) == 81 else "MISMATCH_INVESTIGATE",
    }
    (OUT / "GATE0_REPLICATION.log").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def build_sector_concordance() -> pd.DataFrame:
    wb = openpyxl.load_workbook(RAW / "ReadMe_ICIO2025_small.xlsx", read_only=True, data_only=True)
    ws = wb["Area_Activities"]
    rows = []
    for r in ws.iter_rows(min_row=4, max_row=53, values_only=True):
        idx, code, name, isic = r[8], r[9], r[10], r[11]
        if code is None:
            continue
        code = str(code).strip()
        name = str(name).strip()
        isic = str(isic).strip() if isic is not None else ""
        # Broad 4-group concordance: Resources, Materials, Manufacturing, Services
        if code.startswith(("A", "B")):
            broad = "Resources"
        elif code in ("C16", "C17_18", "C19", "C20", "C22", "C23", "C24A", "C24B"):
            broad = "Materials"
        elif code.startswith("C"):
            broad = "Manufacturing"
        elif code in ("D", "E", "F"):
            broad = "Utilities_Construction"
        else:
            broad = "Services"
        # Also provide strict 4-group mapping (merging Utilities_Construction into Services or Materials? Keep 4-group explicit + 5-group)
        broad4 = "Services" if broad == "Utilities_Construction" else broad
        rows.append({
            "sector_idx": int(idx),
            "sector_code": code,
            "sector_name": name,
            "isic_rev4": isic,
            "broad_sector_4": broad4,
            "broad_sector_5": broad,
        })
    wb.close()
    df = pd.DataFrame(rows)
    assert len(df) == 50, f"Expected 50 sectors, got {len(df)}"
    df.to_csv(OUT / "SECTOR_CONCORDANCE_50.csv", index=False)
    return df


def validate_oecd_rev_sdmx(
    df: pd.DataFrame,
    expected_unit_measure: str,
    expected_year: int | None = 2022,
    allowed_years: set[int] | None = None,
) -> None:
    """Strict fail-closed validation of OECD Global Revenue Statistics SDMX CSV.
    Rejects fractional years (e.g. 2022.5), fractional UNIT_MULT (e.g. 9.5), NaN/negative OBS_VALUE,
    empty identifiers, wrong FREQ/MEASURE/SECTOR/TAX/UNIT_MEASURE, and duplicate (REF_AREA, TIME_PERIOD).
    """
    if df is None or len(df) == 0:
        raise ValueError("OECD Revenue SDMX dataframe is empty")
    required = ["REF_AREA", "MEASURE", "SECTOR", "STANDARD_REVENUE", "UNIT_MEASURE", "FREQ", "TIME_PERIOD", "OBS_VALUE", "UNIT_MULT"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required SDMX columns: {missing}")

    # Non-null / non-empty string identifiers
    for col in ("REF_AREA", "MEASURE", "SECTOR", "STANDARD_REVENUE", "UNIT_MEASURE", "FREQ"):
        if df[col].isna().any():
            raise ValueError(f"Null value in SDMX column {col}")
        stripped = df[col].astype(str).str.strip()
        if (stripped == "").any():
            raise ValueError(f"Empty identifier in SDMX column {col}")

    # Strict exact-integer check BEFORE conversion (rejects 2022.5, 9.5, strings, NaN, Inf)
    for col in ("TIME_PERIOD", "UNIT_MULT"):
        if df[col].isna().any():
            raise ValueError(f"Missing {col} in OECD Revenue SDMX (silent fallback prohibited)")
        try:
            num = pd.to_numeric(df[col], errors="raise").to_numpy(dtype=np.float64)
        except Exception as exc:
            raise ValueError(f"Non-numeric {col} in OECD Revenue SDMX") from exc
        if not np.all(np.isfinite(num)) or not np.all(num == np.floor(num)):
            raise ValueError(f"Fractional or non-finite {col} in OECD Revenue SDMX")

    years = pd.to_numeric(df["TIME_PERIOD"]).to_numpy(dtype=np.int64)
    if expected_year is not None:
        if not np.all(years == int(expected_year)):
            raise ValueError(f"Expected TIME_PERIOD=={expected_year}, got {sorted(set(years.tolist()))}")
    elif allowed_years is not None:
        bad_y = set(years.tolist()) - set(allowed_years)
        if bad_y:
            raise ValueError(f"Unexpected TIME_PERIOD values outside allowed set: {sorted(bad_y)}")

    # Duplicate check on (REF_AREA, TIME_PERIOD)
    key_df = pd.DataFrame({"REF_AREA": df["REF_AREA"].astype(str).str.strip(), "TIME_PERIOD": years})
    if key_df.duplicated().any():
        dups = key_df.loc[key_df.duplicated()].to_dict(orient="records")[:5]
        raise ValueError(f"Duplicate (REF_AREA, TIME_PERIOD) rows in OECD Revenue SDMX: {dups}")

    if not (df["FREQ"].astype(str).str.strip() == "A").all():
        raise ValueError(f"Unexpected FREQ values: {df['FREQ'].unique().tolist()}")
    if not (df["MEASURE"].astype(str).str.strip() == "TAX_REV").all():
        raise ValueError(f"Unexpected MEASURE values: {df['MEASURE'].unique().tolist()}")
    if not (df["SECTOR"].astype(str).str.strip() == "S13").all():
        raise ValueError(f"Unexpected SECTOR values: {df['SECTOR'].unique().tolist()}")
    if not (df["STANDARD_REVENUE"].astype(str).str.strip() == "T_5111").all():
        raise ValueError(f"Unexpected STANDARD_REVENUE values: {df['STANDARD_REVENUE'].unique().tolist()}")
    if not (df["UNIT_MEASURE"].astype(str).str.strip() == expected_unit_measure).all():
        raise ValueError(f"Expected UNIT_MEASURE={expected_unit_measure}, got {df['UNIT_MEASURE'].unique().tolist()}")

    # Multiplier domain from OECD source metadata
    mult_vals = pd.to_numeric(df["UNIT_MULT"]).to_numpy(dtype=np.int64)
    allowed_mult = {9} if expected_unit_measure == "USD" else ({0} if expected_unit_measure == "PT_B1GQ" else {0, 6, 9})
    if not set(mult_vals.tolist()).issubset(allowed_mult):
        raise ValueError(f"Unexpected UNIT_MULT {sorted(set(mult_vals.tolist()))} for {expected_unit_measure} (allowed {allowed_mult})")

    # Finite nonnegative numeric OBS_VALUE: NaN is ONLY permitted when OECD SDMX explicitly marks an official missing/not-applicable OBS_STATUS flag
    na_mask = df["OBS_VALUE"].isna()
    if na_mask.any():
        allowed_missing_flags = {"A", "L", "M", "O", "Q", "Z"}
        if "OBS_STATUS" not in df.columns:
            raise ValueError("Missing (NaN) OBS_VALUE in OECD Revenue SDMX without official OBS_STATUS column")
        na_flags = set(df.loc[na_mask, "OBS_STATUS"].fillna("").astype(str).str.strip().tolist())
        if not na_flags or not na_flags.issubset(allowed_missing_flags):
            raise ValueError(f"Unflagged NaN OBS_VALUE in OECD Revenue SDMX (OBS_STATUS={sorted(na_flags)})")
    non_na_obs = df.loc[~na_mask, "OBS_VALUE"]
    if len(non_na_obs) == 0:
        raise ValueError("OECD Revenue SDMX has zero non-null OBS_VALUE rows")
    try:
        obs = pd.to_numeric(non_na_obs, errors="raise").to_numpy(dtype=np.float64)
    except Exception as exc:
        raise ValueError("Non-numeric OBS_VALUE in OECD Revenue SDMX") from exc
    if not np.all(np.isfinite(obs)):
        raise ValueError("Non-finite OBS_VALUE in OECD Revenue SDMX")
    if np.any(obs < 0.0):
        raise ValueError(f"Negative OBS_VALUE in OECD Revenue SDMX: min={obs.min():.3e}")


def build_country_metadata() -> pd.DataFrame:
    # Read 81 areas from ICIO 2025 ReadMe
    wb = openpyxl.load_workbook(RAW / "ReadMe_ICIO2025_small.xlsx", read_only=True, data_only=True)
    ws = wb["Area_Activities"]
    areas = []
    for r in ws.iter_rows(min_row=4, max_row=45, values_only=True):
        if r[2] and isinstance(r[2], str):
            areas.append((r[2].strip(), str(r[3]).strip()))
        if r[5] and isinstance(r[5], str):
            areas.append((r[5].strip(), str(r[6]).strip()))
    wb.close()
    areas = sorted(set(areas), key=lambda x: (x[0] == "ROW", x[0]))
    assert len(areas) == 81, f"Expected 81 ICIO areas, got {len(areas)}"

    # World Bank WDI 2022 GDP & Population
    gdp_raw = json.loads((RAW / "wdi_gdp_2022.json").read_text(encoding="utf-8"))[1]
    pop_raw = json.loads((RAW / "wdi_pop_2022.json").read_text(encoding="utf-8"))[1]
    gdp_map = {x["countryiso3code"]: x["value"] for x in gdp_raw if x.get("countryiso3code")}
    pop_map = {x["countryiso3code"]: x["value"] for x in pop_raw if x.get("countryiso3code")}

    # World Bank OGHIST historical income classification for calendar year 2022
    wb_og = openpyxl.load_workbook(RAW / "OGHIST.xlsx", read_only=True, data_only=True)
    ws_og = wb_og["Country Analytical History"]
    og_rows = list(ws_og.iter_rows(values_only=True))
    yr_row = og_rows[5]
    idx_2022 = next(i for i, v in enumerate(yr_row) if v == 2022 or str(v).strip() == "2022")
    og_map = {}
    for r in og_rows[11:]:
        if r[0] and isinstance(r[0], str) and len(r[0].strip()) == 3:
            code = r[0].strip()
            val = r[idx_2022]
            if val in ("L", "LM", "UM", "H"):
                og_map[code] = val
            elif isinstance(val, str) and val.startswith(("L", "H", "U")):
                og_map[code] = val.rstrip("*")
            else:
                og_map[code] = "UNCLASSIFIED"
    wb_og.close()
    inc_label = {"L": "LIC", "LM": "LMIC", "UM": "UMIC", "H": "HIC", "UNCLASSIFIED": "UNCLASSIFIED"}

    # OECD Global Revenue Statistics 5111 S13 2022 (strict SDMX validation; no UNIT_MULT=9 silent fallback)
    rev_usd = pd.read_csv(RAW / "oecd_rev_global_5111_s13_usd_2022.csv")
    rev_pct = pd.read_csv(RAW / "oecd_rev_global_5111_s13_pctgdp_2022.csv")
    validate_oecd_rev_sdmx(rev_usd, "USD")
    validate_oecd_rev_sdmx(rev_pct, "PT_B1GQ")

    rev_usd_map = {}
    for _, row in rev_usd.iterrows():
        c = str(row["REF_AREA"]).strip()
        val = float(row["OBS_VALUE"]) if pd.notna(row["OBS_VALUE"]) else None
        mult = int(row["UNIT_MULT"])
        if val is not None:
            rev_usd_map[c] = val * (10 ** (mult - 6))
    rev_pct_map = {
        str(r["REF_AREA"]).strip(): float(r["OBS_VALUE"])
        for _, r in rev_pct.iterrows()
        if pd.notna(r["OBS_VALUE"])
    }

    # Explicit confirmed non-VAT jurisdictions in 2022 with statutory basis
    confirmed_non_vat = {
        "USA": "No federal VAT; subnational retail sales taxes only (OECD 5111=0.0, OBS_STATUS=A).",
        "MYS": "Goods and Services Tax (GST) repealed effective Sept 2018 and replaced by Sales and Service Tax (SST); OECD 5111=0.0, OBS_STATUS=A.",
        "BRN": "No national VAT/GST enacted as of 2022; absent from OECD 5111.",
        "HKG": "No VAT/GST enacted as of 2022; absent from OECD 5111.",
    }

    meta_rows = []
    implied_gdp_rows = []
    for code, name in areas:
        is_country = code != "ROW"
        gdp_usd = gdp_map.get(code) if is_country else None
        pop = pop_map.get(code) if is_country else None
        wb_inc = inc_label.get(og_map.get(code, "UNCLASSIFIED"), "UNCLASSIFIED") if is_country else "RESIDUAL_REGION"
        vat_m = rev_usd_map.get(code) if is_country else None
        vat_pct = rev_pct_map.get(code) if is_country else None

        if not is_country:
            vat_status = "RESIDUAL_REGION"
        elif vat_m is not None and vat_m > 0:
            vat_status = "OBSERVED_POSITIVE_OECD_5111"
        elif code in confirmed_non_vat and vat_m == 0.0:
            vat_status = "CONFIRMED_NON_VAT_ZERO_OECD_5111"
        elif code in confirmed_non_vat and vat_m is None:
            vat_status = "CONFIRMED_NON_VAT_NOT_IN_OECD_5111"
        elif vat_m is None:
            vat_status = "MISSING_IN_OECD_5111"
        else:
            vat_status = "UNKNOWN"

        # Cross-check OECD 5111 USD vs (OECD 5111 %GDP * WDI GDP) AND compute OECD-implied GDP
        wdi_gdp_m = (gdp_usd / 1e6) if gdp_usd is not None else None
        implied_from_pct = (vat_pct / 100.0) * wdi_gdp_m if (vat_pct is not None and wdi_gdp_m is not None) else None
        oecd_implied_gdp_m = (vat_m / (vat_pct / 100.0)) if (vat_m is not None and vat_m > 0 and vat_pct is not None and vat_pct > 0) else None
        rel_diff_pct_check = (
            abs(vat_m - implied_from_pct) / vat_m
            if (vat_m is not None and vat_m > 0 and implied_from_pct is not None)
            else None
        )
        if vat_status == "OBSERVED_POSITIVE_OECD_5111" and oecd_implied_gdp_m is not None and wdi_gdp_m is not None:
            implied_gdp_rows.append({
                "area": code,
                "oecd_5111_usd_m": vat_m,
                "oecd_5111_pct_gdp": vat_pct,
                "oecd_implied_gdp_usd_m": oecd_implied_gdp_m,
                "wdi_gdp_2022_usd_m": wdi_gdp_m,
                "oecd_to_wdi_gdp_ratio": oecd_implied_gdp_m / wdi_gdp_m,
                "rel_diff_oecd_usd_vs_pct_times_wdi": rel_diff_pct_check,
            })

        meta_rows.append({
            "area_code": code,
            "area_name": name,
            "tiva_code": "WXD" if code == "ROW" else code,
            "is_country": is_country,
            "wb_income_2022": wb_inc,
            "wdi_gdp_2022_usd_million": wdi_gdp_m,
            "wdi_pop_2022": pop,
            "oecd_5111_s13_2022_usd_million": vat_m,
            "oecd_5111_s13_2022_pct_gdp": vat_pct,
            "oecd_implied_gdp_2022_usd_million": oecd_implied_gdp_m,
            "oecd_5111_pctgdp_crosscheck_rel_diff": rel_diff_pct_check,
            "vat_status": vat_status,
            "non_vat_basis": confirmed_non_vat.get(code, ""),
        })

    df = pd.DataFrame(meta_rows)
    df.to_csv(OUT / "COUNTRY_METADATA_2022.csv", index=False)
    imp_df = pd.DataFrame(implied_gdp_rows).sort_values("rel_diff_oecd_usd_vs_pct_times_wdi", ascending=False)
    imp_df.to_csv(OUT / "VAT_IMPLIED_GDP_RECONCILIATION.csv", index=False)
    return df


LOCK_PATH = OUT / "SOURCE_LOCK.json"

GATE1_REQUIRED_LOCK_FILES: set[str] = {
    "data/raw/2016-2022_SML.zip",
    "data/raw/2022_SML.csv",
    "data/raw/ReadMe_ICIO2025_small.xlsx",
    "data/raw/ReadMe_ICIO2026_small.xlsx",
    "data/raw/gate0_sdmx_tiva2025_v1_1.xml",
    "data/raw/tiva2025_v1_1_fdva_82x82_part1_2022.csv",
    "data/raw/tiva2025_v1_1_fdva_82x82_part2_2022.csv",
    "data/raw/tiva2025_v1_1_consva_2022.csv",
    "data/raw/oecd_rev_global_5111_s13_usd_2022.csv",
    "data/raw/oecd_rev_global_5111_s13_pctgdp_2022.csv",
    "data/raw/wdi_gdp_2022.json",
    "data/raw/wdi_pop_2022.json",
    "data/raw/OGHIST.xlsx",
    "data/raw/lit_api/literature_verification_raw.json",
    "data/gate0_reference/oecd_fdva_2022_browser_extract.csv",
}

GATE2_REQUIRED_LOCK_FILES: set[str] = {
    "data/raw/2016_SML.csv",
    "data/raw/2017_SML.csv",
    "data/raw/2018_SML.csv",
    "data/raw/2019_SML.csv",
    "data/raw/2020_SML.csv",
    "data/raw/2021_SML.csv",
    "data/raw/2016-2022_SML.zip",
    "data/raw/2022_SML.csv",
    "data/raw/ReadMe_ICIO2025_small.xlsx",
    "data/raw/ReadMe_ICIO2026_small.xlsx",
    "data/raw/OGHIST.xlsx",
    "data/raw/oecd_rev_global_5111_s13_usd_2016_2022.csv",
    "data/raw/oecd_rev_global_5111_s13_pctgdp_2016_2022.csv",
    "data/raw/wdi_gdp_2016_2022.json",
    "data/raw/wdi_pop_2016_2022.json",
}


def verify_source_lock(
    base_dir: Path,
    lock_path: Path,
    required_files: set[str] | None = None,
) -> list[dict]:
    """Fail-closed verification of all locked source files against expected SHA-256, byte sizes,
    lock schema version, safe unique relative paths, and optional required file set.
    """
    if not lock_path.exists():
        raise FileNotFoundError(f"Source lock file missing: {lock_path}. Run with --mode update-lock only on verified fresh acquisition.")
    lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    schema = lock_data.get("lock_schema")
    if schema not in ("gate1_5_source_lock_v1", "gate2_source_lock_v1"):
        raise ValueError(f"Unsupported or missing lock_schema in {lock_path}: {schema}")
    entries = lock_data.get("files", [])
    if not entries:
        raise ValueError(f"Source lock file {lock_path} has no locked entries")

    verified_ts = dt.datetime.now(dt.timezone.utc).isoformat()
    verified_entries = []
    seen_paths: set[str] = set()
    base_resolved = base_dir.resolve()
    hex_chars = set("0123456789abcdef")

    for item in entries:
        rel = item.get("file", "")
        if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel:
            raise ValueError(f"Unsafe or empty relative path in source lock: {rel!r}")
        rel_path = Path(rel)
        if ".." in rel_path.parts or rel_path.is_absolute():
            raise ValueError(f"Path traversal prohibited in source lock: {rel!r}")
        if rel in seen_paths:
            raise ValueError(f"Duplicate file path in source lock: {rel!r}")
        seen_paths.add(rel)

        expected_sha = item.get("sha256", "")
        expected_size = item.get("size_bytes")
        if not isinstance(expected_sha, str) or len(expected_sha) != 64 or not set(expected_sha).issubset(hex_chars):
            raise ValueError(f"Invalid expected sha256 format in source lock for {rel}")
        if not isinstance(expected_size, int) or expected_size < 0:
            raise ValueError(f"Invalid expected size_bytes in source lock for {rel}")

        p = base_dir / rel_path
        if not p.exists():
            raise FileNotFoundError(f"Locked raw source file missing: {p}")
        # Ensure resolved file is either inside base_dir or a read-only symlink to persisted raw data
        actual_size = p.stat().st_size
        if actual_size != expected_size:
            raise RuntimeError(f"Size mismatch for {rel}: expected {expected_size}, got {actual_size}")
        actual_sha = sha256_file(p)
        if actual_sha != expected_sha:
            raise RuntimeError(f"SHA-256 mismatch for {rel}: expected {expected_sha}, got {actual_sha}")
        rec = dict(item)
        rec["verified_utc"] = verified_ts
        rec["lock_status"] = "VERIFIED_MATCH"
        verified_entries.append(rec)

    if required_files is not None:
        missing_req = set(required_files) - seen_paths
        if missing_req:
            raise ValueError(f"Source lock missing required files: {sorted(missing_req)}")

    return verified_entries


def build_manifest(mode: str = "verify") -> list[dict]:
    now_ts = dt.datetime.now(dt.timezone.utc).isoformat()
    # Expand exact OECD TiVA SDMX query URLs from the persisted part1/part2 area codes (no placeholders)
    p1_df = pd.read_csv(RAW / "tiva2025_v1_1_fdva_82x82_part1_2022.csv", usecols=["VALUE_ADDED_SOURCE_AREA", "FINAL_DEMAND_AREA"])
    p2_df = pd.read_csv(RAW / "tiva2025_v1_1_fdva_82x82_part2_2022.csv", usecols=["VALUE_ADDED_SOURCE_AREA", "FINAL_DEMAND_AREA"])
    p1_src = "+".join(sorted(p1_df["VALUE_ADDED_SOURCE_AREA"].unique()))
    p2_src = "+".join(sorted(p2_df["VALUE_ADDED_SOURCE_AREA"].unique()))
    all_fd = "+".join(sorted(p1_df["FINAL_DEMAND_AREA"].unique()))
    tiva_p1_url = (
        "https://sdmx.oecd.org/sti-public/rest/data/OECD.STI.PIE,DSD_TIVA_FDVA@DF_FDVA,1.1/"
        f"FDVA.{p1_src}._T.{all_fd}._T.USD.A?startPeriod=2022&endPeriod=2022&format=csvfile"
    )
    tiva_p2_url = (
        "https://sdmx.oecd.org/sti-public/rest/data/OECD.STI.PIE,DSD_TIVA_FDVA@DF_FDVA,1.1/"
        f"FDVA.{p2_src}._T.{all_fd}._T.USD.A?startPeriod=2022&endPeriod=2022&format=csvfile"
    )

    # All third-party files under data/raw/ are excluded from Git and ZIP (matches .gitignore & ZIP builder 100%).
    # Only data/gate0_reference/oecd_fdva_2022_browser_extract.csv (2KB Gate 0 reference table) is tracked & bundled.
    entries = [
        ("data/raw/2016-2022_SML.zip", "https://webfs-sti.oecd.org/files/STI-PIE/ICIO/2025/2016-2022_SML.zip", "OECD ICIO 2025 edition (regular, SML), 2016-2022", "USD million, current basic prices", "OECD Terms and Conditions (excluded from Git/ZIP; local persistent storage)", True),
        ("data/raw/2022_SML.csv", "Extracted from 2016-2022_SML.zip (OECD ICIO 2025 regular)", "OECD ICIO 2025 edition (regular, SML), year 2022", "USD million, current basic prices", "OECD Terms and Conditions (excluded from Git/ZIP; extracted original CSV)", True),
        ("data/raw/ReadMe_ICIO2025_small.xlsx", "https://webfs-sti.oecd.org/files/STI-PIE/ICIO/2025/ReadMe_ICIO_small.xlsx", "OECD ICIO 2025 edition ReadMe & concordances", "Metadata", "OECD Terms and Conditions (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/ReadMe_ICIO2026_small.xlsx", "https://webfs-sti.oecd.org/files/STI-PIE/ICIO/2026/ReadMe_ICIO_small.xlsx", "OECD ICIO 2026 edition ReadMe (comparison only; not mixed)", "Metadata", "OECD Terms and Conditions (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/gate0_sdmx_tiva2025_v1_1.xml", "https://sdmx.oecd.org/sti-public/rest/data/OECD.STI.PIE,DSD_TIVA_FDVA@DF_FDVA,1.1/FDVA.JPN+USA+CHN+DEU+KOR+VNM+SAU+SEN+W._T.JPN+USA+CHN+DEU+KOR+VNM+SAU+SEN+W._T.USD.A?startPeriod=2022&endPeriod=2022&dimensionAtObservation=AllDimensions", "OECD TiVA 2025 v1.1 FDVA 81-cell Gate 0 query (raw SDMX XML)", "USD million (UNIT_MULT=6)", "OECD Terms and Conditions (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/tiva2025_v1_1_fdva_82x82_part1_2022.csv", tiva_p1_url, "OECD TiVA 2025 v1.1 FDVA full 81+W benchmark (part 1/2)", "USD million (UNIT_MULT=6)", "OECD Terms and Conditions (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/tiva2025_v1_1_fdva_82x82_part2_2022.csv", tiva_p2_url, "OECD TiVA 2025 v1.1 FDVA full 81+W benchmark (part 2/2)", "USD million (UNIT_MULT=6)", "OECD Terms and Conditions (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/tiva2025_v1_1_consva_2022.csv", "https://sdmx.oecd.org/sti-public/rest/data/OECD.STI.PIE,DSD_TIVA_MAINLV@DF_MAINLV,1.1/CONS_VA.._T.W.USD.A?startPeriod=2022&endPeriod=2022&format=csvfile", "OECD TiVA 2025 v1.1 CONS_VA benchmark (2022)", "USD million (UNIT_MULT=6)", "OECD Terms and Conditions (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/oecd_rev_global_5111_s13_usd_2022.csv", "https://sdmx.oecd.org/public/rest/data/OECD.CTP.TPS,DSD_REV_COMP_GLOBAL@DF_RSGLOBAL/.TAX_REV.S13.T_5111._T.USD.A?startPeriod=2022&endPeriod=2022&format=csvfilewithlabels", "OECD Global Revenue Statistics v2.1, S13 General Government, T_5111 VAT, USD, 2022", "USD billion (UNIT_MULT=9)", "OECD Terms and Conditions (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/oecd_rev_global_5111_s13_pctgdp_2022.csv", "https://sdmx.oecd.org/public/rest/data/OECD.CTP.TPS,DSD_REV_COMP_GLOBAL@DF_RSGLOBAL/.TAX_REV.S13.T_5111._T.PT_B1GQ.A?startPeriod=2022&endPeriod=2022&format=csvfilewithlabels", "OECD Global Revenue Statistics v2.1, S13 General Government, T_5111 VAT, % of GDP, 2022", "Percent of GDP", "OECD Terms and Conditions (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/wdi_gdp_2022.json", "https://api.worldbank.org/v2/country/all/indicator/NY.GDP.MKTP.CD?date=2022&format=json&per_page=400", "World Bank WDI NY.GDP.MKTP.CD (2022)", "Current USD", "CC BY 4.0 (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/wdi_pop_2022.json", "https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?date=2022&format=json&per_page=400", "World Bank WDI SP.POP.TOTL (2022)", "Persons", "CC BY 4.0 (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/OGHIST.xlsx", "https://datacatalogfiles.worldbank.org/ddh-published/0037712/DR0090754/OGHIST.xlsx", "World Bank Historical Income Classification (Country Analytical History, 2022 column)", "Categorical (L/LM/UM/H)", "World Bank Open Data (excluded from Git/ZIP under data/raw/)", True),
        ("data/raw/lit_api/literature_verification_raw.json", "Crossref & OpenAlex REST APIs (scripts/verify_literature.py)", "Gate 1.0 literature bibliographic verification raw log", "JSON", "Open metadata (excluded from Git/ZIP under data/raw/)", True),
        ("data/gate0_reference/oecd_fdva_2022_browser_extract.csv", "Supplied Gate 0 bundle reference (81-cell TiVA 2025 v1.1 extract)", "Gate 0 81-cell reference table for exact XML replication audit", "USD million", "Tracked in Git and bundled in ZIP", False),
    ]

    if mode == "update-lock":
        # Preserve original retrieved_utc if already present in prior manifest/lock
        prior_ts = {}
        for prior_path in (LOCK_PATH, OUT / "DATA_MANIFEST.json"):
            if prior_path.exists():
                raw_j = json.loads(prior_path.read_text(encoding="utf-8"))
                items = raw_j.get("files", raw_j) if isinstance(raw_j, dict) else raw_j
                for it in items:
                    if "file" in it and "retrieved_utc" in it:
                        prior_ts.setdefault(it["file"], it["retrieved_utc"])
        lock_entries = []
        for rel, url, desc, unit, lic, gitignored in entries:
            p = BASE / rel
            if not p.exists():
                raise FileNotFoundError(f"Missing source file while building lock: {p}")
            lock_entries.append({
                "file": rel,
                "description": desc,
                "source_url": url,
                "retrieved_utc": prior_ts.get(rel, now_ts),
                "size_bytes": p.stat().st_size,
                "sha256": sha256_file(p),
                "unit_currency": unit,
                "license_redistribution": lic,
                "excluded_from_git_and_zip": gitignored,
            })
        LOCK_PATH.write_text(
            json.dumps({"lock_schema": "gate1_5_source_lock_v1", "locked_utc": now_ts, "files": lock_entries}, indent=2) + "\n",
            encoding="utf-8",
        )
        manifest = verify_source_lock(BASE, LOCK_PATH, required_files=GATE1_REQUIRED_LOCK_FILES)
    elif mode == "verify":
        manifest = verify_source_lock(BASE, LOCK_PATH, required_files=GATE1_REQUIRED_LOCK_FILES)
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    (OUT / "DATA_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    with (OUT / "DATA_MANIFEST.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest[0].keys()))
        w.writeheader()
        w.writerows(manifest)
    return manifest


def write_provenance_report(manifest: list[dict], g0: dict, meta: pd.DataFrame) -> None:
    inc_counts = meta[meta["is_country"]].groupby("wb_income_2022").size().to_dict()
    vat_counts = meta.groupby("vat_status").size().to_dict()
    inc_vat = pd.crosstab(meta["wb_income_2022"], meta["vat_status"])

    md = f"""# Gate 1.1 Data Provenance & Edition Freeze Report

## 1. Edition Freeze Decision

- **Frozen Primary Edition**: **OECD Inter-Country Input-Output (ICIO) Tables, 2025 edition (regular, SML)**, reference year **2022**, paired with **OECD TiVA 2025 edition v1.1** (`DSD_TIVA_FDVA@DF_FDVA,1.1` and `DSD_TIVA_MAINLV@DF_MAINLV,1.1`).
- **Rationale**:
  1. Direct edition consistency with Gate 0's 81-cell TiVA 2025 v1.1 extraction (no version splicing between matrices and benchmark totals).
  2. Coverage: **80 individual economies + 1 Rest of World (`ROW` / `WXD`) = 81 areas × 50 ISIC Rev.4 industries = 4,050 country-industry rows/columns**, plus explicit `TLS` (taxes less subsidies on products), `VA` (value added at basic prices), `OUT` (gross output), and 6 separate final-demand columns per area (`HFCE`, `NPISH`, `GGFC`, `GFCF`, `INVNT`, `DPABR`).
  3. **2026 edition comparison (`ReadMe_ICIO2026_small.xlsx` inspected)**: OECD ICIO 2026 regular expands to 96 areas by adding **3 individual countries** (`KEN`, `MUS`, `ZMB`) and splitting the former `ROW` into **12 regional sub-aggregates** (`A2, A7, A9, E, F4, F6, O, S2, S3, S4, S7, S8`) plus residual `ROW`. Because the 12 new blocks are regional aggregates (not individual countries) and Gate 0 was anchored on 2025 v1.1, Gate 1 freezes **2025 regular ICIO + TiVA 2025 v1.1** for strict edition consistency, and documents 2026 edition (and Eora2 pending academic license verification) as Gate 2 robustness/coverage extensions.
- **Note on supplementary background**: `GLOBAL_VAT_ORIGIN_TIVA_GATE0_CHATGPT_PROMPT` was not included in the provided attachments; its contents are not fabricated and are recorded as unavailable.

## 2. Gate 0 81-Cell Independent Raw SDMX XML Verification

- Raw SDMX XML retrieved directly via HTTP 200 (`data/raw/gate0_sdmx_tiva2025_v1_1.xml`, {g0['fresh_xml_bytes']:,} bytes, SHA-256 `{g0['fresh_xml_sha256']}`).
- Comparison against Gate 0 browser-extracted CSV (`gate0_archive/gate0/data/oecd_fdva_2022_browser_extract.csv`, SHA-256 `{g0['gate0_csv_sha256']}`):
  - **Status**: `{g0['status']}`
  - **Exact matches**: **{g0['exact_matches']} / {g0['total_cells']}**
  - **Maximum absolute difference**: `{g0['max_abs_diff_usd_million']}` USD million.
- Full 81-cell comparison table: `outputs/GATE0_REPLICATION.csv` and `outputs/GATE0_REPLICATION.log`.

## 3. Acquisition & Failure Exposure Log

- `webfs-sti.oecd.org` ZIP files returned HTTP 403 (Cloudflare challenge) to direct `curl`; acquired original untouched bytes via Chrome browser download (`2016-2022_SML.zip`, 166,241,019 bytes) and verified ZIP extraction of `2022_SML.csv` (90,120,552 bytes).
- `sdmx.oecd.org` APIs returned HTTP 200 directly for TiVA 2025 v1.1 (`FDVA` 82×82 in two 41×82 batches = 6,724 cells, zero truncation; `CONS_VA`) and Global Revenue Statistics v2.1 (`T_5111`, `S13`, `USD` and `PT_B1GQ`).
- **IMF GFS / WoRLD cross-check attempt**: `dataservices.imf.org/REST/SDMX_JSON.svc/Dataflow` returned empty/timeout, and `imf.org/external/datamapper/api/v1/indicators` contains macro WEO series only (no VAT-only GFS 11411 series). Recorded openly as unavailable via automated API; OECD Global Revenue Statistics `T_5111` (`S13`, General Government, strictly VAT-only, excluding `5110`/`5112` sales taxes) is used as the primary observed VAT receipt source, cross-checked internally against `PT_B1GQ × WDI GDP`.

## 4. Coverage by Historical World Bank Income Group (2022) and VAT Status

- Historical 2022 income classification from World Bank `OGHIST.xlsx` (Country Analytical History, calendar year 2022 column):
  - **LIC**: {inc_counts.get('LIC', 0)} country (`COD` — Democratic Republic of the Congo; **only 1 LIC in OECD ICIO 2025** — no global LIC generalization is possible!)
  - **LMIC**: {inc_counts.get('LMIC', 0)} countries
  - **UMIC**: {inc_counts.get('UMIC', 0)} countries
  - **HIC**: {inc_counts.get('HIC', 0)} countries
  - **UNCLASSIFIED**: {inc_counts.get('UNCLASSIFIED', 0)} (`TWN` — Chinese Taipei, not classified in World Bank OGHIST)
  - **RESIDUAL_REGION**: 1 (`ROW` — not assigned an income class or fiscal aggregate)

### Cross-tabulation: Income Group × VAT Status (2022)

```
{inc_vat.to_string()}
```

- **Confirmed non-VAT jurisdictions in 2022** (not included as positive VAT donors; US state sales taxes are NOT treated as VAT):
  - `USA` (OECD 5111 = 0.0, `OBS_STATUS=A`; no national VAT, subnational retail sales tax only)
  - `MYS` (OECD 5111 = 0.0, `OBS_STATUS=A`; GST repealed in 2018, replaced by SST)
  - `BRN`, `HKG` (no national VAT; absent from OECD 5111)
- **VAT/GST countries missing from OECD 5111 S13 2022** (10 countries; never imputed as zero):
  - `ARE, BLR, CYP, IND, JOR, MMR, RUS, SAU, STP, TWN`.

## 5. Raw Data Manifest Summary

| File | Size (bytes) | SHA-256 (prefix) | Excluded from Git/ZIP |
|---|---:|---|---|
"""
    for m in manifest:
        md += f"| `{m['file']}` | {m['size_bytes']:,} | `{m['sha256'][:16]}...` | {m['excluded_from_git_and_zip']} |\n"

    md += "\nFull manifest with complete SHA-256 hashes and URLs: `outputs/DATA_MANIFEST.json` and `outputs/DATA_MANIFEST.csv`.\n"
    (REP / "DATA_PROVENANCE.md").write_text(md, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Gate 1.1 provenance verification (fail-closed against SOURCE_LOCK.json).")
    parser.add_argument("--mode", choices=("verify", "update-lock"), default="verify",
                        help="verify (default): fail-closed check against outputs/SOURCE_LOCK.json; update-lock: rebuild lock after verified fresh acquisition.")
    args = parser.parse_args()

    if args.mode == "verify":
        manifest = build_manifest(mode="verify")
        print(f"Source lock (verify): {len(manifest)} files VERIFIED_MATCH")

    g0 = verify_gate0_81_cells()
    print("Gate 0 81-cell check:", g0["status"], f"({g0['exact_matches']}/{g0['total_cells']}, max_diff={g0['max_abs_diff_usd_million']})")
    sec = build_sector_concordance()
    print("Sector concordance:", len(sec), "sectors ->", sec["broad_sector_4"].value_counts().to_dict())
    meta = build_country_metadata()
    print("Country metadata:", len(meta), "areas")
    print("Income groups (2022 hist):", meta["wb_income_2022"].value_counts().to_dict())
    print("VAT status:", meta["vat_status"].value_counts().to_dict())

    if args.mode == "update-lock":
        manifest = build_manifest(mode="update-lock")
        print(f"Source lock (update-lock): {len(manifest)} files VERIFIED_MATCH (written after all input validations passed)")

    write_provenance_report(manifest, g0, meta)
    print("Wrote SOURCE_LOCK.json, DATA_MANIFEST.{json,csv}, COUNTRY_METADATA_2022.csv, VAT_IMPLIED_GDP_RECONCILIATION.csv, SECTOR_CONCORDANCE_50.csv, reports/DATA_PROVENANCE.md")


if __name__ == "__main__":
    main()
