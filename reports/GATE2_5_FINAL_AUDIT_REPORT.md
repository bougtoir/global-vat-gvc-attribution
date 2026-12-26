# Gate 2.5 Final Targeted Remediation & Audit Report
## Beyond the Country of Consumption: Redistributing VAT Revenues Across Global Value Chains

- **Final Verdict**: **`GO FOR MANUSCRIPT CONSTRUCTION`** *(accounting paper only; legal/consumer `Tariff on Label` module remains strictly separate and design-only; no merge, public sync, manuscript submission, or consumer recruitment performed)*
- **Baseline Preservation**: Frozen Gate 1 / 1.5 (2022) headline results remain invariant (`max_diff = 0.00e+00` USD million).

---

## 1. Issue-by-Issue Before / After Remediation Table

| # | Gate 2.5 Finding | Before (Gate 2) | After (Gate 2.5) | Verification Evidence |
|---|---|---|---|---|
| 1 | Missing audit artifacts in package | `.parquet` excluded from ZIP; no CSV country panel; no 7-year HFCE tensors or 6-scenario tensors exported | Exported `GATE2_MULTIYEAR_COUNTRY_PANEL.{csv,parquet}`, `GATE2_TAX_BASE_COUNTRY_ALLOCATIONS.csv`, `outputs/audit_tensors/gate2_1_hfce_tensors_2016_2022.npz`, `outputs/audit_tensors/gate2_3_tax_scenarios_2022.npz`, `GATE2_INCOME_RECLASSIFICATIONS_2016_2022.csv`, `GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv` | Built Core + Audit ZIPs with SHA-256 manifests; standalone test run from extracted Core ZIP |
| 2 | Clean rebuild verification gap | Gate 2.5 changes not yet rebuilt in a fresh clone | Executed true clean `git clone` of exact Gate 2.5 commit with locked raw data, full stdout, dependency versions, exit codes, and byte-level SHA-256 verification | `reports/CLEAN_REBUILD_LOG.txt` |
| 3 | Non-deterministic runtime fields in summary JSON | `solve_seconds` inside `GATE2_1_SUMMARY.json` | Separated all wall-clock timing into `outputs/GATE2_1_RUNTIME_LOG.json`; `GATE2_1_SUMMARY.json` is 100% deterministic | `test_gate2_5_determinism_and_solver_diagnostics` PASS |
| 4 | Per-year solver diagnostics & independent solve | Only 2022 had independent GMRES check | All 7 years (2016–2022) fail-closed checked for 81-area / 50-sector concordance, zero-output integrity, `rho(A) < 1`, adjoint residual `< 1e-12`, forward diff `< 1e-6`, and independent GMRES `< 1e-3` | `outputs/GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv` (7/7 PASS) |
| 5 | `required_files` not enforced at production entry points | `verify_source_lock()` called without `required_files` | Enforced `GATE1_REQUIRED_LOCK_FILES` / `GATE2_REQUIRED_LOCK_FILES` across all Gate 1 & Gate 2 production runners | `scripts/gate1_1_provenance_and_gate0_check.py`, `scripts/run_gate*.py` |
| 6 | Full tensor vs. sector-component tensor API contract | `decompose_five_sets()` silently accepted negative or partial-sum tensors | Hardened `decompose_five_sets()` to reject negative entries (`allow_negative=False` default) and require `sum_ik E_ikj == B_j`; added explicit `decompose_five_sets_component()` for sector components | `src/allocations.py`, mutation M5 KILLED |
| 7 | Zero ties conflated with gainers/losers | `net > 0` vs `net < 0` only | Added `classify_donor_net_outcomes()` separating `gainers`, `losers`, and `ties` (`|net| <= 1e-9`) | `src/allocations.py`, mutation M6 KILLED |
| 8 | Descriptive outcomes asserted inside correctness tests | Empirical hypotheses mixed with accounting invariants | Separated into `tests/test_descriptive_hypotheses.py`; `tests/test_gate2_outputs.py` tests code/accounting correctness only | `pytest` 21/21 PASS |
| 9 | Year-specific VAT status (MYS 2016–2018 GST) | 2022 non-VAT tag applied before positive receipt check | Positive annual `OBS_VALUE > 0` checked first; all-observed donors = 66 in all 7 years (`MYS` 2016–2018; `AGO` 2019–2022), common intersection = 65 | `outputs/GATE2_VAT_STATUS_2016_2022.csv`, regression test PASS |
| 10 | Report numerical errors & stale strings | `>58%` (when min is `56.75%`), hardcoded `-$316.9M`, `>= 84.0%` (from `83.95%`), `65–66 Donors`, `ARG`/`JOR` endpoint-only arrows | All corrected and dynamically derived from CSV/JSON (`>50%`, exact `56.75%–63.95%`, `-$628.42M` to `-$49.41M`, `83.95%`, `66 in every year` / `65` common, interim shifts flagged for `ARG`/`JOR`); extended hardcode audit to Gate 2 EN & JA reports | `scripts/build_gate2_reports.py`, `scripts/run_hardcode_audit.py` (6-metric EN+JA perturbation PASS) |
| 11 | Erroneous Li & Whalley `w23167` citation & missing CFC 2026 | Cited unrelated `w23167` (Chousakos & Gorton 2017); CFC 2026 omitted; Michelena listed as inaccessible | Permanently removed `w23167`; verified **Li & Whalley (2012 NBER `w17919` / 2017 *CESifo Economic Studies* `10.1093/cesifo/ifw013`)**; downloaded & read **Michelena et al. (2026 RedNIE WP 404 & AAEP 4897)** PDFs; placed **CFC & South Centre (9 Sep 2026)** centrally as closest prior policy initiative | `outputs/GATE2_5_VERIFIED_PRIOR_ART_MATRIX.csv`, `outputs/GATE2_5_LITERATURE_SEARCH_LOG.json` |
| 12 | `Tariff on Label` policy & incentive over-claims | Pre-selected voluntary mode; firm profit inequality read like theorem; Tier C display unspecified | Marked voluntary/pilot vs. mandatory as open author decision; required `sector benchmark, product origin unverified` for Tier C; compared destination retention vs. neutral escrow/reserve; reframed profit inequality as design constraint; added UNCLOS/Svalbard/Antarctic boundary notes | `reports/TARIFF_ON_LABEL_DESIGN.md` |

