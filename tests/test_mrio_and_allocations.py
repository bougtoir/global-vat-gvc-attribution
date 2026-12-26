"""Gate 1.4 & 1.5: Comprehensive synthetic, 5-set, ROW-split, fail-closed threshold,
SDMX/source-lock, parquet-reconciliation, and empirical integrity verification suite.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from src.mrio_core import ICIOData, LeontiefSystem, audit_icio_inputs
from src.allocations import (
    allocate_pool,
    compute_vat_clearing_scenarios,
    compute_weight_matrices,
    decompose_five_sets,
    decompose_third_country,
    decompose_vat_pool_five_sets,
)
from scripts.gate1_1_provenance_and_gate0_check import validate_oecd_rev_sdmx, verify_source_lock


def make_synthetic_icio(
    areas: list[str],
    sectors: list[str],
    Z: np.ndarray,
    Y_hfce: np.ndarray,
    VA: np.ndarray | None = None,
    TLS_interm: np.ndarray | None = None,
) -> ICIOData:
    C = len(areas)
    S = len(sectors)
    N = C * S
    assert Z.shape == (N, N)
    assert Y_hfce.shape == (N, C)
    x_row = Z.sum(axis=1) + Y_hfce.sum(axis=1)
    if TLS_interm is None:
        TLS_interm = np.zeros(N, dtype=np.float64)
    if VA is None:
        VA = x_row - Z.sum(axis=0) - TLS_interm
    x_col = Z.sum(axis=0) + TLS_interm + VA
    row_labels = [f"{a}_{s}" for a in areas for s in sectors]
    row_area_idx = np.repeat(np.arange(C, dtype=np.int64), S)
    Y_by_cat = {
        "HFCE": Y_hfce.copy(),
        "NPISH": np.zeros((N, C)),
        "GGFC": np.zeros((N, C)),
        "GFCF": np.zeros((N, C)),
        "INVNT": np.zeros((N, C)),
        "DPABR": np.zeros((N, C)),
    }
    return ICIOData(
        areas=areas,
        sectors=sectors,
        row_labels=row_labels,
        Z=Z.astype(np.float64),
        Y_by_cat=Y_by_cat,
        Y_all=Y_hfce.astype(np.float64),
        TLS_interm=TLS_interm.astype(np.float64),
        TLS_fd={k: np.zeros(C) for k in Y_by_cat},
        VA=VA.astype(np.float64),
        x_row=x_row.astype(np.float64),
        x_col=x_col.astype(np.float64),
        area_to_idx={a: i for i, a in enumerate(areas)},
        sector_to_idx={s: i for i, s in enumerate(sectors)},
        row_area_idx=row_area_idx,
        row_sector_idx=np.tile(np.arange(S, dtype=np.int64), C),
    )


# ---------------------------------------------------------------------------
# 1. Exact analytic synthetic worlds (including 5-set A, B, C, D, E)
# ---------------------------------------------------------------------------

def test_one_country_closed_economy():
    Z = np.array([[10.0, 5.0], [2.0, 8.0]])
    Y = np.array([[50.0], [30.0]])
    data = make_synthetic_icio(["A"], ["S1", "S2"], Z, Y)
    res = LeontiefSystem(data).compute_E_and_verify(data.Y_by_cat["HFCE"])
    assert res["E"].shape == (1, 1, 1)
    assert np.isclose(res["B_j"][0], Y.sum(), rtol=1e-12)
    W = compute_weight_matrices(res["E"], res["B_j"])
    assert np.allclose(W["D"], [[1.0]])
    assert np.allclose(W["S"], [[1.0]])
    assert np.allclose(W["O"], [[1.0]])
    tc = decompose_five_sets(res["E"], res["B_j"])
    assert np.isclose(tc["A_pure_dom_j"][0], Y.sum(), rtol=1e-12)
    assert np.isclose(tc["broad_upstream_DE_j"][0], 0.0, atol=1e-12)


def test_no_cross_country_trade_three_countries():
    Z = np.diag([10.0, 20.0, 30.0])
    Y = np.diag([100.0, 200.0, 300.0])
    data = make_synthetic_icio(["A", "B", "C"], ["S1"], Z, Y)
    res = LeontiefSystem(data).compute_E_and_verify(data.Y_by_cat["HFCE"])
    W = compute_weight_matrices(res["E"], res["B_j"])
    assert np.allclose(W["O"], np.eye(3), atol=1e-12)
    assert np.allclose(W["S"], np.eye(3), atol=1e-12)
    tc = decompose_five_sets(res["E"], res["B_j"])
    assert np.allclose(tc["broad_upstream_DE_j"], 0.0, atol=1e-12)


def test_pure_third_country_chain_A_to_B_to_C_and_two_area_A_to_C():
    """Exact analytic test separating Set D (2-area upstream via domestic supplier)
    from Set E (strict 3-area upstream via foreign final supplier):
      - Z[A->B] = 40, Y[B->C] = 100 -> E[A, B, C] is Set E (i=A, k=B, j=C; 3 distinct areas).
      - Z[A->C] = 20, Y[C->C] = 80  -> E[A, C, C] is Set D (i=A, k=C, j=C; 2 distinct areas, domestic direct supplier).
      - E[B, B, C] is Set C (foreign direct supplier i=k=B != C).
      - E[C, C, C] is Set A (pure domestic).
    Also tests that Set D MUST NOT be misclassified into strict 3-area Set E!
    """
    Z = np.array([
        [0.0, 40.0, 20.0],
        [0.0,  0.0,  0.0],
        [0.0,  0.0,  0.0],
    ])
    Y = np.array([
        [10.0,  0.0,   0.0],
        [ 0.0, 10.0, 100.0],
        [ 0.0,  0.0,  80.0],
    ])
    data = make_synthetic_icio(["A", "B", "C"], ["S1"], Z, Y)
    res = LeontiefSystem(data).compute_E_and_verify(data.Y_by_cat["HFCE"])
    E = res["E"]
    # x_B = 110 (40 from A, 70 VA_B); x_C = 80 (20 from A, 60 VA_C)
    exp_E_ABC = (40.0 / 110.0) * 100.0
    exp_E_BBC = (70.0 / 110.0) * 100.0
    exp_E_ACC = (20.0 / 80.0) * 80.0  # = 20.0
    exp_E_CCC = (60.0 / 80.0) * 80.0  # = 60.0

    assert np.isclose(E[0, 1, 2], exp_E_ABC, rtol=1e-12)
    assert np.isclose(E[1, 1, 2], exp_E_BBC, rtol=1e-12)
    assert np.isclose(E[0, 2, 2], exp_E_ACC, rtol=1e-12)
    assert np.isclose(E[2, 2, 2], exp_E_CCC, rtol=1e-12)

    tc = decompose_five_sets(E, res["B_j"])
    assert np.isclose(tc["A_pure_dom_j"][2], exp_E_CCC, rtol=1e-12)
    assert np.isclose(tc["B_returning_dom_j"][2], 0.0, atol=1e-12)
    assert np.isclose(tc["C_foreign_direct_j"][2], exp_E_BBC, rtol=1e-12)
    assert np.isclose(tc["D_two_area_upstream_j"][2], exp_E_ACC, rtol=1e-12)
    assert np.isclose(tc["E_three_area_upstream_j"][2], exp_E_ABC, rtol=1e-12)
    assert np.isclose(tc["broad_upstream_DE_j"][2], exp_E_ACC + exp_E_ABC, rtol=1e-12)
    # Catch exporter/3-area conflation: strict E != broad D+E whenever D > 0
    assert not np.isclose(tc["E_three_area_upstream_j"][2], tc["broad_upstream_DE_j"][2])

    W = compute_weight_matrices(E, res["B_j"])
    # Under S (direct supplier), A gets 0 from C; under O, A gets (D + E)/B_C
    assert np.isclose(W["S"][0, 2], 0.0, atol=1e-12)
    assert np.isclose(W["O"][0, 2], (exp_E_ACC + exp_E_ABC) / res["B_j"][2], rtol=1e-12)


def test_returning_domestic_va_j_to_k_to_j():
    Z = np.array([[0.0, 30.0], [0.0, 0.0]])
    Y = np.array([[10.0, 0.0], [100.0, 10.0]])
    data = make_synthetic_icio(["A", "B"], ["S1"], Z, Y)
    res = LeontiefSystem(data).compute_E_and_verify(data.Y_by_cat["HFCE"])
    expected_ret = (30.0 / 110.0) * 100.0
    tc = decompose_five_sets(res["E"], res["B_j"])
    assert np.isclose(tc["B_returning_dom_j"][0], expected_ret, rtol=1e-12)
    assert np.isclose(tc["D_two_area_upstream_j"][0], 0.0, atol=1e-12)
    assert np.isclose(tc["E_three_area_upstream_j"][0], 0.0, atol=1e-12)


def test_five_set_row_separation_and_vat_pool_application():
    rng = np.random.default_rng(123)
    areas = ["A", "B", "C", "ROW"]
    Z = rng.uniform(1.0, 6.0, size=(4, 4))
    Y = rng.uniform(20.0, 60.0, size=(4, 4))
    data = make_synthetic_icio(areas, ["S1"], Z, Y)
    res = LeontiefSystem(data).compute_E_and_verify(data.Y_by_cat["HFCE"])
    tc = decompose_five_sets(res["E"], res["B_j"], areas=areas, row_code="ROW")

    ws = tc["world_and_row_split"]
    for k in ("A_pure_domestic", "B_returning_domestic", "C_foreign_direct_supplier",
              "D_foreign_upstream_via_domestic_supplier", "E_strict_three_distinct_areas", "total"):
        assert np.isclose(
            ws["all_areas"][k],
            ws["individual_economies_only_excl_ROW"][k] + ws["flows_involving_ROW_any_axis"][k],
            rtol=1e-12,
        )

    # Observed VAT pool: A and B are donors, C and ROW are non-donors
    donor_mask = np.array([True, True, False, False])
    R_obs = np.array([100.0, 200.0, 0.0, 0.0])
    W = compute_weight_matrices(res["E"], res["B_j"])
    scen = compute_vat_clearing_scenarios(W["O"], R_obs, donor_mask, [0.05])
    v5 = decompose_vat_pool_five_sets(res["E"], res["B_j"], R_obs, donor_mask, 0.05, areas=areas, row_code="ROW")

    # Cross-border total in 5-set VAT decomposition must equal allocate_pool inflow sum
    assert np.isclose(v5["baseline_all_recipients"]["cross_border_total_C_D_E_usd_m"], scen["baseline"]["0.05"]["inflow"].sum(), rtol=1e-12)
    assert np.isclose(v5["symmetric_participants_only"]["cross_border_total_C_D_E_usd_m"], scen["symmetric"]["0.05"]["inflow"].sum(), rtol=1e-12)
    # Non-donors receive 0 in symmetric scenario
    assert np.allclose(scen["symmetric"]["0.05"]["gross"][~donor_mask], 0.0, atol=1e-12)


# ---------------------------------------------------------------------------
# 2. Invariance tests (permutation, industry splitting, unit scaling)
# ---------------------------------------------------------------------------

def test_country_and_sector_permutation_invariance():
    rng = np.random.default_rng(42)
    C, S = 3, 2
    N = C * S
    Z = rng.uniform(0.5, 5.0, size=(N, N))
    Y = rng.uniform(10.0, 30.0, size=(N, C))
    data1 = make_synthetic_icio(["A", "B", "C"], ["S1", "S2"], Z, Y)
    res1 = LeontiefSystem(data1).compute_E_and_verify(data1.Y_by_cat["HFCE"])

    c_perm = [2, 0, 1]
    s_perm = [1, 0]
    row_perm = [c * S + s for c in c_perm for s in s_perm]
    data2 = make_synthetic_icio(["C", "A", "B"], ["S2", "S1"], Z[np.ix_(row_perm, row_perm)], Y[np.ix_(row_perm, c_perm)])
    res2 = LeontiefSystem(data2).compute_E_and_verify(data2.Y_by_cat["HFCE"])
    assert np.allclose(res2["E"], res1["E"][np.ix_(c_perm, c_perm, c_perm)], rtol=1e-12, atol=1e-12)


def test_identical_sector_splitting_invariance():
    Z = np.array([[10.0, 20.0], [5.0, 15.0]])
    Y = np.array([[60.0, 10.0], [15.0, 80.0]])
    d1 = make_synthetic_icio(["A", "B"], ["S1"], Z, Y)
    r1 = LeontiefSystem(d1).compute_E_and_verify(d1.Y_by_cat["HFCE"])

    Z2 = np.kron(Z, np.full((2, 2), 0.25))
    Y2 = np.kron(Y, np.full((2, 1), 0.5))
    d2 = make_synthetic_icio(["A", "B"], ["S1a", "S1b"], Z2, Y2)
    r2 = LeontiefSystem(d2).compute_E_and_verify(d2.Y_by_cat["HFCE"])
    assert np.allclose(r2["E"], r1["E"], rtol=1e-12, atol=1e-12)


def test_unit_scaling_invariance_of_weights():
    rng = np.random.default_rng(7)
    Z = rng.uniform(1.0, 5.0, size=(3, 3))
    Y = rng.uniform(20.0, 50.0, size=(3, 3))
    d1 = make_synthetic_icio(["A", "B", "C"], ["S1"], Z, Y)
    r1 = LeontiefSystem(d1).compute_E_and_verify(d1.Y_by_cat["HFCE"])
    W1 = compute_weight_matrices(r1["E"], r1["B_j"])

    d2 = make_synthetic_icio(["A", "B", "C"], ["S1"], Z * 1000.0, Y * 1000.0)
    r2 = LeontiefSystem(d2).compute_E_and_verify(d2.Y_by_cat["HFCE"])
    W2 = compute_weight_matrices(r2["E"], r2["B_j"])
    assert np.allclose(r2["E"], r1["E"] * 1000.0, rtol=1e-12)
    assert np.allclose(W2["O"], W1["O"], rtol=1e-12)
    assert np.allclose(W2["S"], W1["S"], rtol=1e-12)


# ---------------------------------------------------------------------------
# 3. Edge cases, fail-closed thresholds, SDMX & Source-Lock integrity
# ---------------------------------------------------------------------------

def test_zero_demand_sector_and_no_vat_country():
    Z = np.array([
        [10.0, 0.0,  5.0, 0.0],
        [ 0.0, 0.0,  0.0, 0.0],
        [ 4.0, 0.0, 10.0, 0.0],
        [ 0.0, 0.0,  0.0, 0.0],
    ])
    Y = np.array([[50.0, 10.0], [0.0, 0.0], [15.0, 60.0], [0.0, 0.0]])
    data = make_synthetic_icio(["A", "B"], ["S1", "S2"], Z, Y)
    aud = audit_icio_inputs(data)
    assert aud["zero_output_count"] == 2
    assert aud["zero_output_violations_count"] == 0
    res = LeontiefSystem(data).compute_E_and_verify(data.Y_by_cat["HFCE"])
    W = compute_weight_matrices(res["E"], res["B_j"])
    scen = compute_vat_clearing_scenarios(W["O"], np.array([100.0, 0.0]), np.array([True, False]), [0.05, 1.0])
    assert np.isclose(scen["baseline"]["1.00"]["gross"].sum(), 100.0)
    assert scen["baseline"]["1.00"]["inflow"][1] > 0
    assert np.isclose(scen["symmetric"]["1.00"]["gross"][0], 100.0)
    assert np.isclose(scen["symmetric"]["1.00"]["gross"][1], 0.0)


def test_fail_closed_thresholds_and_malformed_inputs():
    # Non-positive B_j rejected
    with pytest.raises(ValueError):
        compute_weight_matrices(np.zeros((2, 2, 2)), np.array([10.0, 0.0]))
    # NaN / Inf rejected
    E_nan = np.ones((2, 2, 2))
    E_nan[0, 0, 0] = np.nan
    with pytest.raises(ValueError):
        compute_weight_matrices(E_nan, np.array([4.0, 4.0]))
    # Negative weight threshold: just inside tol (-1e-13) allowed, just outside (-1e-6) rejected
    E_ok = np.array([[[1.0 + 1e-13, 0.5], [-1e-13, 0.5]], [[0.0, 0.0], [0.0, 0.0]]])
    compute_weight_matrices(E_ok, np.array([1.0, 1.0]), tol=1e-12)
    E_neg = np.array([[[1.0 + 1e-6, 0.5], [-1e-6, 0.5]], [[0.0, 0.0], [0.0, 0.0]]])
    with pytest.raises(ValueError):
        compute_weight_matrices(E_neg, np.array([1.0, 1.0]), tol=1e-12)
    # Out-of-range lambda rejected
    with pytest.raises(ValueError):
        compute_vat_clearing_scenarios(np.eye(2), np.array([10.0, 10.0]), np.array([True, True]), [1.05])
    with pytest.raises(ValueError):
        compute_vat_clearing_scenarios(np.eye(2), np.array([10.0, 10.0]), np.array([True, True]), [-0.01])
    # Transpose detection on valid positive-VA asymmetric 2-country economy
    Z = np.array([[0.0, 20.0], [2.0, 0.0]])
    Y = np.array([[10.0, 80.0], [5.0, 50.0]])
    res = LeontiefSystem(make_synthetic_icio(["A", "B"], ["S1"], Z, Y)).compute_E_and_verify(Y)
    W = compute_weight_matrices(res["E"], res["B_j"])
    assert np.max(np.abs(W["O"].T.sum(axis=0) - 1.0)) > 1e-2


def test_sdmx_and_source_lock_fail_closed(tmp_path: Path):
    # SDMX validation catches missing/fractional UNIT_MULT, fractional TIME_PERIOD, NaN/neg OBS_VALUE, bad FREQ, empty IDs, duplicates
    good_df = pd.DataFrame({
        "REF_AREA": ["JPN", "DEU"],
        "MEASURE": ["TAX_REV", "TAX_REV"],
        "SECTOR": ["S13", "S13"],
        "STANDARD_REVENUE": ["T_5111", "T_5111"],
        "UNIT_MEASURE": ["USD", "USD"],
        "FREQ": ["A", "A"],
        "TIME_PERIOD": [2022, 2022],
        "OBS_VALUE": [100.0, 200.0],
        "UNIT_MULT": [9, 9],
    })
    validate_oecd_rev_sdmx(good_df, "USD", expected_year=2022)

    for col, val in [
        ("UNIT_MULT", np.nan),
        ("UNIT_MULT", 9.5),
        ("UNIT_MULT", 6),
        ("TIME_PERIOD", 2022.5),
        ("TIME_PERIOD", 2021),
        ("OBS_VALUE", np.nan),
        ("OBS_VALUE", -1.0),
        ("FREQ", "Q"),
        ("REF_AREA", "  "),
    ]:
        bad = good_df.copy()
        bad[col] = bad[col].astype(object)
        bad.loc[0, col] = val
        with pytest.raises(ValueError):
            validate_oecd_rev_sdmx(bad, "USD", expected_year=2022)

    bad_dup = pd.concat([good_df, good_df.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError):
        validate_oecd_rev_sdmx(bad_dup, "USD", expected_year=2022)

    # Source lock catches tampered raw file, missing file, bad schema, path traversal, duplicate path, bad SHA, missing required
    f = tmp_path / "sample.txt"
    f.write_text("original", encoding="utf-8")
    import hashlib
    sha = hashlib.sha256(b"original").hexdigest()
    lock = tmp_path / "SOURCE_LOCK.json"
    valid_lock = {"lock_schema": "gate1_5_source_lock_v1", "files": [{"file": "sample.txt", "size_bytes": 8, "sha256": sha}]}
    lock.write_text(json.dumps(valid_lock), encoding="utf-8")
    assert len(verify_source_lock(tmp_path, lock, required_files={"sample.txt"})) == 1

    with pytest.raises(ValueError):
        verify_source_lock(tmp_path, lock, required_files={"sample.txt", "other.txt"})

    for bad_lock in [
        {"lock_schema": "unknown_v99", "files": valid_lock["files"]},
        {"lock_schema": "gate1_5_source_lock_v1", "files": [{"file": "../sample.txt", "size_bytes": 8, "sha256": sha}]},
        {"lock_schema": "gate1_5_source_lock_v1", "files": [{"file": "sample.txt", "size_bytes": 8, "sha256": sha}, {"file": "sample.txt", "size_bytes": 8, "sha256": sha}]},
        {"lock_schema": "gate1_5_source_lock_v1", "files": [{"file": "sample.txt", "size_bytes": 8, "sha256": "NOT_HEX" * 8}]},
    ]:
        bad_p = tmp_path / "BAD_LOCK.json"
        bad_p.write_text(json.dumps(bad_lock), encoding="utf-8")
        with pytest.raises(ValueError):
            verify_source_lock(tmp_path, bad_p)

    f.write_text("tampered", encoding="utf-8")
    with pytest.raises(RuntimeError):
        verify_source_lock(tmp_path, lock)

    f.unlink()
    with pytest.raises(FileNotFoundError):
        verify_source_lock(tmp_path, lock)


# ---------------------------------------------------------------------------
# 4. Empirical Gate 1.5 output & Parquet integrity checks (zero hardcoded audit values)
# ---------------------------------------------------------------------------

def test_empirical_gate1_outputs_reconcile():
    out = BASE / "outputs"
    diag = json.loads((out / "GATE1_2_DIAGNOSTICS.json").read_text())
    summ = json.loads((out / "GATE1_3_SUMMARY.json").read_text())
    cdf = pd.read_csv(out / "COUNTRY_ALLOCATIONS.csv")
    tdf = pd.read_csv(out / "THIRD_COUNTRY_DECOMPOSITION.csv")
    sdf4 = pd.read_csv(out / "SECTOR_DECOMPOSITION.csv")
    sdf5 = pd.read_csv(out / "SECTOR_DECOMPOSITION_5GROUP.csv")
    idf = pd.read_csv(out / "INCOME_GROUP_SUMMARY.csv")
    v5df = pd.read_csv(out / "VAT_POOL_FIVE_SET_DECOMPOSITION.csv")
    g0 = pd.read_csv(out / "GATE0_REPLICATION.csv")

    assert len(g0) == 81 and g0["exact_match"].all()
    assert len(cdf) == 81 and cdf["area"].nunique() == 81

    # Budget conservation
    assert np.isclose(cdf["D_gross_tau10_usd_m"].sum(), cdf["O_gross_tau10_usd_m"].sum(), rtol=1e-12)
    assert np.isclose(cdf["D_gross_tau10_usd_m"].sum(), cdf["S_gross_tau10_usd_m"].sum(), rtol=1e-12)
    assert np.isclose(cdf["O_minus_D_tau10_usd_m"].sum(), 0.0, atol=1e-6)
    assert np.isclose(cdf["O_minus_S_tau10_usd_m"].sum(), 0.0, atol=1e-6)

    # 5-set exhaustive partition == 1.0 for every destination
    share_5_sum = (
        tdf["share_A_total_j"]
        + tdf["share_B_total_j"]
        + tdf["share_C_total_j"]
        + tdf["share_D_total_j"]
        + tdf["share_E_total_j"]
    )
    assert np.allclose(share_5_sum, 1.0, atol=1e-12)
    assert np.allclose(tdf["share_D_total_j"] + tdf["share_E_total_j"], tdf["third_share_of_total_j"], atol=1e-12)

    # 4-group and 5-group sector decompositions sum to world HFCE B_j
    assert np.isclose(sdf4["total_va_usd_m"].sum(), summ["hfce_world_B_usd_m"], rtol=1e-11)
    assert np.isclose(sdf5["total_va_usd_m"].sum(), summ["hfce_world_B_usd_m"], rtol=1e-11)

    # Non-donors MUST have NaN for observed VAT net change
    non_donors = cdf[~cdf["is_observed_vat_donor"]]
    assert non_donors["vat_net_lam05_usd_m"].isna().all()
    assert non_donors["vat_outflow_lam05_usd_m"].isna().all()

    # Observed VAT 5-set decomposition matches country inflow sums & full 5-lambda grid linearity
    assert {round(float(x), 2) for x in v5df["lambda"].unique()} >= {0.0, 0.01, 0.05, 0.10, 1.00}
    v05_base = v5df[(v5df["lambda"] == 0.05) & (v5df["scenario"] == "baseline_all_recipients")].iloc[0]
    v00_base = v5df[(v5df["lambda"] == 0.00) & (v5df["scenario"] == "baseline_all_recipients")].iloc[0]
    v100_base = v5df[(v5df["lambda"] == 1.00) & (v5df["scenario"] == "baseline_all_recipients")].iloc[0]
    assert np.isclose(v00_base["cross_border_total_C_D_E_usd_m"], 0.0, atol=1e-12)
    assert np.isclose(v05_base["cross_border_total_C_D_E_usd_m"], 0.05 * v100_base["cross_border_total_C_D_E_usd_m"], rtol=1e-11)
    assert np.isclose(v05_base["cross_border_total_C_D_E_usd_m"], cdf["vat_inflow_lam05_usd_m"].sum(), rtol=1e-11)
    assert np.isclose(
        v05_base["C_foreign_direct_supplier_usd_m"] + v05_base["D_two_area_upstream_usd_m"] + v05_base["E_three_area_upstream_usd_m"],
        v05_base["cross_border_total_C_D_E_usd_m"],
        rtol=1e-12,
    )
    v05_sym = v5df[(v5df["lambda"] == 0.05) & (v5df["scenario"] == "symmetric_participants_only")].iloc[0]
    assert np.isclose(
        v05_sym["cross_border_total_C_D_E_usd_m"] + v05_sym["returned_to_donor_from_nonparticipants_usd_m"],
        v05_base["cross_border_total_C_D_E_usd_m"],
        rtol=1e-11,
    )

    # Coverage counts & WDI denominator
    assert int(cdf["is_observed_vat_donor"].sum()) == 66
    assert summ["observed_vat_pool"]["n_countries_with_wdi_gdp"] == 79
    assert summ["observed_vat_pool"]["countries_missing_wdi_gdp"] == ["TWN"]
    assert cdf.loc[cdf["wb_income_2022"] == "LIC", "area"].tolist() == ["COD"]
    assert diag["tiva_2025_v1_1_benchmark"]["world_total_rel_diff_va_plus_tls_pct"] < 0.01
    assert int(idf["n_areas"].sum()) == 81
    assert summ["parquet_independent_verification"]["max_abs_diff_5set_usd_m"] < 1e-6


def test_five_set_strict_contract_component_api_and_zero_ties():
    from src.allocations import classify_donor_net_outcomes, decompose_five_sets_component

    # 1. Negative entry in full tensor E must be rejected by default
    E_neg = np.array([[[10.0, 2.0], [-0.5, 3.0]], [[1.0, 4.0], [2.0, 5.0]]])
    B_neg = E_neg.sum(axis=(0, 1))
    with pytest.raises(ValueError, match="negative entry"):
        decompose_five_sets(E_neg, B_neg)

    # 2. Marginal mismatch between sum_ik E_ikj and B_j must be rejected in full-tensor API
    E_ok = np.array([[[10.0, 2.0], [1.0, 3.0]], [[1.0, 4.0], [2.0, 5.0]]])
    B_ok = E_ok.sum(axis=(0, 1))
    with pytest.raises(ValueError, match="Full-tensor marginal mismatch"):
        decompose_five_sets(E_ok, B_ok + 5.0)

    # 3. Component API accepts partial tensor <= B_total_j and reports share_of_world_B_total
    E_comp = 0.4 * E_ok
    comp = decompose_five_sets_component(E_comp, B_ok)
    assert np.isclose(comp["share_of_world_B_total"], 0.4, rtol=1e-12)
    with pytest.raises(ValueError, match="violates 0 <= comp_total_j <= B_total_j"):
        decompose_five_sets_component(1.2 * E_ok, B_ok)

    # 4. Zero-tie classification explicitly separates exact ties from gainers and losers
    net_arr = np.array([10.0, -5.0, 0.0, 1e-12, 999.0])
    dmask = np.array([True, True, True, True, False])
    cls = classify_donor_net_outcomes(net_arr, dmask, tol=1e-9)
    assert cls == {"n_donors": 4, "n_net_gainers": 1, "n_net_losers": 1, "n_net_ties": 2, "n_non_donors": 1}

