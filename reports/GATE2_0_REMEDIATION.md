# Gate 2.0 Mandatory Pre-Solve Remediation Report

- **Starting Gate 1.5 Commit**: `36f1aadfbaca504d58cc51d3902862eaefae76de` (branch `devin/1797344477-global-vat-gate1`, PR [#943](https://github.com/bougtoir/wip/pull/943))
- **Dedicated Gate 2 Branch**: `devin/1797349101-global-vat-gate2`
- **Headline Estimate Invariance Verdict**: **ZERO substantive or numerical change to any frozen Gate 1.5 headline estimate.** All 2022 HFCE 5-set totals (`B = $49.916T`, `A = $39,432.95B`, `B_ret = $107.63B`, `C = $4,451.66B`, `D = $4,626.95B`, `E = $1,297.02B`, `D+E = $5,923.97B`, `57.10%` of foreign VA) and 66-donor observed VAT clearing totals (`R = $3,435.1B`, `lambda=5%` baseline cross-border `$44.02B`, `D+E = $26.16B [59.43%]`; symmetric `$30.94B`, `D+E = $17.32B [55.97%]`) are bit-for-bit invariant. Gate 2 full runs are authorized to proceed.

---

## 2.0.1 Archive, Clean-Clone, and Commit Reconciliation

### Exact 16-File Comparison: `reports/CLEAN_REBUILD_LOG.txt` vs `GLOBAL_VAT_GATE1_5_PACKAGE.zip`
- **15 / 16 files**: Byte-identical SHA-256 match between `CLEAN_REBUILD_LOG.txt` (generated at commit `4e0288bad879d28a82041594c467f9f3d808a583`) and `GLOBAL_VAT_GATE1_5_PACKAGE.zip` (rebuilt at commit `e0141f0bd6878753616f09319538bdf594c63a0c`).
- **1 / 16 file (`outputs/GATE1_3_SUMMARY.json`)**:
  - `CLEAN_REBUILD_LOG.txt` SHA-256: `24fea4ce9636...` (at `4e0288bad`)
  - `GLOBAL_VAT_GATE1_5_PACKAGE.zip` SHA-256: `158f0eab240d...` (at `e0141f0bd` / `36f1aadfb`)
- **Structural & Numerical Diff Diagnosis**:
  - Exactly **1 key added**: `parquet_independent_verification.max_abs_cell_diff_usd_m: <MISSING> -> 0.0`.
  - **0 keys removed; 0 existing numerical values changed.**
  - **Root cause**: Commit `e0141f0bd` strengthened `verify_against_parquet()` to verify every `(i, k, j)` cell of the `81^3` tensor and added `max_abs_cell_diff_usd_m` to `GATE1_3_SUMMARY.json`, regenerating `GATE1_3_SUMMARY.json` and the ZIP without re-running `CLEAN_REBUILD_LOG.txt`.
- **Private Branch vs. Public-Main Reproducibility**: Current clean-clone checks verify **private-branch reproducibility** (`bougtoir/wip`, branch `devin/1797349101-global-vat-gate2`) with locally persisted `data/raw/` verified via `SOURCE_LOCK.json`. Public-main reproducibility is deferred until author-approved merge and public synchronization.

---

## 2.0.2 Complete VAT 5-Set Decomposition Across `lambda in {0, 0.01, 0.05, 0.10, 1.00}`

- Expanded `outputs/VAT_POOL_FIVE_SET_DECOMPOSITION.csv` to all 5 required `lambda` values (`0.00`, `0.01`, `0.05`, `0.10`, `1.00`) for both `baseline_all_recipients` and `symmetric_participants_only` (10 rows total).
- Added explicit output `returned_to_donor_from_nonparticipants_usd_m`, `cleared_pool_lam_R_usd_m`, `A_same_area_usd_m`, and `B_returning_domestic_usd_m`.
- Automatically verified at runtime and in `pytest`:
  1. Exact pool conservation: `A + B + C + D + E + returned_to_donor == lambda * sum(R_donors)`.
  2. Exact zero boundary at `lambda = 0.00`.
  3. Exact linearity in `lambda`: `val(lambda) == lambda * val(1.00)` across `{0.01, 0.05, 0.10}`.
  4. Exact identity `symmetric_cross_border + returned_to_donor == baseline_cross_border`.
  5. Explicit separation of recipient `i` participation vs. intermediary `k` participation (`E_three_area_via_participant_k_usd_m` vs. `E_three_area_via_nonparticipant_k_usd_m`).

---

## 2.0.3 Fail-Closed Input & SDMX Validation Hardening

- **`scripts/gate1_1_provenance_and_gate0_check.py::validate_oecd_rev_sdmx()`**:
  - Configurable `expected_year` / `allowed_years` (ready for 2016–2022 multi-year runs).
  - Pre-conversion exact-integer checks on `TIME_PERIOD` and `UNIT_MULT` rejecting fractional values (`2022.5`, `9.5`), strings, NaN, and Inf.
  - Non-empty string checks on all identifier dimensions (`REF_AREA`, `MEASURE`, `SECTOR`, `STANDARD_REVENUE`, `UNIT_MEASURE`, `FREQ`), `FREQ == 'A'`, duplicate `(REF_AREA, TIME_PERIOD)` rejection, and `UNIT_MULT` domain checks (`USD -> {9}`, `PT_B1GQ -> {0}`).
  - Finite nonnegative `OBS_VALUE` enforcement: `NaN` is rejected unless accompanied by an explicit official OECD SDMX missing/not-applicable `OBS_STATUS` flag (`{A, L, M, O, Q, Z}`; e.g., non-ICIO regional aggregates `F`, `SO` with `OBS_STATUS='A'`).
- **`src/allocations.py`**:
  - Replaced critical `assert` statements with explicit `ValueError` / `RuntimeError` exceptions (immune to `python -O`).
  - Enforced finite nonnegative inputs, strictly positive denominators `B_j`, exact shapes, `donor_mask.dtype == bool`, `0 <= lambda <= 1`, column-stochastic weight matrices, and `sum_ik E_ikj == B_j` marginal consistency across all direct API functions.

---

## 2.0.4 Source Lock & Provenance Hardening

- `verify_source_lock()` now validates: `lock_schema` version, unique safe relative paths (rejecting `..`, absolute paths, backslashes, duplicates), 64-character lowercase hex SHA-256 format, nonnegative integer byte sizes, and optional `required_files` set.
- Invoked fail-closed at the start of every production entry point (`gate1_1_provenance_and_gate0_check.py`, `run_gate1_2_mrio.py`, `run_gate1_3_allocations.py`).
- Preserves original `retrieved_utc` separately from `verified_utc`; never overwrites expected hashes in default `--mode verify`.

---

## 2.0.5 OECD USD vs `%GDP x WDI` Discrepancy Language Correction

- Removed the categorical claim that all top gaps (`PAK`, `BGD`, `AGO`, etc.) are "explained by" fiscal-year/FX differences.
- Separated **observed quantitative facts** (ratio of OECD-implied GDP `vat_usd / (pct_gdp/100)` to WDI calendar-year GDP in `outputs/VAT_IMPLIED_GDP_RECONCILIATION.csv`) from **hypothesized causes** (fiscal-year alignment, exchange-rate conversion, national-accounts vintage). Untouched OECD `5111` USD receipts remain primary.

---

## 2.0.6 README & Terminology Precision

- Fixed broken `reports/LITERATURE_AND_NOVELTY.md` reference in `README.md` to actual deliverables (`reports/SEARCH_LOG.md`, `reports/VERIFIED_SOURCES.md`).
- Added explicit **Section 4 (Terminology & Accounting Precision)** in `README.md` and updated reports to clarify:
  - **Rule D / S / O** vs **Set A / B / C / D / E** naming;
  - **Set A (`i=k=j`)** means same-area VA origin, direct supplier, and destination, *not* absence of foreign intermediate routing along the path;
  - **Direct supplier `k`** is the MRIO final-demand supplying economy (including services), not generally customs country of origin, assembly site, or finished-goods exporter;
  - **Set E (`three distinct areas`)** is not a count of border crossings;
  - **`ROW`** is an aggregate of non-individualized economies, not a country;
  - **`B+C+E`** is value added embodied in imported final supply (including services), not gross customs imports.

---

## 2.0.7 Expanded Hardcode & Consistency Audit

- Removed remaining hardcoded donor/area counts in `scripts/build_gate1_4_reports.py`.
- Extended `scripts/run_hardcode_audit.py` to:
  1. Verify static absence of hardcoded empirical strings;
  2. Verify cross-file JSON/CSV consistency (`B_j`, donor counts, 5-lambda grid);
  3. Perturb **3 independent metrics** (`D+E`, `n_observed_positive_donors`, `VAT Set D at lambda=5%`) in a sandbox and verify propagation into `GATE1_REPORT.md`;
  4. Verify that inconsistent perturbed outputs are rejected by the consistency checker.
- All audits PASS (`pytest` 12/12 PASS, mutation audit 4/4 KILLED, hardcode & consistency audit PASS).
