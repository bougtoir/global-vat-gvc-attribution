"""Gate 1.3 & 1.5: Allocation rules (D, S, O), observed VAT clearing W(lambda),
and exhaustive 5-set (A, B, C, D, E) third-country upstream decomposition.
"""
from __future__ import annotations

from typing import Dict, List, Optional
import numpy as np


def _validate_finite(name: str, arr: np.ndarray) -> None:
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} contains NaN or Inf values")


def compute_weight_matrices(
    E: np.ndarray,
    B_j: np.ndarray,
    tol: float = 1e-12,
    allow_negative_weights: bool = False,
) -> Dict[str, np.ndarray]:
    """Compute D, S, O weight matrices (C x C) on the same denominator B_j.
    E has shape (C, C, C) indexed by [i=origin, k=direct_supplier, j=destination].
    """
    _validate_finite("E", E)
    _validate_finite("B_j", B_j)
    if E.ndim != 3 or E.shape[0] != E.shape[1] or E.shape[0] != E.shape[2]:
        raise ValueError(f"E must have shape (C, C, C), got {E.shape}")
    C = E.shape[0]
    if B_j.shape != (C,):
        raise ValueError(f"B_j must have shape ({C},), got {B_j.shape}")
    if np.any(B_j <= 0):
        raise ValueError("Non-positive denominator B_j encountered")

    D = np.eye(C, dtype=np.float64)
    # S_{kj} = sum_i E_{ikj} / B_j  -> row index is direct supplier k, col index is destination j
    S_num = E.sum(axis=0)  # (C, C) [k, j]
    S = S_num / B_j[np.newaxis, :]
    # O_{ij} = sum_k E_{ikj} / B_j  -> row index is VA origin i, col index is destination j
    O_num = E.sum(axis=1)  # (C, C) [i, j]
    O = O_num / B_j[np.newaxis, :]

    for name, M in (("D", D), ("S", S), ("O", O)):
        _validate_finite(name, M)
        if not allow_negative_weights and np.any(M < -tol):
            raise ValueError(f"Weight matrix {name} contains negative entry min={M.min():.3e}")
        col_err = float(np.max(np.abs(M.sum(axis=0) - 1.0)))
        if col_err > tol:
            raise ValueError(f"Weight matrix {name} column sums deviate from 1 by {col_err}")

    return {"D": D, "S": S, "O": O}


