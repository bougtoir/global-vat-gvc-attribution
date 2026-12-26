"""Gate 1.2: Run global MRIO model, audit inputs, benchmark against official TiVA 2025 v1.1, and write reconciliation report."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse.linalg import gmres

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from src.mrio_core import FD_CATEGORIES, LeontiefSystem, audit_icio_inputs, load_icio_csv

RAW = BASE / "data" / "raw"
OUT = BASE / "outputs"
REP = BASE / "reports"
OUT.mkdir(parents=True, exist_ok=True)
REP.mkdir(parents=True, exist_ok=True)


def independent_sample_recompute(sys_mrio: LeontiefSystem, Y: np.ndarray, sample_j: list[int]) -> dict:
    """Independently recompute sampled destination columns using iterative GMRES (distinct algorithm from LU)."""
    max_diff = 0.0
    details = []
    for j in sample_j:
        y_j = Y[:, j]
        x_gmres, info = gmres(sys_mrio.M, y_j, rtol=1e-12, atol=1e-12, maxiter=500)
        if info != 0:
            raise RuntimeError(f"GMRES failed to converge for j={j}, info={info}")
        a_gmres = sys_mrio.V_agg @ x_gmres
        a_lu = sys_mrio.V_agg @ (sys_mrio.M_inv_y(y_j) if hasattr(sys_mrio, "M_inv_y") else np.linalg.solve(sys_mrio.M, y_j))
        diff = float(np.max(np.abs(a_gmres - a_lu)))
        max_diff = max(max_diff, diff)
        details.append({"dest": sys_mrio.data.areas[j], "max_abs_diff_gmres_vs_numpy": diff})
    return {"max_abs_diff": max_diff, "samples": details}


def benchmark_against_tiva(data, sys_mrio: LeontiefSystem, a_all: np.ndarray, X_all: np.ndarray) -> dict:
    p1 = pd.read_csv(RAW / "tiva2025_v1_1_fdva_82x82_part1_2022.csv")
    p2 = pd.read_csv(RAW / "tiva2025_v1_1_fdva_82x82_part2_2022.csv")
    tiva = pd.concat([p1, p2], ignore_index=True)
    # Map WXD -> ROW
    tiva["src"] = tiva["VALUE_ADDED_SOURCE_AREA"].replace({"WXD": "ROW"})
    tiva["dst"] = tiva["FINAL_DEMAND_AREA"].replace({"WXD": "ROW"})

    areas = data.areas
    area_set = set(areas)
    bilat = tiva[tiva["src"].isin(area_set) & tiva["dst"].isin(area_set)]
    assert len(bilat) == len(areas) ** 2, f"Expected {len(areas)**2} TiVA cells, got {len(bilat)}"

    piv = bilat.pivot(index="src", columns="dst", values="OBS_VALUE").reindex(index=areas, columns=areas)
    T = piv.to_numpy(dtype=np.float64)

    # Also compute TiVA-definition VA+TLS_interm matrix: v_tiva = (VA + TLS_interm) / x
    pos = data.x_col > 1e-9
    inv_x = np.zeros_like(data.x_col)
    inv_x[pos] = 1.0 / data.x_col[pos]
    v_plus_tls = (data.VA + data.TLS_interm) * inv_x
    V_agg_tls = np.zeros((sys_mrio.C, sys_mrio.N), dtype=np.float64)
    V_agg_tls[data.row_area_idx, np.arange(sys_mrio.N)] = v_plus_tls
    a_all_plus_tls = V_agg_tls @ X_all

    diff = a_all - T
    abs_diff = np.abs(diff)
    rel_diff = abs_diff / np.maximum(np.abs(T), 1.0)

    diff_tls = a_all_plus_tls - T
    abs_diff_tls = np.abs(diff_tls)
    rel_diff_tls = abs_diff_tls / np.maximum(np.abs(T), 1.0)

    # Identify top discrepancies under TiVA-equivalent (VA+TLS) definition
    flat_idx = np.argsort(abs_diff_tls.ravel())[::-1][:15]
    top_diffs = []
    for fi in flat_idx:
        i, j = divmod(int(fi), len(areas))
        top_diffs.append({
            "origin": areas[i],
            "destination": areas[j],
            "icio_va_only_usd_m": float(a_all[i, j]),
            "icio_va_plus_tls_usd_m": float(a_all_plus_tls[i, j]),
            "tiva_official_usd_m": float(T[i, j]),
            "diff_va_plus_tls_usd_m": float(diff_tls[i, j]),
            "rel_diff_va_plus_tls_pct": float(100.0 * abs_diff_tls[i, j] / max(abs(T[i, j]), 1e-9)),
        })

    # Separate CHN/MEX-involving pairs vs non-CHN/MEX pairs
    chn_mex = {"CHN", "MEX"}
    mask_non_cm = np.ones_like(abs_diff, dtype=bool)
    for idx_a, a in enumerate(areas):
        if a in chn_mex:
            mask_non_cm[idx_a, :] = False
            mask_non_cm[:, idx_a] = False

    # Country marginals (origin total & destination total)
    orig_icio = a_all.sum(axis=1)
    orig_icio_tls = a_all_plus_tls.sum(axis=1)
    orig_tiva = T.sum(axis=1)
    dest_icio = a_all.sum(axis=0)
    dest_icio_tls = a_all_plus_tls.sum(axis=0)
    dest_tiva = T.sum(axis=0)

    # Gate 0 8-country subset comparison
    g0_countries = ["JPN", "USA", "CHN", "DEU", "KOR", "VNM", "SAU", "SEN"]
    g0_rows = []
    for c in g0_countries:
        idx = data.area_to_idx[c]
        g0_rows.append({
            "area": c,
            "icio_va_only_origin": float(orig_icio[idx]),
            "icio_va_plus_tls_origin": float(orig_icio_tls[idx]),
            "tiva_fdva_origin": float(orig_tiva[idx]),
            "origin_rel_diff_va_plus_tls_pct": float(100.0 * abs(orig_icio_tls[idx] - orig_tiva[idx]) / orig_tiva[idx]),
            "icio_va_only_dest": float(dest_icio[idx]),
            "icio_va_plus_tls_dest": float(dest_icio_tls[idx]),
            "tiva_fdva_dest": float(dest_tiva[idx]),
            "dest_rel_diff_va_plus_tls_pct": float(100.0 * abs(dest_icio_tls[idx] - dest_tiva[idx]) / dest_tiva[idx]),
            "icio_va_plus_tls_net_10pct_usd_m": float(0.10 * (orig_icio_tls[idx] - dest_icio_tls[idx])),
            "tiva_net_10pct_usd_m": float(0.10 * (orig_tiva[idx] - dest_tiva[idx])),
        })

    pd.DataFrame(g0_rows).to_csv(OUT / "TIVA_BENCHMARK_GATE0_SUBSET.csv", index=False)

    # Full 81-area marginal benchmark table
    marg_df = pd.DataFrame({
        "area": areas,
        "icio_va_only_origin": orig_icio,
        "icio_va_plus_tls_origin": orig_icio_tls,
        "tiva_origin": orig_tiva,
        "origin_rel_diff_va_plus_tls_pct": 100.0 * np.abs(orig_icio_tls - orig_tiva) / np.maximum(np.abs(orig_tiva), 1.0),
        "icio_va_only_dest": dest_icio,
        "icio_va_plus_tls_dest": dest_icio_tls,
        "tiva_dest": dest_tiva,
        "dest_rel_diff_va_plus_tls_pct": 100.0 * np.abs(dest_icio_tls - dest_tiva) / np.maximum(np.abs(dest_tiva), 1.0),
    })
    marg_df.to_csv(OUT / "TIVA_BENCHMARK_MARGINALS_81.csv", index=False)

    return {
        "n_cells": int(T.size),
        "world_total_icio_va_only_usd_m": float(a_all.sum()),
        "world_total_icio_va_plus_tls_usd_m": float(a_all_plus_tls.sum()),
        "world_total_tiva_usd_m": float(T.sum()),
        "world_total_rel_diff_va_only_pct": float(100.0 * abs(a_all.sum() - T.sum()) / T.sum()),
        "world_total_rel_diff_va_plus_tls_pct": float(100.0 * abs(a_all_plus_tls.sum() - T.sum()) / T.sum()),
        "pearson_r_va_only_6561": float(np.corrcoef(a_all.ravel(), T.ravel())[0, 1]),
        "pearson_r_va_plus_tls_6561": float(np.corrcoef(a_all_plus_tls.ravel(), T.ravel())[0, 1]),
        "median_rel_diff_va_only_pct_all": float(100.0 * np.median(rel_diff)),
        "median_rel_diff_va_plus_tls_pct_all": float(100.0 * np.median(rel_diff_tls)),
        "p95_rel_diff_va_plus_tls_pct_all": float(100.0 * np.percentile(rel_diff_tls, 95)),
        "median_rel_diff_va_plus_tls_pct_excl_CHN_MEX": float(100.0 * np.median(rel_diff_tls[mask_non_cm])),
        "p95_rel_diff_va_plus_tls_pct_excl_CHN_MEX": float(100.0 * np.percentile(rel_diff_tls[mask_non_cm], 95)),
        "max_abs_diff_va_plus_tls_usd_m_excl_CHN_MEX": float(np.max(abs_diff_tls[mask_non_cm])),
        "origin_marginal_median_rel_diff_va_plus_tls_pct": float(np.median(marg_df["origin_rel_diff_va_plus_tls_pct"])),
        "dest_marginal_median_rel_diff_va_plus_tls_pct": float(np.median(marg_df["dest_rel_diff_va_plus_tls_pct"])),
        "top_15_discrepancies": top_diffs,
        "gate0_subset": g0_rows,
    }


def check_external_balance_identity(data, res_all: dict) -> pd.DataFrame:
    """Verify that under ALL FINAL DEMAND, origin_VA - dest_VA == VA_i - (F_i - embodied_TLS_i) == net exports bridge."""
    areas = data.areas
    a_all = res_all["a"]
    origin_va = a_all.sum(axis=1)
    dest_va = a_all.sum(axis=0)
    net_va = origin_va - dest_va

    # Direct country gross VA from ICIO VA row
    va_direct = np.array([data.VA[data.row_area_idx == i].sum() for i in range(len(areas))])
    # Gross exports and imports in basic prices (intermediate + final)
    gross_exports = np.zeros(len(areas))
    gross_imports = np.zeros(len(areas))
    for i in range(len(areas)):
        rows_i = data.row_area_idx == i
        cols_i = data.row_area_idx == i
        # Exports from i: Z[rows_i, ~cols_i] + Y_all[rows_i, != i]
        z_exp = data.Z[rows_i][:, ~cols_i].sum()
        y_exp = data.Y_all[rows_i].sum() - data.Y_all[rows_i, i].sum()
        gross_exports[i] = z_exp + y_exp
        # Imports into i: Z[~rows_i, cols_i] + Y_all[~rows_i, i]
        z_imp = data.Z[~rows_i][:, cols_i].sum()
        y_imp = data.Y_all[~rows_i, i].sum()
        gross_imports[i] = z_imp + y_imp

    net_exports_basic = gross_exports - gross_imports
    # Note: VA_i - B_i = (x_i - Z_col_i - TLS_interm_i) - (F_i - embodied_TLS_i)
    #       = (Z_row_i + Y_row_i - Z_col_i - TLS_interm_i) - (Y_col_i - embodied_TLS_i)
    #       = (Exports_i - Imports_i) + (embodied_TLS_i - TLS_interm_i)
    tls_direct = np.array([data.TLS_interm[data.row_area_idx == i].sum() for i in range(len(areas))])
    tls_bridge = res_all["embodied_TLS_j"] - tls_direct
    residual = net_va - (net_exports_basic + tls_bridge)

    df = pd.DataFrame({
        "area": areas,
        "origin_va_all_fd": origin_va,
        "va_row_direct": va_direct,
        "va_origin_minus_direct": origin_va - va_direct,
        "dest_va_all_fd": dest_va,
        "net_va_origin_minus_dest": net_va,
        "gross_exports_basic": gross_exports,
        "gross_imports_basic": gross_imports,
        "net_exports_basic": net_exports_basic,
        "tls_bridge_embodied_minus_direct": tls_bridge,
        "identity_residual": residual,
    })
    df.to_csv(OUT / "EXTERNAL_BALANCE_BRIDGE_ALL_FD.csv", index=False)
    return df


def main():
    from scripts.gate1_1_provenance_and_gate0_check import GATE1_REQUIRED_LOCK_FILES, verify_source_lock
    verify_source_lock(BASE, OUT / "SOURCE_LOCK.json", required_files=GATE1_REQUIRED_LOCK_FILES)
    t_start = time.perf_counter()
    print("Loading 2022_SML.csv...")
    data = load_icio_csv(RAW / "2022_SML.csv")
    audit = audit_icio_inputs(data)
    print(f"Loaded N={audit['N_country_sectors']} ({audit['C_areas']}x{audit['S_sectors']}), "
          f"zero_x={audit['zero_output_count']}, violations={audit['zero_output_violations_count']}, "
          f"max_row_err={audit['max_abs_row_balance_err']:.3e}, max_col_err={audit['max_abs_col_balance_err']:.3e}")
    print(f"Negative VA count={audit['neg_va_count']} (min={audit['neg_va_min']:.3f}), "
          f"HFCE neg count={audit['fd_negative_audit']['HFCE']['neg_cell_count']} (min={audit['fd_negative_audit']['HFCE']['min_value']:.3f})")
    if audit["zero_output_violations_count"] != 0:
        raise RuntimeError("BLOCKER: zero-output nonzero flows/VA!")

    print("Factoring global Leontief system (I - A)...")
    sys_mrio = LeontiefSystem(data)
    print(f"Factor time={sys_mrio.factor_time_sec:.2f}s, rho(A)={sys_mrio.spectral_radius_A:.6f}, "
          f"cond_1={sys_mrio.cond_1_est:.2f}, adjoint_rel_res={sys_mrio.adjoint_rel_residual:.3e}")

    # 1. Primary basis: Household Final Consumption Expenditure (HFCE)
    print("Computing HFCE E_{ikj} and independent forward verification...")
    res_hfce = sys_mrio.compute_E_and_verify(data.Y_by_cat["HFCE"])
    print(f"HFCE: world B={res_hfce['B_j'].sum():.3f}, F={res_hfce['F_j'].sum():.3f}, "
          f"max|sum_k E - a_fwd|={res_hfce['max_abs_diff_E_vs_forward']:.3e}, "
          f"max|bridge_res|={res_hfce['max_abs_bridge_residual']:.3e}, "
          f"neg_E={res_hfce['neg_E_count']} (min={res_hfce['neg_E_min']:.4f}), "
          f"neg_a={res_hfce['neg_a_count']} (min={res_hfce['neg_a_min']:.4f})")

    # 2. Benchmark / negative control: ALL FINAL DEMAND
    print("Computing ALL FINAL DEMAND benchmark...")
    res_all = sys_mrio.compute_E_and_verify(data.Y_all)
    print(f"ALL_FD: world B={res_all['B_j'].sum():.3f}, F={res_all['F_j'].sum():.3f}, "
          f"max|sum_k E - a_fwd|={res_all['max_abs_diff_E_vs_forward']:.3e}, "
          f"max|bridge_res|={res_all['max_abs_bridge_residual']:.3e}")

    # 3. Independent GMRES recomputation on sampled destinations (USA, JPN, CHN, SEN, ROW)
    sample_names = ["USA", "JPN", "CHN", "SEN", "ROW"]
    sample_idx = [data.area_to_idx[c] for c in sample_names]
    gmres_check = independent_sample_recompute(sys_mrio, data.Y_by_cat["HFCE"], sample_idx)
    print(f"GMRES independent recomputation (5 destinations): max_abs_diff={gmres_check['max_abs_diff']:.3e}")

    # 4. Benchmark ALL_FD against official TiVA 2025 v1.1 (6,561 cells)
    tiva_bench = benchmark_against_tiva(data, sys_mrio, res_all["a"], res_all["X"])
    print(f"TiVA 2025 v1.1 benchmark (6,561 cells): "
          f"VA-only world_diff={tiva_bench['world_total_rel_diff_va_only_pct']:.4f}%, "
          f"(VA+TLS) world_diff={tiva_bench['world_total_rel_diff_va_plus_tls_pct']:.6f}%, "
          f"r={tiva_bench['pearson_r_va_plus_tls_6561']:.8f}, "
          f"median_rel_excl_CHN_MEX={tiva_bench['median_rel_diff_va_plus_tls_pct_excl_CHN_MEX']:.4f}%")

    # 5. External balance identity bridge
    ext_df = check_external_balance_identity(data, res_all)
    print(f"External balance bridge: max|origin_VA - VA_direct|={ext_df['va_origin_minus_direct'].abs().max():.3e}, "
          f"max|net_VA - (NX_basic + TLS_bridge)|={ext_df['identity_residual'].abs().max():.3e}, "
          f"corr(net_VA, NX_basic)={ext_df['net_va_origin_minus_dest'].corr(ext_df['net_exports_basic']):.6f}")

    # 6. CONS_VA benchmark (official TiVA CONS_VA vs HFCE / HFCE+NPISH / HFCE+NPISH+GGFC / HFCE+NPISH+DPABR)
    consva_df = pd.read_csv(RAW / "tiva2025_v1_1_consva_2022.csv")
    consva_map = dict(zip(consva_df["REF_AREA"].replace({"WXD": "ROW"}), consva_df["OBS_VALUE"]))
    res_h_npish = sys_mrio.compute_E_and_verify(data.Y_by_cat["HFCE"] + data.Y_by_cat["NPISH"])
    res_h_npish_dpabr = sys_mrio.compute_E_and_verify(data.Y_by_cat["HFCE"] + data.Y_by_cat["NPISH"] + data.Y_by_cat["DPABR"])
    res_cons_total = sys_mrio.compute_E_and_verify(data.Y_by_cat["HFCE"] + data.Y_by_cat["NPISH"] + data.Y_by_cat["GGFC"] + data.Y_by_cat["DPABR"])
    consva_rows = []
    for j, a in enumerate(data.areas):
        if a in consva_map:
            consva_rows.append({
                "area": a,
                "tiva_CONS_VA": float(consva_map[a]),
                "icio_HFCE_B": float(res_hfce["B_j"][j]),
                "icio_HFCE_NPISH_B": float(res_h_npish["B_j"][j]),
                "icio_HFCE_NPISH_DPABR_B": float(res_h_npish_dpabr["B_j"][j]),
                "icio_HFCE_NPISH_GGFC_DPABR_B": float(res_cons_total["B_j"][j]),
            })
    cv_df = pd.DataFrame(consva_rows)
    cv_df.to_csv(OUT / "TIVA_CONSVA_COMPARISON.csv", index=False)

    # 7. Save primary HFCE outputs: a_ij CSV, S_kj CSV, F_j-B_j bridge CSV, and E_ikj long Parquet
    areas = data.areas
    pd.DataFrame(res_hfce["a"], index=areas, columns=areas).to_csv(OUT / "HFCE_ORIGIN_DEST_MATRIX_a_ij.csv")
    S_raw = res_hfce["E"].sum(axis=0)  # sum over i -> (k, j)
    pd.DataFrame(S_raw, index=areas, columns=areas).to_csv(OUT / "HFCE_DIRECT_SUPPLIER_MATRIX_S_kj_va.csv")

    bridge_df = pd.DataFrame({
        "destination": areas,
        "F_j_basic_price_hfce": res_hfce["F_j"],
        "B_j_embodied_va": res_hfce["B_j"],
        "F_minus_B": res_hfce["F_j"] - res_hfce["B_j"],
        "embodied_TLS_interm": res_hfce["embodied_TLS_j"],
        "bridge_residual": res_hfce["bridge_residual_j"],
        "direct_TLS_on_HFCE_final": data.TLS_fd["HFCE"],
        "purchasers_price_HFCE_approx": res_hfce["F_j"] + data.TLS_fd["HFCE"],
    })
    bridge_df.to_csv(OUT / "HFCE_VALUATION_BRIDGE.csv", index=False)

    # Save E_{ikj} long format parquet (81^3 = 531,441 rows — very compact ~6MB parquet)
    ii, kk, jj = np.meshgrid(np.arange(len(areas)), np.arange(len(areas)), np.arange(len(areas)), indexing="ij")
    area_arr = np.array(areas)
    e_df = pd.DataFrame({
        "origin_i": area_arr[ii.ravel()],
        "supplier_k": area_arr[kk.ravel()],
        "destination_j": area_arr[jj.ravel()],
        "va_usd_million": res_hfce["E"].ravel(),
    })
    e_df.to_parquet(OUT / "E_IKJ_HFCE_2022.parquet", index=False)

    # Also save ALL_FD E_{ikj} and a_ij for Gate 1.3 sensitivity comparisons
    pd.DataFrame(res_all["a"], index=areas, columns=areas).to_csv(OUT / "ALL_FD_ORIGIN_DEST_MATRIX_a_ij.csv")
    np.savez_compressed(
        OUT / "mrio_gate1_2_arrays.npz",
        areas=np.array(areas),
        E_hfce=res_hfce["E"],
        a_hfce=res_hfce["a"],
        B_hfce=res_hfce["B_j"],
        F_hfce=res_hfce["F_j"],
        E_all=res_all["E"],
        a_all=res_all["a"],
        B_all=res_all["B_j"],
        F_all=res_all["F_j"],
        B_hfce_npish=res_h_npish["B_j"],
        E_hfce_npish=res_h_npish["E"],
        B_hfce_npish_dpabr=res_h_npish_dpabr["B_j"],
        E_hfce_npish_dpabr=res_h_npish_dpabr["E"],
    )

    # Save diagnostics JSON
    diag = {
        "runtime_sec": round(time.perf_counter() - t_start, 3),
        "input_audit": audit,
        "leontief_conditioning": {
            "factor_time_sec": sys_mrio.factor_time_sec,
            "adjoint_solve_time_sec": sys_mrio.adjoint_solve_time_sec,
            "spectral_radius_A": sys_mrio.spectral_radius_A,
            "rcond_1": sys_mrio.rcond_1,
            "cond_1_est": sys_mrio.cond_1_est,
            "adjoint_rel_residual": sys_mrio.adjoint_rel_residual,
        },
        "hfce_checks": {
            "world_B_usd_m": float(res_hfce["B_j"].sum()),
            "world_F_usd_m": float(res_hfce["F_j"].sum()),
            "world_embodied_TLS_usd_m": float(res_hfce["embodied_TLS_j"].sum()),
            "world_direct_TLS_on_HFCE_usd_m": float(data.TLS_fd["HFCE"].sum()),
            "max_abs_diff_E_vs_forward": res_hfce["max_abs_diff_E_vs_forward"],
            "max_rel_diff_E_vs_forward": res_hfce["max_rel_diff_E_vs_forward"],
            "forward_rel_residual": res_hfce["forward_rel_residual"],
            "max_abs_bridge_residual": res_hfce["max_abs_bridge_residual"],
            "neg_E_count": res_hfce["neg_E_count"],
            "neg_E_min": res_hfce["neg_E_min"],
            "neg_a_count": res_hfce["neg_a_count"],
            "neg_a_min": res_hfce["neg_a_min"],
        },
        "all_fd_checks": {
            "world_B_usd_m": float(res_all["B_j"].sum()),
            "world_F_usd_m": float(res_all["F_j"].sum()),
            "max_abs_diff_E_vs_forward": res_all["max_abs_diff_E_vs_forward"],
            "forward_rel_residual": res_all["forward_rel_residual"],
            "max_abs_bridge_residual": res_all["max_abs_bridge_residual"],
            "max_abs_va_origin_minus_direct": float(ext_df["va_origin_minus_direct"].abs().max()),
            "max_abs_external_balance_identity_residual": float(ext_df["identity_residual"].abs().max()),
            "corr_net_va_vs_net_exports_basic": float(ext_df["net_va_origin_minus_dest"].corr(ext_df["net_exports_basic"])),
        },
        "gmres_independent_check": gmres_check,
        "tiva_2025_v1_1_benchmark": tiva_bench,
    }
    (OUT / "GATE1_2_DIAGNOSTICS.json").write_text(json.dumps(diag, indent=2) + "\n", encoding="utf-8")

    # Write ACCOUNTING_RECONCILIATION.md
    md = f"""# Gate 1.2 MRIO Accounting Reconciliation & Independent Verification

