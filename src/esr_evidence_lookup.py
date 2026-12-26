"""Typed, zero-hardcode dynamic evidence lookup for the ESR working manuscript.

All empirical statistics cited in the manuscript abstract, body text, captions,
tables, and disclosures are loaded dynamically from frozen outputs/ artifacts.
Accepts an arbitrary `outputs_dir` so disposable perturbation audits can swap
source CSV/JSON files without touching frozen production outputs.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class EsrEvidence:
    # 2022 Headline Five-Set (HFCE strict VA/x, current nominal USD)
    world_B_2022_usd_m: float
    world_B_2022_usd_t: float
    world_foreign_VA_2022_usd_t: float
    foreign_share_2022_pct: float
    set_A_2022_usd_b: float
    set_A_2022_pct_B: float
    set_B_2022_usd_b: float
    set_B_2022_pct_B: float
    set_C_2022_usd_b: float
    set_C_2022_pct_B: float
    set_D_2022_usd_b: float
    set_D_2022_pct_B: float
    set_D_2022_pct_for: float
    set_E_2022_usd_b: float
    set_E_2022_pct_B: float
    set_E_2022_pct_for: float
    set_DE_2022_usd_b: float
    set_DE_2022_pct_B: float
    set_DE_2022_pct_for: float
    set_DE_excl_ROW_2022_pct_for: float
    set_E_pct_direct_imp_2022: float

    # 2016-2022 Multi-year Five-Set & Rank Stability
    n_years: int
    de_for_min_pct: float
    de_for_max_pct: float
    de_excl_row_min_pct: float
    de_excl_row_max_pct: float
    pre_covid_de_mean_pct: float
    covid_de_mean_pct: float
    tau10_half_l1_OD_2022_usd_b: float
    tau10_half_l1_OS_2022_usd_b: float
    sign_reversals_S_vs_O_2022: int
    min_spearman_OD_net_vs_2022: float
    min_spearman_OS_net_vs_2022: float
    min_sign_agree_OD_vs_2022_pct: float
    n_income_reclassifications: int

    # TiVA & Solver Diagnostics
    tiva_world_rel_diff_va_plus_tls_pct: float
    tiva_pearson_r_va_plus_tls: float
    tiva_n_cells: int
    solver_years_passed: int
    solver_max_rho_A: float
    solver_max_adjoint_rel_res: float
    solver_max_forward_diff: float
    solver_max_gmres_diff: float
    n_zero_output_2022: int

    # Observed OECD 5111 VAT Pool (2016-2022)
    n_donors_all_obs_2022: int
    n_donors_common: int
    vat_R_all_obs_2022_usd_b: float
    vat_R_common_2022_usd_b: float
    vat_gdp_share_2022_pct: float
    vat_hfce_share_2022_pct: float
    vat_lam05_all_base_cb_2022_usd_b: float
    vat_lam05_all_base_de_2022_usd_b: float
    vat_lam05_all_base_de_pct_2022: float
    vat_lam05_all_sym_cb_2022_usd_b: float
    vat_lam05_all_sym_de_2022_usd_b: float
    vat_lam05_all_sym_de_pct_2022: float
    vat_lam05_com_base_cb_2022_usd_b: float
    vat_lam05_com_sym_cb_2022_usd_b: float

    # Cyprus 67-donor Expanded Sensitivity & ICIO 2026
    cyp_eurostat_2022_usd_m: float
    exp67_lam05_base_cb_usd_b: float
    exp67_lam05_base_de_pct: float
    exp67_lam05_sym_cb_usd_b: float
    exp67_lam05_sym_de_pct: float
    remaining_unverified_vat_economies: int
    icio2025_indiv_econ: int
    icio2026_indiv_econ: int
    icio2026_reg_residuals: int

    # S0-S5 Illustrative Taxability Proxies (Baseline & Symmetric)
    scen_base_cb_min_usd_b: float
    scen_base_cb_max_usd_b: float
    scen_base_de_min_pct: float
    scen_base_de_max_pct: float
    scen_sym_cb_min_usd_b: float
    scen_sym_cb_max_usd_b: float
    scen_sym_de_min_pct: float
    scen_sym_de_max_pct: float
    scen_base_losers_min: int
    scen_base_losers_max: int
    scen_sym_losers_min: int
    scen_sym_losers_max: int
    scen_lmic_base_net_min_usd_m: float
    scen_lmic_base_net_max_usd_m: float
    scen_lmic_sym_net_min_usd_m: float
    scen_lmic_sym_net_max_usd_m: float
    scen_lmic_base_gross_min_usd_m: float
    scen_lmic_base_gross_max_usd_m: float
    scen_lmic_sym_gross_min_usd_m: float
    scen_lmic_sym_gross_max_usd_m: float
    scen_lmic_base_gross_by_id: dict[str, float]
    scen_lmic_sym_gross_by_id: dict[str, float]
    scen_lmic_sym_pos_count: int
    scen_lmic_base_pos_count: int
    n_lmic_total: int
    n_lmic_donors_2022: int
    n_lmic_non_donors_2022: int


def load_esr_evidence(outputs_dir: Path) -> EsrEvidence:
    out = Path(outputs_dir)
    with (out / "GATE1_3_SUMMARY.json").open(encoding="utf-8") as f:
        g13 = json.load(f)
    with (out / "GATE1_2_DIAGNOSTICS.json").open(encoding="utf-8") as f:
        g12 = json.load(f)
    with (out / "GATE2_2_SUMMARY.json").open(encoding="utf-8") as f:
        g22 = json.load(f)

    w5_raw = pd.read_csv(out / "GATE2_MULTIYEAR_WORLD_5SET.csv")
    w5 = w5_raw[(w5_raw["basis"] == "HFCE_strict_VA") & (w5_raw["scope"] == "all_areas")].sort_values("year")
    w5_norow = w5_raw[(w5_raw["basis"] == "HFCE_strict_VA") & (w5_raw["scope"] == "individual_economies_only_excl_ROW")].sort_values("year")
    diag = pd.read_csv(out / "GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv").sort_values("year")
    vat = pd.read_csv(out / "GATE2_MULTIYEAR_VAT_CLEARING.csv")
    scen = pd.read_csv(out / "GATE2_TAX_BASE_SENSITIVITY.csv")
    ca = pd.read_csv(out / "GATE2_TAX_BASE_COUNTRY_ALLOCATIONS.csv")
    exp67 = pd.read_csv(out / "GATE2_EXPANDED_VAT_SENSITIVITY.csv")
    panel = pd.read_csv(out / "GATE2_MULTIYEAR_COUNTRY_PANEL.csv")
    reclass = pd.read_csv(out / "GATE2_INCOME_RECLASSIFICATIONS_2016_2022.csv")
    alloc22 = pd.read_csv(out / "COUNTRY_ALLOCATIONS.csv")

    # Cross-verify scenario aggregates directly from country allocations (fail-closed)
    base_gross_by_id: dict[str, float] = {}
    sym_gross_by_id: dict[str, float] = {}
    for _, row in scen.iterrows():
        sid = str(row["scenario_id"])
        g = ca[ca["scenario_id"] == sid]
        donors = g[g["is_observed_vat_donor"] == True]  # noqa: E712
        non_donors = g[g["is_observed_vat_donor"] == False]  # noqa: E712
        lmic_all = g[g["wb_income_2022"] == "LMIC"]
        lmic_don = donors[donors["wb_income_2022"] == "LMIC"]
        # Verify non-donor nets remain strictly NaN (undefined)
        assert non_donors["lam05_base_net_O_vs_D_usd_m"].isna().all(), f"Non-donor base net not NaN in {sid}"
        assert non_donors["lam05_sym_net_O_vs_D_usd_m"].isna().all(), f"Non-donor sym net not NaN in {sid}"
        # Verify donor-level net aggregation matches scenario summary
        assert abs(lmic_don["lam05_base_net_O_vs_D_usd_m"].sum() - row["lmic_donor_net_sum_usd_m"]) < 1e-4
        assert abs(lmic_don["lam05_sym_net_O_vs_D_usd_m"].sum() - row["lmic_donor_sym_net_sum_usd_m"]) < 1e-4
        # Derive both baseline and symmetric cross-border gross inflows directly from country rows (j != i)
        bg = float(lmic_all["lam05_base_inflow_O_usd_m"].sum())
        sg = float(lmic_all["lam05_sym_inflow_O_usd_m"].sum())
        assert abs(bg - row["lmic_all_inflow_sum_usd_m"]) < 1e-4
        # Verify total cross-border inflows across all 81 areas equal scenario cross-border totals
        assert abs(g["lam05_base_inflow_O_usd_m"].sum() - row["vat_lam05_base_cross_border_usd_m"]) < 1e-3
        assert abs(g["lam05_sym_inflow_O_usd_m"].sum() - row["vat_lam05_sym_cross_border_usd_m"]) < 1e-3
        base_gross_by_id[sid] = bg
        sym_gross_by_id[sid] = sg

    # Compute rank stability dynamically from GATE2_MULTIYEAR_COUNTRY_PANEL.csv
    p22 = panel[panel["year"] == 2022].set_index("area")
    sp_od, sp_os, sg_od = [], [], []
    for y in sorted(panel["year"].unique()):
        py = panel[panel["year"] == y].set_index("area").loc[p22.index]
        sp_od.append(float(py["O_minus_D_tau10_usd_m"].corr(p22["O_minus_D_tau10_usd_m"], method="spearman")))
        sp_os.append(float(py["O_minus_S_tau10_usd_m"].corr(p22["O_minus_S_tau10_usd_m"], method="spearman")))
        sg_od.append(float((np.sign(py["O_minus_D_tau10_usd_m"]) == np.sign(p22["O_minus_D_tau10_usd_m"])).mean() * 100.0))

    # Sign reversals between S-D and O-D in 2022
    rev_2022 = int((np.sign(alloc22["S_minus_D_tau10_usd_m"]) != np.sign(alloc22["O_minus_D_tau10_usd_m"])).sum())

    # 2022 row in w5
    r22 = w5[w5["year"] == 2022].iloc[0]
    r22_norow = w5_norow[w5_norow["year"] == 2022].iloc[0]
    world_B_m = float(r22["total"])

    # VAT 2022 lambda=0.05 rows
    v22 = vat[(vat["year"] == 2022) & (vat["lambda"] == 0.05)]
    ab = v22[(v22["donor_panel"] == "all_observed_donors") & (v22["scenario"] == "baseline_all_recipients")].iloc[0]
    as_ = v22[(v22["donor_panel"] == "all_observed_donors") & (v22["scenario"] == "symmetric_participants_only")].iloc[0]
    cb = v22[(v22["donor_panel"] == "common_balanced_donors") & (v22["scenario"] == "baseline_all_recipients")].iloc[0]
    cs = v22[(v22["donor_panel"] == "common_balanced_donors") & (v22["scenario"] == "symmetric_participants_only")].iloc[0]

    # Cyprus 67-donor sensitivity
    e67_b = exp67[(exp67["pool_definition"] == "expanded_oecd_plus_eurostat_cyp_67_donors") & (exp67["lambda"] == 0.05) & (exp67["scenario"] == "baseline_all_recipients")].iloc[0]
    e67_s = exp67[(exp67["pool_definition"] == "expanded_oecd_plus_eurostat_cyp_67_donors") & (exp67["lambda"] == 0.05) & (exp67["scenario"] == "symmetric_participants_only")].iloc[0]

    # Solver pass check
    sp_mask = (
        (diag["rho_A"] < 1.0)
        & (diag["adjoint_rel_res"] < 1e-12)
        & (diag["forward_max_abs_diff"] < 1e-6)
        & (diag["gmres_max_abs_diff"] < 1e-3)
    )

    g0 = ca[ca["scenario_id"] == "S0_baseline_HFCE_basic"]
    n_lmic_tot = int((g0["wb_income_2022"] == "LMIC").sum())
    n_lmic_don = int(((g0["wb_income_2022"] == "LMIC") & (g0["is_observed_vat_donor"] == True)).sum())  # noqa: E712

    tiva = g12["tiva_2025_v1_1_benchmark"]

    return EsrEvidence(
        world_B_2022_usd_m=world_B_m,
        world_B_2022_usd_t=world_B_m / 1e6,
        world_foreign_VA_2022_usd_t=float(r22["foreign_total_C_D_E"]) / 1e6,
        foreign_share_2022_pct=float(r22["foreign_total_C_D_E"]) / world_B_m * 100.0,
        set_A_2022_usd_b=float(r22["A_pure_domestic"]) / 1e3,
        set_A_2022_pct_B=float(r22["share_A_of_total"]) * 100.0,
        set_B_2022_usd_b=float(r22["B_returning_domestic"]) / 1e3,
        set_B_2022_pct_B=float(r22["share_B_of_total"]) * 100.0,
        set_C_2022_usd_b=float(r22["C_foreign_direct_supplier"]) / 1e3,
        set_C_2022_pct_B=float(r22["share_C_of_total"]) * 100.0,
        set_D_2022_usd_b=float(r22["D_foreign_upstream_via_domestic_supplier"]) / 1e3,
        set_D_2022_pct_B=float(r22["share_D_of_total"]) * 100.0,
        set_D_2022_pct_for=float(r22["share_D_of_foreign"]) * 100.0,
        set_E_2022_usd_b=float(r22["E_strict_three_distinct_areas"]) / 1e3,
        set_E_2022_pct_B=float(r22["share_E_of_total"]) * 100.0,
        set_E_2022_pct_for=float(r22["share_E_of_foreign"]) * 100.0,
        set_DE_2022_usd_b=float(r22["D_plus_E_broad_foreign_upstream"]) / 1e3,
        set_DE_2022_pct_B=float(r22["share_DE_of_total"]) * 100.0,
        set_DE_2022_pct_for=float(r22["share_DE_of_foreign"]) * 100.0,
        set_DE_excl_ROW_2022_pct_for=float(r22_norow["share_DE_of_foreign"]) * 100.0,
        set_E_pct_direct_imp_2022=float(r22["share_E_of_direct_imported_final"]) * 100.0,
        n_years=int(len(w5)),
        de_for_min_pct=float(w5["share_DE_of_foreign"].min()) * 100.0,
        de_for_max_pct=float(w5["share_DE_of_foreign"].max()) * 100.0,
        de_excl_row_min_pct=float(w5_norow["share_DE_of_foreign"].min()) * 100.0,
        de_excl_row_max_pct=float(w5_norow["share_DE_of_foreign"].max()) * 100.0,
        pre_covid_de_mean_pct=float(w5[w5["year"] <= 2019]["share_DE_of_foreign"].mean()) * 100.0,
        covid_de_mean_pct=float(w5[w5["year"] >= 2020]["share_DE_of_foreign"].mean()) * 100.0,
        tau10_half_l1_OD_2022_usd_b=float(r22["tau10_half_L1_O_minus_D_usd_m"]) / 1e3,
        tau10_half_l1_OS_2022_usd_b=float(r22["tau10_half_L1_O_minus_S_usd_m"]) / 1e3,
        sign_reversals_S_vs_O_2022=rev_2022,
        min_spearman_OD_net_vs_2022=min(sp_od),
        min_spearman_OS_net_vs_2022=min(sp_os),
        min_sign_agree_OD_vs_2022_pct=min(sg_od),
        n_income_reclassifications=int(len(reclass)),
        tiva_world_rel_diff_va_plus_tls_pct=float(tiva["world_total_rel_diff_va_plus_tls_pct"]),
        tiva_pearson_r_va_plus_tls=float(tiva["pearson_r_va_plus_tls_6561"]),
        tiva_n_cells=int(tiva["n_cells"]),
        solver_years_passed=int(sp_mask.sum()),
        solver_max_rho_A=float(diag["rho_A"].max()),
        solver_max_adjoint_rel_res=float(diag["adjoint_rel_res"].max()),
        solver_max_forward_diff=float(diag["forward_max_abs_diff"].max()),
        solver_max_gmres_diff=float(diag["gmres_max_abs_diff"].max()),
        n_zero_output_2022=int(g12["input_audit"]["zero_output_count"]),
        n_donors_all_obs_2022=int(ab["n_donors"]),
        n_donors_common=int(cb["n_donors"]),
        vat_R_all_obs_2022_usd_b=float(ab["total_R_usd_m"]) / 1e3,
        vat_R_common_2022_usd_b=float(cb["total_R_usd_m"]) / 1e3,
        vat_gdp_share_2022_pct=float(ab["donor_share_wdi_gdp_pct"]),
        vat_hfce_share_2022_pct=float(ab["donor_share_world_hfce_pct"]),
        vat_lam05_all_base_cb_2022_usd_b=float(ab["cross_border_total_C_D_E_usd_m"]) / 1e3,
        vat_lam05_all_base_de_2022_usd_b=float(ab["D_plus_E_broad_upstream_usd_m"]) / 1e3,
        vat_lam05_all_base_de_pct_2022=float(ab["share_DE_of_cross_border_pct"]),
        vat_lam05_all_sym_cb_2022_usd_b=float(as_["cross_border_total_C_D_E_usd_m"]) / 1e3,
        vat_lam05_all_sym_de_2022_usd_b=float(as_["D_plus_E_broad_upstream_usd_m"]) / 1e3,
        vat_lam05_all_sym_de_pct_2022=float(as_["share_DE_of_cross_border_pct"]),
        vat_lam05_com_base_cb_2022_usd_b=float(cb["cross_border_total_C_D_E_usd_m"]) / 1e3,
        vat_lam05_com_sym_cb_2022_usd_b=float(cs["cross_border_total_C_D_E_usd_m"]) / 1e3,
        cyp_eurostat_2022_usd_m=float(g22["missing_10_vat_audit"]["cyp_eurostat_2022_usd_m"]),
        exp67_lam05_base_cb_usd_b=float(e67_b["cross_border_total_C_D_E_usd_m"]) / 1e3,
        exp67_lam05_base_de_pct=float(e67_b["share_DE_of_cross_border_pct"]),
        exp67_lam05_sym_cb_usd_b=float(e67_s["cross_border_total_C_D_E_usd_m"]) / 1e3,
        exp67_lam05_sym_de_pct=float(e67_s["share_DE_of_cross_border_pct"]),
        remaining_unverified_vat_economies=int(g22["missing_10_vat_audit"]["remaining_unverified_count"]),
        icio2025_indiv_econ=int(g22["icio_2025_individual_economies"]),
        icio2026_indiv_econ=int(g22["icio_2026_individual_economies"]),
        icio2026_reg_residuals=int(g22["icio_2026_regional_residuals"]),
        scen_base_cb_min_usd_b=float(scen["vat_lam05_base_cross_border_usd_m"].min()) / 1e3,
        scen_base_cb_max_usd_b=float(scen["vat_lam05_base_cross_border_usd_m"].max()) / 1e3,
        scen_base_de_min_pct=float(scen["vat_lam05_base_DE_share_pct"].min()),
        scen_base_de_max_pct=float(scen["vat_lam05_base_DE_share_pct"].max()),
        scen_sym_cb_min_usd_b=float(scen["vat_lam05_sym_cross_border_usd_m"].min()) / 1e3,
        scen_sym_cb_max_usd_b=float(scen["vat_lam05_sym_cross_border_usd_m"].max()) / 1e3,
        scen_sym_de_min_pct=float(scen["vat_lam05_sym_DE_share_pct"].min()),
        scen_sym_de_max_pct=float(scen["vat_lam05_sym_DE_share_pct"].max()),
        scen_base_losers_min=int(scen["n_donor_net_losers_O_vs_D"].min()),
        scen_base_losers_max=int(scen["n_donor_net_losers_O_vs_D"].max()),
        scen_sym_losers_min=int(scen["n_donor_sym_net_losers_O_vs_D"].min()),
        scen_sym_losers_max=int(scen["n_donor_sym_net_losers_O_vs_D"].max()),
        scen_lmic_base_net_min_usd_m=float(scen["lmic_donor_net_sum_usd_m"].min()),
        scen_lmic_base_net_max_usd_m=float(scen["lmic_donor_net_sum_usd_m"].max()),
        scen_lmic_sym_net_min_usd_m=float(scen["lmic_donor_sym_net_sum_usd_m"].min()),
        scen_lmic_sym_net_max_usd_m=float(scen["lmic_donor_sym_net_sum_usd_m"].max()),
        scen_lmic_base_gross_min_usd_m=min(base_gross_by_id.values()),
        scen_lmic_base_gross_max_usd_m=max(base_gross_by_id.values()),
        scen_lmic_sym_gross_min_usd_m=min(sym_gross_by_id.values()),
        scen_lmic_sym_gross_max_usd_m=max(sym_gross_by_id.values()),
        scen_lmic_base_gross_by_id=base_gross_by_id,
        scen_lmic_sym_gross_by_id=sym_gross_by_id,
        scen_lmic_sym_pos_count=int((scen["lmic_donor_sym_net_sum_usd_m"] > 0).sum()),
        scen_lmic_base_pos_count=int((scen["lmic_donor_net_sum_usd_m"] > 0).sum()),
        n_lmic_total=n_lmic_tot,
        n_lmic_donors_2022=n_lmic_don,
        n_lmic_non_donors_2022=n_lmic_tot - n_lmic_don,
    )