def decompose_five_sets(
    E: np.ndarray,
    B_j: np.ndarray,
    areas: Optional[List[str]] = None,
    row_code: str = "ROW",
    allow_negative: bool = False,
    tol: float = 1e-8,
) -> Dict[str, object]:
    """Exhaustive disjoint 5-set decomposition of a FULL E_{ikj} tensor whose marginals equal B_j:
      A        : i == k == j             (pure domestic)
      B        : i == j and i != k       (returning domestic via foreign final supplier)
      C        : i == k and i != j       (foreign direct supplier)
      D        : i != j and k == j       (foreign upstream through domestic direct supplier; 2 distinct areas)
      E_strict : i != j, i != k, k != j  (three distinct areas: cross-border final supplier + third-area upstream VA)

    Strict contract:
      - E must be finite, shape (C, C, C), and nonnegative (>= -tol) unless allow_negative=True.
      - B_j must be finite, shape (C,), strictly positive, and match E.sum(axis=(0, 1)) within tol.
      For partial / sector-component tensors whose marginal is a subset of B_j, use
      `decompose_five_sets_component(E_comp, B_total_j, ...)`.
    """
    _validate_finite("E", E)
    _validate_finite("B_j", B_j)
    if E.ndim != 3 or E.shape[0] != E.shape[1] or E.shape[0] != E.shape[2]:
        raise ValueError(f"E must have shape (C, C, C), got {E.shape}")
    C = E.shape[0]
    if B_j.shape != (C,):
        raise ValueError(f"B_j must have shape ({C},), got {B_j.shape}")
    if np.any(B_j <= 0):
        raise ValueError("Non-positive denominator B_j encountered")
    if not allow_negative and np.any(E < -tol):
        raise ValueError(f"E contains negative entry min={float(E.min()):.3e} (set allow_negative=True only if explicitly intended)")
    total_j_check = E.sum(axis=(0, 1))
    marg_tol = tol * np.maximum(np.abs(B_j), 1.0)
    if not np.all(np.abs(total_j_check - B_j) <= marg_tol):
        max_diff = float(np.max(np.abs(total_j_check - B_j)))
        raise ValueError(
            f"Full-tensor marginal mismatch: max|sum_ik E_ikj - B_j|={max_diff:.3e} exceeds tol. "
            "Use decompose_five_sets_component() for partial/sector-component tensors."
        )

    idx = np.arange(C)
    ii, kk, jj = np.meshgrid(idx, idx, idx, indexing="ij")

    mask_A = (ii == kk) & (kk == jj)
    mask_B = (ii == jj) & (ii != kk)
    mask_C = (ii == kk) & (ii != jj)
    mask_D = (ii != jj) & (kk == jj)
    mask_E = (ii != jj) & (ii != kk) & (kk != jj)

    # Verify masks are mutually exclusive and collectively exhaustive
    mask_sum = mask_A.astype(int) + mask_B.astype(int) + mask_C.astype(int) + mask_D.astype(int) + mask_E.astype(int)
    if not np.all(mask_sum == 1):
        raise RuntimeError("5-set partition masks failed mutual exclusivity / exhaustiveness check")

    # Destination-side totals (shape C,)
    A_j = (E * mask_A).sum(axis=(0, 1))
    B_ret_j = (E * mask_B).sum(axis=(0, 1))
    C_dir_j = (E * mask_C).sum(axis=(0, 1))
    D_2area_j = (E * mask_D).sum(axis=(0, 1))
    E_3area_j = (E * mask_E).sum(axis=(0, 1))

    broad_up_j = D_2area_j + E_3area_j
    own_total_j = A_j + B_ret_j
    total_j = E.sum(axis=(0, 1))
    foreign_pool_j = C_dir_j + D_2area_j + E_3area_j
    direct_imported_final_j = B_ret_j + C_dir_j + E_3area_j

    tol_check = 1e-11 * np.maximum(np.abs(total_j), 1.0)
    if not np.all(np.abs((A_j + B_ret_j + C_dir_j + D_2area_j + E_3area_j) - total_j) <= tol_check):
        raise RuntimeError("5-set destination sums do not equal total_j")

    # Origin-side totals (shape C,)
    A_i = (E * mask_A).sum(axis=(1, 2))
    B_ret_i = (E * mask_B).sum(axis=(1, 2))
    C_dir_i = (E * mask_C).sum(axis=(1, 2))
    D_2area_i = (E * mask_D).sum(axis=(1, 2))
    E_3area_i = (E * mask_E).sum(axis=(1, 2))
    broad_up_i = D_2area_i + E_3area_i

    def _safe_div(num: np.ndarray, den: np.ndarray) -> np.ndarray:
        return np.divide(num, den, out=np.full_like(num, np.nan, dtype=np.float64), where=den > 0)

    def _world_stats(E_sub: np.ndarray) -> Dict[str, float]:
        a = float((E_sub * mask_A).sum())
        b = float((E_sub * mask_B).sum())
        c = float((E_sub * mask_C).sum())
        d = float((E_sub * mask_D).sum())
        e = float((E_sub * mask_E).sum())
        tot = a + b + c + d + e
        fgn = c + d + e
        imp = b + c + e
        de = d + e
        return {
            "A_pure_domestic": a,
            "B_returning_domestic": b,
            "C_foreign_direct_supplier": c,
            "D_foreign_upstream_via_domestic_supplier": d,
            "E_strict_three_distinct_areas": e,
            "D_plus_E_broad_foreign_upstream": de,
            "total": tot,
            "foreign_total_C_D_E": fgn,
            "direct_imported_final_B_C_E": imp,
            "share_A_of_total": a / tot if tot > 0 else float("nan"),
            "share_B_of_total": b / tot if tot > 0 else float("nan"),
            "share_C_of_total": c / tot if tot > 0 else float("nan"),
            "share_D_of_total": d / tot if tot > 0 else float("nan"),
            "share_E_of_total": e / tot if tot > 0 else float("nan"),
            "share_DE_of_total": de / tot if tot > 0 else float("nan"),
            "share_C_of_foreign": c / fgn if fgn > 0 else float("nan"),
            "share_D_of_foreign": d / fgn if fgn > 0 else float("nan"),
            "share_E_of_foreign": e / fgn if fgn > 0 else float("nan"),
            "share_DE_of_foreign": de / fgn if fgn > 0 else float("nan"),
            "share_B_of_direct_imported_final": b / imp if imp > 0 else float("nan"),
            "share_C_of_direct_imported_final": c / imp if imp > 0 else float("nan"),
            "share_E_of_direct_imported_final": e / imp if imp > 0 else float("nan"),
        }

    world_all = _world_stats(E)
    row_split: Dict[str, Dict[str, float]] = {"all_areas": world_all}
    if areas is not None and row_code in areas:
        r = areas.index(row_code)
        any_row = (ii == r) | (kk == r) | (jj == r)
        no_row = ~any_row
        row_split["individual_economies_only_excl_ROW"] = _world_stats(np.where(no_row, E, 0.0))
        row_split["flows_involving_ROW_any_axis"] = _world_stats(np.where(any_row, E, 0.0))
        row_split["E_strict_involving_ROW_breakdown"] = {
            "i_is_ROW": float((E * mask_E * (ii == r)).sum()),
            "k_is_ROW": float((E * mask_E * (kk == r)).sum()),
            "j_is_ROW": float((E * mask_E * (jj == r)).sum()),
            "no_axis_is_ROW_strict_three_countries": float((E * mask_E * no_row).sum()),
            "any_axis_is_ROW": float((E * mask_E * any_row).sum()),
        }

    return {
        "total_j": total_j,
        "own_total_j": own_total_j,
        "A_pure_dom_j": A_j,
        "B_returning_dom_j": B_ret_j,
        "C_foreign_direct_j": C_dir_j,
        "D_two_area_upstream_j": D_2area_j,
        "E_three_area_upstream_j": E_3area_j,
        "broad_upstream_DE_j": broad_up_j,
        "foreign_pool_j": foreign_pool_j,
        "direct_imported_final_j": direct_imported_final_j,
        "share_A_total_j": A_j / B_j,
        "share_B_total_j": B_ret_j / B_j,
        "share_C_total_j": C_dir_j / B_j,
        "share_D_total_j": D_2area_j / B_j,
        "share_E_total_j": E_3area_j / B_j,
        "share_DE_total_j": broad_up_j / B_j,
        "share_D_foreign_j": _safe_div(D_2area_j, foreign_pool_j),
        "share_E_foreign_j": _safe_div(E_3area_j, foreign_pool_j),
        "share_DE_foreign_j": _safe_div(broad_up_j, foreign_pool_j),
        "share_E_direct_imported_final_j": _safe_div(E_3area_j, direct_imported_final_j),
        # Origin-side arrays
        "A_pure_dom_i": A_i,
        "B_returning_dom_i": B_ret_i,
        "C_foreign_direct_i": C_dir_i,
        "D_two_area_upstream_i": D_2area_i,
        "E_three_area_upstream_i": E_3area_i,
        "broad_upstream_DE_i": broad_up_i,
        # World & ROW breakdown
        "world_and_row_split": row_split,
        # Backward-compatible aliases (Gate 1.3 tests & legacy references)
        "pure_dom_j": A_j,
        "returning_dom_j": B_ret_j,
        "foreign_direct_j": C_dir_j,
        "third_country_j": broad_up_j,
        "third_share_of_total_j": broad_up_j / B_j,
        "third_share_of_foreign_j": _safe_div(broad_up_j, foreign_pool_j),
        "own_origin_i": A_i + B_ret_i,
        "foreign_direct_origin_i": C_dir_i,
        "third_country_origin_i": broad_up_i,
    }