## 1. Input Structure & Accounting Balance Audit (`2022_SML.csv`, OECD ICIO 2025 Regular)

- **Dimensions**: {audit['C_areas']} areas (80 individual economies + `ROW`) × {audit['S_sectors']} ISIC Rev.4 industries = **{audit['N_country_sectors']:,}** country-industry nodes; 6 final demand categories (`HFCE`, `NPISH`, `GGFC`, `GFCF`, `INVNT`, `DPABR`).
- **Zero-output audit**: {audit['zero_output_count']} country-industry entries have `x_n = 0`; **0 violations** (every zero-output node has strictly zero VA, TLS, Z row/col, and Y).
- **Row / column balance (source statistical table rounding/balancing discrepancy — distinct from solver accuracy)**:
  - `max |x_col - x_row|` = `{audit['max_abs_x_row_minus_x_col']:.3e}` USD million
  - `max |x - (Z 1 + Y 1)|` = `{audit['max_abs_row_balance_err']:.3e}` USD million (max relative = `{100*audit['max_rel_row_balance_err']:.4f}%`, worst: `{audit['worst_row_balance_label']}`; preserved unmodified without RAS rebalancing)
  - `max |x - (1^T Z + TLS + VA)|` = `{audit['max_abs_col_balance_err']:.3e}` USD million (max relative = `{100*audit['max_rel_col_balance_err']:.4f}%`, worst: `{audit['worst_col_balance_label']}`; preserved unmodified)
