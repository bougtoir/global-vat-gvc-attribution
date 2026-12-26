"""Descriptive empirical hypothesis checks (intentionally separated from mathematical
correctness / accounting-invariant unit tests so that a future dataset revision does not
conflate a changed empirical finding with a software bug).
"""
from __future__ import annotations

from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "outputs"


def test_descriptive_broad_upstream_exceeds_half_across_2016_2022():
    wdf = pd.read_csv(OUT / "GATE2_MULTIYEAR_WORLD_5SET.csv")
    prim = wdf[(wdf["basis"] == "HFCE_strict_VA") & (wdf["scope"] == "all_areas")]
    assert (prim["share_DE_of_foreign"] > 0.50).all()


def test_descriptive_tax_base_scenarios_broad_upstream_exceeds_half():
    tdf = pd.read_csv(OUT / "GATE2_TAX_BASE_SENSITIVITY.csv")
    assert (tdf["vat_lam05_base_DE_share_pct"] > 50.0).all()
    assert (tdf["lmic_donor_net_sum_usd_m"] < 0.0).all()
