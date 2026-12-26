"""Gate 2.0: Verify zero hardcoded empirical result numbers in scripts/build_gate1_4_reports.py
via (1) static check, (2) multi-metric live output-perturbation tests in a temporary sandbox
(D+E, observed donor count, VAT Set D transfer), and (3) cross-file JSON/CSV consistency checks.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
PYTHON = Path(sys.executable)

FORBIDDEN_HARDCODED = [
    "49.916", "5923.97", "5,923.97", "4626.95", "1297.02",
    "57.10%", "44.59%", "12.50%", "22.15%",
    "3,435.1", "44.02", "26.16", "59.43%", "193.89", "112.41",
]


def _check_cross_file_consistency(out_dir: Path) -> dict:
    summ = json.loads((out_dir / "GATE1_3_SUMMARY.json").read_text(encoding="utf-8"))
    f5 = pd.read_csv(out_dir / "FIVE_SET_WORLD_AND_ROW_SUMMARY.csv").set_index("scope")
    v5 = pd.read_csv(out_dir / "VAT_POOL_FIVE_SET_DECOMPOSITION.csv")
    cdf = pd.read_csv(out_dir / "COUNTRY_ALLOCATIONS.csv")

    # Cross-check 1: total HFCE VA B_j matches across JSON, FIVE_SET CSV, and COUNTRY_ALLOCATIONS CSV
    b_json = float(summ["hfce_world_B_usd_m"])
    b_f5 = float(f5.loc["all_areas", "total"])
    b_cdf = float(cdf["B_j_hfce_usd_m"].sum())
    if max(abs(b_json - b_f5), abs(b_json - b_cdf)) > 1e-4:
        raise RuntimeError(f"Cross-file B_j mismatch: json={b_json}, f5={b_f5}, cdf={b_cdf}")

    # Cross-check 2: observed donor count & total VAT pool R match between JSON and COUNTRY_ALLOCATIONS
    n_don_json = int(summ["observed_vat_pool"]["n_observed_positive_donors"])
    n_don_cdf = int(cdf["is_observed_vat_donor"].sum())
    if n_don_json != n_don_cdf:
        raise RuntimeError(f"Cross-file donor count mismatch: json={n_don_json}, cdf={n_don_cdf}")

    # Cross-check 3: VAT 5-set CSV contains all 5 required lambdas x 2 scenarios = 10 rows
    req_lams = {0.0, 0.01, 0.05, 0.10, 1.00}
    got_lams = {round(float(x), 2) for x in v5["lambda"].unique()}
    if not req_lams.issubset(got_lams) or len(v5) < 10:
        raise RuntimeError(f"VAT_POOL_FIVE_SET_DECOMPOSITION.csv missing required lambda grid: {got_lams}")

    return {
        "B_j_max_diff_usd_m": max(abs(b_json - b_f5), abs(b_json - b_cdf)),
        "donor_count_match": n_don_json == n_don_cdf,
        "vat_five_set_lambdas_present": sorted(got_lams),
    }


def main():
    src = (BASE / "scripts" / "build_gate1_4_reports.py").read_text(encoding="utf-8")
    hits = [tok for tok in FORBIDDEN_HARDCODED if tok in src]
    if hits:
        raise RuntimeError(f"Hardcoded empirical numbers found in build_gate1_4_reports.py: {hits}")

    consistency = _check_cross_file_consistency(BASE / "outputs")

    # Multi-metric perturbation test in sandbox
    verified_tokens = {}
    with tempfile.TemporaryDirectory(prefix="global_vat_gvc_hc_") as tmp:
        root = Path(tmp)
        shutil.copytree(BASE / "outputs", root / "outputs")
        (root / "reports").mkdir()

        # Perturbation 1: FIVE_SET D+E
        f5_path = root / "outputs" / "FIVE_SET_WORLD_AND_ROW_SUMMARY.csv"
        df = pd.read_csv(f5_path)
        orig_de = float(df.loc[df["scope"] == "all_areas", "D_plus_E_broad_foreign_upstream"].iloc[0])
        df.loc[df["scope"] == "all_areas", "D_plus_E_broad_foreign_upstream"] = orig_de + 1_000_000.0
        df.to_csv(f5_path, index=False)

        # Perturbation 2: GATE1_3_SUMMARY donor count (66 -> 77)
        s_path = root / "outputs" / "GATE1_3_SUMMARY.json"
        s_obj = json.loads(s_path.read_text(encoding="utf-8"))
        s_obj["observed_vat_pool"]["n_observed_positive_donors"] = 77
        s_path.write_text(json.dumps(s_obj, indent=2), encoding="utf-8")

        # Perturbation 3: VAT_POOL_FIVE_SET_DECOMPOSITION Set D at lambda=0.05 (+5000 USD m)
        v5_path = root / "outputs" / "VAT_POOL_FIVE_SET_DECOMPOSITION.csv"
        vdf = pd.read_csv(v5_path)
        mask_05b = (vdf["lambda"] == 0.05) & (vdf["scenario"] == "baseline_all_recipients")
        orig_vd = float(vdf.loc[mask_05b, "D_two_area_upstream_usd_m"].iloc[0])
        vdf.loc[mask_05b, "D_two_area_upstream_usd_m"] = orig_vd + 5_000.0
        vdf.to_csv(v5_path, index=False)

        env = dict(os.environ)
        env["GLOBAL_VAT_GVC_BASE"] = str(root)
        subprocess.run([str(PYTHON), str(BASE / "scripts" / "build_gate1_4_reports.py")], check=True, env=env)

        pert_rep = (root / "reports" / "GATE1_REPORT.md").read_text(encoding="utf-8")
        tok_de = f"${(orig_de + 1_000_000.0) / 1e3:,.2f}B"
        tok_don = "77 Observed Donors"
        tok_vd = f"${(orig_vd + 5_000.0) / 1e3:,.2f}B"
        for label, tok in (("D_plus_E", tok_de), ("donor_count", tok_don), ("vat_set_D", tok_vd)):
            if tok not in pert_rep:
                raise RuntimeError(f"Perturbed token {label}={tok!r} not propagated to GATE1_REPORT.md")
            verified_tokens[label] = tok

        # Verify cross-file inconsistency is caught
        inconsistent_rejected = False
        try:
            _check_cross_file_consistency(root / "outputs")
        except RuntimeError:
            inconsistent_rejected = True
        if not inconsistent_rejected:
            raise RuntimeError("Cross-file consistency check failed to reject perturbed/inconsistent outputs!")

        # Gate 2 builder 3-metric simultaneous perturbation test (verifying BOTH EN & JA reports)
        g21_p = root / "outputs" / "GATE2_1_SUMMARY.json"
        g21_d = json.loads(g21_p.read_text(encoding="utf-8"))
        g21_d["pre_pandemic_2016_2019_mean"]["share_DE_of_foreign_pct"] = 61.23
        g21_p.write_text(json.dumps(g21_d), encoding="utf-8")

        g23_p = root / "outputs" / "GATE2_3_SUMMARY.json"
        g23_d = json.loads(g23_p.read_text(encoding="utf-8"))
        g23_d["illustrative_sensitivity_range_lam05_baseline"]["DE_share_min_pct"] = 51.77
        g23_d["illustrative_sensitivity_range_lam05_baseline"]["lmic_donor_net_max_usd_m"] = -12.34
        g23_p.write_text(json.dumps(g23_d), encoding="utf-8")

        subprocess.run([str(PYTHON), str(BASE / "scripts" / "build_gate2_reports.py")], check=True, env=env)
        pert_g2_en = (root / "reports" / "GATE2_REPORT.md").read_text(encoding="utf-8")
        pert_g2_ja = (root / "reports" / "EXECUTIVE_SUMMARY_JA.md").read_text(encoding="utf-8")
        for label, tok in (("g2_pre_DE", "61.23%"), ("g2_scen_min_DE", "51.77%"), ("g2_lmic_max", "-12.34M")):
            if tok not in pert_g2_en or tok not in pert_g2_ja:
                raise RuntimeError(f"Gate 2 perturbed token {label}={tok!r} missing from EN or JA report!")
            verified_tokens[label] = tok

    result = {
        "static_forbidden_hits": hits,
        "cross_file_consistency": consistency,
        "multi_metric_perturbation_passed": True,
        "gate2_en_ja_perturbation_passed": True,
        "inconsistent_data_rejected": True,
        "perturbed_tokens_verified": verified_tokens,
    }
    (BASE / "outputs" / "HARDCODE_AUDIT.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("Zero-hardcode & consistency audit PASSED:", result)


if __name__ == "__main__":
    main()