def decompose_third_country(E: np.ndarray, B_j: np.ndarray) -> Dict[str, np.ndarray]:
    """Backward-compatible wrapper returning the 5-set decomposition dict (with Gate 1.3 alias keys)."""
    return decompose_five_sets(E, B_j)


def allocate_pool(W: np.ndarray, P_j: np.ndarray, tol: float = 1e-12) -> Dict[str, np.ndarray]:
    """Allocate pool P_j (C,) using weight matrix W (C x C): T_i = sum_j W_{ij} P_j.
    Directed transfer matrix F_{ij} = W_{ij} P_j (from destination j to recipient i).
    """
    _validate_finite("W", W)
    _validate_finite("P_j", P_j)
    if P_j.ndim != 1:
        raise ValueError(f"P_j must be 1D, got shape {P_j.shape}")
    if W.ndim != 2 or W.shape[0] != W.shape[1] or W.shape[0] != len(P_j):
        raise ValueError(f"Incompatible shapes: W={W.shape}, P_j={P_j.shape}")
    if np.any(P_j < 0):
        raise ValueError(f"P_j contains negative values min={P_j.min():.3e}")
    if np.any(W < -tol):
        raise ValueError(f"W contains negative weight min={W.min():.3e}")
    col_err = float(np.max(np.abs(W.sum(axis=0) - 1.0)))
    if col_err > tol:
        raise ValueError(f"W column sums deviate from 1 by {col_err:.3e}")
    F = W * P_j[np.newaxis, :]  # (C, C) [i=recipient, j=donor/destination]
    gross_allocated = F.sum(axis=1)
    diag = np.diag(F)
    inflow = gross_allocated - diag
    outflow = P_j - diag
    net = gross_allocated - P_j  # == inflow - outflow
    return {
        "F": F,
        "gross": gross_allocated,
        "retained_own": diag,
        "inflow": inflow,
        "outflow": outflow,
        "net": net,
    }


