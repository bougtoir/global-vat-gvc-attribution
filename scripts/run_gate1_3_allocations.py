"""Gate 1.3 & 1.5: Compare D, S, O allocation rules on uniform and observed VAT pools,
run exhaustive 5-set (A, B, C, D, E) third-country & ROW-separated decomposition,
apply D/E decomposition to observed VAT pool (baseline & symmetric),
aggregate by income & 4-/5-group sectors, verify against E_IKJ_HFCE_2022.parquet,
and generate reproducible figures.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ["SOURCE_DATE_EPOCH"] = "1797344477"

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["svg.hashsalt"] = "global-vat-gvc-gate1-2026"
plt.rcParams["font.size"] = 9

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from src.mrio_core import LeontiefSystem, load_icio_csv
from src.allocations import (
    allocate_pool,
    compute_vat_clearing_scenarios,
    compute_weight_matrices,
    decompose_five_sets,
    decompose_five_sets_component,
    decompose_vat_pool_five_sets,
)

RAW = BASE / "data" / "raw"
OUT = BASE / "outputs"
FIG = BASE / "figures"
FIG.mkdir(parents=True, exist_ok=True)

LAMBDAS = [0.0, 0.05, 0.10, 0.25, 0.50, 1.0]


def concentration_stats(values: np.ndarray) -> dict:
    v = np.asarray(values, dtype=np.float64)
    v = v[np.isfinite(v) & (v > 0)]
    if len(v) == 0:
        return {"n_pos": 0, "sum": 0.0, "top3_share": np.nan, "top5_share": np.nan, "hhi": np.nan}
    s = v.sum()
    vs = np.sort(v)[::-1]
    shares = vs / s
    return {
        "n_pos": int(len(v)),
        "sum": float(s),
        "top3_share": float(shares[:3].sum()),
        "top5_share": float(shares[:5].sum()),
        "hhi": float(np.sum(shares ** 2)),
    }


def make_figures(
    country_df: pd.DataFrame,
    third_df: pd.DataFrame,
    sec5_df: pd.DataFrame,
    inc_df: pd.DataFrame,
    bridge_df: pd.DataFrame,
    tiva_marg_df: pd.DataFrame,
    summary: dict,
) -> None:
    def save_fig(fig, stem: str):
        fig.tight_layout()
        fig.savefig(FIG / f"{stem}.png", dpi=300, bbox_inches="tight")
        fig.savefig(FIG / f"{stem}.svg", bbox_inches="tight")
        plt.close(fig)

    # Fig 1: Accounting bridge & TiVA benchmark
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))
    top_b = bridge_df.sort_values("F_j_basic_price_hfce", ascending=False).head(12)
    y_pos = np.arange(len(top_b))
    ax1.barh(y_pos, top_b["B_j_embodied_va"] / 1e3, color="#2b5c8f", label="Embodied VA ($B_j$)")
    ax1.barh(y_pos, top_b["embodied_TLS_interm"] / 1e3, left=top_b["B_j_embodied_va"] / 1e3,
             color="#e07b39", label="Embodied Interm. TLS")
    ax1.barh(y_pos, top_b["direct_TLS_on_HFCE_final"] / 1e3,
             left=(top_b["B_j_embodied_va"] + top_b["embodied_TLS_interm"]) / 1e3,
             color="#8c564b", alpha=0.8, label="Direct TLS on HFCE")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(top_b["destination"])
    ax1.invert_yaxis()
    ax1.set_xlabel("USD billion (2022 current prices)")
    ax1.set_title("A. HFCE Valuation Bridge (Top 12 Destinations)")
    ax1.legend(fontsize=7.5, loc="lower right")

    ax2.scatter(tiva_marg_df["tiva_origin"] / 1e3, tiva_marg_df["icio_va_plus_tls_origin"] / 1e3,
                s=22, alpha=0.8, color="#2b5c8f", label=f"Origin VA+TLS ({summary['n_areas']} areas)")
    lim = max(tiva_marg_df["tiva_origin"].max(), tiva_marg_df["icio_va_plus_tls_origin"].max()) / 1e3 * 1.05
    ax2.plot([0, lim], [0, lim], "--", color="gray", lw=1)
    ax2.set_xlabel("Official OECD TiVA 2025 v1.1 FDVA (USD bn)")
    ax2.set_ylabel("Regular ICIO 2025 (VA+TLS) ALL_FD (USD bn)")
    ax2.set_title("B. Independent Benchmark vs. Official TiVA 2025 v1.1")
    ax2.legend(fontsize=8)
    save_fig(fig, "fig1_accounting_bridge_and_tiva_benchmark")

    # Fig 2: 5-set foreign VA split (C, D, E) by top destinations & 5-group origin sectors
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.9))
    top_d = third_df.sort_values("B_j_usd_m", ascending=False).head(15)
    y_pos = np.arange(len(top_d))
    f_C = 100.0 * top_d["C_foreign_direct_j"] / top_d["B_j_usd_m"]
    f_D = 100.0 * top_d["D_two_area_upstream_j"] / top_d["B_j_usd_m"]
    f_E = 100.0 * top_d["E_three_area_upstream_j"] / top_d["B_j_usd_m"]
    ax1.barh(y_pos, f_C, color="#4c78a8", label="C: Foreign direct supplier ($i=k\\neq j$)")
    ax1.barh(y_pos, f_D, left=f_C, color="#f58518", label="D: 2-area upstream via dom. supplier ($i\\neq j, k=j$)")
    ax1.barh(y_pos, f_E, left=f_C + f_D, color="#e45756", label="E: 3-area upstream ($i\\neq j, i\\neq k, k\\neq j$)")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(top_d["area"])
    ax1.invert_yaxis()
    ax1.set_xlabel("Share of destination HFCE embodied VA $B_j$ (%)")
    ax1.set_title("A. Foreign VA Split (Sets C, D, E) in Top 15 Destinations")
    ax1.legend(fontsize=7.0, loc="lower right")

    s_pos = np.arange(len(sec5_df))
    w = 0.25
    ax2.bar(s_pos - w, 100.0 * sec5_df["share_C_of_foreign"], width=w, color="#4c78a8", label="C: Foreign direct (% foreign)")
    ax2.bar(s_pos, 100.0 * sec5_df["share_D_of_foreign"], width=w, color="#f58518", label="D: 2-area upstream (% foreign)")
    ax2.bar(s_pos + w, 100.0 * sec5_df["share_E_of_foreign"], width=w, color="#e45756", label="E: 3-area upstream (% foreign)")
    ax2.set_xticks(s_pos)
    short_labels = [s.replace("Utilities_Construction", "Util.&Const.\n(D,E,F)").replace("Services_G_to_T", "Services\n(G-T)") for s in sec5_df["broad_sector_5"]]
    ax2.set_xticklabels(short_labels, fontsize=8)
    ax2.set_ylabel("Share of sector foreign VA (%)")
    ax2.set_title("B. Foreign VA Split (C, D, E) by 5-Group Origin Sector")
    ax2.legend(fontsize=7.2)
    save_fig(fig, "fig2_third_country_decomposition")

    # Fig 3: O - S vs O - D divergence
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 5.0))
    sub_os = pd.concat([
        country_df.sort_values("O_minus_S_tau10_usd_m", ascending=False).head(10),
        country_df.sort_values("O_minus_S_tau10_usd_m", ascending=True).head(10),
    ]).drop_duplicates("area").sort_values("O_minus_S_tau10_usd_m", ascending=True)
    colors = ["#d62728" if v < 0 else "#2ca02c" for v in sub_os["O_minus_S_tau10_usd_m"]]
    ax1.barh(np.arange(len(sub_os)), sub_os["O_minus_S_tau10_usd_m"] / 1e3, color=colors)
    ax1.axvline(0, color="black", lw=0.8)
    ax1.set_yticks(np.arange(len(sub_os)))
    ax1.set_yticklabels(sub_os["area"])
    ax1.set_xlabel("O minus S at $\\tau=10\\%$ (USD billion)")
    ax1.set_title("A. Upstream Reassignment ($O - S$): Top Gainers & Losers")

    sub_od = pd.concat([
        country_df.sort_values("O_minus_D_tau10_usd_m", ascending=False).head(10),
        country_df.sort_values("O_minus_D_tau10_usd_m", ascending=True).head(10),
    ]).drop_duplicates("area").sort_values("O_minus_D_tau10_usd_m", ascending=True)
    colors2 = ["#d62728" if v < 0 else "#2b5c8f" for v in sub_od["O_minus_D_tau10_usd_m"]]
    ax2.barh(np.arange(len(sub_od)), sub_od["O_minus_D_tau10_usd_m"] / 1e3, color=colors2)
    ax2.axvline(0, color="black", lw=0.8)
    ax2.set_yticks(np.arange(len(sub_od)))
    ax2.set_yticklabels(sub_od["area"])
    ax2.set_xlabel("O minus D at $\\tau=10\\%$ (USD billion)")
    ax2.set_title("B. Origin vs. Destination ($O - D$): Top Gainers & Losers")
    save_fig(fig, "fig3_rule_divergence_O_S_D")

    # Fig 4: Observed VAT receipt pool (lambda=0.05)
    n_donors = summary["observed_vat_pool"]["n_observed_positive_donors"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.8))
    donors = country_df[country_df["is_observed_vat_donor"]].copy()
    top_net = pd.concat([
        donors.sort_values("vat_net_lam05_usd_m", ascending=False).head(8),
        donors.sort_values("vat_net_lam05_usd_m", ascending=True).head(8),
    ]).drop_duplicates("area").sort_values("vat_net_lam05_usd_m", ascending=True)
    c_net = ["#d62728" if v < 0 else "#2ca02c" for v in top_net["vat_net_lam05_usd_m"]]
    ax1.barh(np.arange(len(top_net)), top_net["vat_net_lam05_usd_m"] / 1e3, color=c_net)
    ax1.axvline(0, color="black", lw=0.8)
    ax1.set_yticks(np.arange(len(top_net)))
    ax1.set_yticklabels(top_net["area"])
    ax1.set_xlabel("Conditional net change at $\\lambda=5\\%$ (USD billion)")
    ax1.set_title(f"A. Observed VAT Pool ({n_donors} Donors, $\\lambda=5\\%$): Conditional Net")

    top_in = country_df.sort_values("vat_inflow_lam05_usd_m", ascending=False).head(15).sort_values("vat_inflow_lam05_usd_m", ascending=True)
    c_in = ["#4c78a8" if d else "#e07b39" for d in top_in["is_observed_vat_donor"]]
    ax2.barh(np.arange(len(top_in)), top_in["vat_inflow_lam05_usd_m"] / 1e3, color=c_in)
    ax2.set_yticks(np.arange(len(top_in)))
    ax2.set_yticklabels(top_in["area"])
    ax2.set_xlabel("Gross cross-border inflow at $\\lambda=5\\%$ (USD billion)")
    ax2.set_title("B. Top 15 Gross Recipients (Blue=Donor, Orange=Non-Donor)")
    save_fig(fig, "fig4_observed_vat_pool_lambda05")

    # Fig 5: Historical World Bank Income Group distribution (2022)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.5))
    order = ["HIC", "UMIC", "LMIC", "LIC", "RESIDUAL_REGION"]
    inc_ord = inc_df.set_index("wb_income_2022").reindex(order).reset_index()
    labels = [f"{r['wb_income_2022']}\n(n={int(r['n_areas'])})" for _, r in inc_ord.iterrows()]
    x = np.arange(len(inc_ord))
    ax1.bar(x - 0.18, inc_ord["O_minus_D_tau10_usd_m"] / 1e3, width=0.35, color="#2b5c8f", label="$O - D$ ($\\tau=10\\%$)")
    ax1.bar(x + 0.18, inc_ord["O_minus_S_tau10_usd_m"] / 1e3, width=0.35, color="#f58518", label="$O - S$ ($\\tau=10\\%$)")
    ax1.axhline(0, color="black", lw=0.8)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylabel("USD billion (2022 HFCE basis)")
    lic_list = country_df.loc[country_df["wb_income_2022"] == "LIC", "area"].tolist()
    ax1.set_title(f"A. Net Reallocation by 2022 Income Group (LIC = {', '.join(lic_list)} only)")
    ax1.legend(fontsize=8)

    grp_order = ["HIC", "UMIC", "LMIC", "LIC"]
    data_box = [
        country_df[(country_df["wb_income_2022"] == g) & country_df["O_minus_D_tau10_pct_gdp"].notna()]["O_minus_D_tau10_pct_gdp"].to_numpy()
        for g in grp_order
    ]
    n_obs_gdp = summary["observed_vat_pool"]["n_countries_with_wdi_gdp"]
    miss_gdp = ", ".join(summary["observed_vat_pool"]["countries_missing_wdi_gdp"])
    ax2.boxplot(data_box, tick_labels=grp_order, showfliers=True)
    ax2.axhline(0, color="black", lw=0.8, ls="--")
    ax2.set_ylabel("$O - D$ at $\\tau=10\\%$ (% of 2022 WDI GDP)")
    ax2.set_title(f"B. Within-Group Dispersion (n={n_obs_gdp} WDI-obs.; excl. {miss_gdp})")
    save_fig(fig, "fig5_income_group_distribution")


def verify_against_parquet(E_hfce: np.ndarray, areas: list[str], tc5: dict) -> dict:
    """Independently load outputs/E_IKJ_HFCE_2022.parquet and verify every (i, k, j) cell and 5-set total."""
    pq_path = OUT / "E_IKJ_HFCE_2022.parquet"
    df = pd.read_parquet(pq_path)
    i_col, k_col, j_col, v_col = "origin_i", "supplier_k", "destination_j", "va_usd_million"

    C = len(areas)
    expected_rows = C * C * C
    if len(df) != expected_rows:
        raise RuntimeError(f"Parquet row count mismatch: expected {expected_rows}, got {len(df)}")
    area_to_idx = {a: idx for idx, a in enumerate(areas)}
    ii = df[i_col].map(area_to_idx)
    kk = df[k_col].map(area_to_idx)
    jj = df[j_col].map(area_to_idx)
    if ii.isna().any() or kk.isna().any() or jj.isna().any():
        raise RuntimeError("Parquet contains unknown area codes outside ICIO areas")
    ii_arr = ii.to_numpy(dtype=np.int64)
    kk_arr = kk.to_numpy(dtype=np.int64)
    jj_arr = jj.to_numpy(dtype=np.int64)

    # Reconstruct full (C, C, C) tensor and fail closed on duplicate/missing (i, k, j) triples or any per-cell mismatch
    seen = np.zeros((C, C, C), dtype=np.int8)
    np.add.at(seen, (ii_arr, kk_arr, jj_arr), 1)
    if not np.all(seen == 1):
        raise RuntimeError("Parquet does not form a bijective (i, k, j) grid (duplicate or missing triples detected)")
    E_pq = np.empty((C, C, C), dtype=np.float64)
    E_pq[ii_arr, kk_arr, jj_arr] = df[v_col].to_numpy(dtype=np.float64)
    if not np.all(np.isfinite(E_pq)):
        raise RuntimeError("Parquet contains NaN or Inf values in va_usd_million")
    max_cell_err = float(np.max(np.abs(E_pq - E_hfce)))
    if not (max_cell_err <= 1e-6):
        raise RuntimeError(f"Parquet per-cell (i, k, j) mismatch vs in-memory E_hfce: max_abs_diff={max_cell_err:.3e}")

    mA = (df[i_col] == df[k_col]) & (df[k_col] == df[j_col])
    mB = (df[i_col] == df[j_col]) & (df[i_col] != df[k_col])
    mC = (df[i_col] == df[k_col]) & (df[i_col] != df[j_col])
    mD = (df[i_col] != df[j_col]) & (df[k_col] == df[j_col])
    mE = (df[i_col] != df[j_col]) & (df[i_col] != df[k_col]) & (df[k_col] != df[j_col])

    w = tc5["world_and_row_split"]["all_areas"]
    checks = {
        "A": abs(float(df.loc[mA, v_col].sum()) - w["A_pure_domestic"]),
        "B": abs(float(df.loc[mB, v_col].sum()) - w["B_returning_domestic"]),
        "C": abs(float(df.loc[mC, v_col].sum()) - w["C_foreign_direct_supplier"]),
        "D": abs(float(df.loc[mD, v_col].sum()) - w["D_foreign_upstream_via_domestic_supplier"]),
        "E": abs(float(df.loc[mE, v_col].sum()) - w["E_strict_three_distinct_areas"]),
    }
    max_err = max(checks.values())
    if max_err > 1e-6:
        raise RuntimeError(f"Parquet 5-set verification mismatch: {checks}")

    # Export small CSV audit projection (top 100 strict 3-area triples E) for parquet-free auditing
    df_E = df.loc[mE].sort_values(v_col, ascending=False).head(100).copy()
    df_E["involves_ROW"] = (df_E[i_col] == "ROW") | (df_E[k_col] == "ROW") | (df_E[j_col] == "ROW")
    df_E.to_csv(OUT / "E_IKJ_AUDIT_PROJECTION_TOP100_SET_E.csv", index=False)

    return {
        "parquet_rows": int(len(df)),
        "max_abs_cell_diff_usd_m": max_cell_err,
        "max_abs_diff_5set_usd_m": float(max_err),
        "per_set_abs_diff": checks,
    }


def main():
    # Fail-closed raw-source verification before any MRIO solve (Gate 2.0.4)
    from scripts.gate1_1_provenance_and_gate0_check import GATE1_REQUIRED_LOCK_FILES, verify_source_lock
    verify_source_lock(BASE, OUT / "SOURCE_LOCK.json", required_files=GATE1_REQUIRED_LOCK_FILES)
    print("Loading Gate 1.2 arrays and metadata...")
    npz = np.load(OUT / "mrio_gate1_2_arrays.npz", allow_pickle=False)
    areas = list(npz["areas"])
    C = len(areas)
    E_hfce = npz["E_hfce"]
    B_hfce = npz["B_hfce"]
    E_all = npz["E_all"]
    B_all = npz["B_all"]
    E_h_npish = npz["E_hfce_npish"]
    B_h_npish = npz["B_hfce_npish"]
    E_h_npish_dp = npz["E_hfce_npish_dpabr"]
    B_h_npish_dp = npz["B_hfce_npish_dpabr"]

    meta = pd.read_csv(OUT / "COUNTRY_METADATA_2022.csv").set_index("area_code").reindex(areas).reset_index()
    sec_conc = pd.read_csv(OUT / "SECTOR_CONCORDANCE_50.csv")

    # 1. Three allocation rules (D, S, O) on primary HFCE basis (tau=0.10 and tau=1.0)
    W_hfce = compute_weight_matrices(E_hfce, B_hfce)
    P_tau10 = 0.10 * B_hfce
    P_tau100 = 1.00 * B_hfce

    alloc_D_10 = allocate_pool(W_hfce["D"], P_tau10)
    alloc_S_10 = allocate_pool(W_hfce["S"], P_tau10)
    alloc_O_10 = allocate_pool(W_hfce["O"], P_tau10)

    alloc_D_100 = allocate_pool(W_hfce["D"], P_tau100)
    alloc_S_100 = allocate_pool(W_hfce["S"], P_tau100)
    alloc_O_100 = allocate_pool(W_hfce["O"], P_tau100)

    # 2. Exhaustive 5-set (A, B, C, D, E) & ROW-separated decomposition (HFCE)
    tc = decompose_five_sets(E_hfce, B_hfce, areas=areas, row_code="ROW")
    pq_audit = verify_against_parquet(E_hfce, areas, tc)

    third_df = pd.DataFrame({
        "area": areas,
        "wb_income_2022": meta["wb_income_2022"].values,
        "B_j_usd_m": B_hfce,
        "own_total_j": tc["own_total_j"],
        "pure_dom_j": tc["A_pure_dom_j"],
        "returning_dom_j": tc["B_returning_dom_j"],
        "foreign_direct_j": tc["C_foreign_direct_j"],
        "third_country_j": tc["broad_upstream_DE_j"],
        "A_pure_dom_j": tc["A_pure_dom_j"],
        "B_returning_dom_j": tc["B_returning_dom_j"],
        "C_foreign_direct_j": tc["C_foreign_direct_j"],
        "D_two_area_upstream_j": tc["D_two_area_upstream_j"],
        "E_three_area_upstream_j": tc["E_three_area_upstream_j"],
        "foreign_pool_j": tc["foreign_pool_j"],
        "direct_imported_final_j": tc["direct_imported_final_j"],
        "own_share_of_total_j": tc["own_total_j"] / B_hfce,
        "foreign_direct_share_of_total_j": tc["share_C_total_j"],
        "third_share_of_total_j": tc["share_DE_total_j"],
        "third_share_of_foreign_j": tc["share_DE_foreign_j"],
        "share_A_total_j": tc["share_A_total_j"],
        "share_B_total_j": tc["share_B_total_j"],
        "share_C_total_j": tc["share_C_total_j"],
        "share_D_total_j": tc["share_D_total_j"],
        "share_E_total_j": tc["share_E_total_j"],
        "share_D_foreign_j": tc["share_D_foreign_j"],
        "share_E_foreign_j": tc["share_E_foreign_j"],
        "share_E_direct_imported_final_j": tc["share_E_direct_imported_final_j"],
        "own_origin_i": tc["own_origin_i"],
        "foreign_direct_origin_i": tc["C_foreign_direct_i"],
        "third_country_origin_i": tc["broad_upstream_DE_i"],
        "D_two_area_origin_i": tc["D_two_area_upstream_i"],
        "E_three_area_origin_i": tc["E_three_area_upstream_i"],
        "origin_third_share_of_foreign_exports": tc["broad_upstream_DE_i"] / np.maximum(tc["C_foreign_direct_i"] + tc["broad_upstream_DE_i"], 1e-12),
    })
    third_df.to_csv(OUT / "THIRD_COUNTRY_DECOMPOSITION.csv", index=False)

    # Save 5-set world & ROW split summary CSV
    row_split_rows = []
    for scope_key in ("all_areas", "individual_economies_only_excl_ROW", "flows_involving_ROW_any_axis"):
        rec = {"scope": scope_key}
        rec.update(tc["world_and_row_split"][scope_key])
        row_split_rows.append(rec)
    pd.DataFrame(row_split_rows).to_csv(OUT / "FIVE_SET_WORLD_AND_ROW_SUMMARY.csv", index=False)

    # 3. Observed VAT receipt pool R_j (66 observed positive donors in OECD 5111 S13 2022)
    donor_mask = (meta["vat_status"] == "OBSERVED_POSITIVE_OECD_5111").to_numpy()
    non_vat_mask = meta["vat_status"].isin(["CONFIRMED_NON_VAT_ZERO_OECD_5111", "CONFIRMED_NON_VAT_NOT_IN_OECD_5111"]).to_numpy()
    R_obs = np.where(donor_mask, meta["oecd_5111_s13_2022_usd_million"].fillna(0.0).to_numpy(dtype=np.float64), 0.0)

    vat_scen = compute_vat_clearing_scenarios(W_hfce["O"], R_obs, donor_mask, LAMBDAS)
    vat_S_lam1 = allocate_pool(W_hfce["S"], R_obs)

    # Apply 5-set (C, D, E, D+E) decomposition directly to observed VAT pool across required lambda grid
    vat_5set_lambdas = [0.0, 0.01, 0.05, 0.10, 1.00]
    vat_5set_by_lam = {
        f"{lam:.2f}": decompose_vat_pool_five_sets(E_hfce, B_hfce, R_obs, donor_mask, lam, areas=areas, row_code="ROW")
        for lam in vat_5set_lambdas
    }
    vat_5set_05 = vat_5set_by_lam["0.05"]
    vat_5set_100 = vat_5set_by_lam["1.00"]
    # Verify exact linearity in lambda and exact zero boundary at lambda=0.00
    for scen_lbl in ("baseline_all_recipients", "symmetric_participants_only"):
        v0 = vat_5set_by_lam["0.00"][scen_lbl]
        v1 = vat_5set_by_lam["1.00"][scen_lbl]
        for k in ("cleared_pool_lam_R_usd_m", "cross_border_total_C_D_E_usd_m", "D_two_area_upstream_usd_m", "E_three_area_upstream_usd_m", "returned_to_donor_from_nonparticipants_usd_m"):
            if abs(v0[k]) > 1e-12:
                raise RuntimeError(f"lambda=0 boundary violated for {scen_lbl}.{k}: {v0[k]}")
            for lam in (0.01, 0.05, 0.10):
                vl = vat_5set_by_lam[f"{lam:.2f}"][scen_lbl][k]
                if abs(vl - lam * v1[k]) > 1e-7 * max(abs(v1[k]), 1.0):
                    raise RuntimeError(f"Linearity in lambda violated for {scen_lbl}.{k} at lam={lam}")
    vat_5set_rows = []
    for lam in vat_5set_lambdas:
        lam_lbl = f"{lam:.2f}"
        vobj = vat_5set_by_lam[lam_lbl]
        for scen_lbl in ("baseline_all_recipients", "symmetric_participants_only"):
            r = {"lambda": lam_lbl, "scenario": scen_lbl}
            r.update(vobj[scen_lbl])
            vat_5set_rows.append(r)
    pd.DataFrame(vat_5set_rows).to_csv(OUT / "VAT_POOL_FIVE_SET_DECOMPOSITION.csv", index=False)

    # Compute ranks for D, S, O (tau=0.10 gross)
    rank_D = pd.Series(alloc_D_10["gross"]).rank(ascending=False, method="min").to_numpy(dtype=int)
    rank_S = pd.Series(alloc_S_10["gross"]).rank(ascending=False, method="min").to_numpy(dtype=int)
    rank_O = pd.Series(alloc_O_10["gross"]).rank(ascending=False, method="min").to_numpy(dtype=int)

    gdp_m = meta["wdi_gdp_2022_usd_million"].to_numpy(dtype=np.float64)
    pop = meta["wdi_pop_2022"].to_numpy(dtype=np.float64)

    lam05_b = vat_scen["baseline"]["0.05"]
    lam10_b = vat_scen["baseline"]["0.10"]
    lam25_b = vat_scen["baseline"]["0.25"]
    lam100_b = vat_scen["baseline"]["1.00"]
    lam05_sym = vat_scen["symmetric"]["0.05"]
    lam100_sym = vat_scen["symmetric"]["1.00"]

    O_minus_D_10 = alloc_O_10["gross"] - alloc_D_10["gross"]
    O_minus_S_10 = alloc_O_10["gross"] - alloc_S_10["gross"]
    S_minus_D_10 = alloc_S_10["gross"] - alloc_D_10["gross"]

    sign_reversal_S_vs_O = (np.sign(S_minus_D_10) != np.sign(O_minus_D_10)) & (np.abs(S_minus_D_10) > 1e-6) & (np.abs(O_minus_D_10) > 1e-6)

    country_df = pd.DataFrame({
        "area": areas,
        "area_name": meta["area_name"].values,
        "is_country": meta["is_country"].values,
        "wb_income_2022": meta["wb_income_2022"].values,
        "vat_status": meta["vat_status"].values,
        "is_observed_vat_donor": donor_mask,
        "is_confirmed_non_vat": non_vat_mask,
        "wdi_gdp_2022_usd_m": gdp_m,
        "wdi_pop_2022": pop,
        "oecd_5111_vat_2022_usd_m": meta["oecd_5111_s13_2022_usd_million"].values,
        "B_j_hfce_usd_m": B_hfce,
        "D_gross_tau10_usd_m": alloc_D_10["gross"],
        "S_gross_tau10_usd_m": alloc_S_10["gross"],
        "O_gross_tau10_usd_m": alloc_O_10["gross"],
        "O_minus_D_tau10_usd_m": O_minus_D_10,
        "O_minus_S_tau10_usd_m": O_minus_S_10,
        "S_minus_D_tau10_usd_m": S_minus_D_10,
        "O_minus_D_tau100_usd_m": alloc_O_100["gross"] - alloc_D_100["gross"],
        "O_minus_S_tau100_usd_m": alloc_O_100["gross"] - alloc_S_100["gross"],
        "O_minus_D_tau10_pct_gdp": np.where(np.isfinite(gdp_m) & (gdp_m > 0), 100.0 * O_minus_D_10 / gdp_m, np.nan),
        "O_minus_S_tau10_pct_gdp": np.where(np.isfinite(gdp_m) & (gdp_m > 0), 100.0 * O_minus_S_10 / gdp_m, np.nan),
        "O_minus_D_tau10_usd_per_cap": np.where(np.isfinite(pop) & (pop > 0), 1e6 * O_minus_D_10 / pop, np.nan),
        "rank_D_gross": rank_D,
        "rank_S_gross": rank_S,
        "rank_O_gross": rank_O,
        "rank_change_O_vs_S": rank_S - rank_O,
        "sign_reversal_O_D_vs_S_D": sign_reversal_S_vs_O,
        "third_country_origin_va_usd_m": tc["broad_upstream_DE_i"],
        "D_two_area_origin_va_usd_m": tc["D_two_area_upstream_i"],
        "E_three_area_origin_va_usd_m": tc["E_three_area_upstream_i"],
        "vat_inflow_lam05_usd_m": lam05_b["inflow"],
        "vat_outflow_lam05_usd_m": np.where(donor_mask, lam05_b["outflow"], np.nan),
        "vat_net_lam05_usd_m": np.where(donor_mask, lam05_b["net"], np.nan),
        "vat_net_lam05_pct_gdp": np.where(donor_mask & np.isfinite(gdp_m) & (gdp_m > 0), 100.0 * lam05_b["net"] / gdp_m, np.nan),
        "vat_net_lam05_pct_vat": np.divide(
            100.0 * lam05_b["net"], R_obs,
            out=np.full(C, np.nan, dtype=np.float64),
            where=donor_mask & (R_obs > 0),
        ),
        "vat_inflow_lam05_pct_gdp": np.where(np.isfinite(gdp_m) & (gdp_m > 0), 100.0 * lam05_b["inflow"] / gdp_m, np.nan),
        "vat_inflow_lam10_usd_m": lam10_b["inflow"],
        "vat_net_lam10_usd_m": np.where(donor_mask, lam10_b["net"], np.nan),
        "vat_inflow_lam25_usd_m": lam25_b["inflow"],
        "vat_net_lam25_usd_m": np.where(donor_mask, lam25_b["net"], np.nan),
        "vat_inflow_lam100_usd_m": lam100_b["inflow"],
        "vat_outflow_lam100_usd_m": np.where(donor_mask, lam100_b["outflow"], np.nan),
        "vat_net_lam100_usd_m": np.where(donor_mask, lam100_b["net"], np.nan),
        "vat_O_minus_S_lam100_usd_m": lam100_b["gross"] - vat_S_lam1["gross"],
        "vat_sym_net_lam05_usd_m": np.where(donor_mask, lam05_sym["net"], np.nan),
        "vat_sym_net_lam100_usd_m": np.where(donor_mask, lam100_sym["net"], np.nan),
    })
    country_df.to_csv(OUT / "COUNTRY_ALLOCATIONS.csv", index=False)

    # 4. Bilateral directed transfers parquet
    ii, jj = np.meshgrid(np.arange(C), np.arange(C), indexing="ij")
    off_diag = ii != jj
    area_arr = np.array(areas)
    bilat_df = pd.DataFrame({
        "recipient_i": area_arr[ii[off_diag]],
        "donor_j": area_arr[jj[off_diag]],
        "O_weight_ij": W_hfce["O"][off_diag],
        "S_weight_ij": W_hfce["S"][off_diag],
        "uniform_tau10_O_usd_m": alloc_O_10["F"][off_diag],
        "uniform_tau10_S_usd_m": alloc_S_10["F"][off_diag],
        "observed_vat_lam05_usd_m": lam05_b["F"][off_diag],
        "observed_vat_lam100_usd_m": lam100_b["F"][off_diag],
    })
    bilat_df.to_parquet(OUT / "BILATERAL_TRANSFERS.parquet", index=False)

    # 5. Income group summary (2022 historical WB classification, ROW separate)
    inc_rows = []
    for grp, gdf in country_df.groupby("wb_income_2022", sort=False):
        donors_g = gdf[gdf["is_observed_vat_donor"]]
        inc_rows.append({
            "wb_income_2022": grp,
            "n_areas": int(len(gdf)),
            "n_observed_vat_donors": int(len(donors_g)),
            "sum_gdp_usd_m": float(gdf["wdi_gdp_2022_usd_m"].sum(min_count=1)) if gdf["wdi_gdp_2022_usd_m"].notna().any() else np.nan,
            "sum_B_hfce_usd_m": float(gdf["B_j_hfce_usd_m"].sum()),
            "sum_observed_vat_usd_m": float(donors_g["oecd_5111_vat_2022_usd_m"].sum()),
            "O_minus_D_tau10_usd_m": float(gdf["O_minus_D_tau10_usd_m"].sum()),
            "O_minus_S_tau10_usd_m": float(gdf["O_minus_S_tau10_usd_m"].sum()),
            "n_net_gainers_O_D": int((gdf["O_minus_D_tau10_usd_m"] > 0).sum()),
            "n_net_gainers_O_S": int((gdf["O_minus_S_tau10_usd_m"] > 0).sum()),
            "median_O_minus_D_pct_gdp": float(gdf["O_minus_D_tau10_pct_gdp"].median()) if gdf["O_minus_D_tau10_pct_gdp"].notna().any() else np.nan,
            "sum_third_country_origin_va_usd_m": float(gdf["third_country_origin_va_usd_m"].sum()),
            "sum_D_two_area_origin_va_usd_m": float(gdf["D_two_area_origin_va_usd_m"].sum()),
            "sum_E_three_area_origin_va_usd_m": float(gdf["E_three_area_origin_va_usd_m"].sum()),
            "sum_vat_inflow_lam05_usd_m": float(gdf["vat_inflow_lam05_usd_m"].sum()),
            "sum_vat_net_lam05_donors_only_usd_m": float(donors_g["vat_net_lam05_usd_m"].sum()) if len(donors_g) > 0 else np.nan,
            "n_vat_net_gainers_donors_only": int((donors_g["vat_net_lam05_usd_m"] > 0).sum()),
        })
    inc_df = pd.DataFrame(inc_rows)
    inc_df.to_csv(OUT / "INCOME_GROUP_SUMMARY.csv", index=False)

    # 6. Sector decomposition: BOTH 4-group (with explicit Services_incl_DEF label) and 5-group (separating Utilities & Construction D/E/F)
    print("Computing origin 4-group and 5-group sector decompositions of HFCE E_{ikj}...")
    data = load_icio_csv(RAW / "2022_SML.csv")
    sys_mrio = LeontiefSystem(data)

    def _run_sector_decomp(col_name: str, group_names: list[str], label_override: dict[str, str] | None = None) -> tuple[pd.DataFrame, float]:
        sec_map = dict(zip(sec_conc["sector_code"], sec_conc[col_name]))
        row_groups = np.array([group_names.index(sec_map[lbl.split("_", 1)[1]]) for lbl in data.row_labels], dtype=np.int64)
        E_by_sec = sys_mrio.compute_sector_decomposition(data.Y_by_cat["HFCE"], row_groups, group_names)
        err = float(np.max(np.abs(sum(E_by_sec.values()) - E_hfce)))
        if err >= 1e-7:
            raise RuntimeError(f"Sector decomposition ({col_name}) additivity failed: {err}")
        rows = []
        for g in group_names:
            Eg = E_by_sec[g]
            # Official OECD ICIO can contain small negative industry VA (negative operating surplus)
            w5 = decompose_five_sets_component(Eg, B_hfce, allow_negative=True)["world_and_row_split"]["all_areas"]
            disp = label_override.get(g, g) if label_override else g
            rows.append({
                col_name: disp,
                "total_va_usd_m": w5["total"],
                "share_of_world_hfce_va": w5["total"] / float(B_hfce.sum()),
                "own_va_usd_m": w5["A_pure_domestic"] + w5["B_returning_domestic"],
                "A_pure_dom_usd_m": w5["A_pure_domestic"],
                "B_returning_dom_usd_m": w5["B_returning_domestic"],
                "foreign_va_usd_m": w5["foreign_total_C_D_E"],
                "foreign_direct_va_usd_m": w5["C_foreign_direct_supplier"],
                "D_two_area_upstream_va_usd_m": w5["D_foreign_upstream_via_domestic_supplier"],
                "E_three_area_upstream_va_usd_m": w5["E_strict_three_distinct_areas"],
                "third_country_va_usd_m": w5["D_plus_E_broad_foreign_upstream"],
                "third_share_of_total": w5["share_DE_of_total"],
                "third_share_of_foreign": w5["share_DE_of_foreign"],
                "share_C_of_foreign": w5["share_C_of_foreign"],
                "share_D_of_foreign": w5["share_D_of_foreign"],
                "share_E_of_foreign": w5["share_E_of_foreign"],
            })
        return pd.DataFrame(rows), err

    sec4_df, sec4_err = _run_sector_decomp(
        "broad_sector_4",
        ["Resources", "Materials", "Manufacturing", "Services"],
        label_override={"Services": "Services_incl_DEF"},
    )
    sec4_df.to_csv(OUT / "SECTOR_DECOMPOSITION.csv", index=False)

    sec5_df, sec5_err = _run_sector_decomp(
        "broad_sector_5",
        ["Resources", "Materials", "Manufacturing", "Utilities_Construction", "Services"],
        label_override={"Services": "Services_G_to_T"},
    )
    sec5_df.to_csv(OUT / "SECTOR_DECOMPOSITION_5GROUP.csv", index=False)
    print(f"Sector additivity: 4-group={sec4_err:.3e}, 5-group={sec5_err:.3e}")

    # 7. Final demand category sensitivity (including 5-set D and E shares)
    res_ggfc = sys_mrio.compute_E_and_verify(data.Y_by_cat["GGFC"])
    res_gfcf = sys_mrio.compute_E_and_verify(data.Y_by_cat["GFCF"])
    fd_cases = [
        ("HFCE (Primary)", E_hfce, B_hfce),
        ("HFCE + NPISH", E_h_npish, B_h_npish),
        ("HFCE + NPISH + DPABR", E_h_npish_dp, B_h_npish_dp),
        ("ALL_FD (Benchmark)", E_all, B_all),
        ("GGFC (Government only)", res_ggfc["E"], res_ggfc["B_j"]),
        ("GFCF (Investment only)", res_gfcf["E"], res_gfcf["B_j"]),
    ]
    fd_rows = []
    for label, E_c, B_c in fd_cases:
        w5 = decompose_five_sets(E_c, B_c)["world_and_row_split"]["all_areas"]
        W_c = compute_weight_matrices(E_c, B_c)
        P10 = 0.10 * B_c
        O10 = allocate_pool(W_c["O"], P10)
        S10 = allocate_pool(W_c["S"], P10)
        fd_rows.append({
            "basis": label,
            "world_B_usd_m": w5["total"],
            "world_pool_tau10_usd_m": 0.10 * w5["total"],
            "foreign_share_of_B": w5["foreign_total_C_D_E"] / w5["total"],
            "third_share_of_B": w5["share_DE_of_total"],
            "third_share_of_foreign": w5["share_DE_of_foreign"],
            "share_D_of_foreign": w5["share_D_of_foreign"],
            "share_E_of_foreign": w5["share_E_of_foreign"],
            "gross_cross_border_O_tau10_usd_m": float(O10["inflow"].sum()),
            "half_L1_net_O_minus_D_tau10_usd_m": float(0.5 * np.abs(O10["net"]).sum()),
            "half_L1_O_minus_S_tau10_usd_m": float(0.5 * np.abs(O10["gross"] - S10["gross"]).sum()),
        })
    fd_sens_df = pd.DataFrame(fd_rows)
    fd_sens_df.to_csv(OUT / "FD_SENSITIVITY_SUMMARY.csv", index=False)

    # 8. Coverage & headline summary JSON (single source of truth for all reports)
    w_all = tc["world_and_row_split"]["all_areas"]
    wdi_gdp_obs_mask = country_df["is_country"] & country_df["wdi_gdp_2022_usd_m"].notna()
    wdi_gdp_missing_countries = country_df.loc[country_df["is_country"] & country_df["wdi_gdp_2022_usd_m"].isna(), "area"].tolist()
    donor_gdp = float(country_df.loc[donor_mask & country_df["wdi_gdp_2022_usd_m"].notna(), "wdi_gdp_2022_usd_m"].sum())
    wdi_obs_countries_gdp = float(country_df.loc[wdi_gdp_obs_mask, "wdi_gdp_2022_usd_m"].sum())
    n_countries_with_wdi_gdp = int(wdi_gdp_obs_mask.sum())
    # Also compute denominator over VAT-jurisdiction countries with WDI GDP (excluding confirmed non-VAT USA, MYS, BRN, HKG and missing-GDP TWN)
    vat_jur_wdi_mask = wdi_gdp_obs_mask & (~non_vat_mask)
    vat_jur_wdi_gdp = float(country_df.loc[vat_jur_wdi_mask, "wdi_gdp_2022_usd_m"].sum())
    donor_B = float(B_hfce[donor_mask].sum())
    obs_vat_total = float(R_obs.sum())

    summary = {
        "edition": "OECD ICIO 2025 edition (regular, SML), reference year 2022",
        "primary_basis": "HFCE (Household Final Consumption Expenditure, basic prices, embodied VA B_j)",
        "n_areas": C,
        "n_countries": int(country_df["is_country"].sum()),
        "hfce_world_B_usd_m": w_all["total"],
        "hfce_world_pool_tau10_usd_m": 0.10 * w_all["total"],
        "hfce_own_total_usd_m": w_all["A_pure_domestic"] + w_all["B_returning_domestic"],
        "hfce_pure_domestic_usd_m": w_all["A_pure_domestic"],
        "hfce_returning_domestic_usd_m": w_all["B_returning_domestic"],
        "hfce_foreign_total_usd_m": w_all["foreign_total_C_D_E"],
        "hfce_foreign_direct_usd_m": w_all["C_foreign_direct_supplier"],
        "hfce_D_two_area_upstream_usd_m": w_all["D_foreign_upstream_via_domestic_supplier"],
        "hfce_E_three_area_upstream_usd_m": w_all["E_strict_three_distinct_areas"],
        "hfce_third_country_usd_m": w_all["D_plus_E_broad_foreign_upstream"],
        "hfce_direct_imported_final_usd_m": w_all["direct_imported_final_B_C_E"],
        "hfce_foreign_share_of_B_pct": 100.0 * w_all["foreign_total_C_D_E"] / w_all["total"],
        "hfce_third_share_of_B_pct": 100.0 * w_all["share_DE_of_total"],
        "hfce_third_share_of_foreign_pct": 100.0 * w_all["share_DE_of_foreign"],
        "hfce_D_share_of_foreign_pct": 100.0 * w_all["share_D_of_foreign"],
        "hfce_E_share_of_foreign_pct": 100.0 * w_all["share_E_of_foreign"],
        "hfce_E_share_of_direct_imported_final_pct": 100.0 * w_all["share_E_of_direct_imported_final"],
        "five_set_world_and_row_split": tc["world_and_row_split"],
        "parquet_independent_verification": pq_audit,
        "tau10_O_gross_cross_border_usd_m": float(alloc_O_10["inflow"].sum()),
        "tau10_S_gross_cross_border_usd_m": float(alloc_S_10["inflow"].sum()),
        "tau10_half_L1_O_minus_D_usd_m": float(0.5 * np.abs(O_minus_D_10).sum()),
        "tau10_half_L1_O_minus_S_usd_m": float(0.5 * np.abs(O_minus_S_10).sum()),
        "tau10_sign_reversals_O_vs_S_count": int(sign_reversal_S_vs_O.sum()),
        "tau10_sign_reversals_areas": country_df.loc[sign_reversal_S_vs_O, "area"].tolist(),
        "tau10_concentration_O_inflow": concentration_stats(alloc_O_10["inflow"]),
        "tau10_concentration_O_net_pos": concentration_stats(O_minus_D_10),
        "tau10_concentration_O_minus_S_pos": concentration_stats(O_minus_S_10),
        "observed_vat_pool": {
            "n_observed_positive_donors": int(donor_mask.sum()),
            "n_confirmed_non_vat": int(non_vat_mask.sum()),
            "confirmed_non_vat_areas": country_df.loc[non_vat_mask, "area"].tolist(),
            "total_observed_vat_R_usd_m": obs_vat_total,
            "n_countries_with_wdi_gdp": n_countries_with_wdi_gdp,
            "countries_missing_wdi_gdp": wdi_gdp_missing_countries,
            "donor_share_of_wdi_gdp_obs_countries_pct": 100.0 * donor_gdp / wdi_obs_countries_gdp,
            "n_vat_jurisdictions_with_wdi_gdp": int(vat_jur_wdi_mask.sum()),
            "donor_share_of_vat_jurisdictions_wdi_gdp_pct": 100.0 * donor_gdp / vat_jur_wdi_gdp,
            "donor_share_of_world_hfce_B_pct": 100.0 * donor_B / w_all["total"],
            "lam05_gross_cross_border_usd_m": float(lam05_b["inflow"].sum()),
            "lam100_gross_cross_border_usd_m": float(lam100_b["inflow"].sum()),
            "lam05_gross_to_non_donors_usd_m": float(lam05_b["inflow"][~donor_mask].sum()),
            "lam05_gross_to_confirmed_non_vat_usd_m": float(lam05_b["inflow"][non_vat_mask].sum()),
            "lam05_sym_gross_cross_border_usd_m": float(lam05_sym["inflow"].sum()),
            "lam05_donor_net_gainers_count": int((country_df.loc[donor_mask, "vat_net_lam05_usd_m"] > 0).sum()),
            "lam05_concentration_inflow": concentration_stats(lam05_b["inflow"]),
            "five_set_lam05": vat_5set_05,
            "five_set_lam100": vat_5set_100,
        },
        "sector_additivity_max_err": max(sec4_err, sec5_err),
        "sector4_additivity_max_err": sec4_err,
        "sector5_additivity_max_err": sec5_err,
    }
    (OUT / "GATE1_3_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    # 9. Generate reproducible figures
    bridge_df = pd.read_csv(OUT / "HFCE_VALUATION_BRIDGE.csv")
    tiva_marg_df = pd.read_csv(OUT / "TIVA_BENCHMARK_MARGINALS_81.csv")
    make_figures(country_df, third_df, sec5_df, inc_df, bridge_df, tiva_marg_df, summary)

    # Print concise verification summary
    v05b = vat_5set_05["baseline_all_recipients"]
    v05s = vat_5set_05["symmetric_participants_only"]
    w_no_row = tc["world_and_row_split"]["individual_economies_only_excl_ROW"]
    print("=== GATE 1.5 FIVE-SET & VAT POOL SUMMARY ===")
    print(f"HFCE World B_j = {w_all['total']/1e6:.3f}T USD | Foreign (C+D+E) = {100*w_all['foreign_total_C_D_E']/w_all['total']:.2f}%")
    print(f"  Set A (pure dom i=k=j):            {w_all['A_pure_domestic']/1e3:9.2f}B ({100*w_all['share_A_of_total']:5.2f}% of B)")
    print(f"  Set B (returning dom i=j!=k):      {w_all['B_returning_domestic']/1e3:9.2f}B ({100*w_all['share_B_of_total']:5.2f}% of B)")
    print(f"  Set C (foreign direct i=k!=j):     {w_all['C_foreign_direct_supplier']/1e3:9.2f}B ({100*w_all['share_C_of_total']:5.2f}% of B | {100*w_all['share_C_of_foreign']:5.2f}% of foreign)")
    print(f"  Set D (2-area upstream i!=j,k=j):  {w_all['D_foreign_upstream_via_domestic_supplier']/1e3:9.2f}B ({100*w_all['share_D_of_total']:5.2f}% of B | {100*w_all['share_D_of_foreign']:5.2f}% of foreign)")
    print(f"  Set E (3-area upstream i!=j!=k!=i):{w_all['E_strict_three_distinct_areas']/1e3:9.2f}B ({100*w_all['share_E_of_total']:5.2f}% of B | {100*w_all['share_E_of_foreign']:5.2f}% of foreign | {100*w_all['share_E_of_direct_imported_final']:5.2f}% of dir. imported final)")
    print(f"  Set D+E (broad foreign upstream):  {w_all['D_plus_E_broad_foreign_upstream']/1e3:9.2f}B ({100*w_all['share_DE_of_total']:5.2f}% of B | {100*w_all['share_DE_of_foreign']:5.2f}% of foreign)")
    print(f"  Excl. ROW (80 individual economies only): D={100*w_no_row['share_D_of_foreign']:.2f}%, E={100*w_no_row['share_E_of_foreign']:.2f}%, D+E={100*w_no_row['share_DE_of_foreign']:.2f}% of foreign VA")
    print(f"Observed VAT pool (lambda=5%, baseline): cross-border={v05b['cross_border_total_C_D_E_usd_m']/1e3:.4f}B | D+E={v05b['D_plus_E_broad_upstream_usd_m']/1e3:.4f}B ({v05b['share_DE_of_cross_border_pct']:.4f}%) | D={v05b['D_two_area_upstream_usd_m']/1e3:.4f}B ({v05b['share_D_of_cross_border_pct']:.4f}%) | E={v05b['E_three_area_upstream_usd_m']/1e3:.4f}B ({v05b['share_E_of_cross_border_pct']:.4f}%)")
    print(f"Observed VAT pool (lambda=5%, symmetric): cross-border={v05s['cross_border_total_C_D_E_usd_m']/1e3:.4f}B | D+E={v05s['D_plus_E_broad_upstream_usd_m']/1e3:.4f}B ({v05s['share_DE_of_cross_border_pct']:.4f}%) | D={v05s['D_two_area_upstream_usd_m']/1e3:.4f}B ({v05s['share_D_of_cross_border_pct']:.4f}%) | E={v05s['E_three_area_upstream_usd_m']/1e3:.4f}B ({v05s['share_E_of_cross_border_pct']:.4f}%)")
    print(f"Parquet independent check: rows={pq_audit['parquet_rows']}, max_abs_diff={pq_audit['max_abs_diff_5set_usd_m']:.3e}")
    print("5-group sector decomposition (foreign shares C, D, E, D+E):")
    print(sec5_df[["broad_sector_5", "share_of_world_hfce_va", "share_C_of_foreign", "share_D_of_foreign", "share_E_of_foreign", "third_share_of_foreign"]].to_string(index=False))


if __name__ == "__main__":
    main()