---

## 2. Adversarial & Semantic Audit Summary

- **Accounting & Numerical Integrity**: 21/21 automated tests PASS; 6/6 real-code mutants KILLED (`outputs/MUTATION_AUDIT.json`); 6-metric EN+JA hardcode & cross-file consistency audit PASS (`outputs/HARDCODE_AUDIT.json`); 7/7 yearly GMRES independent checks `< 1e-3` USD million.
- **Semantic Guardrails Confirmed**:
  - Current nominal USD only; price vs. real-volume effects not separately identified.
  - Set A (`i=k=j`) does not exclude intermediate foreign routing; Set E means 3 distinct MRIO areas, not 3 border crossings.
  - Direct supplier `k` is not automatically customs origin or physical assembly location.
  - `S0–S5` are illustrative sensitivity scenarios, not estimated statutory effective VAT rates or formal mathematical bounds.
  - Only 1 individual LIC (`COD`) exists in ICIO 2025 and ICIO 2026; global LIC generalization remains **NO-GO**.
  - Primary paper evaluates hypothetical ex-post budget-balanced clearing of existing destination VAT receipts without changing statutory VAT liabilities or firm-level invoice-credit chains.
  - Zero claims of "first origin taxation", "first VAT revenue recycling", or "first destination-preserving collection"; explicit attribution to CFC & South Centre (9 Sep 2026).

---

## 3. Open Author Decisions (Required Before Manuscript Submission / Future Extensions)

1. **Journal Target Selection**: Confirm first-choice target from `reports/MANUSCRIPT_OUTLINE_AND_JOURNAL_TARGETS.md` (primary recommendation: *International Tax and Public Finance* or *Economic Systems Research*).
2. **Public Repository Sync & PR Merge**: Both [bougtoir/wip#943](https://github.com/bougtoir/wip/pull/943) and [bougtoir/wip#944](https://github.com/bougtoir/wip/pull/944) remain unmerged; no public mirror created.
3. **Separate Module `Tariff on Label`**: Voluntary/pilot vs. mandatory policy option and future IRB/pre-registration for `CONSUMER_STUDY_PROTOCOL_DRAFT.md` remain deferred to a separate paper/project.