def compute_vat_clearing_scenarios(
    O: np.ndarray,
    R_observed: np.ndarray,
    donor_mask: np.ndarray,
    lambdas: List[float],
) -> Dict[str, dict]:
    """Compute observed-donor baseline and symmetric-participant clearing for each lambda.
    R_observed: (C,) with positive observed VAT for donor_mask==True and 0.0 elsewhere.
    """
    _validate_finite("O", O)
    _validate_finite("R_observed", R_observed)
    if O.ndim != 2 or O.shape[0] != O.shape[1]:
        raise ValueError(f"O must be square 2D, got {O.shape}")
    C = O.shape[0]
    if R_observed.shape != (C,):
        raise ValueError(f"R_observed must have shape ({C},), got {R_observed.shape}")
    if not isinstance(donor_mask, np.ndarray) or donor_mask.dtype != np.bool_ or donor_mask.shape != (C,):
        raise ValueError(f"donor_mask must be boolean ndarray of shape ({C},)")
    if np.any(R_observed < 0):
        raise ValueError("R_observed contains negative values")
    if np.any(O < -1e-12) or float(np.max(np.abs(O.sum(axis=0) - 1.0))) > 1e-12:
        raise ValueError("O must be a nonnegative column-stochastic matrix")
    for lam in lambdas:
        if not np.isfinite(lam) or lam < 0.0 or lam > 1.0:
            raise ValueError(f"lambda must be in [0, 1], got {lam}")

    C = O.shape[0]
    D = np.eye(C, dtype=np.float64)
    P_obs = np.where(donor_mask, R_observed, 0.0)

    baseline = {}
    symmetric = {}

    O_sym = np.zeros_like(O)
    non_part_mask = ~donor_mask
    for j in range(C):
        if donor_mask[j]:
            O_sym[donor_mask, j] = O[donor_mask, j]
            returned_share = O[non_part_mask, j].sum()
            O_sym[j, j] += returned_share
            if abs(O_sym[:, j].sum() - 1.0) >= 1e-12:
                raise RuntimeError(f"Symmetric weight column {j} sum != 1")
        else:
            O_sym[j, j] = 1.0

    for lam in lambdas:
        W_base = (1.0 - lam) * D + lam * O
        res_b = allocate_pool(W_base, P_obs)
        if abs(res_b["gross"].sum() - P_obs.sum()) >= 1e-6 * max(P_obs.sum(), 1.0):
            raise RuntimeError("Baseline VAT budget conservation violated")
        baseline[f"{lam:.2f}"] = res_b

        W_sym = (1.0 - lam) * D + lam * O_sym
        res_s = allocate_pool(W_sym, P_obs)
        if abs(res_s["gross"].sum() - P_obs.sum()) >= 1e-6 * max(P_obs.sum(), 1.0):
            raise RuntimeError("Symmetric VAT budget conservation violated")
        if np.any(np.abs(res_s["gross"][non_part_mask]) >= 1e-12):
            raise RuntimeError("Non-participant received nonzero allocation in symmetric scenario")
        symmetric[f"{lam:.2f}"] = res_s

    return {"baseline": baseline, "symmetric": symmetric}