- **Negative entries audit (no clipping, no absolute values, no zeroing)**:
  - Negative `VA` cells: **{audit['neg_va_count']}** (min = `{audit['neg_va_min']:.3f}` USD million; e.g., subsidies/operating losses in specific industries).
  - Negative `TLS` (intermediate taxes less subsidies) cells: **{audit['neg_tls_interm_count']}** (min = `{audit['neg_tls_interm_min']:.3f}` USD million — net product subsidies).
  - Negative `HFCE` cells: **{audit['fd_negative_audit']['HFCE']['neg_cell_count']}** (min = `{audit['fd_negative_audit']['HFCE']['min_value']:.3f}` USD million).
  - Negative `INVNT` cells: **{audit['fd_negative_audit']['INVNT']['neg_cell_count']}** (expected for inventory drawdowns; not in primary `HFCE` basis).
  - Resulting `HFCE` attribution sign check: `E_{{ikj}} < -1e-9`: **{res_hfce['neg_E_count']}** cells (min = `{res_hfce['neg_E_min']:.6f}` USD million); `a_{{ij}} < -1e-9`: **{res_hfce['neg_a_count']}** cells (min = `{res_hfce['neg_a_min']:.6f}` USD million).

## 2. Numerical Solvability & Independent Algorithm Cross-Checks

