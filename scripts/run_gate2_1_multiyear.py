"""Gate 2.1: Multi-year (2016-2022) ICIO 2025 regular MRIO 5-set decomposition,
D/S/O allocation stability, fixed vs contemporaneous WB income groups, FD & VA+TLS sensitivities,
and common-panel vs all-observed-panel OECD 5111 VAT clearing across lambda in {0, 0.01, 0.05, 0.10, 1.00}.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
import pandas as pd
from scipy.linalg import lu_solve
from scipy.sparse.linalg import gmres
from scipy.stats import spearmanr

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from scripts.gate1_1_provenance_and_gate0_check import (
    GATE2_REQUIRED_LOCK_FILES,
    validate_oecd_rev_sdmx,
    verify_source_lock,
)
from src.allocations import (
    allocate_pool,
    classify_donor_net_outcomes,
    compute_vat_clearing_scenarios,
    compute_weight_matrices,
    decompose_five_sets,
    decompose_five_sets_component,
    decompose_vat_pool_five_sets,
)
from src.mrio_core import LeontiefSystem, audit_icio_inputs, load_icio_csv


def gmres_independent_check_year(
    sys_mrio: LeontiefSystem,
    Y: np.ndarray,
    a_forward: np.ndarray,
    dest_indices: tuple[int, ...] = (0, 20, 60),
) -> dict[str, float]:
    max_diff = 0.0
    for j in dest_indices:
        x_g, info = gmres(sys_mrio.M, Y[:, j], rtol=1e-12, atol=1e-12, maxiter=500)
        if info != 0:
            raise RuntimeError(f"GMRES did not converge for dest={j} (info={info})")
        a_g = sys_mrio.V_agg @ x_g
        max_diff = max(max_diff, float(np.max(np.abs(a_g - a_forward[:, j]))))
    return {"gmres_max_abs_diff": max_diff}

RAW = BASE / "data" / "raw"
OUT = BASE / "outputs"
AUDIT_TENSORS = OUT / "audit_tensors"
FIG = BASE / "figures"
OUT.mkdir(parents=True, exist_ok=True)
AUDIT_TENSORS.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

YEARS = list(range(2016, 2023))
LAMBDAS = [0.0, 0.01, 0.05, 0.10, 1.00]
CONFIRMED_NON_VAT = {"USA", "MYS", "BRN", "HKG"}


def load_wb_historical_income_panel(areas: list[str]) -> dict[int, dict[str, str]]:
    """Read World Bank OGHIST.xlsx historical income classifications for 2016-2022."""
    wb = openpyxl.load_workbook(RAW / "OGHIST.xlsx", read_only=True, data_only=True)
    ws = wb["Country Analytical History"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    header_idx = None
    year_cols = {}
    for idx, r in enumerate(rows[:20]):
        if r and any(str(x).strip() == "2022" for x in r if x is not None):
            header_idx = idx
            for c_i, val in enumerate(r):
                if val is not None and str(val).strip().isdigit():
                    y = int(str(val).strip())
                    if y in YEARS:
                        year_cols[y] = c_i
            break
    if header_idx is None or set(year_cols.keys()) != set(YEARS):
        raise RuntimeError(f"Failed to parse 2016-2022 columns in OGHIST.xlsx: found {sorted(year_cols)}")

    code_map = {"H": "HIC", "UM": "UMIC", "LM": "LMIC", "L": "LIC"}
    panel = {y: {} for y in YEARS}
    for r in rows[header_idx + 1:]:
        if not r or not r[0]:
            continue
        iso = str(r[0]).strip()
        if iso in areas:
            for y, c_i in year_cols.items():
                raw_v = str(r[c_i]).strip() if c_i < len(r) and r[c_i] is not None else ""
                if raw_v in code_map:
                    panel[y][iso] = code_map[raw_v]
    # Apply known official mapping for TWN (HIC in WB historical analytical history) and ROW
    for y in YEARS:
        for a in areas:
            if a == "ROW":
                panel[y][a] = "RESIDUAL_REGION"
            elif a not in panel[y]:
                if a == "TWN":
                    panel[y][a] = "HIC"
                else:
                    raise RuntimeError(f"Missing WB income classification for {a} in {y}")
    return panel


def load_wdi_panel(path: Path, areas: list[str]) -> dict[int, dict[str, float]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    out = {y: {a: np.nan for a in areas} for y in YEARS}
    area_set = set(areas)
    for rec in payload[1]:
        iso = rec.get("countryiso3code")
        yr_s = rec.get("date")
        val = rec.get("value")
        if iso in area_set and yr_s and yr_s.isdigit():
            y = int(yr_s)
            if y in out and val is not None:
                out[y][iso] = float(val)
    return out


def compute_E_va_plus_tls(data, sys_mrio: LeontiefSystem, Y_cat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute E_{ikj} under TiVA-equivalent v = (VA + TLS_interm) / x."""
    pos = data.x_col > 1e-9
    inv_x = np.zeros_like(data.x_col)
    inv_x[pos] = 1.0 / data.x_col[pos]
    v_tls = (data.VA + data.TLS_interm) * inv_x
    V_agg_tls = np.zeros((sys_mrio.C, sys_mrio.N), dtype=np.float64)
    V_agg_tls[data.row_area_idx, np.arange(sys_mrio.N)] = v_tls
    V_L_tls = lu_solve((sys_mrio.lu, sys_mrio.piv), V_agg_tls.T, trans=1).T
    # E_{ikj} = sum_r (V_L_tls)[i, (k,r)] * Y[(k,r), j]
    C, S = sys_mrio.C, sys_mrio.S
    E = np.einsum("ikr,krj->ikj", V_L_tls.reshape(C, C, S), Y_cat.reshape(C, S, C), optimize=True)
    B_j = E.sum(axis=(0, 1))
    return E, B_j