def decompose_vat_pool_five_sets(
    E: np.ndarray,
    B_j: np.ndarray,
    R_observed: np.ndarray,
    donor_mask: np.ndarray,
    lam: float,
    areas: Optional[List[str]] = None,
    row_code: str = "ROW",
) -> Dict[str, dict]:
    """Apply the 5-set (C, D, E_strict, D+E) decomposition directly to the observed VAT pool R_j:
      F_{ikj}(lam) = lam * R_j * (E_{ikj} / B_j)  for j in donor_mask.
    Evaluated for both:
      - baseline: all recipients i in 0..C-1 (66 donors -> 81 areas)
      - symmetric: participating recipients i in donor_mask only (non-participant weights returned to donor j)
    Also breaks out flows involving ROW vs individual economies only.
    """
    if not np.isfinite(lam) or lam < 0.0 or lam > 1.0:
        raise ValueError(f"lambda must be in [0, 1], got {lam}")
    _validate_finite("E", E)
    _validate_finite("B_j", B_j)
    _validate_finite("R_observed", R_observed)
    if E.ndim != 3 or E.shape[0] != E.shape[1] or E.shape[0] != E.shape[2]:
        raise ValueError(f"E must have shape (C, C, C), got {E.shape}")
    C = E.shape[0]
    if B_j.shape != (C,) or np.any(B_j <= 0):
        raise ValueError(f"B_j must be strictly positive of shape ({C},)")
    if R_observed.shape != (C,) or np.any(R_observed < 0):
        raise ValueError(f"R_observed must be nonnegative of shape ({C},)")
    if not isinstance(donor_mask, np.ndarray) or donor_mask.dtype != np.bool_ or donor_mask.shape != (C,):
        raise ValueError(f"donor_mask must be boolean ndarray of shape ({C},)")
    if np.any(E < -1e-9):
        raise ValueError(f"E contains negative entry min={E.min():.3e}")
    marg_err = float(np.max(np.abs(E.sum(axis=(0, 1)) - B_j) / np.maximum(B_j, 1.0)))
    if marg_err > 1e-11:
        raise ValueError(f"E marginal sum_ik E_ikj disagrees with B_j (max rel err={marg_err:.3e})")

    P_obs = np.where(donor_mask, R_observed, 0.0)
    scale_j = lam * (P_obs / B_j)  # (C,)
    # Weighted 3-index flow tensor: T[i, k, j] = lam * R_j * E[i, k, j] / B_j
    T = E * scale_j[np.newaxis, np.newaxis, :]

    idx = np.arange(C)
    ii, kk, jj = np.meshgrid(idx, idx, idx, indexing="ij")
    mask_A = (ii == kk) & (kk == jj)
    mask_B = (ii == jj) & (ii != kk)
    mask_C = (ii == kk) & (ii != jj)
    mask_D = (ii != jj) & (kk == jj)
    mask_E = (ii != jj) & (ii != kk) & (kk != jj)

    has_row = areas is not None and row_code in areas
    r = areas.index(row_code) if has_row else -1
    no_row = ((ii != r) & (kk != r) & (jj != r)) if has_row else np.ones_like(mask_C, dtype=bool)
    any_row = ~no_row

    pool_cleared_total = float(lam * P_obs.sum())

    def _summarize(elig_mask: np.ndarray, returned_to_donor: float) -> dict:
        a_val = float((T * mask_A * elig_mask).sum())
        b_val = float((T * mask_B * elig_mask).sum())
        c_val = float((T * mask_C * elig_mask).sum())
        d_val = float((T * mask_D * elig_mask).sum())
        e_val = float((T * mask_E * elig_mask).sum())
        de_val = d_val + e_val
        cb_val = c_val + d_val + e_val
        # Verify exact conservation of cleared pool lambda * sum(R_donors)
        cons_err = abs((a_val + b_val + cb_val + returned_to_donor) - pool_cleared_total)
        if cons_err > 1e-6 * max(pool_cleared_total, 1.0):
            raise RuntimeError(f"5-set VAT pool conservation violated: err={cons_err:.3e}")
        out = {
            "cleared_pool_lam_R_usd_m": pool_cleared_total,
            "A_same_area_usd_m": a_val,
            "B_returning_domestic_usd_m": b_val,
            "returned_to_donor_from_nonparticipants_usd_m": returned_to_donor,
            "cross_border_total_C_D_E_usd_m": cb_val,
            "C_foreign_direct_supplier_usd_m": c_val,
            "D_two_area_upstream_usd_m": d_val,
            "E_three_area_upstream_usd_m": e_val,
            "D_plus_E_broad_upstream_usd_m": de_val,
            "share_C_of_cross_border_pct": 100.0 * c_val / cb_val if cb_val > 0 else float("nan"),
            "share_D_of_cross_border_pct": 100.0 * d_val / cb_val if cb_val > 0 else float("nan"),
            "share_E_of_cross_border_pct": 100.0 * e_val / cb_val if cb_val > 0 else float("nan"),
            "share_DE_of_cross_border_pct": 100.0 * de_val / cb_val if cb_val > 0 else float("nan"),
        }
        if has_row:
            out["E_three_area_no_ROW_usd_m"] = float((T * mask_E * elig_mask * no_row).sum())
            out["E_three_area_with_ROW_usd_m"] = float((T * mask_E * elig_mask * any_row).sum())
            out["D_two_area_no_ROW_usd_m"] = float((T * mask_D * elig_mask * no_row).sum())
            out["D_two_area_with_ROW_usd_m"] = float((T * mask_D * elig_mask * any_row).sum())
            out["DE_broad_no_ROW_usd_m"] = out["D_two_area_no_ROW_usd_m"] + out["E_three_area_no_ROW_usd_m"]
            out["DE_broad_with_ROW_usd_m"] = out["D_two_area_with_ROW_usd_m"] + out["E_three_area_with_ROW_usd_m"]
        return out

    elig_base = np.ones_like(mask_C, dtype=bool)
    elig_sym = donor_mask[ii]  # recipient i must be in participating donor set (j already gated by P_obs)
    returned_sym = float((T * (~elig_sym)).sum())

    # Distinguish recipient i (participant) vs intermediary k (participant vs non-participant)
    non_part_k = ~donor_mask[kk]
    sym_summary = _summarize(elig_sym, returned_to_donor=returned_sym)
    sym_summary["E_three_area_via_participant_k_usd_m"] = float((T * (mask_E & elig_sym & (~non_part_k))).sum())
    sym_summary["E_three_area_via_nonparticipant_k_usd_m"] = float((T * (mask_E & elig_sym & non_part_k)).sum())

    return {
        "lambda": lam,
        "baseline_all_recipients": _summarize(elig_base, returned_to_donor=0.0),
        "symmetric_participants_only": sym_summary,
    }