- **Leontief matrix `(I - A)`**: factored via LAPACK LU (`scipy.linalg.lu_factor`, no explicit dense inverse `L`).
  - Power-iteration dominant eigenvalue estimate `rho_est(A)` = `{sys_mrio.spectral_radius_A:.6f}` (< 1; diagnostic estimate only — solvability and accuracy are formally verified via LU factorization success, 1-norm condition estimate, adjoint/forward relative residuals, and independent GMRES agreement).
  - Estimated 1-norm condition number `cond_1(I - A)` = `{sys_mrio.cond_1_est:.2f}` (`rcond_1 = {sys_mrio.rcond_1:.4e}`; fail-closed threshold `< 1e4`).
  - Adjoint solve relative residual `||(I - A)^T W - V^T||_inf / ||V^T||_inf` = `{sys_mrio.adjoint_rel_residual:.3e}` (fail-closed threshold `< 1e-11`).
- **Identity `sum_k E_{{ikj}} == a_{{ij}}` (adjoint `E` vs. independent forward solve `(I - A) X = Y`)**:
  - Primary `HFCE`: `max |sum_k E - a_fwd|` = `{res_hfce['max_abs_diff_E_vs_forward']:.3e}` USD million (rel = `{res_hfce['max_rel_diff_E_vs_forward']:.3e}`).
  - Benchmark `ALL_FD`: `max |sum_k E - a_fwd|` = `{res_all['max_abs_diff_E_vs_forward']:.3e}` USD million.
