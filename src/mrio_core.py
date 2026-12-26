"""Core global MRIO solver and E_{ikj} three-index value-added attribution engine.

Implements vectorized block LU solves without forming explicit dense L = (I - A)^{-1}.
Never clips, takes absolute values of, or silently zeros out negative VA or negative final demand.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy import linalg


FD_CATEGORIES = ("HFCE", "NPISH", "GGFC", "GFCF", "INVNT", "DPABR")


@dataclass
class ICIOData:
    areas: List[str]
    sectors: List[str]
    row_labels: List[str]
    Z: np.ndarray               # (N, N)
    Y_by_cat: Dict[str, np.ndarray]  # cat -> (N, C)
    Y_all: np.ndarray           # (N, C)
    TLS_interm: np.ndarray      # (N,)
    TLS_fd: Dict[str, np.ndarray]    # cat -> (C,)
    VA: np.ndarray              # (N,)
    x_row: np.ndarray           # (N,) OUT row
    x_col: np.ndarray           # (N,) OUT col
    area_to_idx: Dict[str, int]
    sector_to_idx: Dict[str, int]
    row_area_idx: np.ndarray    # (N,) int in [0, C)
    row_sector_idx: np.ndarray  # (N,) int in [0, S)


def load_icio_csv(csv_path: Path) -> ICIOData:
    t0 = time.perf_counter()
    df = pd.read_csv(csv_path, index_col=0)
    row_idx = list(df.index)
    col_idx = list(df.columns)

    # Identify summary rows at bottom
    if row_idx[-3:] != ["TLS", "VA", "OUT"]:
        raise ValueError(f"Unexpected trailing rows: {row_idx[-5:]}")
    if col_idx[-1] != "OUT":
        raise ValueError(f"Unexpected trailing col: {col_idx[-3:]}")

    prod_rows = row_idx[:-3]
    N = len(prod_rows)
    if len(set(prod_rows)) != N:
        raise ValueError("Duplicate country-sector row labels detected")
    if col_idx[:N] != prod_rows:
        raise ValueError("Intermediate column labels do not match row labels exactly")

    # Parse areas and sectors preserving exact order
    areas: List[str] = []
    sectors: List[str] = []
    area_seen = set()
    sec_seen = set()
    for lbl in prod_rows:
        a, s = lbl.split("_", 1)
        if a not in area_seen:
            area_seen.add(a)
            areas.append(a)
        if s not in sec_seen:
            sec_seen.add(s)
            sectors.append(s)

    C = len(areas)
    S = len(sectors)
    if N != C * S:
        raise ValueError(f"Expected N={C*S}, got {N}")

    area_to_idx = {a: i for i, a in enumerate(areas)}
    sector_to_idx = {s: i for i, s in enumerate(sectors)}
    row_area_idx = np.array([area_to_idx[lbl.split("_", 1)[0]] for lbl in prod_rows], dtype=np.int64)
    row_sector_idx = np.array([sector_to_idx[lbl.split("_", 1)[1]] for lbl in prod_rows], dtype=np.int64)

    arr = df.to_numpy(dtype=np.float64, copy=False)
    if not np.all(np.isfinite(arr)):
        raise ValueError("Non-finite (NaN/Inf) entries detected in ICIO table")

    Z = arr[:N, :N].copy()
    TLS_interm = arr[N, :N].copy()
    VA = arr[N + 1, :N].copy()
    x_row = arr[N + 2, :N].copy()
    x_col = arr[:N, -1].copy()

    # Extract final demand matrices by category
    fd_col_names = col_idx[N:-1]
    if len(set(fd_col_names)) != len(fd_col_names):
        raise ValueError("Duplicate final demand column labels detected")

    Y_by_cat: Dict[str, np.ndarray] = {}
    TLS_fd: Dict[str, np.ndarray] = {}
    col_pos = {c: idx for idx, c in enumerate(col_idx)}
    for cat in FD_CATEGORIES:
        cat_cols = [f"{a}_{cat}" for a in areas]
        missing = [c for c in cat_cols if c not in col_pos]
        if missing:
            raise ValueError(f"Missing final demand columns for {cat}: {missing[:5]}")
        c_indices = [col_pos[c] for c in cat_cols]
        Y_by_cat[cat] = arr[:N, c_indices].copy()
        TLS_fd[cat] = arr[N, c_indices].copy()

    Y_all = sum(Y_by_cat.values())
    _ = time.perf_counter() - t0
    return ICIOData(
        areas=areas,
        sectors=sectors,
        row_labels=prod_rows,
        Z=Z,
        Y_by_cat=Y_by_cat,
        Y_all=Y_all,
        TLS_interm=TLS_interm,
        TLS_fd=TLS_fd,
        VA=VA,
        x_row=x_row,
        x_col=x_col,
        area_to_idx=area_to_idx,
        sector_to_idx=sector_to_idx,
        row_area_idx=row_area_idx,
        row_sector_idx=row_sector_idx,
    )


def audit_icio_inputs(data: ICIOData, zero_tol: float = 1e-9) -> dict:
    """Comprehensive input accounting and sign audit (no clipping or silent repair)."""
    N = len(data.row_labels)
    x = data.x_col

    # Check negative output
    neg_x = np.where(x < -zero_tol)[0]
    if len(neg_x) > 0:
        raise ValueError(f"Negative gross output detected in {len(neg_x)} entries")

    # Zero-output audit: zero output with nonzero VA, Z, or Y is a blocker
    zero_x = np.where(np.abs(x) <= zero_tol)[0]
    zero_x_violations = []
    for idx in zero_x:
        va_nz = abs(data.VA[idx]) > zero_tol
        tls_nz = abs(data.TLS_interm[idx]) > zero_tol
        z_row_nz = np.max(np.abs(data.Z[idx, :])) > zero_tol
        z_col_nz = np.max(np.abs(data.Z[:, idx])) > zero_tol
        y_row_nz = np.max(np.abs(data.Y_all[idx, :])) > zero_tol
        if va_nz or tls_nz or z_row_nz or z_col_nz or y_row_nz:
            zero_x_violations.append({
                "label": data.row_labels[idx],
                "x": float(x[idx]),
                "VA": float(data.VA[idx]),
                "TLS": float(data.TLS_interm[idx]),
                "max_Z_row": float(np.max(np.abs(data.Z[idx, :]))),
                "max_Z_col": float(np.max(np.abs(data.Z[:, idx]))),
                "max_Y_row": float(np.max(np.abs(data.Y_all[idx, :]))),
            })

    # Row and column balance checks
    row_sum = data.Z.sum(axis=1) + data.Y_all.sum(axis=1)
    col_sum = data.Z.sum(axis=0) + data.TLS_interm + data.VA
    row_diff = np.abs(data.x_col - row_sum)
    col_diff = np.abs(data.x_row - col_sum)
    x_rc_diff = np.abs(data.x_col - data.x_row)

    # Negative entries audit (never clipped)
    neg_va_idx = np.where(data.VA < 0)[0]
    neg_va_records = [
        {"label": data.row_labels[i], "VA": float(data.VA[i]), "x": float(x[i])}
        for i in neg_va_idx
    ]
    neg_tls_count = int(np.sum(data.TLS_interm < 0))
    neg_z_count = int(np.sum(data.Z < 0))
    neg_z_min = float(np.min(data.Z)) if neg_z_count > 0 else 0.0

    fd_neg_audit = {}
    for cat, Y in data.Y_by_cat.items():
        n_neg = int(np.sum(Y < 0))
        fd_neg_audit[cat] = {
            "total_sum": float(Y.sum()),
            "neg_cell_count": n_neg,
            "min_value": float(np.min(Y)),
            "neg_sum": float(Y[Y < 0].sum()) if n_neg > 0 else 0.0,
        }

    return {
        "N_country_sectors": N,
        "C_areas": len(data.areas),
        "S_sectors": len(data.sectors),
        "zero_output_count": int(len(zero_x)),
        "zero_output_labels_sample": [data.row_labels[i] for i in zero_x[:15]],
        "zero_output_violations_count": len(zero_x_violations),
        "zero_output_violations": zero_x_violations[:20],
        "max_abs_x_row_minus_x_col": float(np.max(x_rc_diff)),
        "max_abs_row_balance_err": float(np.max(row_diff)),
        "max_rel_row_balance_err": float(np.max(row_diff / np.maximum(np.abs(data.x_col), 1.0))),
        "max_abs_col_balance_err": float(np.max(col_diff)),
        "max_rel_col_balance_err": float(np.max(col_diff / np.maximum(np.abs(data.x_row), 1.0))),
        "worst_row_balance_label": data.row_labels[int(np.argmax(row_diff))],
        "worst_col_balance_label": data.row_labels[int(np.argmax(col_diff))],
        "total_world_VA_usd_million": float(data.VA.sum()),
        "total_world_TLS_interm_usd_million": float(data.TLS_interm.sum()),
        "total_world_Y_all_usd_million": float(data.Y_all.sum()),
        "neg_va_count": len(neg_va_records),
        "neg_va_min": float(np.min(data.VA)) if len(neg_va_records) > 0 else 0.0,
        "neg_va_records": sorted(neg_va_records, key=lambda r: r["VA"])[:20],
        "neg_tls_interm_count": neg_tls_count,
        "neg_tls_interm_min": float(np.min(data.TLS_interm)),
        "neg_z_count": neg_z_count,
        "neg_z_min": neg_z_min,
        "fd_negative_audit": fd_neg_audit,
    }


class LeontiefSystem:
    """Factored global Leontief system (I - A) using LU decomposition (no explicit L inverse)."""

    def __init__(self, data: ICIOData, zero_tol: float = 1e-9):
        self.data = data
        self.N = len(data.row_labels)
        self.C = len(data.areas)
        self.S = len(data.sectors)

        x = data.x_col
        pos = x > zero_tol
        inv_x = np.zeros_like(x)
        inv_x[pos] = 1.0 / x[pos]

        # Technical coefficients A = Z diag(x)^(-1), VA coeffs v = VA / x, TLS coeffs t = TLS / x
        self.A = data.Z * inv_x[np.newaxis, :]
        self.v = data.VA * inv_x
        self.t = data.TLS_interm * inv_x

        t0 = time.perf_counter()
        self.M = np.eye(self.N, dtype=np.float64) - self.A
        self.lu, self.piv = linalg.lu_factor(self.M, overwrite_a=False, check_finite=True)
        self.factor_time_sec = time.perf_counter() - t0

        # Estimate spectral radius of A via power iteration (nonnegative/near-nonnegative matrix)
        rng = np.random.default_rng(42)
        u = rng.random(self.N)
        u /= np.linalg.norm(u)
        rho = 0.0
        for _ in range(80):
            u_next = self.A @ u
            nrm = np.linalg.norm(u_next)
            if nrm == 0:
                rho = 0.0
                break
            rho = nrm
            u = u_next / nrm
        self.spectral_radius_A = float(rho)

        # Estimate 1-norm condition number of (I - A) via LAPACK dgecon (no inversion)
        anorm_1 = float(np.max(np.sum(np.abs(self.M), axis=0)))
        gecon = linalg.get_lapack_funcs("gecon", (self.lu,))
        rcond, info = gecon(self.lu, anorm_1, norm="1")
        self.rcond_1 = float(rcond) if info == 0 else float("nan")
        self.cond_1_est = float(1.0 / rcond) if (info == 0 and rcond > 0) else float("inf")

        # Build country aggregation matrix V_agg (C x N): V_agg[i, n] = v_n if n in country i
        self.V_agg = np.zeros((self.C, self.N), dtype=np.float64)
        self.V_agg[data.row_area_idx, np.arange(self.N)] = self.v

        # Solve adjoint system (I - A)^T W = V_agg^T  => W (N x C), W[n, i] = (V_agg L)[i, n]
        t1 = time.perf_counter()
        self.W = linalg.lu_solve((self.lu, self.piv), self.V_agg.T, trans=1, check_finite=True)
        self.adjoint_solve_time_sec = time.perf_counter() - t1

        # Adjoint residual check: ||(I - A)^T W - V_agg^T||_inf / ||V_agg^T||_inf
        adj_res = self.M.T @ self.W - self.V_agg.T
        self.adjoint_rel_residual = float(np.max(np.abs(adj_res)) / max(np.max(np.abs(self.V_agg)), 1e-30))

        # Solve adjoint for embodied TLS: (I - A)^T w_tls = t
        self.w_tls = linalg.lu_solve((self.lu, self.piv), self.t, trans=1, check_finite=True)

        # Build broad-sector aggregation (if needed later, also keep sector-level adjoint helper)
        self._area_row_slices = [np.where(data.row_area_idx == k)[0] for k in range(self.C)]

    def compute_E_and_verify(self, Y: np.ndarray) -> dict:
        """Compute E_{ikj} (C x C x C), a_{ij} independently via forward solve, and bridge F_j - B_j."""
        if Y.shape != (self.N, self.C):
            raise ValueError(f"Expected Y shape {(self.N, self.C)}, got {Y.shape}")

        # 1. Three-index E_{ikj} = sum_{n in k} W[n, i] * Y[n, j]
        t0 = time.perf_counter()
        E = np.empty((self.C, self.C, self.C), dtype=np.float64)
        for k in range(self.C):
            rows_k = self._area_row_slices[k]
            # W[rows_k, :].T is (C, S_k); Y[rows_k, :] is (S_k, C) -> (C, C) for (i, j)
            E[:, k, :] = self.W[rows_k, :].T @ Y[rows_k, :]
        t_e = time.perf_counter() - t0

        a_from_E = E.sum(axis=1)  # sum over k -> (C, C) [i, j]

        # 2. Independent forward solve: (I - A) X = Y, then a_forward = V_agg @ X
        t1 = time.perf_counter()
        X = linalg.lu_solve((self.lu, self.piv), Y, trans=0, check_finite=True)
        fwd_res = self.M @ X - Y
        fwd_rel_residual = float(np.max(np.abs(fwd_res)) / max(np.max(np.abs(Y)), 1e-30))
        a_forward = self.V_agg @ X
        t_fwd = time.perf_counter() - t1

        diff_E_vs_fwd = np.abs(a_from_E - a_forward)
        max_abs_diff_E_fwd = float(np.max(diff_E_vs_fwd))
        max_rel_diff_E_fwd = float(np.max(diff_E_vs_fwd / np.maximum(np.abs(a_forward), 1.0)))

        # 3. Denominators and valuation bridge
        B_j = a_forward.sum(axis=0)         # (C,) total VA embodied in Y_j
        F_j = Y.sum(axis=0)                 # (C,) total basic-price final demand in j
        embodied_TLS_j = self.w_tls @ Y     # (C,) intermediate TLS embodied in Y_j
        bridge_residual_j = F_j - B_j - embodied_TLS_j

        # 4. Negative check on E and a
        neg_E_count = int(np.sum(E < -1e-9))
        neg_E_min = float(np.min(E))
        neg_a_count = int(np.sum(a_forward < -1e-9))
        neg_a_min = float(np.min(a_forward))

        return {
            "E": E,
            "a": a_forward,
            "a_from_E": a_from_E,
            "X": X,
            "B_j": B_j,
            "F_j": F_j,
            "embodied_TLS_j": embodied_TLS_j,
            "bridge_residual_j": bridge_residual_j,
            "max_abs_diff_E_vs_forward": max_abs_diff_E_fwd,
            "max_rel_diff_E_vs_forward": max_rel_diff_E_fwd,
            "forward_rel_residual": fwd_rel_residual,
            "max_abs_bridge_residual": float(np.max(np.abs(bridge_residual_j))),
            "neg_E_count": neg_E_count,
            "neg_E_min": neg_E_min,
            "neg_a_count": neg_a_count,
            "neg_a_min": neg_a_min,
            "time_E_sec": t_e,
            "time_forward_sec": t_fwd,
        }

    def compute_sector_decomposition(self, Y: np.ndarray, sector_groups: np.ndarray, group_names: List[str]) -> np.ndarray:
        """Decompose E_{ikj} by ORIGIN broad sector g (n in i and sector(n) in g).
        Returns array of shape (G, C, C, C) indexed by [g, i, k, j] where sum_g == E_{ikj}.
        Wait: instead of storing 4D dense tensor if large, compute aggregated summaries directly:
        For each origin broad sector g, return (C, C, C) or (G, C) summaries:
        Here G=4, 4*81*81*81*8 bytes = 17 MB — very small, or compute directly per group.
        """
        G = len(group_names)
        # Solve adjoint for each group g: V_g[i, n] = v_n if (area(n)==i and group(n)==g)
        results = {}
        for g_idx, g_name in enumerate(group_names):
            V_g = np.zeros((self.C, self.N), dtype=np.float64)
            mask = sector_groups == g_idx
            idxs = np.where(mask)[0]
            V_g[self.data.row_area_idx[idxs], idxs] = self.v[idxs]
            W_g = linalg.lu_solve((self.lu, self.piv), V_g.T, trans=1, check_finite=True)
            E_g = np.empty((self.C, self.C, self.C), dtype=np.float64)
            for k in range(self.C):
                rows_k = self._area_row_slices[k]
                E_g[:, k, :] = W_g[rows_k, :].T @ Y[rows_k, :]
            results[g_name] = E_g
        return results