def decompose_five_sets_component(
    E_comp: np.ndarray,
    B_total_j: np.ndarray,
    areas: Optional[List[str]] = None,
    row_code: str = "ROW",
    allow_negative: bool = False,
    tol: float = 1e-8,
) -> Dict[str, object]:
    """5-set decomposition for a partial/sector-component tensor E_comp whose own marginal
    comp_total_j = sum_{i,k} E_comp[i,k,j] satisfies 0 <= comp_total_j <= B_total_j + tol.
    Validates E_comp against its own marginal and separately reports share_of_world_B_total.
    """
    _validate_finite("E_comp", E_comp)
    _validate_finite("B_total_j", B_total_j)
    if E_comp.ndim != 3 or E_comp.shape[0] != E_comp.shape[1] or E_comp.shape[0] != E_comp.shape[2]:
        raise ValueError(f"E_comp must have shape (C, C, C), got {E_comp.shape}")
    C = E_comp.shape[0]
    if B_total_j.shape != (C,) or np.any(B_total_j <= 0):
        raise ValueError("B_total_j must have shape (C,) with strictly positive entries")
    if not allow_negative and np.any(E_comp < -tol):
        raise ValueError(f"E_comp contains negative entry min={float(E_comp.min()):.3e}")

    comp_total_j = E_comp.sum(axis=(0, 1))
    bound_tol = tol * np.maximum(np.abs(B_total_j), 1.0)
    if np.any(comp_total_j < -bound_tol) or np.any(comp_total_j > B_total_j + bound_tol):
        raise ValueError(
            "Component tensor marginal comp_total_j violates 0 <= comp_total_j <= B_total_j "
            f"(min={float(comp_total_j.min()):.3e}, max_excess={float(np.max(comp_total_j - B_total_j)):.3e})"
        )

    # Guard against exact zero component marginal in individual destinations by using safe denominator
    safe_den = np.where(comp_total_j > 0.0, comp_total_j, 1.0)
    # Delegate partition computation using exact own marginal (or safe_den where zero)
    res = decompose_five_sets(
        E_comp,
        safe_den,
        areas=areas,
        row_code=row_code,
        allow_negative=allow_negative,
        tol=tol,
    ) if np.all(comp_total_j > 0.0) else _decompose_component_with_zero_destinations(
        E_comp, comp_total_j, areas=areas, row_code=row_code
    )
    res["component_total_world"] = float(comp_total_j.sum())
    res["world_B_total"] = float(B_total_j.sum())
    res["share_of_world_B_total"] = float(comp_total_j.sum() / B_total_j.sum())
    return res


