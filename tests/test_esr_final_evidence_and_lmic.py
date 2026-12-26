"""Tests for final ESR dynamic evidence lookup, Baseline/Symmetric LMIC Gross & Net, and donor-set integrity."""
from __future__ import annotations

from pathlib import Path
import sys
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from src.esr_evidence_lookup import load_esr_evidence

OUT = BASE / "outputs"


def test_esr_evidence_symmetric_and_baseline_lmic_gross_and_net():
    ev = load_esr_evidence(OUT)
    # Exact verified 2022 S0-S5 Symmetric LMIC Gross Inflow checkpoints (USD million, j != i)
    expected_sym_gross = {
        "S0_baseline_HFCE_basic": 1533.88,
        "S1_exempt_excluded_bound": 2089.91,
        "S2_reduced_and_partial_exempt": 1923.21,
        "S3_VA_plus_TLS_benchmark": 1527.49,
        "S4_HFCE_NPISH_GGFC": 1193.22,
        "S5_full_final_demand": 1246.93,
    }
    expected_base_gross = {
        "S0_baseline_HFCE_basic": 2445.03,
        "S1_exempt_excluded_bound": 3255.94,
        "S2_reduced_and_partial_exempt": 3036.43,
        "S3_VA_plus_TLS_benchmark": 2449.48,
        "S4_HFCE_NPISH_GGFC": 1963.31,
        "S5_full_final_demand": 2176.70,
    }
    for sid, val in expected_sym_gross.items():
        assert abs(ev.scen_lmic_sym_gross_by_id[sid] - val) < 0.01, f"Sym gross mismatch for {sid}"
    for sid, val in expected_base_gross.items():
        assert abs(ev.scen_lmic_base_gross_by_id[sid] - val) < 0.01, f"Base gross mismatch for {sid}"

    assert ev.n_lmic_total == 19
    assert ev.n_lmic_donors_2022 == 15
    assert ev.n_lmic_non_donors_2022 == 4
    assert ev.scen_lmic_base_pos_count == 0
    assert ev.scen_lmic_sym_pos_count == 5


def test_non_donor_nets_strictly_undefined_and_symmetric_inflow_zero():
    ca = pd.read_csv(OUT / "GATE2_TAX_BASE_COUNTRY_ALLOCATIONS.csv")
    for sid, g in ca.groupby("scenario_id"):
        don = g[g["is_observed_vat_donor"] == True]  # noqa: E712
        non = g[g["is_observed_vat_donor"] == False]  # noqa: E712
        assert len(don) == 66 and len(non) == 15, f"Unexpected donor split in {sid}"
        # Non-donor nets must be strictly NaN (undefined) under both rules
        assert non["lam05_base_net_O_vs_D_usd_m"].isna().all()
        assert non["lam05_sym_net_O_vs_D_usd_m"].isna().all()
        # Non-donor symmetric inflows must be strictly 0.0
        assert np.allclose(non["lam05_sym_inflow_O_usd_m"].to_numpy(), 0.0, atol=1e-12)
        # Symmetric donor net sum must be exactly 0.0 (budget-balanced within J)
        assert abs(don["lam05_sym_net_O_vs_D_usd_m"].sum()) < 1e-6, f"Symmetric budget balance broken in {sid}"
