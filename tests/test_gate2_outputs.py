"""Gate 2 comprehensive automated verification tests (2.1 multi-year, 2.2 coverage/missing VAT,
2.3 bounded tax-base sensitivity & prior-art audit, 2.L design separation).
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "outputs"
REP = BASE / "reports"


def test_gate2_1_multiyear_invariance_and_completeness():
    g21 = json.loads((OUT / "GATE2_1_SUMMARY.json").read_text(encoding="utf-8"))
    wdf = pd.read_csv(OUT / "GATE2_MULTIYEAR_WORLD_5SET.csv")
    vdf = pd.read_csv(OUT / "GATE2_MULTIYEAR_VAT_CLEARING.csv")
    cdf = pd.read_parquet(OUT / "GATE2_MULTIYEAR_COUNTRY_PANEL.parquet")
    idf = pd.read_csv(OUT / "GATE2_MULTIYEAR_INCOME_GROUPS.csv")
    sdf = pd.read_csv(OUT / "GATE2_MULTIYEAR_SECTORS_5GROUP.csv")

    assert g21["years"] == list(range(2016, 2023))
    assert g21["gate1_5_2022_invariance_max_diff_usd_m"] < 1e-4
    assert len(cdf) == 7 * 81
    assert set(wdf["year"].unique()) == set(range(2016, 2023))
    assert set(wdf["basis"].unique()) == {
        "HFCE_strict_VA",
        "HFCE_plus_NPISH_strict_VA",
        "HFCE_plus_NPISH_plus_DPABR_strict_VA",
        "ALL_FD_strict_VA",
        "HFCE_VA_plus_TLS",
    }
    assert set(idf["classification_mode"].unique()) == {"fixed_2022", "contemporaneous"}
    assert len(sdf) == 7 * 5

    # Ensure MYS GST years (2016-2018) are classified as OBSERVED_POSITIVE_OECD_5111, not CONFIRMED_NON_VAT
    st_df = pd.read_csv(OUT / "GATE2_VAT_STATUS_2016_2022.csv")
    mys_16_18 = st_df[(st_df["area"] == "MYS") & (st_df["year"].isin([2016, 2017, 2018]))]
    assert (mys_16_18["vat_status"] == "OBSERVED_POSITIVE_OECD_5111").all()
    assert (mys_16_18["oecd_5111_usd_m"] > 0).all()
    mys_19_22 = st_df[(st_df["area"] == "MYS") & (st_df["year"].isin([2019, 2020, 2021, 2022]))]
    assert (mys_19_22["vat_status"] == "CONFIRMED_NON_VAT").all()

    # Check common vs all-observed donor panels & 5-lambda linearity across all 7 years
    assert set(vdf["donor_panel"].unique()) == {"common_balanced_donors", "all_observed_donors"}
    assert {round(float(x), 2) for x in vdf["lambda"].unique()} == {0.0, 0.01, 0.05, 0.10, 1.00}
    assert len(vdf) == 7 * 2 * 5 * 2  # 140 rows
    v0 = vdf[vdf["lambda"] == 0.0]
    assert np.allclose(v0["cross_border_total_C_D_E_usd_m"], 0.0, atol=1e-12)


def test_gate2_2_icio2026_lic_and_missing_vat_separation():
    g22 = json.loads((OUT / "GATE2_2_SUMMARY.json").read_text(encoding="utf-8"))
    xdf = pd.read_csv(OUT / "GATE2_ICIO2025_VS_2026_CROSSWALK.csv")
    mdf = pd.read_csv(OUT / "GATE2_MISSING_VAT_AUDIT_10_ECONOMIES.csv")
    edf = pd.read_csv(OUT / "GATE2_EXPANDED_VAT_SENSITIVITY.csv")

    assert g22["icio_2025_individual_economies"] == 80
    assert g22["icio_2026_individual_economies"] == 83
    assert g22["icio_2026_regional_residuals"] == 13
    assert g22["icio_2025_individual_LICs"] == ["COD"]
    assert g22["icio_2026_individual_LICs"] == ["COD"]
    assert len(mdf) == 10
    assert int(mdf["usable_in_expanded_sensitivity"].sum()) == 1  # CYP only
    assert set(edf["pool_definition"].unique()) == {"primary_oecd_66_donors", "expanded_oecd_plus_eurostat_cyp_67_donors"}
    # Ensure regional residuals are never tagged as individual economies
    res_rows = xdf[xdf["area_code"].str.contains("_") | (xdf["area_code"] == "ROW")]
    assert (res_rows["entity_type"] == "REGIONAL_RESIDUAL_AGGREGATE").all()


def test_gate2_3_tax_base_scenarios_and_country_table():
    tdf = pd.read_csv(OUT / "GATE2_TAX_BASE_SENSITIVITY.csv")
    ldf = pd.read_csv(OUT / "GATE2_TAX_BASE_TOP_NET_LOSERS.csv")
    cdf = pd.read_csv(OUT / "GATE2_TAX_BASE_COUNTRY_ALLOCATIONS.csv")
    pdf = pd.read_csv(OUT / "GATE2_PRIOR_ART_FULLTEXT_AUDIT.csv")

    assert len(tdf) == 6
    assert len(ldf) == 6 * 5
    assert len(cdf) == 6 * 81
    # Pure mathematical validity (descriptive >50% check lives in tests/test_descriptive_hypotheses.py)
    assert ((tdf["vat_lam05_base_DE_share_pct"] >= 0.0) & (tdf["vat_lam05_base_DE_share_pct"] <= 100.0)).all()
    assert (
        tdf["n_donor_net_gainers_O_vs_D"]
        + tdf["n_donor_net_losers_O_vs_D"]
        + tdf["n_donor_net_ties_O_vs_D"]
        == 66
    ).all()
    assert (
        tdf["n_donor_sym_net_gainers_O_vs_D"]
        + tdf["n_donor_sym_net_losers_O_vs_D"]
        + tdf["n_donor_sym_net_ties_O_vs_D"]
        == 66
    ).all()
    # Non-donor conditional nets must remain NaN (never zero-filled)
    non_don = cdf[~cdf["is_observed_vat_donor"]]
    assert non_don["lam05_base_net_O_vs_D_usd_m"].isna().all()
    assert non_don["lam05_sym_net_O_vs_D_usd_m"].isna().all()
    # Prior-art citation integrity guards: w23167 must never appear as a DOI; CFC 2026 & Li & Whalley w17919 must be present
    assert len(pdf) >= 14
    assert not pdf["doi_or_id"].astype(str).str.contains("w23167|23167", case=False).any()
    assert "PA01_CFC_SouthCentre_2026" in set(pdf["cite_id"])
    assert "PA02_Li_Whalley_2012_2017" in set(pdf["cite_id"])
    assert "PA03_Michelena_et_al_2026" in set(pdf["cite_id"])


def test_gate2_5_determinism_and_solver_diagnostics():
    g21 = json.loads((OUT / "GATE2_1_SUMMARY.json").read_text(encoding="utf-8"))
    # Ensure runtime timing is separated from deterministic summary JSON
    assert "total_runtime_sec" not in g21
    for yr_rec in g21["year_audits"].values():
        assert "solve_sec" not in yr_rec
    diag = pd.read_csv(OUT / "GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv")
    assert set(diag["year"].tolist()) == set(range(2016, 2023))
    assert (diag["zero_output_violations"] == 0).all()
    assert (diag["rho_A"] < 1.0).all()
    assert (diag["adjoint_rel_res"] < 1e-12).all()
    assert (diag["forward_max_abs_diff"] < 1e-6).all()
    assert (diag["gmres_max_abs_diff"] < 1e-3).all()
    # Verify CSV and Parquet country panels agree exactly
    c_pq = pd.read_parquet(OUT / "GATE2_MULTIYEAR_COUNTRY_PANEL.parquet")
    c_csv = pd.read_csv(OUT / "GATE2_MULTIYEAR_COUNTRY_PANEL.csv")
    assert len(c_pq) == len(c_csv) == 7 * 81
    assert np.allclose(c_pq["B_j_hfce_usd_m"], c_csv["B_j_hfce_usd_m"], rtol=1e-12, atol=1e-8)


def test_gate2_5_cross_report_roundtrip_and_no_stale_claims():
    en = (REP / "GATE2_REPORT.md").read_text(encoding="utf-8")
    ja = (REP / "EXECUTIVE_SUMMARY_JA.md").read_text(encoding="utf-8")
    g23 = json.loads((OUT / "GATE2_3_SUMMARY.json").read_text(encoding="utf-8"))
    rng = g23["illustrative_sensitivity_range_lam05_baseline"]

    # Stale/false strings from prior draft must never reappear
    for bad in (">58%", "-$316.9M", ">= 84.0%", "65–66 Donors"):
        assert bad not in en, f"Stale string {bad!r} found in GATE2_REPORT.md"
        assert bad not in ja, f"Stale string {bad!r} found in EXECUTIVE_SUMMARY_JA.md"

    # Exact CSV-derived range tokens must appear in BOTH EN & JA reports
    for tok in (
        f"{rng['DE_share_min_pct']:.2f}%",
        f"{rng['DE_share_max_pct']:.2f}%",
        f"{rng['lmic_donor_net_min_usd_m']:+.2f}M",
        f"{rng['lmic_donor_net_max_usd_m']:+.2f}M",
        "83.95%",
    ):
        assert tok in en, f"Expected CSV-derived token {tok!r} missing from GATE2_REPORT.md"
        assert tok in ja, f"Expected CSV-derived token {tok!r} missing from EXECUTIVE_SUMMARY_JA.md"


def test_gate2_L_design_documents_and_protocol_present():
    for fn in [
        "GATE2_PROTOCOL.md",
        "GATE2_0_REMEDIATION.md",
        "GATE2_REPORT.md",
        "EXECUTIVE_SUMMARY_JA.md",
        "TARIFF_ON_LABEL_DESIGN.md",
        "CONSUMER_STUDY_PROTOCOL_DRAFT.md",
    ]:
        p = REP / fn
        assert p.exists() and p.stat().st_size > 1000, f"Missing or empty report: {fn}"
    tol_txt = (REP / "TARIFF_ON_LABEL_DESIGN.md").read_text(encoding="utf-8")
    for tok in ("Japan", "42%", "Vietnam", "28%", "Korea", "18%", "Unverified", "12%"):
        assert tok in tol_txt, f"Missing required fictional mock example token {tok!r} in TARIFF_ON_LABEL_DESIGN.md"