def _decompose_component_with_zero_destinations(
    E_comp: np.ndarray,
    comp_total_j: np.ndarray,
    areas: Optional[List[str]] = None,
    row_code: str = "ROW",
) -> Dict[str, object]:
    """Fallback for component tensors where one or more destination areas have zero component demand."""
    C = E_comp.shape[0]
    idx = np.arange(C)
    ii, kk, jj = np.meshgrid(idx, idx, idx, indexing="ij")
    mask_A = (ii == kk) & (kk == jj)
    mask_B = (ii == jj) & (ii != kk)
    mask_C = (ii == kk) & (ii != jj)
    mask_D = (ii != jj) & (kk == jj)
    mask_E = (ii != jj) & (ii != kk) & (kk != jj)

    def _ws(E_sub: np.ndarray) -> Dict[str, float]:
        a = float((E_sub * mask_A).sum())
        b = float((E_sub * mask_B).sum())
        c = float((E_sub * mask_C).sum())
        d = float((E_sub * mask_D).sum())
        e = float((E_sub * mask_E).sum())
        tot = a + b + c + d + e
        fgn = c + d + e
        imp = b + c + e
        de = d + e
        return {
            "A_pure_domestic": a,
            "B_returning_domestic": b,
            "C_foreign_direct_supplier": c,
            "D_foreign_upstream_via_domestic_supplier": d,
            "E_strict_three_distinct_areas": e,
            "D_plus_E_broad_foreign_upstream": de,
            "total": tot,
            "foreign_pool_C_D_E": fgn,
            "direct_imported_final_B_C_E": imp,
            "share_A_of_total": a / tot if tot > 0 else float("nan"),
            "share_B_of_total": b / tot if tot > 0 else float("nan"),
            "share_C_of_total": c / tot if tot > 0 else float("nan"),
            "share_D_of_total": d / tot if tot > 0 else float("nan"),
            "share_E_of_total": e / tot if tot > 0 else float("nan"),
            "share_DE_of_total": de / tot if tot > 0 else float("nan"),
            "share_C_of_foreign": c / fgn if fgn > 0 else float("nan"),
            "share_D_of_foreign": d / fgn if fgn > 0 else float("nan"),
            "share_E_of_foreign": e / fgn if fgn > 0 else float("nan"),
            "share_DE_of_foreign": de / fgn if fgn > 0 else float("nan"),
            "share_E_of_direct_imported_final": e / imp if imp > 0 else float("nan"),
        }

    row_split: Dict[str, Dict[str, float]] = {"all_areas": _ws(E_comp)}
    if areas is not None and row_code in areas:
        ridx = areas.index(row_code)
        no_row = (ii != ridx) & (kk != ridx) & (jj != ridx)
        row_split["individual_economies_only_excl_ROW"] = _ws(E_comp * no_row)
    return {"total_j": comp_total_j, "world_and_row_split": row_split}


def classify_donor_net_outcomes(
    net_arr: np.ndarray,
    donor_mask: np.ndarray,
    tol: float = 1e-9,
) -> Dict[str, int]:
    """Explicitly classify donor net outcomes into gainers (> tol), losers (< -tol),
    exact zero ties (|net| <= tol), and non-donors (missing/excluded).
    """
    if donor_mask.dtype != np.bool_ or donor_mask.ndim != 1 or net_arr.shape != donor_mask.shape:
        raise ValueError("donor_mask must be 1-D boolean array matching net_arr shape")
    d_vals = net_arr[donor_mask]
    if not np.all(np.isfinite(d_vals)):
        raise ValueError("Non-finite net outcome found for an active donor")
    return {
        "n_donors": int(donor_mask.sum()),
        "n_net_gainers": int((d_vals > tol).sum()),
        "n_net_losers": int((d_vals < -tol).sum()),
        "n_net_ties": int((np.abs(d_vals) <= tol).sum()),
        "n_non_donors": int((~donor_mask).sum()),
    }