def make_figures(world_df: pd.DataFrame, vat_df: pd.DataFrame, inc_df: pd.DataFrame) -> None:
    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3})

    # Fig G2.1: Multi-year 5-set shares & half-L1 trends (2016-2022)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4))
    w_all = world_df[(world_df["basis"] == "HFCE_strict_VA") & (world_df["scope"] == "all_areas")].sort_values("year")
    w_ex = world_df[(world_df["basis"] == "HFCE_strict_VA") & (world_df["scope"] == "individual_economies_only_excl_ROW")].sort_values("year")
    yrs = w_all["year"].to_numpy()
    ax1.plot(yrs, 100 * w_all["share_DE_of_foreign"], "o-", lw=2, color="#1f4e79", label="Broad Upstream D+E (% Foreign, All 81)")
    ax1.plot(yrs, 100 * w_ex["share_DE_of_foreign"], "s--", lw=1.6, color="#4e79a7", label="Broad Upstream D+E (% Foreign, Excl. ROW)")
    ax1.plot(yrs, 100 * w_all["share_D_of_foreign"], "^-", lw=1.8, color="#f28e2b", label="Set D: 2-Area Upstream (% Foreign)")
    ax1.plot(yrs, 100 * w_all["share_E_of_foreign"], "d-", lw=1.8, color="#e15759", label="Set E: 3-Area Upstream (% Foreign)")
    ax1.axvspan(2019.5, 2022.3, color="#f0f0f0", alpha=0.6, label="2020-2022 (Pandemic / Price Shock)")
    ax1.set_title("A. Five-Set Upstream Shares of Foreign HFCE VA (2016-2022)")
    ax1.set_ylabel("Share of Foreign VA (%)")
    ax1.set_xticks(yrs)
    ax1.set_ylim(0, 70)
    ax1.legend(fontsize=7.5, loc="center right")

    ax2.plot(yrs, w_all["tau10_half_L1_O_minus_D_usd_m"] / 1e3, "o-", lw=2, color="#1f4e79", label="Half-L1(O - D) at tau=10%")
    ax2.plot(yrs, w_all["tau10_half_L1_O_minus_S_usd_m"] / 1e3, "s-", lw=2, color="#e15759", label="Half-L1(O - S) at tau=10%")
    ax2.axvspan(2019.5, 2022.3, color="#f0f0f0", alpha=0.6)
    ax2.set_title("B. Global Redistribution Magnitude (Current Nominal USD B)")
    ax2.set_ylabel("USD Billion (Current Nominal)")
    ax2.set_xticks(yrs)
    ax2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fig_g2_1_multiyear_5set_trends.png", dpi=200)
    plt.close(fig)

    # Fig G2.2: Observed VAT pool (common vs all-observed donor panels) & Income-group net O-D
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4))
    for panel_lbl, col, ls in [("common_balanced_donors", "#1f4e79", "-"), ("all_observed_donors", "#e15759", "--")]:
        sub = vat_df[(vat_df["donor_panel"] == panel_lbl) & (vat_df["lambda"] == 0.05) & (vat_df["scenario"] == "baseline_all_recipients")].sort_values("year")
        ax1.plot(sub["year"], sub["cross_border_total_C_D_E_usd_m"] / 1e3, f"o{ls}", lw=1.9, color=col, label=f"Cross-border ({panel_lbl.replace('_',' ')})")
        ax1.plot(sub["year"], sub["D_plus_E_broad_upstream_usd_m"] / 1e3, f"s{ls}", lw=1.5, color=col, alpha=0.75, label=f"Set D+E ({panel_lbl.replace('_',' ')})")
    ax1.set_title("A. Observed VAT Clearing at lambda=5% (Baseline, Current USD B)")
    ax1.set_ylabel("USD Billion (Current Nominal)")
    ax1.set_xticks(YEARS)
    ax1.legend(fontsize=7.2)

    inc_fix = inc_df[inc_df["classification_mode"] == "fixed_2022"]
    for grp, col in [("HIC", "#4e79a7"), ("UMIC", "#59a14f"), ("LMIC", "#f28e2b"), ("RESIDUAL_REGION", "#bab0ac")]:
        sub = inc_fix[inc_fix["income_group"] == grp].sort_values("year")
        ax2.plot(sub["year"], sub["O_minus_D_tau10_usd_m"] / 1e3, "o-", lw=1.8, color=col, label=grp)
    ax2.axhline(0, color="black", lw=0.8)
    ax2.set_title("B. Net O - D by Fixed 2022 WB Income Group (tau=10%, USD B)")
    ax2.set_ylabel("USD Billion (Current Nominal)")
    ax2.set_xticks(YEARS)
    ax2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fig_g2_2_multiyear_vat_clearing_and_income.png", dpi=200)
    plt.close(fig)