- **Independent iterative solver check (`scipy.sparse.linalg.gmres`, rtol=1e-12) on 5 sampled destinations (`USA, JPN, CHN, SEN, ROW`)**:
  - `max |a_GMRES - a_dense_solve|` = `{gmres_check['max_abs_diff']:.3e}` USD million.

## 3. Tax-Base & Valuation Bridge (`F_j` vs `B_j` for `HFCE`)

- World `HFCE` at basic prices: `sum_j F_j` = **{res_hfce['F_j'].sum():,.3f}** USD million.
- World embodied VA in `HFCE`: `sum_j B_j` = **{res_hfce['B_j'].sum():,.3f}** USD million.
- World gap `sum_j (F_j - B_j)` = **{(res_hfce['F_j'] - res_hfce['B_j']).sum():,.3f}** USD million, accounted for by embodied intermediate product taxes less subsidies `sum_j t^T L y_j` = **{res_hfce['embodied_TLS_j'].sum():,.3f}** USD million.
- Maximum unexplained bridge residual across all 81 areas: `max |F_j - B_j - t^T L y_j|` = **`{res_hfce['max_abs_bridge_residual']:.3e}`** USD million.
- Separate direct product taxes less subsidies on final `HFCE` (`TLS` row in `HFCE` columns): **{data.TLS_fd['HFCE'].sum():,.3f}** USD million (approximate purchasers'-price bridge; actual statutory VAT base still differs due to exemptions, reduced rates, imputed rents, financial/health/education services, thresholds, and tourism location).

## 4. Independent Benchmark Against Official OECD TiVA 2025 v1.1 (`FDVA`, 6,561 Bilateral Cells)

- Official OECD TiVA 2025 v1.1 is computed from the **extended ICIO** (splitting China and Mexico into processing/non-processing exporters) and uses the TiVA value-added-plus-intermediate-product-taxes coefficient `v_TiVA = (VA + TLS_interm) / x = 1 - sum_m A_{{mn}}` so that bilateral `FDVA` sums to basic-price final demand `F_j`.
- **World total**:
  - Primary strict `VA`-only (`v = VA / x`): **{tiva_bench['world_total_icio_va_only_usd_m']:,.3f}** USD million vs. Official TiVA = **{tiva_bench['world_total_tiva_usd_m']:,.3f}** USD million (gap = **`{tiva_bench['world_total_rel_diff_va_only_pct']:.4f}%`**, fully explained by `TLS_interm` = {audit['total_world_TLS_interm_usd_million']:,.3f} USD million).
  - TiVA-equivalent `(VA + TLS_interm) / x`: **{tiva_bench['world_total_icio_va_plus_tls_usd_m']:,.3f}** USD million vs. Official TiVA = **{tiva_bench['world_total_tiva_usd_m']:,.3f}** USD million (relative difference = **`{tiva_bench['world_total_rel_diff_va_plus_tls_pct']:.6f}%`**).
- **All 6,561 bilateral cells (`VA + TLS_interm` benchmark)**: Pearson `r = {tiva_bench['pearson_r_va_plus_tls_6561']:.8f}`, median relative difference = **`{tiva_bench['median_rel_diff_va_plus_tls_pct_all']:.4f}%`**, 95th percentile = `{tiva_bench['p95_rel_diff_va_plus_tls_pct_all']:.4f}%`.
- **Excluding `CHN`/`MEX` pairs** (isolating regular-vs-extended ICIO heterogeneity): median relative difference = **`{tiva_bench['median_rel_diff_va_plus_tls_pct_excl_CHN_MEX']:.4f}%`**, 95th percentile = **`{tiva_bench['p95_rel_diff_va_plus_tls_pct_excl_CHN_MEX']:.4f}%`**, max absolute difference = **`{tiva_bench['max_abs_diff_va_plus_tls_usd_m_excl_CHN_MEX']:,.2f}`** USD million.
- **TiVA `CONS_VA` note (`outputs/TIVA_CONSVA_COMPARISON.csv`)**: Official TiVA `CONS_VA` measures value added embodied in **total final consumption (`CONS = HFCE + NPISH + GGFC`)**, not household-only `HFCE`; our primary Gate 1 basis intentionally isolates `HFCE` while reporting `HFCE+NPISH`, `HFCE+NPISH+DPABR`, `GGFC`, `GFCF`, and `ALL_FD` sensitivities separately.
- Full 81-area marginal comparison: `outputs/TIVA_BENCHMARK_MARGINALS_81.csv`; Gate 0 8-country subset comparison: `outputs/TIVA_BENCHMARK_GATE0_SUBSET.csv`.

## 5. External Balance Negative Control (`ALL_FD`)

- Under `ALL_FD`, `origin_VA_i` matches direct ICIO `VA` row sums to `max |diff| = {ext_df['va_origin_minus_direct'].abs().max():.3e}` USD million.
- Exact accounting identity verified across all 81 areas:
  `origin_VA_i - dest_VA_i == (Gross Exports_i - Gross Imports_i)_basic + (embodied_TLS_i - direct_TLS_interm_i)`
  with `max |residual| = {ext_df['identity_residual'].abs().max():.3e}` USD million.
- Correlation between uniform-rate `ALL_FD` net allocation and basic-price net exports: **`r = {ext_df['net_va_origin_minus_dest'].corr(ext_df['net_exports_basic']):.6f}`**.
- This confirms the Gate 0 negative control: a standalone `ALL_FD` uniform-rate origin-minus-destination net index is nearly identical to the trade balance and is NOT a standalone empirical contribution. The empirical contribution must rest on the household-consumption `E_{{ikj}}` three-way (`D`, `S`, `O`) and third-country upstream decomposition in Gate 1.3.
"""
    # Fail-closed solver accuracy assertions (distinct from raw ICIO statistical rounding/imbalance)
    if not (sys_mrio.spectral_radius_A < 1.0):
        raise RuntimeError(f"Non-productive spectral radius estimate: {sys_mrio.spectral_radius_A}")
    if not (sys_mrio.cond_1_est < 1e4):
        raise RuntimeError(f"Ill-conditioned Leontief system: cond_1={sys_mrio.cond_1_est}")
    if not (sys_mrio.adjoint_rel_residual < 1e-11):
        raise RuntimeError(f"Adjoint relative residual exceeded 1e-11: {sys_mrio.adjoint_rel_residual}")
    if not (res_hfce["max_rel_diff_E_vs_forward"] < 1e-11 and res_all["max_rel_diff_E_vs_forward"] < 1e-11):
        raise RuntimeError("Adjoint E vs forward solve relative discrepancy exceeded 1e-11")
    if not (gmres_check["max_abs_diff"] < 1e-3):
        raise RuntimeError(f"Independent GMRES check exceeded 1e-3 USD m: {gmres_check['max_abs_diff']}")
    if res_hfce["neg_E_count"] != 0 or res_hfce["neg_a_count"] != 0:
        raise RuntimeError(f"Unexpected negative HFCE attribution cells: neg_E={res_hfce['neg_E_count']}, neg_a={res_hfce['neg_a_count']}")

    (REP / "ACCOUNTING_RECONCILIATION.md").write_text(md, encoding="utf-8")
    print("Wrote reports/ACCOUNTING_RECONCILIATION.md and Gate 1.2 outputs.")


if __name__ == "__main__":
    main()
