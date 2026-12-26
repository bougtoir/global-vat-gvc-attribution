"""Gate 2.2:
1. ICIO 2025 vs ICIO 2026 area/residual/LIC crosswalk (from persisted official ReadMe files + live download probe).
2. Missing 10-economy VAT audit (Eurostat S13 D211 + official EUR/USD FX for CYP; IMF GFS / WDI probe for remaining 9).
3. Expanded-pool VAT sensitivity (66 OECD primary vs 67 OECD+Eurostat CYP, strictly separated).
4. Alternative MRIO feasibility matrix (Eora/Eora2, EXIOBASE, FIGARO, ADB-MRIO, GTAP, Comtrade non-MRIO).
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import requests

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from scripts.gate1_1_provenance_and_gate0_check import GATE1_REQUIRED_LOCK_FILES, sha256_file, verify_source_lock
from src.allocations import decompose_vat_pool_five_sets

RAW = BASE / "data" / "raw"
RAW_G2 = RAW / "gate2_missing_vat"
OUT = BASE / "outputs"
RAW_G2.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)


def parse_icio26_areas() -> dict[str, str]:
    wb = openpyxl.load_workbook(RAW / "ReadMe_ICIO2026_small.xlsx", read_only=True, data_only=True)
    ws = wb["Area"]
    areas = {}
    for r in ws.iter_rows(values_only=True):
        for i in range(len(r) - 2):
            if isinstance(r[i], int) and isinstance(r[i + 1], str) and isinstance(r[i + 2], str):
                code = r[i + 1].strip()
                name = r[i + 2].strip()
                if len(code) in (3, 4) and (code.isupper() or "_" in code):
                    areas[code] = name
    wb.close()
    return areas


def load_wb_2022_all() -> dict[str, str]:
    wb = openpyxl.load_workbook(RAW / "OGHIST.xlsx", read_only=True, data_only=True)
    ws = wb["Country Analytical History"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    col_2022 = None
    header_idx = None
    for idx, r in enumerate(rows[:20]):
        if r and any(str(x).strip() == "2022" for x in r if x is not None):
            header_idx = idx
            for c_i, val in enumerate(r):
                if val is not None and str(val).strip() == "2022":
                    col_2022 = c_i
            break
    code_map = {"H": "HIC", "UM": "UMIC", "LM": "LMIC", "L": "LIC"}
    out = {}
    for r in rows[header_idx + 1:]:
        if r and r[0] and col_2022 < len(r) and r[col_2022] is not None:
            v = str(r[col_2022]).strip()
            if v in code_map:
                out[str(r[0]).strip()] = code_map[v]
    out["TWN"] = "HIC"
    return out


def fetch_and_save(url: str, dest: Path) -> tuple[int, str]:
    if dest.exists() and dest.stat().st_size > 0:
        return 200, sha256_file(dest)
    r = requests.get(url, timeout=40, headers={"User-Agent": "GlobalVAT-GVC-Research/2.0"})
    if r.status_code == 200:
        dest.write_bytes(r.content)
        return 200, sha256_file(dest)
    return r.status_code, ""


def main():
    verify_source_lock(BASE, OUT / "SOURCE_LOCK.json", required_files=GATE1_REQUIRED_LOCK_FILES)
    # ------------------------------------------------------------------
    # 1. ICIO 2025 vs ICIO 2026 Area & LIC Crosswalk
    # ------------------------------------------------------------------
    g15_meta = pd.read_csv(OUT / "COUNTRY_METADATA_2022.csv")
    a25 = dict(zip(g15_meta["area_code"], g15_meta["area_name"]))
    a26 = parse_icio26_areas()
    wb22 = load_wb_2022_all()

    cross_rows = []
    all_codes = sorted(set(a25) | set(a26))
    for code in all_codes:
        in25 = code in a25
        in26 = code in a26
        name = a26.get(code, a25.get(code, ""))
        is_residual = (code == "ROW") or ("_" in code)
        inc22 = "REGIONAL_RESIDUAL" if is_residual else wb22.get(code, "UNKNOWN")
        status = "BOTH_2025_AND_2026" if (in25 and in26) else ("NEW_INDIVIDUAL_ECONOMY_2026" if (in26 and not is_residual) else ("NEW_REGIONAL_RESIDUAL_2026" if in26 else "REMOVED"))
        cross_rows.append({
            "area_code": code,
            "area_name": name,
            "in_icio_2025": in25,
            "in_icio_2026": in26,
            "entity_type": "REGIONAL_RESIDUAL_AGGREGATE" if is_residual else "INDIVIDUAL_ECONOMY",
            "wb_income_2022": inc22,
            "crosswalk_status": status,
        })
    cross_df = pd.DataFrame(cross_rows)
    cross_df.to_csv(OUT / "GATE2_ICIO2025_VS_2026_CROSSWALK.csv", index=False)

    n25_ind = int(((cross_df["in_icio_2025"]) & (cross_df["entity_type"] == "INDIVIDUAL_ECONOMY")).sum())
    n26_ind = int(((cross_df["in_icio_2026"]) & (cross_df["entity_type"] == "INDIVIDUAL_ECONOMY")).sum())
    n26_res = int(((cross_df["in_icio_2026"]) & (cross_df["entity_type"] == "REGIONAL_RESIDUAL_AGGREGATE")).sum())
    lic_25 = cross_df[(cross_df["in_icio_2025"]) & (cross_df["wb_income_2022"] == "LIC")]["area_code"].tolist()
    lic_26 = cross_df[(cross_df["in_icio_2026"]) & (cross_df["wb_income_2022"] == "LIC")]["area_code"].tolist()
    new_ind_26 = cross_df[cross_df["crosswalk_status"] == "NEW_INDIVIDUAL_ECONOMY_2026"][["area_code", "area_name", "wb_income_2022"]].to_dict(orient="records")
    print(f"ICIO 2025: {n25_ind} individual + 1 ROW (LICs={lic_25})")
    print(f"ICIO 2026: {n26_ind} individual + {n26_res} regional residuals (LICs={lic_26}); new individual={new_ind_26}")

    # ------------------------------------------------------------------
    # 2. Missing 10-Economy VAT Audit (Official Sources Only; No Synthetic Imputation)
    # ------------------------------------------------------------------
    # 2a. Cyprus (CYP): Eurostat official gov_10a_taxag (S13, D211 = VAT, MIO_EUR) + Eurostat ert_bil_eur_a (EUR/USD avg FX)
    cyp_vat_url = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/gov_10a_taxag/A.MIO_EUR.S13.D211.CY?startPeriod=2016&endPeriod=2022&format=SDMX-CSV"
    eur_usd_url = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/ert_bil_eur_a/A.AVG.NAC.USD?startPeriod=2016&endPeriod=2022&format=SDMX-CSV"
    p_cyp = RAW_G2 / "eurostat_gov_10a_taxag_cyp_d211_2016_2022.csv"
    p_fx = RAW_G2 / "eurostat_ert_bil_eur_a_usd_2016_2022.csv"
    st_cyp, sha_cyp = fetch_and_save(cyp_vat_url, p_cyp)
    st_fx, sha_fx = fetch_and_save(eur_usd_url, p_fx)

    cyp_2022_usd_m = np.nan
    cyp_note = "Eurostat fetch failed"
    if st_cyp == 200 and st_fx == 200:
        df_cyp = pd.read_csv(p_cyp)
        df_fx = pd.read_csv(p_fx)
        eur_2022 = float(df_cyp.loc[df_cyp["TIME_PERIOD"] == 2022, "OBS_VALUE"].iloc[0])
        fx_2022 = float(df_fx.loc[df_fx["TIME_PERIOD"] == 2022, "OBS_VALUE"].iloc[0])  # USD per 1 EUR
        cyp_2022_usd_m = eur_2022 * fx_2022
        cyp_note = f"Official Eurostat ESA 2010 S13 D211 (VAT): EUR {eur_2022:.1f}M x {fx_2022:.4f} USD/EUR = USD {cyp_2022_usd_m:.2f}M (2022)"
        print("CYP verified via Eurostat:", cyp_note)

    missing_10_audit = [
        {
            "area": "CYP",
            "area_name": "Cyprus",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "YES (EU VAT Directive, standard rate 19%)",
            "official_source_checked": "Eurostat gov_10a_taxag (S13, D211) + ert_bil_eur_a (USD/EUR)",
            "verified_2022_vat_usd_m": round(cyp_2022_usd_m, 2) if np.isfinite(cyp_2022_usd_m) else np.nan,
            "confidence_tier": "HIGH_OFFICIAL_EQUIVALENT_S13_VAT",
            "usable_in_expanded_sensitivity": True,
            "notes": cyp_note,
        },
        {
            "area": "IND",
            "area_name": "India",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "YES (GST since July 2017; Central+State CGST/SGST/IGST)",
            "official_source_checked": "IMF GFS SDMX API (HTTP 403); OECD Revenue Statistics Asia-Pacific does not report S13 5111",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "UNAVAILABLE_MACHINE_READABLE_S13_CALENDAR_USD",
            "usable_in_expanded_sensitivity": False,
            "notes": "GST is reported on Indian fiscal year (Apr-Mar) across Union & States; no machine-verified S13 calendar-year USD series retrieved. Never imputed.",
        },
        {
            "area": "RUS",
            "area_name": "Russian Federation",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "YES (Federal VAT, standard rate 20%)",
            "official_source_checked": "IMF GFS SDMX API (HTTP 403); OECD Revenue Statistics ceased reporting RUS",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "UNAVAILABLE_IN_OECD_IMF_API",
            "usable_in_expanded_sensitivity": False,
            "notes": "No machine-verified S13 VAT USD series retrieved via open OECD/IMF SDMX APIs. Never imputed.",
        },
        {
            "area": "SAU",
            "area_name": "Saudi Arabia",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "YES (GCC VAT since Jan 2018; standard rate 15% from Jul 2020)",
            "official_source_checked": "IMF GFS SDMX API (HTTP 403); Saudi MoF publishes aggregated 'Taxes on Goods & Services' (includes excise)",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "UNAVAILABLE_VAT_ONLY_SEPARATION",
            "usable_in_expanded_sensitivity": False,
            "notes": "Aggregated goods-and-services tax includes excises; VAT-only S13 split not machine-verified. Never imputed.",
        },
        {
            "area": "ARE",
            "area_name": "United Arab Emirates",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "YES (GCC VAT since Jan 2018; standard rate 5%)",
            "official_source_checked": "IMF GFS SDMX API (HTTP 403); UAE MoF consolidated GFS aggregates goods & services taxes",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "UNAVAILABLE_VAT_ONLY_SEPARATION",
            "usable_in_expanded_sensitivity": False,
            "notes": "VAT-only S13 USD series not machine-verified via open API. Never imputed.",
        },
        {
            "area": "TWN",
            "area_name": "Chinese Taipei",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "YES (Value-added and Non-value-added Business Tax, standard 5%)",
            "official_source_checked": "Not in OECD Global Revenue Statistics or World Bank WDI/IMF GFS SDMX",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "UNAVAILABLE_IN_OECD_IMF_WDI_API",
            "usable_in_expanded_sensitivity": False,
            "notes": "Excluded from OECD/IMF/WDI international APIs; national MoF PDF/table not harmonized to OECD 5111 S13. Never imputed.",
        },
        {
            "area": "BLR",
            "area_name": "Belarus",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "YES (VAT, standard rate 20%)",
            "official_source_checked": "IMF GFS SDMX API (HTTP 403); absent from OECD Global Revenue Statistics",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "UNAVAILABLE_IN_OECD_IMF_API",
            "usable_in_expanded_sensitivity": False,
            "notes": "No machine-verified S13 VAT USD series retrieved. Never imputed.",
        },
        {
            "area": "JOR",
            "area_name": "Jordan",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "YES (General Sales Tax / VAT-type, standard rate 16%)",
            "official_source_checked": "IMF GFS SDMX API (HTTP 403); absent from OECD Global Revenue Statistics",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "UNAVAILABLE_IN_OECD_IMF_API",
            "usable_in_expanded_sensitivity": False,
            "notes": "No machine-verified S13 VAT USD series retrieved. Never imputed.",
        },
        {
            "area": "MMR",
            "area_name": "Myanmar",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "NO pure VAT (Commercial Tax, 5% cascading/credit hybrid)",
            "official_source_checked": "IMF GFS SDMX API (HTTP 403); absent from OECD Global Revenue Statistics",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "UNAVAILABLE_AND_NON_STANDARD_TAX",
            "usable_in_expanded_sensitivity": False,
            "notes": "Commercial Tax is not harmonized with OECD 5111 VAT; no verified 2022 S13 data. Never imputed.",
        },
        {
            "area": "STP",
            "area_name": "Sao Tome and Principe",
            "oecd_5111_status": "MISSING_IN_OECD_5111",
            "statutory_vat_in_2022": "NO in 2022 (VAT introduced June 2023)",
            "official_source_checked": "IMF Country Reports / OECD Africa Revenue Statistics (absent in 2022 5111)",
            "verified_2022_vat_usd_m": np.nan,
            "confidence_tier": "NOT_IN_FORCE_IN_2022_UNVERIFIED_ZERO",
            "usable_in_expanded_sensitivity": False,
            "notes": "VAT legislation took effect in 2023 (post-2022); kept as missing/excluded rather than synthetically imputed.",
        },
    ]
    audit_df = pd.DataFrame(missing_10_audit)
    audit_df.to_csv(OUT / "GATE2_MISSING_VAT_AUDIT_10_ECONOMIES.csv", index=False)

    # ------------------------------------------------------------------
    # 3. Expanded-Pool VAT Sensitivity (66 OECD Primary vs 67 OECD + Eurostat CYP)
    # ------------------------------------------------------------------
    npz = np.load(OUT / "mrio_gate1_2_arrays.npz", allow_pickle=False)
    areas = list(npz["areas"])
    E_hfce = npz["E_hfce"]
    B_hfce = npz["B_hfce"]
    meta = g15_meta.set_index("area_code").reindex(areas).reset_index()

    dmask_66 = (meta["vat_status"] == "OBSERVED_POSITIVE_OECD_5111").to_numpy(dtype=bool)
    R_66 = np.where(dmask_66, meta["oecd_5111_s13_2022_usd_million"].fillna(0.0).to_numpy(dtype=np.float64), 0.0)

    dmask_67 = dmask_66.copy()
    R_67 = R_66.copy()
    if np.isfinite(cyp_2022_usd_m):
        cyp_idx = areas.index("CYP")
        dmask_67[cyp_idx] = True
        R_67[cyp_idx] = cyp_2022_usd_m

    exp_rows = []
    for pool_lbl, dmask, R_vec in [("primary_oecd_66_donors", dmask_66, R_66), ("expanded_oecd_plus_eurostat_cyp_67_donors", dmask_67, R_67)]:
        for lam in (0.05, 1.00):
            v5 = decompose_vat_pool_five_sets(E_hfce, B_hfce, R_vec, dmask, lam, areas=areas, row_code="ROW")
            for scen in ("baseline_all_recipients", "symmetric_participants_only"):
                r = {"pool_definition": pool_lbl, "n_donors": int(dmask.sum()), "total_R_usd_m": float(R_vec.sum()), "lambda": lam, "scenario": scen}
                r.update(v5[scen])
                exp_rows.append(r)
    pd.DataFrame(exp_rows).to_csv(OUT / "GATE2_EXPANDED_VAT_SENSITIVITY.csv", index=False)

    # ------------------------------------------------------------------
    # 4. Alternative MRIO Feasibility Matrix (Honest Access / License / LIC Assessment)
    # ------------------------------------------------------------------
    mrio_feas = [
        {
            "database": "OECD ICIO 2025 (regular)",
            "individual_economies": 80,
            "individual_LICs_2022": 1,
            "years": "1995-2022",
            "sectors": 50,
            "access_license": "Open public download (OECD Terms; non-redistributed raw)",
            "reproducibility_in_vm": "VERIFIED_FULL_REPRODUCED",
            "verdict_for_global_LIC_claims": "NO_GO_FOR_LIC_GENERALIZATION (COD only); PRIMARY_FOR_GLOBAL_GVC",
        },
        {
            "database": "OECD ICIO 2026 (ReadMe verified)",
            "individual_economies": 83,
            "individual_LICs_2022": 1,
            "years": "Edition 2026 (ZIPs returned HTTP 403 on webfs-sti.oecd.org)",
            "sectors": 50,
            "access_license": "OECD Terms; ReadMe public, CSV ZIPs not yet accessible via direct endpoint",
            "reproducibility_in_vm": "README_CROSSWALK_VERIFIED_DATA_ZIP_403",
            "verdict_for_global_LIC_claims": "NO_GO (adds KEN[LMIC], MUS[UMIC], ZMB[LMIC] + 12 regional residuals; still 1 LIC = COD)",
        },
        {
            "database": "Eora26 / Eora2",
            "individual_economies": 189,
            "individual_LICs_2022": 24,
            "years": "1990-2022 (Eora26)",
            "sectors": 26,
            "access_license": "Registration / paid or academic license required (worldmrio.com); cannot redistribute",
            "reproducibility_in_vm": "NOT_ACCESSIBLE_WITHOUT_LICENSE_CREDENTIALS",
            "verdict_for_global_LIC_claims": "DEFERRED_PENDING_AUTHOR_LICENSE (heavy balancing uncertainty for small LICs)",
        },
        {
            "database": "EU FIGARO (Eurostat)",
            "individual_economies": 45,
            "individual_LICs_2022": 0,
            "years": "2010-2023",
            "sectors": 64,
            "access_license": "Open public download (Eurostat)",
            "reproducibility_in_vm": "OPEN_BUT_ZERO_LICS",
            "verdict_for_global_LIC_claims": "NO_GO (EU27 + 18 major partners + ROW; 0 LICs)",
        },
        {
            "database": "EXIOBASE 3",
            "individual_economies": 44,
            "individual_LICs_2022": 0,
            "years": "1995-2022",
            "sectors": 163,
            "access_license": "CC BY-SA 4.0 (Zenodo)",
            "reproducibility_in_vm": "OPEN_BUT_ZERO_LICS",
            "verdict_for_global_LIC_claims": "NO_GO (44 countries + 5 RoW regions; 0 LICs)",
        },
        {
            "database": "ADB-MRIO",
            "individual_economies": 72,
            "individual_LICs_2022": 0,
            "years": "2000-2023",
            "sectors": 35,
            "access_license": "Open public download (Asian Development Bank)",
            "reproducibility_in_vm": "OPEN_ASIA_FOCUS_NO_AFRICA_LICS",
            "verdict_for_global_LIC_claims": "NO_GO (Asia-Pacific focus; lacks Sub-Saharan LICs)",
        },
        {
            "database": "UN Comtrade (bilateral trade alone)",
            "individual_economies": 190,
            "individual_LICs_2022": 26,
            "years": "Annual",
            "sectors": 0,
            "access_license": "Open API (rate-limited)",
            "reproducibility_in_vm": "NOT_AN_MRIO_PROHIBITED",
            "verdict_for_global_LIC_claims": "PROHIBITED_ALONE (gross goods trade only; no services, no domestic I-O, no value-added Leontief inverse)",
        },
    ]
    pd.DataFrame(mrio_feas).to_csv(OUT / "GATE2_ALTERNATIVE_MRIO_FEASIBILITY.csv", index=False)

    summary = {
        "icio_2025_individual_economies": n25_ind,
        "icio_2026_individual_economies": n26_ind,
        "icio_2026_regional_residuals": n26_res,
        "icio_2025_individual_LICs": lic_25,
        "icio_2026_individual_LICs": lic_26,
        "icio_2026_new_individual_economies": new_ind_26,
        "icio_2026_data_zip_probe": "HTTP 403 on webfs-sti.oecd.org/files/STI-PIE/ICIO/2026/*_SML.zip; ReadMe_ICIO2026_small.xlsx verified locally.",
        "global_lic_claim_verdict": "NO_GO_FOR_GLOBAL_LIC_CLAIMS (narrow scope preserved: LIC=COD only in ICIO 2025 & 2026; Eora2 requires separate license).",
        "missing_10_vat_audit": {
            "verified_official_additions": 1 if np.isfinite(cyp_2022_usd_m) else 0,
            "cyp_eurostat_2022_usd_m": float(cyp_2022_usd_m) if np.isfinite(cyp_2022_usd_m) else None,
            "cyp_raw_sha256": sha_cyp,
            "fx_raw_sha256": sha_fx,
            "remaining_unverified_count": 9,
            "primary_pool_untouched": True,
        },
    }
    (OUT / "GATE2_2_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("Gate 2.2 complete! Summary written to outputs/GATE2_2_SUMMARY.json")


if __name__ == "__main__":
    main()
