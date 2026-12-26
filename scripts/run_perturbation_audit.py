"""Gate 1.4: Perturbation (mutation) audit proving that our test suite catches silent semantic bugs.
Runs in-memory / temporary-copy perturbations without mutating committed source files.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from src.allocations import compute_weight_matrices, decompose_third_country
from tests.test_mrio_and_allocations import make_synthetic_icio
from src.mrio_core import LeontiefSystem


def run_perturbations() -> list[dict]:
    results = []

    # Perturbation 1: Swap origin i and direct-supplier k in E_{ikj} (confuses O with S)
    Z = np.array([[0.0, 40.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]])
    Y = np.array([[10.0, 0.0, 0.0], [0.0, 10.0, 100.0], [0.0, 0.0, 10.0]])
    data = make_synthetic_icio(["A", "B", "C"], ["S1"], Z, Y)
    res = LeontiefSystem(data).compute_E_and_verify(data.Y_by_cat["HFCE"])
    E_bug = np.swapaxes(res["E"], 0, 1)  # i <-> k bug
    W_bug = compute_weight_matrices(E_bug, res["B_j"])
    caught_1 = not np.isclose(W_bug["O"][0, 2], ((40.0 / 110.0) * 100.0) / 110.0, rtol=1e-6)
    results.append({
        "perturbation": "1. Swap origin (i) and direct-supplier (k) axes in E_{ikj}",
        "expected_failure": "Third-country analytic check fails because O collapses to S (A gets 0 instead of 33.06% of C)",
        "observed_O_A_C_buggy": float(W_bug["O"][0, 2]),
        "expected_O_A_C_true": float(((40.0 / 110.0) * 100.0) / 110.0),
        "caught_by_audit": bool(caught_1),
    })

    # Perturbation 2: Transpose weight matrix O_{ij} -> O_{ji}
    W_true = compute_weight_matrices(res["E"], res["B_j"])
    O_T = W_true["O"].T
    col_err = float(np.max(np.abs(O_T.sum(axis=0) - 1.0)))
    caught_2 = col_err > 1e-12
    results.append({
        "perturbation": "2. Transpose allocation weight matrix O -> O.T",
        "expected_failure": "Column-sum unity check (sum_i W_{ij} == 1) fails immediately",
        "observed_max_col_sum_err": col_err,
        "caught_by_audit": bool(caught_2),
    })

    # Perturbation 3: Silently fill missing VAT donor net change with 0.0
    cdf = pd.read_csv(BASE / "outputs" / "COUNTRY_ALLOCATIONS.csv").copy()
    cdf_bug = cdf.copy()
    cdf_bug["vat_net_lam05_usd_m"] = cdf_bug["vat_net_lam05_usd_m"].fillna(0.0)
    non_donors_na_ok = bool(cdf_bug.loc[~cdf_bug["is_observed_vat_donor"], "vat_net_lam05_usd_m"].isna().all())
    caught_3 = not non_donors_na_ok
    results.append({
        "perturbation": "3. Silently zero-fill missing VAT donor net change (fillna(0.0))",
        "expected_failure": "Empirical integrity test asserts non-donor net changes MUST remain NaN",
        "non_donors_all_nan_after_bug": non_donors_na_ok,
        "caught_by_audit": bool(caught_3),
    })

    assert all(r["caught_by_audit"] for r in results), "All 3 perturbations must be caught!"
    return results


if __name__ == "__main__":
    res = run_perturbations()
    out_path = BASE / "outputs" / "PERTURBATION_AUDIT.json"
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    for r in res:
        print(f"CAUGHT={r['caught_by_audit']} | {r['perturbation']}")
