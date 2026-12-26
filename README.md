# Beyond the Country of Consumption: Redistributing VAT Revenues Across Global Value Chains

Reproducible quantitative MRIO accounting and ex-post sovereign VAT clearing audit package (Gate 1, Gate 1.5, Gate 2, and Gate 2.5).

> **Scope & Separation Notice**: The primary quantitative accounting pipeline (`src/`, `scripts/`, `outputs/`) evaluates hypothetical ex-post budget-balanced clearing of existing destination-collected VAT receipts without altering statutory VAT liabilities or firm-facing invoice-credit chains. Separate design-only policy/behavioral modules (`reports/TARIFF_ON_LABEL_DESIGN.md`, `reports/CONSUMER_STUDY_PROTOCOL_DRAFT.md`) do not enter any numerical estimate.

## 1. Environment Setup

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

## 2. Raw Data & Fail-Closed Source Locks

Third-party raw datasets (`data/raw/`) are excluded from Git and distribution ZIPs due to license/size constraints, and are verified fail-closed via:
- `outputs/SOURCE_LOCK.json` (Gate 1 / 1.5 2022 baseline, 15 required files)
- `outputs/GATE2_SOURCE_LOCK.json` (Gate 2 / 2.5 2016–2022 multi-year panel, 15 required files)

To acquire public raw datasets from official OECD / World Bank / Eurostat endpoints and verify locks:
```bash
.venv/bin/python scripts/acquire_gate2_multiyear_raw.py
.venv/bin/python scripts/gate1_1_provenance_and_gate0_check.py --mode verify
```

## 3. Full Reproducible Pipeline Execution

```bash
# Gate 1 / 1.5 (Frozen 2022 baseline)
.venv/bin/python scripts/run_gate1_2_mrio.py
.venv/bin/python scripts/run_gate1_3_allocations.py
.venv/bin/python scripts/build_gate1_4_reports.py

# Gate 2 / 2.5 (2016-2022 multi-year, ICIO 2026 / missing VAT audit, illustrative tax-base scenarios, verified prior art)
.venv/bin/python scripts/run_gate2_1_multiyear.py
.venv/bin/python scripts/run_gate2_2_coverage_and_missing_vat.py
.venv/bin/python scripts/run_gate2_3_taxbase_and_prior_art.py
.venv/bin/python scripts/build_gate2_reports.py
```

## 4. Verification, Audits & Standalone Test Execution

All accounting, schema, determinism, citation-integrity, and cross-report roundtrip checks can be run directly from the repository root (or from an extracted Core ZIP):

```bash
.venv/bin/pytest -q tests/
.venv/bin/python scripts/run_mutation_audit.py
.venv/bin/python scripts/run_hardcode_audit.py
```

- `tests/test_mrio_and_allocations.py` & `tests/test_gate2_outputs.py`: pure code, accounting, solver-diagnostic, and citation-integrity correctness tests.
- `tests/test_descriptive_hypotheses.py`: empirical/descriptive findings separated from correctness invariants.
- `scripts/run_mutation_audit.py`: 6 real-code mutants (O/S swap, O transpose, D/E conflation, symmetric-return drop, negative-E guard drop, zero-tie misclassification).
- `scripts/run_hardcode_audit.py`: static literal scan + cross-file consistency + 6-metric simultaneous perturbation of Gate 1.5 and Gate 2 EN/JA report builders.

## 5. Distribution Packages (Gate 2.5)

- **Core Package (`GLOBAL_VAT_GATE2_5_CORE.zip`)**: All source code, tests, scripts, reports, figures, CSV/JSON/Parquet outputs, and manifests (excludes third-party `data/raw/` and heavy binary `.npz` tensors). Supports standalone `pytest` verification directly after extraction.
- **Audit Tensors Package (`GLOBAL_VAT_GATE2_5_AUDIT_TENSORS.zip`)**: Deterministic compressed NumPy archives (`outputs/audit_tensors/gate2_1_hfce_tensors_2016_2022.npz` and `outputs/audit_tensors/gate2_3_tax_scenarios_2022.npz`) containing all 7-year HFCE \(E_{ikj}\), \(B_j\), \(O/S\) weight matrices, donor arrays, and 6-scenario 2022 tensors for independent numerical audit.
