# Gate 1.5 Verification & Mutation Test Report

## 1. Automated Test Suite (`pytest -v tests/test_mrio_and_allocations.py`)
- **12 / 12 tests PASS** covering: closed economy, no-trade, exact analytic 2-area (`D`) vs 3-area (`E`) chain, returning VA (`B`), `ROW` separation, observed VAT 5-set baseline/symmetric clearing, country/sector permutation invariance, sector-splitting invariance, unit-scaling invariance, zero-demand & non-VAT edge cases, fail-closed negative-weight/lambda/NaN thresholds, SDMX & `SOURCE_LOCK.json` fail-closed tampering checks, and empirical cross-file reconciliation.

## 2. Independent Parquet Audit (`outputs/E_IKJ_HFCE_2022.parquet`)
- Rows independently read and marginalized: **531,441** (`81^3`).
- Maximum absolute discrepancy across all 5 sets (`A/B/C/D/E`) vs in-memory `E`: **`7.451e-09`** USD million.
- Audit projection exported: `outputs/E_IKJ_AUDIT_PROJECTION_TOP100_SET_E.csv`.

## 3. Real Source-Code Mutation Audit (`scripts/run_mutation_audit.py`)
Each mutant modifies `src/allocations.py` in a temporary sandbox and executes `pytest tests/test_mrio_and_allocations.py`:

| Mutant ID | Code Mutation | Pytest Exit | Verdict | Failing Tests |
|---|---|---:|---|---:|
| `M1_swap_O_to_S` | Mutate src/allocations.py: O_num = E.sum(axis=1) -> E.sum(axis=0) (conflates O with S) | `1` | `KILLED` | 2 |
| `M2_transpose_O` | Mutate src/allocations.py: transpose O weight matrix (O = (O_num / B_j[np.newaxis, :]).T) | `1` | `KILLED` | 5 |
| `M3_conflate_set_D_into_E` | Mutate src/allocations.py: mask_E drops (kk != jj), misclassifying 2-area Set D as 3-area Set E | `1` | `KILLED` | 4 |
| `M4_drop_symmetric_return` | Mutate src/allocations.py: drop O_sym[j, j] += returned_share (breaks symmetric budget conservation) | `1` | `KILLED` | 2 |