def main():
    t0 = time.perf_counter()
    # 1. Fail-closed verification of Gate 2 multi-year source lock (enforcing all 15 required files)
    verify_source_lock(BASE, OUT / "GATE2_SOURCE_LOCK.json", required_files=GATE2_REQUIRED_LOCK_FILES)
    print("GATE2_SOURCE_LOCK verified fail-closed (15 required files enforced).")

    # Load frozen 2022 areas & sector concordance
    g15_meta = pd.read_csv(OUT / "COUNTRY_METADATA_2022.csv")
    areas = g15_meta["area_code"].tolist()
    C = len(areas)
    sec_conc = pd.read_csv(OUT / "SECTOR_CONCORDANCE_50.csv")
    sec5_groups = ["Resources", "Materials", "Manufacturing", "Utilities_Construction", "Services"]
    sec5_disp = {"Services": "Services_G_to_T"}
    sec5_map = dict(zip(sec_conc["sector_code"], sec_conc["broad_sector_5"]))

    # Load WB historical income panel (2016-2022) & WDI GDP/POP (2016-2022)
    wb_inc = load_wb_historical_income_panel(areas)
    wdi_gdp = load_wdi_panel(RAW / "wdi_gdp_2016_2022.json", areas)
    wdi_pop = load_wdi_panel(RAW / "wdi_pop_2016_2022.json", areas)

    # Identify income-group reclassifications across 2016-2022 (distinguishing interim vs endpoint shifts)
    reclassified = []
    reclass_rows = []
    for a in areas:
        seq = [wb_inc[y][a] for y in YEARS]
        if len(set(seq)) > 1:
            start_end_same = (seq[0] == seq[-1])
            reclassified.append({
                "area": a,
                "start_2016": seq[0],
                "end_2022": seq[-1],
                "start_end_same_interim_shift_only": start_end_same,
                "by_year": {str(y): wb_inc[y][a] for y in YEARS},
            })
            row = {"area": a, "start_2016": seq[0], "end_2022": seq[-1], "start_end_same_interim_shift_only": start_end_same}
            for y in YEARS:
                row[f"y{y}"] = wb_inc[y][a]
            reclass_rows.append(row)
    pd.DataFrame(reclass_rows).to_csv(OUT / "GATE2_INCOME_RECLASSIFICATIONS_2016_2022.csv", index=False)
    print(f"WB income-group reclassifications across 2016-2022: {len(reclassified)} economies")

    # Load & fail-closed validate OECD 5111 S13 2016-2022
    rev_usd = pd.read_csv(RAW / "oecd_rev_global_5111_s13_usd_2016_2022.csv")
    rev_pct = pd.read_csv(RAW / "oecd_rev_global_5111_s13_pctgdp_2016_2022.csv")
    validate_oecd_rev_sdmx(rev_usd, "USD", expected_year=None, allowed_years=set(YEARS))
    validate_oecd_rev_sdmx(rev_pct, "PT_B1GQ", expected_year=None, allowed_years=set(YEARS))

    # Build (area, year) VAT lookup (USD million: UNIT_MULT=9 -> * 1000)
    vat_usd_map: dict[tuple[str, int], float] = {}
    for _, r in rev_usd.dropna(subset=["OBS_VALUE"]).iterrows():
        iso = str(r["REF_AREA"]).strip()
        yr = int(r["TIME_PERIOD"])
        val_m = float(r["OBS_VALUE"]) * (10.0 ** (int(r["UNIT_MULT"]) - 6))
        vat_usd_map[(iso, yr)] = val_m

    vat_status_rows = []
    donor_sets_by_year: dict[int, set[str]] = {}
    for yr in YEARS:
        dset = set()
        for a in areas:
            val = vat_usd_map.get((a, yr), np.nan)
            if a == "ROW":
                st = "RESIDUAL_REGION"
            elif np.isfinite(val) and val > 0:
                # Evaluate positive observed OECD 5111 receipts BEFORE 2022 non-VAT tags
                # (e.g., MYS had GST in 2016-2018 before repealing it in Sept 2018).
                st = "OBSERVED_POSITIVE_OECD_5111"
                dset.add(a)
            elif a in CONFIRMED_NON_VAT:
                st = "CONFIRMED_NON_VAT"
                val = 0.0 if np.isnan(val) else val
            elif np.isfinite(val) and val == 0.0:
                st = "OBSERVED_ZERO_OECD_5111"
            else:
                st = "MISSING_IN_OECD_5111"
            vat_status_rows.append({"year": yr, "area": a, "vat_status": st, "oecd_5111_usd_m": val})
        donor_sets_by_year[yr] = dset

    common_donors = set.intersection(*[donor_sets_by_year[y] for y in YEARS])
    print("Observed positive donors per year:", {y: len(donor_sets_by_year[y]) for y in YEARS})
    print(f"Common balanced donor panel (all 7 years 2016-2022): {len(common_donors)} economies")
    pd.DataFrame(vat_status_rows).to_csv(OUT / "GATE2_VAT_STATUS_2016_2022.csv", index=False)

    world_rows = []
    country_rows = []
    income_rows = []
    sector_rows = []
    vat_rows = []
    solver_diag_rows = []
    year_audits = {}
    runtime_log = {"years_solve_sec": {}}
    npz_payload: dict[str, np.ndarray] = {"areas": np.array(areas)}
    expected_sectors = set(sec_conc["sector_code"].tolist())

    for yr in YEARS:
        ty0 = time.perf_counter()
        data = load_icio_csv(RAW / f"{yr}_SML.csv")
        if data.areas != areas:
            raise RuntimeError(f"Area list mismatch in {yr}_SML.csv!")
        yr_sectors = {lbl.split("_", 1)[1] for lbl in data.row_labels}
        if yr_sectors != expected_sectors:
            raise RuntimeError(f"Sector concordance mismatch in {yr}_SML.csv: diff={yr_sectors ^ expected_sectors}")
        aud = audit_icio_inputs(data)
        if aud["zero_output_violations_count"] != 0:
            raise RuntimeError(f"Zero-output violation in {yr}_SML.csv!")
        sys_mrio = LeontiefSystem(data)
        if not (0.0 < sys_mrio.spectral_radius_A < 1.0):
            raise RuntimeError(f"Invalid spectral radius rho(A)={sys_mrio.spectral_radius_A} in {yr}")
        if sys_mrio.adjoint_rel_residual > 1e-12:
            raise RuntimeError(f"Adjoint residual too large in {yr}: {sys_mrio.adjoint_rel_residual}")

        # Primary HFCE + Sensitivity FD bases (matches GATE2_PROTOCOL.md)
        res_hfce = sys_mrio.compute_E_and_verify(data.Y_by_cat["HFCE"])
        if res_hfce["max_abs_diff_E_vs_forward"] > 1e-6:
            raise RuntimeError(f"Forward check failed in {yr}: {res_hfce['max_abs_diff_E_vs_forward']}")
        gmres_chk = gmres_independent_check_year(sys_mrio, data.Y_by_cat["HFCE"], res_hfce["a"], dest_indices=(0, 20, 60))
        if gmres_chk["gmres_max_abs_diff"] > 1e-3:
            raise RuntimeError(f"GMRES independent solve check failed in {yr}: {gmres_chk['gmres_max_abs_diff']}")
        res_h_npish = sys_mrio.compute_E_and_verify(data.Y_by_cat["HFCE"] + data.Y_by_cat["NPISH"])
        res_h_npish_dpabr = sys_mrio.compute_E_and_verify(
            data.Y_by_cat["HFCE"] + data.Y_by_cat["NPISH"] + data.Y_by_cat["DPABR"]
        )
        res_all = sys_mrio.compute_E_and_verify(sum(data.Y_by_cat.values()))
        E_tls, B_tls = compute_E_va_plus_tls(data, sys_mrio, data.Y_by_cat["HFCE"])

        E_h, B_h = res_hfce["E"], res_hfce["B_j"]
        W_h = compute_weight_matrices(E_h, B_h)
        P10 = 0.10 * B_h
        aD = allocate_pool(W_h["D"], P10)
        aS = allocate_pool(W_h["S"], P10)
        aO = allocate_pool(W_h["O"], P10)
        O_m_D = aO["gross"] - aD["gross"]
        O_m_S = aO["gross"] - aS["gross"]
        S_m_D = aS["gross"] - aD["gross"]
        half_L1_OD = float(0.5 * np.abs(O_m_D).sum())
        half_L1_OS = float(0.5 * np.abs(O_m_S).sum())
        sign_rev = int(((np.sign(S_m_D) != np.sign(O_m_D)) & (np.abs(S_m_D) > 1e-6) & (np.abs(O_m_D) > 1e-6)).sum())

        # Record 5-set world & ROW split across all 5 bases
        for basis_lbl, Eb, Bb in [
            ("HFCE_strict_VA", E_h, B_h),
            ("HFCE_plus_NPISH_strict_VA", res_h_npish["E"], res_h_npish["B_j"]),
            ("HFCE_plus_NPISH_plus_DPABR_strict_VA", res_h_npish_dpabr["E"], res_h_npish_dpabr["B_j"]),
            ("ALL_FD_strict_VA", res_all["E"], res_all["B_j"]),
            ("HFCE_VA_plus_TLS", E_tls, B_tls),
        ]:
            tc5 = decompose_five_sets(Eb, Bb, areas=areas, row_code="ROW")
            for scope in ("all_areas", "individual_economies_only_excl_ROW"):
                rec = {"year": yr, "basis": basis_lbl, "scope": scope}
                rec.update(tc5["world_and_row_split"][scope])
                if basis_lbl == "HFCE_strict_VA" and scope == "all_areas":
                    rec["tau10_half_L1_O_minus_D_usd_m"] = half_L1_OD
                    rec["tau10_half_L1_O_minus_S_usd_m"] = half_L1_OS
                    rec["tau10_sign_reversals_count"] = sign_rev
                world_rows.append(rec)

        tc_h = decompose_five_sets(E_h, B_h, areas=areas, row_code="ROW")

        # 5-group sector decomposition for year yr
        row_groups = np.array([sec5_groups.index(sec5_map[lbl.split("_", 1)[1]]) for lbl in data.row_labels], dtype=np.int64)
        E_by_sec = sys_mrio.compute_sector_decomposition(data.Y_by_cat["HFCE"], row_groups, sec5_groups)
        for g in sec5_groups:
            # Official OECD ICIO can contain small negative industry VA (negative operating surplus, e.g. 2020 shock)
            comp_res = decompose_five_sets_component(E_by_sec[g], B_h, allow_negative=True)
            w5 = comp_res["world_and_row_split"]["all_areas"]
            sector_rows.append({
                "year": yr,
                "broad_sector_5": sec5_disp.get(g, g),
                "total_va_usd_m": w5["total"],
                "share_of_world_hfce_va": w5["total"] / float(B_h.sum()),
                "foreign_va_usd_m": w5["foreign_total_C_D_E"],
                "share_C_of_foreign": w5["share_C_of_foreign"],
                "share_D_of_foreign": w5["share_D_of_foreign"],
                "share_E_of_foreign": w5["share_E_of_foreign"],
                "share_DE_of_foreign": w5["share_DE_of_foreign"],
            })

        # Country panel rows
        rank_O = pd.Series(aO["gross"]).rank(ascending=False, method="min").to_numpy(dtype=int)
        rank_D = pd.Series(aD["gross"]).rank(ascending=False, method="min").to_numpy(dtype=int)
        rank_S = pd.Series(aS["gross"]).rank(ascending=False, method="min").to_numpy(dtype=int)
        gdp_m = np.array([wdi_gdp[yr][a] / 1e6 if np.isfinite(wdi_gdp[yr][a]) else np.nan for a in areas])
        pop_a = np.array([wdi_pop[yr][a] for a in areas])

        # Observed VAT pools: both all-observed yearly panel AND common balanced panel
        for panel_lbl, dset in [("all_observed_donors", donor_sets_by_year[yr]), ("common_balanced_donors", common_donors)]:
            dmask = np.array([a in dset for a in areas], dtype=bool)
            R_vec = np.array([vat_usd_map[(a, yr)] if a in dset else 0.0 for a in areas], dtype=np.float64)
            n_gdp_obs = int(np.isfinite(gdp_m).sum())
            donor_gdp_share = float(100.0 * np.nansum(gdp_m[dmask]) / np.nansum(gdp_m))
            donor_hfce_share = float(100.0 * B_h[dmask].sum() / B_h.sum())
            for lam in LAMBDAS:
                v5 = decompose_vat_pool_five_sets(E_h, B_h, R_vec, dmask, lam, areas=areas, row_code="ROW")
                for scen_lbl in ("baseline_all_recipients", "symmetric_participants_only"):
                    rec = {
                        "year": yr,
                        "donor_panel": panel_lbl,
                        "n_donors": int(dmask.sum()),
                        "total_R_usd_m": float(R_vec.sum()),
                        "n_countries_with_wdi_gdp": n_gdp_obs,
                        "donor_share_wdi_gdp_pct": donor_gdp_share,
                        "donor_share_world_hfce_pct": donor_hfce_share,
                        "lambda": lam,
                        "scenario": scen_lbl,
                    }
                    rec.update(v5[scen_lbl])
                    vat_rows.append(rec)

        # Save yearly country panel
        dmask_all = np.array([a in donor_sets_by_year[yr] for a in areas], dtype=bool)
        R_all = np.array([vat_usd_map[(a, yr)] if a in donor_sets_by_year[yr] else 0.0 for a in areas], dtype=np.float64)
        vscen = compute_vat_clearing_scenarios(W_h["O"], R_all, dmask_all, [0.05])
        v05_b = vscen["baseline"]["0.05"]

        for idx_a, a in enumerate(areas):
            country_rows.append({
                "year": yr,
                "area": a,
                "wb_income_fixed_2022": wb_inc[2022][a],
                "wb_income_contemporaneous": wb_inc[yr][a],
                "wdi_gdp_usd_m": gdp_m[idx_a],
                "wdi_pop": pop_a[idx_a],
                "B_j_hfce_usd_m": float(B_h[idx_a]),
                "share_D_foreign_j": float(tc_h["share_D_foreign_j"][idx_a]),
                "share_E_foreign_j": float(tc_h["share_E_foreign_j"][idx_a]),
                "share_DE_foreign_j": float(tc_h["share_DE_foreign_j"][idx_a]),
                "O_minus_D_tau10_usd_m": float(O_m_D[idx_a]),
                "O_minus_S_tau10_usd_m": float(O_m_S[idx_a]),
                "O_minus_D_tau10_pct_gdp": float(100.0 * O_m_D[idx_a] / gdp_m[idx_a]) if np.isfinite(gdp_m[idx_a]) and gdp_m[idx_a] > 0 else np.nan,
                "rank_D": int(rank_D[idx_a]),
                "rank_S": int(rank_S[idx_a]),
                "rank_O": int(rank_O[idx_a]),
                "is_observed_vat_donor": bool(dmask_all[idx_a]),
                "is_common_balanced_donor": bool(a in common_donors),
                "oecd_5111_usd_m": float(R_all[idx_a]) if dmask_all[idx_a] else np.nan,
                "vat_inflow_lam05_usd_m": float(v05_b["inflow"][idx_a]),
                "vat_net_lam05_usd_m": float(v05_b["net"][idx_a]) if dmask_all[idx_a] else np.nan,
            })

        # Income group aggregation under BOTH fixed 2022 and contemporaneous year-t classifications
        cdf_y = pd.DataFrame([r for r in country_rows if r["year"] == yr])
        for mode_lbl, col in [("fixed_2022", "wb_income_fixed_2022"), ("contemporaneous", "wb_income_contemporaneous")]:
            for grp, gdf in cdf_y.groupby(col, sort=False):
                don_g = gdf[gdf["is_observed_vat_donor"]]
                income_rows.append({
                    "year": yr,
                    "classification_mode": mode_lbl,
                    "income_group": grp,
                    "n_areas": int(len(gdf)),
                    "n_observed_vat_donors": int(len(don_g)),
                    "sum_B_hfce_usd_m": float(gdf["B_j_hfce_usd_m"].sum()),
                    "O_minus_D_tau10_usd_m": float(gdf["O_minus_D_tau10_usd_m"].sum()),
                    "O_minus_S_tau10_usd_m": float(gdf["O_minus_S_tau10_usd_m"].sum()),
                    "n_net_gainers_O_D": int((gdf["O_minus_D_tau10_usd_m"] > 0).sum()),
                    "n_net_gainers_O_S": int((gdf["O_minus_S_tau10_usd_m"] > 0).sum()),
                    "sum_vat_inflow_lam05_usd_m": float(gdf["vat_inflow_lam05_usd_m"].sum()),
                    "sum_vat_net_lam05_donors_only_usd_m": float(don_g["vat_net_lam05_usd_m"].sum()) if len(don_g) > 0 else np.nan,
                })

        # Store deterministic per-year HFCE audit tensors & donor arrays
        npz_payload[f"E_hfce_{yr}"] = E_h
        npz_payload[f"B_hfce_{yr}"] = B_h
        npz_payload[f"W_O_{yr}"] = W_h["O"]
        npz_payload[f"W_S_{yr}"] = W_h["S"]
        npz_payload[f"R_obs_all_{yr}"] = R_all
        npz_payload[f"donor_mask_all_{yr}"] = dmask_all

        diag_row = {
            "year": yr,
            "n_areas": C,
            "n_sectors": len(yr_sectors),
            "zero_output_violations": int(aud["zero_output_violations_count"]),
            "max_abs_row_balance_err": float(aud["max_abs_row_balance_err"]),
            "max_abs_col_balance_err": float(aud["max_abs_col_balance_err"]),
            "rho_A": float(sys_mrio.spectral_radius_A),
            "cond_1_est": float(sys_mrio.cond_1_est),
            "adjoint_rel_res": float(sys_mrio.adjoint_rel_residual),
            "forward_max_abs_diff": float(res_hfce["max_abs_diff_E_vs_forward"]),
            "gmres_max_abs_diff": float(gmres_chk["gmres_max_abs_diff"]),
            "hfce_world_B_usd_m": float(B_h.sum()),
            "negative_E_entries": int((E_h < -1e-12).sum()),
        }
        solver_diag_rows.append(diag_row)
        year_audits[str(yr)] = {k: v for k, v in diag_row.items() if k != "year"}
        yr_sec = round(time.perf_counter() - ty0, 2)
        runtime_log["years_solve_sec"][str(yr)] = yr_sec
        print(f"  Year {yr}: B={B_h.sum()/1e6:.3f}T, Foreign={100*tc_h['world_and_row_split']['all_areas']['foreign_total_C_D_E']/B_h.sum():.2f}%, "
              f"D+E/For={100*tc_h['world_and_row_split']['all_areas']['share_DE_of_foreign']:.2f}%, "
              f"half-L1(O-D)=${half_L1_OD/1e3:.2f}B, donors={int(dmask_all.sum())}, gmres={gmres_chk['gmres_max_abs_diff']:.2e}, ({yr_sec}s)")

    world_df = pd.DataFrame(world_rows)
    country_df = pd.DataFrame(country_rows)
    income_df = pd.DataFrame(income_rows)
    sector_df = pd.DataFrame(sector_rows)
    vat_df = pd.DataFrame(vat_rows)
    diag_df = pd.DataFrame(solver_diag_rows)

    world_df.to_csv(OUT / "GATE2_MULTIYEAR_WORLD_5SET.csv", index=False)
    country_df.to_parquet(OUT / "GATE2_MULTIYEAR_COUNTRY_PANEL.parquet", index=False)
    country_df.to_csv(OUT / "GATE2_MULTIYEAR_COUNTRY_PANEL.csv", index=False)
    income_df.to_csv(OUT / "GATE2_MULTIYEAR_INCOME_GROUPS.csv", index=False)
    sector_df.to_csv(OUT / "GATE2_MULTIYEAR_SECTORS_5GROUP.csv", index=False)
    vat_df.to_csv(OUT / "GATE2_MULTIYEAR_VAT_CLEARING.csv", index=False)
    diag_df.to_csv(OUT / "GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv", index=False)
    np.savez_compressed(AUDIT_TENSORS / "gate2_1_hfce_tensors_2016_2022.npz", **npz_payload)

    # Verify 2022 exact invariance vs frozen Gate 1.5 GATE1_3_SUMMARY.json
    g15_summ = json.loads((OUT / "GATE1_3_SUMMARY.json").read_text(encoding="utf-8"))
    w22 = world_df[(world_df["year"] == 2022) & (world_df["basis"] == "HFCE_strict_VA") & (world_df["scope"] == "all_areas")].iloc[0]
    diff_2022_B = abs(float(w22["total"]) - float(g15_summ["hfce_world_B_usd_m"]))
    if diff_2022_B > 1e-4:
        raise RuntimeError(f"2022 Gate 2.1 world HFCE B_j disagrees with frozen Gate 1.5 by {diff_2022_B}")

    # Compute rank stability (Spearman rho of O-D and O-S vs 2022) & pre-pandemic vs 2020-2022
    c22 = country_df[country_df["year"] == 2022].set_index("area")
    rank_stab = {}
    for yr in YEARS:
        cy = country_df[country_df["year"] == yr].set_index("area").reindex(areas)
        rank_stab[str(yr)] = {
            "spearman_O_minus_D_vs_2022": float(spearmanr(cy["O_minus_D_tau10_usd_m"], c22["O_minus_D_tau10_usd_m"]).statistic),
            "spearman_O_minus_S_vs_2022": float(spearmanr(cy["O_minus_S_tau10_usd_m"], c22["O_minus_S_tau10_usd_m"]).statistic),
            "sign_agreement_O_minus_D_vs_2022_pct": float(100.0 * (np.sign(cy["O_minus_D_tau10_usd_m"]) == np.sign(c22["O_minus_D_tau10_usd_m"])).mean()),
        }

    w_prim = world_df[(world_df["basis"] == "HFCE_strict_VA") & (world_df["scope"] == "all_areas")]
    pre = w_prim[w_prim["year"].between(2016, 2019)]
    post = w_prim[w_prim["year"].between(2020, 2022)]

    summary = {
        "years": YEARS,
        "nominal_unit_warning": "All monetary values are in current nominal USD; price vs quantity effects are not separately identified.",
        "gate1_5_2022_invariance_max_diff_usd_m": diff_2022_B,
        "common_balanced_donor_count": len(common_donors),
        "common_balanced_donors": sorted(common_donors),
        "all_observed_donors_by_year": {str(y): len(donor_sets_by_year[y]) for y in YEARS},
        "wb_income_reclassifications": reclassified,
        "pre_pandemic_2016_2019_mean": {
            "world_B_usd_m": float(pre["total"].mean()),
            "share_DE_of_foreign_pct": float(100.0 * pre["share_DE_of_foreign"].mean()),
            "share_D_of_foreign_pct": float(100.0 * pre["share_D_of_foreign"].mean()),
            "share_E_of_foreign_pct": float(100.0 * pre["share_E_of_foreign"].mean()),
            "tau10_half_L1_O_minus_D_usd_m": float(pre["tau10_half_L1_O_minus_D_usd_m"].mean()),
            "tau10_half_L1_O_minus_S_usd_m": float(pre["tau10_half_L1_O_minus_S_usd_m"].mean()),
        },
        "pandemic_post_2020_2022_mean": {
            "world_B_usd_m": float(post["total"].mean()),
            "share_DE_of_foreign_pct": float(100.0 * post["share_DE_of_foreign"].mean()),
            "share_D_of_foreign_pct": float(100.0 * post["share_D_of_foreign"].mean()),
            "share_E_of_foreign_pct": float(100.0 * post["share_E_of_foreign"].mean()),
            "tau10_half_L1_O_minus_D_usd_m": float(post["tau10_half_L1_O_minus_D_usd_m"].mean()),
            "tau10_half_L1_O_minus_S_usd_m": float(post["tau10_half_L1_O_minus_S_usd_m"].mean()),
        },
        "rank_stability_vs_2022": rank_stab,
        "year_audits": year_audits,
    }
    (OUT / "GATE2_1_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    runtime_log["total_runtime_sec"] = round(time.perf_counter() - t0, 2)
    (OUT / "GATE2_1_RUNTIME_LOG.json").write_text(json.dumps(runtime_log, indent=2) + "\n", encoding="utf-8")

    make_figures(world_df, vat_df, income_df)
    print(f"\nGate 2.1 complete in {runtime_log['total_runtime_sec']}s! 2022 invariance diff={diff_2022_B:.3e}")


if __name__ == "__main__":
    main()
