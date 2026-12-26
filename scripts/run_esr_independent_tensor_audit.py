"""ESR Stage A.2: Fully Independent Audit of 7-Year HFCE & 6-Scenario 2022 Audit Tensors.
Does NOT import src/allocations.py or any production calculation module.
Extracts GLOBAL_VAT_GATE2_5_AUDIT_TENSORS.zip, independently recomputes all 5-set decompositions,
D/S/O weight matrices, tau=10% net allocations, Spearman rank correlations vs 2022,
5-lambda baseline/symmetric VAT clearing, and 6 taxability scenarios directly from raw NPZ arrays,
and cross-checks against CSV, Parquet, and JSON outputs.
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "outputs"
AUDIT_ZIP = BASE / "GLOBAL_VAT_GATE2_5_AUDIT_TENSORS.zip"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if not AUDIT_ZIP.exists():
        raise FileNotFoundError(f"Audit tensor ZIP missing: {AUDIT_ZIP}")
    audit_zip_sha = sha256(AUDIT_ZIP)

    with tempfile.TemporaryDirectory(prefix="esr_indep_audit_") as tmp:
        tmp_path = Path(tmp)
        with zipfile.ZipFile(AUDIT_ZIP, "r") as zf:
            zf.extractall(tmp_path)
        npz_7y = np.load(tmp_path / "outputs/audit_tensors/gate2_1_hfce_tensors_2016_2022.npz", allow_pickle=False)
        npz_6s = np.load(tmp_path / "outputs/audit_tensors/gate2_3_tax_scenarios_2022.npz", allow_pickle=False)

        areas = [str(a) for a in npz_7y["areas"]]
        C = len(areas)
        assert C == 81, f"Expected 81 areas, got {C}"
        row_idx = areas.index("ROW")
        idx = np.arange(C)
        I, K, J = np.meshgrid(idx, idx, idx, indexing="ij")
        mA = (I == K) & (K == J)
        mB = (I == J) & (I != K)
        mC = (I == K) & (I != J)
        mD = (I != J) & (K == J)
        mE = (I != J) & (I != K) & (K != J)
        assert np.all((mA.astype(int) + mB + mC + mD + mE) == 1), "5-set partition not disjoint/exhaustive"
        no_row = (I != row_idx) & (K != row_idx) & (J != row_idx)

        wdf = pd.read_csv(OUT / "GATE2_MULTIYEAR_WORLD_5SET.csv")
        vdf = pd.read_csv(OUT / "GATE2_MULTIYEAR_VAT_CLEARING.csv")
        cp_csv = pd.read_csv(OUT / "GATE2_MULTIYEAR_COUNTRY_PANEL.csv")
        cp_pq = pd.read_parquet(OUT / "GATE2_MULTIYEAR_COUNTRY_PANEL.parquet")
        g21 = json.loads((OUT / "GATE2_1_SUMMARY.json").read_text(encoding="utf-8"))
        diag = pd.read_csv(OUT / "GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv")
        tdf = pd.read_csv(OUT / "GATE2_TAX_BASE_SENSITIVITY.csv")
        talloc = pd.read_csv(OUT / "GATE2_TAX_BASE_COUNTRY_ALLOCATIONS.csv")

        # 0. Country panel CSV vs Parquet & row count
        assert len(cp_csv) == len(cp_pq) == 7 * 81
        max_pq_csv_diff = float(np.max(np.abs(cp_csv["B_j_hfce_usd_m"].to_numpy() - cp_pq["B_j_hfce_usd_m"].to_numpy())))
        assert max_pq_csv_diff < 1e-8

        # 1. Independent 7-year HFCE audit
        yearly_checks = {}
        od_net_by_year = {}
        os_net_by_year = {}
        max_err_5set = 0.0
        max_err_w = 0.0
        max_err_vat = 0.0
        max_err_panel = 0.0

        # Common balanced donor mask across all 7 years (independently derived from NPZ masks)
        common_dmask = np.ones(len(areas), dtype=bool)
        for y in range(2016, 2023):
            common_dmask &= npz_7y[f"donor_mask_all_{y}"].astype(bool)
        assert int(common_dmask.sum()) == 65
        vat_rows_checked = 0

        for y in range(2016, 2023):
            E = npz_7y[f"E_hfce_{y}"]
            B_j = npz_7y[f"B_hfce_{y}"]
            O_arch = npz_7y[f"W_O_{y}"]
            S_arch = npz_7y[f"W_S_{y}"]
            R_j = npz_7y[f"R_obs_all_{y}"]
            dmask = npz_7y[f"donor_mask_all_{y}"].astype(bool)

            assert E.shape == (81, 81, 81) and np.all(np.isfinite(E)) and np.all(E >= -1e-8)
            assert B_j.shape == (81,) and np.all(np.isfinite(B_j)) and np.all(B_j > 0)
            marg_err = float(np.max(np.abs(E.sum(axis=(0, 1)) - B_j)))
            assert marg_err < 1e-6, f"Year {y} marginal err={marg_err}"

            # Independently reconstruct O and S from raw E
            O_ind = E.sum(axis=1) / B_j[None, :]
            S_ind = E.sum(axis=0) / B_j[None, :]
            max_err_w = max(
                max_err_w,
                float(np.max(np.abs(O_ind - O_arch))),
                float(np.max(np.abs(S_ind - S_arch))),
                float(np.max(np.abs(O_ind.sum(axis=0) - 1.0))),
                float(np.max(np.abs(S_ind.sum(axis=0) - 1.0))),
            )
            assert max_err_w < 1e-11

            # 5-set totals (all & excl ROW)
            val_D = float(E[mD].sum())
            val_E = float(E[mE].sum())
            val_for = float(E[mC].sum() + val_D + val_E)
            de_share = (val_D + val_E) / val_for
            row_csv = wdf[(wdf["year"] == y) & (wdf["basis"] == "HFCE_strict_VA") & (wdf["scope"] == "all_areas")].iloc[0]
            max_err_5set = max(
                max_err_5set,
                abs(de_share - float(row_csv["share_DE_of_foreign"])),
                abs(float(B_j.sum()) - float(row_csv["total"])),
            )
            # ROW-excluded check
            de_ex = float(E[mD & no_row].sum() + E[mE & no_row].sum()) / float(E[(mC | mD | mE) & no_row].sum())
            row_ex = wdf[(wdf["year"] == y) & (wdf["basis"] == "HFCE_strict_VA") & (wdf["scope"] == "individual_economies_only_excl_ROW")].iloc[0]
            max_err_5set = max(max_err_5set, abs(de_ex - float(row_ex["share_DE_of_foreign"])))

            # Uniform tau=10% net allocation differences
            rev_D = 0.10 * B_j
            rev_O = O_ind @ rev_D
            rev_S = S_ind @ rev_D
            od_net = rev_O - rev_D
            os_net = rev_O - rev_S
            od_net_by_year[y] = od_net
            os_net_by_year[y] = os_net
            assert abs(float(od_net.sum())) < 1e-6 and abs(float(os_net.sum())) < 1e-6

            # Cross-check against country panel CSV
            cp_y = cp_csv[cp_csv["year"] == y].set_index("area").loc[areas]
            max_err_panel = max(
                max_err_panel,
                float(np.max(np.abs(od_net - cp_y["O_minus_D_tau10_usd_m"].to_numpy()))),
                float(np.max(np.abs(os_net - cp_y["O_minus_S_tau10_usd_m"].to_numpy()))),
            )

            # Independent VAT clearing across BOTH donor panels, ALL 5 lambdas, and BOTH scenarios (140 rows total)
            cb_base = 0.0
            de_base_pct = 0.0
            for panel_name, pmask in (
                ("all_observed_donors", dmask),
                ("common_balanced_donors", common_dmask),
            ):
                R_eff = np.where(pmask, R_j, 0.0)
                recip_part_3d = pmask[:, None, None]  # i in P
                for lam in (0.0, 0.01, 0.05, 0.10, 1.0):
                    scale = (lam * R_eff) / B_j
                    E_vat = E * scale[None, None, :]
                    for scen_name in ("baseline_all_recipients", "symmetric_participants_only"):
                        if scen_name == "baseline_all_recipients":
                            cb_val = float(E_vat[mC | mD | mE].sum())
                            de_val = float(E_vat[mD | mE].sum())
                        else:
                            cb_val = float(E_vat[(mC | mD | mE) & recip_part_3d].sum())
                            de_val = float(E_vat[(mD | mE) & recip_part_3d].sum())
                        de_pct = (100.0 * de_val / cb_val) if cb_val > 0.0 else 0.0
                        vr = vdf[
                            (vdf["year"] == y)
                            & (vdf["donor_panel"] == panel_name)
                            & (np.isclose(vdf["lambda"], lam))
                            & (vdf["scenario"] == scen_name)
                        ]
                        assert len(vr) == 1, f"Missing VAT row: {y} {panel_name} {lam} {scen_name}"
                        vr0 = vr.iloc[0]
                        cb_csv = float(vr0["cross_border_total_C_D_E_usd_m"])
                        de_csv = float(vr0["D_plus_E_broad_upstream_usd_m"])
                        de_pct_csv = float(vr0["share_DE_of_cross_border_pct"])
                        assert np.isfinite(cb_csv) and np.isfinite(de_csv), (
                            f"Non-finite VAT clearing value in CSV: {y} {panel_name} {lam} {scen_name}"
                        )
                        if cb_val > 0.0:
                            assert np.isfinite(de_pct_csv), (
                                f"Non-finite D+E share for positive cross-border row: {y} {panel_name} {lam} {scen_name}"
                            )
                            de_pct_err = abs(de_pct - de_pct_csv)
                        else:
                            assert np.isnan(de_pct_csv) or abs(de_pct_csv) < 1e-12, (
                                f"Unexpected D+E share for zero cross-border row: {de_pct_csv}"
                            )
                            de_pct_err = 0.0
                        max_err_vat = max(
                            max_err_vat,
                            abs(cb_val - cb_csv),
                            abs(de_val - de_csv),
                            de_pct_err,
                        )
                        vat_rows_checked += 1
                        if panel_name == "all_observed_donors" and lam == 0.05 and scen_name == "baseline_all_recipients":
                            cb_base = cb_val
                            de_base_pct = de_pct

            yearly_checks[str(y)] = {
                "n_donors": int(dmask.sum()),
                "world_B_usd_m": float(B_j.sum()),
                "DE_share_of_foreign_pct": 100.0 * de_share,
                "DE_share_excl_ROW_pct": 100.0 * de_ex,
                "half_L1_O_minus_D_tau10_usd_m": 0.5 * float(np.sum(np.abs(od_net))),
                "half_L1_O_minus_S_tau10_usd_m": 0.5 * float(np.sum(np.abs(os_net))),
                "vat_lam05_base_cb_usd_m": cb_base,
                "vat_lam05_base_DE_pct": de_base_pct,
            }

        # Independent Spearman rank correlations & sign agreement vs 2022 (net differences)
        rank_audit = {}
        for y in range(2016, 2023):
            rho_od = float(spearmanr(od_net_by_year[y], od_net_by_year[2022]).statistic)
            rho_os = float(spearmanr(os_net_by_year[y], os_net_by_year[2022]).statistic)
            sign_agree = 100.0 * float(np.mean(np.sign(od_net_by_year[y]) == np.sign(od_net_by_year[2022])))
            g21_r = g21["rank_stability_vs_2022"][str(y)]
            assert abs(rho_od - g21_r["spearman_O_minus_D_vs_2022"]) < 1e-12
            assert abs(rho_os - g21_r["spearman_O_minus_S_vs_2022"]) < 1e-12
            assert abs(sign_agree - g21_r["sign_agreement_O_minus_D_vs_2022_pct"]) < 1e-12
            rank_audit[str(y)] = {
                "spearman_O_minus_D_vs_2022": rho_od,
                "spearman_O_minus_S_vs_2022": rho_os,
                "sign_agreement_O_minus_D_vs_2022_pct": sign_agree,
            }

        min_rho_od = min(v["spearman_O_minus_D_vs_2022"] for v in rank_audit.values())
        min_rho_os = min(v["spearman_O_minus_S_vs_2022"] for v in rank_audit.values())
        min_sign = min(v["sign_agreement_O_minus_D_vs_2022_pct"] for v in rank_audit.values())

        # 2. Independent 6-scenario 2022 audit
        scen_ids = list(tdf["scenario_id"])
        R_2022 = npz_6s["R_obs_66"]
        dmask_22 = npz_6s["donor_mask_66"].astype(bool)
        R_eff_22 = np.where(dmask_22, R_2022, 0.0)
        scen_checks = {}
        max_err_scen = 0.0
        for sid in scen_ids:
            E_s = npz_6s[f"E_{sid}"]
            B_s = npz_6s[f"B_{sid}"]
            O_s = E_s.sum(axis=1) / B_s[None, :]
            assert np.max(np.abs(E_s.sum(axis=(0, 1)) - B_s)) < 1e-6
            assert np.max(np.abs(O_s.sum(axis=0) - 1.0)) < 1e-11
            scale_s = (0.05 * R_eff_22) / B_s
            E_vat_s = E_s * scale_s[None, None, :]
            cb_s = float(E_vat_s[mC | mD | mE].sum())
            de_s_pct = 100.0 * float(E_vat_s[mD | mE].sum()) / cb_s
            # Baseline net for donors
            alloc_O = 0.95 * R_eff_22 + O_s @ (0.05 * R_eff_22)
            net_base = alloc_O - R_eff_22
            n_losers = int(np.sum(net_base[dmask_22] < -1e-9))
            n_gainers = int(np.sum(net_base[dmask_22] > 1e-9))
            n_ties = int(np.sum(np.abs(net_base[dmask_22]) <= 1e-9))
            assert n_losers + n_gainers + n_ties == int(dmask_22.sum()) == 66
            row_t = tdf[tdf["scenario_id"] == sid].iloc[0]
            max_err_scen = max(
                max_err_scen,
                abs(cb_s - float(row_t["vat_lam05_base_cross_border_usd_m"])),
                abs(de_s_pct - float(row_t["vat_lam05_base_DE_share_pct"])),
            )
            assert n_losers == int(row_t["n_donor_net_losers_O_vs_D"])
            # Cross-check country allocations table
            ta_s = talloc[talloc["scenario_id"] == sid].set_index("area").loc[areas]
            max_err_scen = max(
                max_err_scen,
                float(np.max(np.abs(net_base[dmask_22] - ta_s.loc[np.array(areas)[dmask_22], "lam05_base_net_O_vs_D_usd_m"].to_numpy()))),
            )
            scen_checks[sid] = {
                "world_B_usd_m": float(B_s.sum()),
                "vat_lam05_base_cb_usd_m": cb_s,
                "vat_lam05_base_DE_pct": de_s_pct,
                "n_donor_losers": n_losers,
                "n_donor_gainers": n_gainers,
                "n_donor_ties": n_ties,
            }

        assert vat_rows_checked == len(vdf) == 140, f"Checked {vat_rows_checked} vs {len(vdf)} VAT rows"
        assert max_err_5set < 1e-6, f"max_err_5set={max_err_5set}"
        assert max_err_vat < 1e-6, f"max_err_vat={max_err_vat}"
        assert max_err_panel < 1e-6, f"max_err_panel={max_err_panel}"
        assert max_err_scen < 1e-6, f"max_err_scen={max_err_scen}"

        solver_pass_mask = (
            (diag["rho_A"] < 1.0)
            & (diag["adjoint_rel_res"] < 1e-12)
            & (diag["forward_max_abs_diff"] < 1e-6)
            & (diag["gmres_max_abs_diff"] < 1e-3)
        )
        solver_all_pass = bool(len(diag) == 7 and solver_pass_mask.all())
        assert solver_all_pass, (
            f"Solver diagnostics failed: {int(solver_pass_mask.sum())}/{len(diag)} years passed"
        )

        res = {
            "audit_method": "Standalone NumPy/SciPy verification from extracted NPZ archives (zero imports from src/)",
            "audit_tensors_zip_sha256": audit_zip_sha,
            "vat_rows_checked": vat_rows_checked,
            "max_errors": {
                "country_panel_csv_vs_parquet_usd_m": max_pq_csv_diff,
                "weight_matrix_and_colsum_err": max_err_w,
                "five_set_share_and_total_err": max_err_5set,
                "vat_clearing_7yr_err": max_err_vat,
                "country_panel_tau10_err_usd_m": max_err_panel,
                "tax_scenarios_6x81_err": max_err_scen,
            },
            "rank_stability_summary_vs_2022": {
                "min_spearman_O_minus_D_net_vs_2022": min_rho_od,
                "min_spearman_O_minus_S_net_vs_2022": min_rho_os,
                "min_sign_agreement_O_minus_D_vs_2022_pct": min_sign,
            },
            "rank_stability_by_year": rank_audit,
            "yearly_hfce_checks": yearly_checks,
            "scenario_2022_checks": scen_checks,
            "solver_diagnostics_7yr_all_pass": solver_all_pass,
            "verdict": "PASS_ALL_INDEPENDENT_NPZ_CHECKS",
        }
        (OUT / "ESR_INDEPENDENT_TENSOR_AUDIT.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
        print("INDEPENDENT NPZ TENSOR AUDIT PASSED!")
        print("  min Spearman O-D vs 2022 =", min_rho_od)
        print("  min Spearman O-S vs 2022 =", min_rho_os)
        print("  min Sign Agree O-D vs 2022 =", min_sign)
        print("  max errors =", res["max_errors"])


if __name__ == "__main__":
    main()
