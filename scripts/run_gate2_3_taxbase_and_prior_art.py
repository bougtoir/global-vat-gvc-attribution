"""Gate 2.3:
1. Bounded tax-base & policy-design sensitivity scenarios on 2022 ICIO 2025:
   - S0: Baseline HFCE (basic prices, uniform weight 1.0)
   - S1: Exempt-sector exclusion bound (L Real Estate / Imputed Rent, K Finance, O Public Admin, P Education, Q Health = 0.0)
   - S2: Reduced-rate essentials + partial exemptions bound (A01-A03, C10T12 = 0.5; L, K, O, P, Q = 0.15; others = 1.0)
   - S3: Purchasers'-price / TLS-inclusive VA benchmark ((VA + TLS_interm)/x on HFCE) + explicit HFCE TLS audit
   - S4: HFCE + NPISH + GGFC (unrecoverable exempt-sector government/NPISH VAT proxy)
   - S5: Full Final Demand (All 6 FD categories)
   All normalized to the IDENTICAL observed 66-donor OECD 5111 VAT pool R_j (receipt-based normalization, budget-balanced).
   Explicitly reports net losers, top losers, and LMIC/LIC impacts; makes zero welfare/pass-through claims.
2. Prior-art full-text accessibility & novelty matrix audit (honest OA vs paywalled status).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from scipy.linalg import lu_solve

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from scripts.gate1_1_provenance_and_gate0_check import GATE1_REQUIRED_LOCK_FILES, verify_source_lock
from src.allocations import (
    allocate_pool,
    classify_donor_net_outcomes,
    compute_vat_clearing_scenarios,
    compute_weight_matrices,
    decompose_five_sets,
    decompose_vat_pool_five_sets,
)
from src.mrio_core import LeontiefSystem, load_icio_csv

RAW = BASE / "data" / "raw"
OUT = BASE / "outputs"
AUDIT_TENSORS = OUT / "audit_tensors"
FIG = BASE / "figures"
OUT.mkdir(parents=True, exist_ok=True)
AUDIT_TENSORS.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)


def compute_E_va_plus_tls(data, sys_mrio: LeontiefSystem, Y_cat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    pos = data.x_col > 1e-9
    inv_x = np.zeros_like(data.x_col)
    inv_x[pos] = 1.0 / data.x_col[pos]
    v_tls = (data.VA + data.TLS_interm) * inv_x
    V_agg_tls = np.zeros((sys_mrio.C, sys_mrio.N), dtype=np.float64)
    V_agg_tls[data.row_area_idx, np.arange(sys_mrio.N)] = v_tls
    V_L_tls = lu_solve((sys_mrio.lu, sys_mrio.piv), V_agg_tls.T, trans=1).T
    C, S = sys_mrio.C, sys_mrio.S
    E = np.einsum("ikr,krj->ikj", V_L_tls.reshape(C, C, S), Y_cat.reshape(C, S, C), optimize=True)
    return E, E.sum(axis=(0, 1))


def main():
    verify_source_lock(BASE, OUT / "SOURCE_LOCK.json", required_files=GATE1_REQUIRED_LOCK_FILES)
    data = load_icio_csv(RAW / "2022_SML.csv")
    sys_mrio = LeontiefSystem(data)
    areas = data.areas
    C = len(areas)
    meta = pd.read_csv(OUT / "COUNTRY_METADATA_2022.csv").set_index("area_code").reindex(areas).reset_index()

    # Exact 66-donor observed VAT pool R_j (identical across all scenarios)
    dmask = (meta["vat_status"] == "OBSERVED_POSITIVE_OECD_5111").to_numpy(dtype=bool)
    R_obs = np.where(dmask, meta["oecd_5111_s13_2022_usd_million"].fillna(0.0).to_numpy(dtype=np.float64), 0.0)

    # Sector codes for each of the N = C*S rows
    row_sectors = [lbl.split("_", 1)[1] for lbl in data.row_labels]
    exempt_core = {"L", "K", "O", "P", "Q"}  # Real estate/imputed rent (ICIO code L), finance/insurance, public admin, education, health
    reduced_essentials = {"A01", "A02", "A03", "C10T12"}  # Agriculture/forestry/fishing & food/beverages/tobacco
    missing_sec = (exempt_core | reduced_essentials) - set(row_sectors)
    if missing_sec:
        raise ValueError(f"Taxability scenario sector codes not present in ICIO row labels: {sorted(missing_sec)}")

    w_s1 = np.array([0.0 if s in exempt_core else 1.0 for s in row_sectors], dtype=np.float64)[:, np.newaxis]
    w_s2 = np.array([0.15 if s in exempt_core else (0.50 if s in reduced_essentials else 1.0) for s in row_sectors], dtype=np.float64)[:, np.newaxis]

    Y_hfce = data.Y_by_cat["HFCE"]
    Y_s1 = Y_hfce * w_s1
    Y_s2 = Y_hfce * w_s2
    Y_s4 = data.Y_by_cat["HFCE"] + data.Y_by_cat["NPISH"] + data.Y_by_cat["GGFC"]
    Y_s5 = sum(data.Y_by_cat.values())

    # Audit HFCE basic-price vs TLS (taxes less subsidies on products) directly from 2022_SML.csv
    raw_df = pd.read_csv(RAW / "2022_SML.csv", index_col=0)
    hfce_cols = [f"{a}_HFCE" for a in areas]
    hfce_basic_by_j = raw_df.loc[data.row_labels, hfce_cols].sum(axis=0).to_numpy(dtype=np.float64)
    hfce_tls_by_j = raw_df.loc["TLS", hfce_cols].to_numpy(dtype=np.float64)
    tls_world_ratio_pct = float(100.0 * hfce_tls_by_j.sum() / hfce_basic_by_j.sum())
    print(f"HFCE basic-price world total = ${hfce_basic_by_j.sum()/1e6:.3f}T | HFCE TLS = ${hfce_tls_by_j.sum()/1e6:.3f}T ({tls_world_ratio_pct:.2f}% of basic)")

    scenarios = [
        ("S0_baseline_HFCE_basic", "Unweighted HFCE (basic prices, strict VA/x)", *sys_mrio.compute_E_and_verify(Y_hfce).values()),
    ]
    # Build clean tuple list (id, desc, E, B_j)
    r_s0 = sys_mrio.compute_E_and_verify(Y_hfce)
    r_s1 = sys_mrio.compute_E_and_verify(Y_s1)
    r_s2 = sys_mrio.compute_E_and_verify(Y_s2)
    E_s3, B_s3 = compute_E_va_plus_tls(data, sys_mrio, Y_hfce)
    r_s4 = sys_mrio.compute_E_and_verify(Y_s4)
    r_s5 = sys_mrio.compute_E_and_verify(Y_s5)

    scen_specs = [
        ("S0_baseline_HFCE_basic", "Baseline HFCE (basic prices, strict VA/x, uniform weight 1.0)", r_s0["E"], r_s0["B_j"]),
        ("S1_exempt_excluded_bound", "Exclude L(real estate/imputed rent), K(finance), O(gov), P(edu), Q(health) = 0.0", r_s1["E"], r_s1["B_j"]),
        ("S2_reduced_and_partial_exempt", "Food/Ag(A01-A03,C10T12)=0.50; Exempt core(L,K,O,P,Q)=0.15; Others=1.0", r_s2["E"], r_s2["B_j"]),
        ("S3_VA_plus_TLS_benchmark", "TiVA-equivalent (VA+TLS_interm)/x on HFCE (purchasers'-price TLS sensitivity)", E_s3, B_s3),
        ("S4_HFCE_NPISH_GGFC", "Expanded scope: HFCE + NPISH + GGFC (unrecoverable exempt gov/NPISH VAT)", r_s4["E"], r_s4["B_j"]),
        ("S5_full_final_demand", "Full Final Demand (all 6 ICIO FD categories)", r_s5["E"], r_s5["B_j"]),
    ]

    sens_rows = []
    loser_rows = []
    country_scen_rows = []
    scen_npz: dict[str, np.ndarray] = {
        "areas": np.array(areas),
        "R_obs_66": R_obs,
        "donor_mask_66": dmask,
    }
    for sid, desc, E_s, B_s in scen_specs:
        tc5 = decompose_five_sets(E_s, B_s, areas=areas, row_code="ROW")
        w_all = tc5["world_and_row_split"]["all_areas"]
        w_ex = tc5["world_and_row_split"]["individual_economies_only_excl_ROW"]
        W_s = compute_weight_matrices(E_s, B_s)
        scen_npz[f"E_{sid}"] = E_s
        scen_npz[f"B_{sid}"] = B_s
        scen_npz[f"W_O_{sid}"] = W_s["O"]
        scen_npz[f"W_S_{sid}"] = W_s["S"]

        # Receipt-based normalized VAT clearing on IDENTICAL 66-donor R_obs at lambda=5%
        v5_05 = decompose_vat_pool_five_sets(E_s, B_s, R_obs, dmask, 0.05, areas=areas, row_code="ROW")
        v05_b = v5_05["baseline_all_recipients"]
        v05_s = v5_05["symmetric_participants_only"]

        # Compare Rule D, Rule S, Rule O on identical observed VAT pool (lambda=5%, baseline & symmetric)
        vat_all = compute_vat_clearing_scenarios(W_s["O"], R_obs, dmask, [0.05])
        vat_O = vat_all["baseline"]["0.05"]
        vat_O_sym = vat_all["symmetric"]["0.05"]
        vat_S = allocate_pool(0.95 * np.eye(C) + 0.05 * W_s["S"], R_obs)
        cls_b = classify_donor_net_outcomes(vat_O["net"], dmask)
        cls_s = classify_donor_net_outcomes(vat_O_sym["net"], dmask)

        # LMIC & LIC net impact (donors only) and gross inflow
        lmic_mask = (meta["wb_income_2022"] == "LMIC").to_numpy()
        lic_mask = (meta["wb_income_2022"] == "LIC").to_numpy()
        lmic_don = lmic_mask & dmask
        lic_don = lic_mask & dmask

        # Export full 81-area country table for this scenario (preserving NaN for non-donor conditional net)
        for idx_a, a in enumerate(areas):
            is_d = bool(dmask[idx_a])
            country_scen_rows.append({
                "scenario_id": sid,
                "area": a,
                "wb_income_2022": meta.loc[idx_a, "wb_income_2022"],
                "vat_status": meta.loc[idx_a, "vat_status"],
                "is_observed_vat_donor": is_d,
                "R_obs_usd_m": float(R_obs[idx_a]) if is_d else np.nan,
                "B_j_scenario_usd_m": float(B_s[idx_a]),
                "lam05_base_inflow_O_usd_m": float(vat_O["inflow"][idx_a]),
                "lam05_base_outflow_O_usd_m": float(vat_O["outflow"][idx_a]) if is_d else np.nan,
                "lam05_base_net_O_vs_D_usd_m": float(vat_O["net"][idx_a]) if is_d else np.nan,
                "lam05_base_O_minus_S_gross_usd_m": float(vat_O["gross"][idx_a] - vat_S["gross"][idx_a]),
                "lam05_sym_inflow_O_usd_m": float(vat_O_sym["inflow"][idx_a]) if is_d else 0.0,
                "lam05_sym_net_O_vs_D_usd_m": float(vat_O_sym["net"][idx_a]) if is_d else np.nan,
            })

        sens_rows.append({
            "scenario_id": sid,
            "description": desc,
            "world_base_B_usd_m": w_all["total"],
            "foreign_share_of_B_pct": 100.0 * w_all["foreign_total_C_D_E"] / w_all["total"],
            "share_D_of_foreign_pct": 100.0 * w_all["share_D_of_foreign"],
            "share_E_of_foreign_pct": 100.0 * w_all["share_E_of_foreign"],
            "share_DE_of_foreign_pct": 100.0 * w_all["share_DE_of_foreign"],
            "share_DE_of_foreign_excl_ROW_pct": 100.0 * w_ex["share_DE_of_foreign"],
            "vat_lam05_base_cross_border_usd_m": v05_b["cross_border_total_C_D_E_usd_m"],
            "vat_lam05_base_D_usd_m": v05_b["D_two_area_upstream_usd_m"],
            "vat_lam05_base_E_usd_m": v05_b["E_three_area_upstream_usd_m"],
            "vat_lam05_base_DE_usd_m": v05_b["D_plus_E_broad_upstream_usd_m"],
            "vat_lam05_base_DE_share_pct": v05_b["share_DE_of_cross_border_pct"],
            "vat_lam05_sym_cross_border_usd_m": v05_s["cross_border_total_C_D_E_usd_m"],
            "vat_lam05_sym_DE_share_pct": v05_s["share_DE_of_cross_border_pct"],
            "vat_lam05_half_L1_O_minus_S_usd_m": float(0.5 * np.abs(vat_O["gross"] - vat_S["gross"]).sum()),
            "n_donor_net_gainers_O_vs_D": cls_b["n_net_gainers"],
            "n_donor_net_losers_O_vs_D": cls_b["n_net_losers"],
            "n_donor_net_ties_O_vs_D": cls_b["n_net_ties"],
            "n_donor_sym_net_gainers_O_vs_D": cls_s["n_net_gainers"],
            "n_donor_sym_net_losers_O_vs_D": cls_s["n_net_losers"],
            "n_donor_sym_net_ties_O_vs_D": cls_s["n_net_ties"],
            "lmic_donor_net_sum_usd_m": float(vat_O["net"][lmic_don].sum()),
            "lmic_donor_sym_net_sum_usd_m": float(vat_O_sym["net"][lmic_don].sum()),
            "lmic_all_inflow_sum_usd_m": float(vat_O["inflow"][lmic_mask].sum()),
            "lic_COD_donor_net_usd_m": float(vat_O["net"][lic_don].sum()) if lic_don.any() else np.nan,
            "lic_COD_inflow_usd_m": float(vat_O["inflow"][lic_mask].sum()),
        })

        # Record top 5 net donor losers for each scenario
        donor_idx = np.where(dmask)[0]
        order_loss = donor_idx[np.argsort(vat_O["net"][donor_idx])[:5]]
        for rank_l, i_a in enumerate(order_loss, start=1):
            loser_rows.append({
                "scenario_id": sid,
                "loser_rank": rank_l,
                "area": areas[i_a],
                "wb_income_2022": meta.loc[i_a, "wb_income_2022"],
                "vat_net_lam05_usd_m": float(vat_O["net"][i_a]),
                "vat_net_pct_of_own_R": float(100.0 * vat_O["net"][i_a] / R_obs[i_a]),
            })

    sens_df = pd.DataFrame(sens_rows)
    sens_df.to_csv(OUT / "GATE2_TAX_BASE_SENSITIVITY.csv", index=False)
    pd.DataFrame(loser_rows).to_csv(OUT / "GATE2_TAX_BASE_TOP_NET_LOSERS.csv", index=False)
    pd.DataFrame(country_scen_rows).to_csv(OUT / "GATE2_TAX_BASE_COUNTRY_ALLOCATIONS.csv", index=False)
    np.savez_compressed(AUDIT_TENSORS / "gate2_3_tax_scenarios_2022.npz", **scen_npz)

    # Plot Fig G2.3: Tax-base illustrative sensitivity comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4))
    y_pos = np.arange(len(sens_df))
    labels = [s.replace("_", "\n", 1) for s in sens_df["scenario_id"]]
    ax1.barh(y_pos - 0.18, sens_df["vat_lam05_base_cross_border_usd_m"] / 1e3, height=0.34, color="#1f4e79", label="Cross-border gross (C+D+E)")
    ax1.barh(y_pos + 0.18, sens_df["vat_lam05_base_DE_usd_m"] / 1e3, height=0.34, color="#e15759", label="Broad Upstream (Set D+E)")
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(labels, fontsize=7.5)
    ax1.invert_yaxis()
    ax1.set_xlabel("USD Billion (2022, lambda=5%, 66-donor pool)")
    ax1.set_title("A. Illustrative Tax-Base Scenarios: VAT Cross-Border & D+E")
    ax1.legend(fontsize=7.5)

    ax2.barh(y_pos, sens_df["vat_lam05_base_DE_share_pct"], color="#4e79a7", alpha=0.85, label="Baseline (all 81 recipients)")
    ax2.plot(sens_df["vat_lam05_sym_DE_share_pct"], y_pos, "o", color="#f28e2b", ms=7, label="Symmetric (66 participants)")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([""] * len(sens_df))
    ax2.invert_yaxis()
    ax2.set_xlim(40, 75)
    ax2.set_xlabel("Set D+E Share of Cross-Border VAT Clearing (%)")
    ax2.set_title("B. Upstream Share Across Illustrative Tax-Base Scenarios")
    ax2.legend(fontsize=7.5)
    fig.tight_layout()
    fig.savefig(FIG / "fig_g2_3_tax_base_sensitivity_bounds.png", dpi=200)
    plt.close(fig)

    # ------------------------------------------------------------------
    # 2. Primary-Source-Verified Prior-Art Audit (single source of truth)
    # ------------------------------------------------------------------
    from scripts.run_gate2_5_prior_art_verification import main as run_prior_art_verification
    run_prior_art_verification()

    summary = {
        "hfce_basic_world_usd_m": float(hfce_basic_by_j.sum()),
        "hfce_tls_world_usd_m": float(hfce_tls_by_j.sum()),
        "hfce_tls_pct_of_basic": tls_world_ratio_pct,
        "illustrative_sensitivity_range_lam05_baseline": {
            "cross_border_min_usd_m": float(sens_df["vat_lam05_base_cross_border_usd_m"].min()),
            "cross_border_max_usd_m": float(sens_df["vat_lam05_base_cross_border_usd_m"].max()),
            "DE_share_min_pct": float(sens_df["vat_lam05_base_DE_share_pct"].min()),
            "DE_share_max_pct": float(sens_df["vat_lam05_base_DE_share_pct"].max()),
            "donor_net_losers_min": int(sens_df["n_donor_net_losers_O_vs_D"].min()),
            "donor_net_losers_max": int(sens_df["n_donor_net_losers_O_vs_D"].max()),
            "lmic_donor_net_min_usd_m": float(sens_df["lmic_donor_net_sum_usd_m"].min()),
            "lmic_donor_net_max_usd_m": float(sens_df["lmic_donor_net_sum_usd_m"].max()),
        },
        "scope_guardrails": [
            "Scenarios S1-S5 are illustrative taxability sensitivity scenarios, NOT estimated statutory effective VAT rates or mathematically guaranteed bounds.",
            "Baseline keeps firm-level invoice-credit VAT collection unchanged; evaluates ex-post clearing of fraction lambda of R_j.",
            "No welfare, pass-through, trade-incentive, or WTO/treaty compliance claims are made.",
            "Prior-art audit is directly verified against primary publishers/repositories (w23167 retracted; CFC & South Centre 9 Sep 2026 included as closest prior policy initiative).",
        ],
    }
    (OUT / "GATE2_3_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("\n=== GATE 2.3 ILLUSTRATIVE TAX-BASE SENSITIVITY (lambda=5%, 66-donor pool) ===")
    print(sens_df[["scenario_id", "vat_lam05_base_cross_border_usd_m", "vat_lam05_base_DE_share_pct", "n_donor_net_losers_O_vs_D", "lmic_donor_net_sum_usd_m"]].to_string(index=False))


if __name__ == "__main__":
    main()
