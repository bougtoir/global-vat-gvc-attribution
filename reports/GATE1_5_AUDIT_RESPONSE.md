# Gate 1.5 Audit Response & Before/After Reconciliation

**Scope**: Single-year (2022) frozen OECD ICIO 2025 regular + TiVA 2025 v1.1 + OECD Global Revenue Statistics `5111 S13` audit remediation only. Gate 2 extensions, manuscript drafting, public mirror sync, and PR merge are explicitly NOT started.

## 1. Point-by-Point Audit Resolution Matrix

| Audit Item | Finding Addressed | Gate 1.5 Resolution & Evidence | Status |
|---|---|---|---|
| **1. 5-set exhaustive partition (`A/B/C/D/E`)** | Prior "third-country" (`i!=j & i!=k`) conflated 2-area domestic-supplier upstream (`D`: `i!=j, k=j`) with strict 3-area routing (`E`: `i!=j, i!=k, k!=j`). | Implemented `decompose_five_sets()` in `src/allocations.py` with hard mutual-exclusivity check (`A+B+C+D+E == 1`). Renamed `D+E` to **broad foreign upstream VA outside destination and direct supplier**; reported `D`, `E`, and `D+E` separately across all 3 denominators (`B_j`, foreign `C+D+E`, direct-imported-final `B+C+E`). | RESOLVED |
| **2. `ROW` separation** | `ROW` is a multi-economy residual aggregate and must not be conflated with individual countries. | Separated `all_areas`, `individual_economies_only_excl_ROW` (`i,k,j != ROW`), and `flows_involving_ROW_any_axis` in `outputs/FIVE_SET_WORLD_AND_ROW_SUMMARY.csv` and `outputs/VAT_POOL_FIVE_SET_DECOMPOSITION.csv`. | RESOLVED |
| **3. Observed VAT pool 5-set decomposition** | Need `D`, `E`, and `D+E` applied directly to observed OECD `5111` VAT receipts (baseline & symmetric). | Implemented `decompose_vat_pool_five_sets()` and exported `outputs/VAT_POOL_FIVE_SET_DECOMPOSITION.csv` for `lambda in {0.01, 0.05, 0.10, 1.00}` under both baseline and symmetric-participant scenarios. | RESOLVED |
| **4. `O-S` half-L1 vs upstream gross allocation** | Prevent confusing net reallocation half-L1 (`O-S`) with gross upstream flow `D+E`. | Explicitly separated net `O-S` half-L1 ($112.41B) from gross broad upstream `D+E` ($5,923.97B at `tau=100%`, or $26.16B in `lambda=5%` observed VAT pool). | RESOLVED |
| **5. WDI GDP denominator (`TWN` missing)** | Denominator is 79 WDI-observed countries, not 80. | Verified `n_countries_with_wdi_gdp = 79`, `countries_missing_wdi_gdp = ['TWN']`, share = `64.83%`. | RESOLVED |
| **6. OECD USD vs `%GDP x WDI` discrepancy** | Investigate large gaps (`PAK`, `BGD`, `AGO`, etc.) without silent replacement/exclusion. | Exported `outputs/VAT_IMPLIED_GDP_RECONCILIATION.csv` computing OECD-implied GDP `vat_usd / (pct_gdp/100)` vs WDI calendar-year GDP; preserved untouched OECD `5111` USD values. | RESOLVED |
| **7. SDMX strict validation & `UNIT_MULT=9` removal** | Silent fallback `UNIT_MULT=9` and unchecked SDMX dimensions/duplicates. | Added `validate_oecd_rev_sdmx()` checking `TIME_PERIOD=2022`, `MEASURE=TAX_REV`, `SECTOR=S13`, `STANDARD_REVENUE=T_5111`, `UNIT_MEASURE`, non-null integer `UNIT_MULT`, and zero duplicate `REF_AREA` (fail-closed). | RESOLVED |
| **8. Missing vs non-VAT classification & conditional donor pool** | Avoid claiming unknown missing countries as VAT countries; state statutory basis for 4 non-VAT jurisdictions and conditional nature of donor net changes. | Relabeled 10 unobserved countries to `MISSING_IN_OECD_5111`, documented statutory basis for `USA, MYS, BRN, HKG`, and labeled observed-pool net changes as strictly conditional on the 66-donor pool. | RESOLVED |
| **9. Source lock (`SOURCE_LOCK.json`) & timestamps** | Raw/manifest tampering must fail closed; separate `retrieved_utc` from `verified_utc`; fix `excluded_from_git_and_zip` flags. | Created `outputs/SOURCE_LOCK.json` and fail-closed `verify_source_lock()` (`--mode verify` default). Separated `retrieved_utc` and `verified_utc`. Aligned `excluded_from_git_and_zip=True` for all `data/raw/*` files and `False` only for tracked `data/gate0_reference/oecd_fdva_2022_browser_extract.csv`. | RESOLVED |
| **10. Numerical solver thresholds vs source imbalance** | Separate OECD table rounding imbalance from solver accuracy; clarify power-iteration diagnostic role. | Added fail-closed solver assertions in `scripts/run_gate1_2_mrio.py` and separated source ICIO rounding imbalance (`max_row=238.6M`, `1.87%`) from solver residual (`1.55e-15`). | RESOLVED |
| **11. Real source-code mutation audit** | Prior perturbation script only compared in-memory arrays; need actual source mutations detected by pytest. | Built `scripts/run_mutation_audit.py` mutating `src/allocations.py` across 4 semantic bugs and running `pytest` in a temporary sandbox: **4/4 mutants KILLED**. | RESOLVED |
| **12. Independent Parquet verification & audit projection** | Independently read `outputs/E_IKJ_HFCE_2022.parquet` and reconcile 5-set marginals. | Verified all 531,441 Parquet rows against in-memory `E` (`max_abs_diff = 7.451e-09` USD m) and exported `outputs/E_IKJ_AUDIT_PROJECTION_TOP100_SET_E.csv`. | RESOLVED |
| **13. 5-group sector split (`D/E/F` vs `G-T`)** | Services in 4-group included Utilities & Construction (`D/E/F`). | Added `outputs/SECTOR_DECOMPOSITION_5GROUP.csv` separating `Utilities_Construction` (`3.64%` of B) from `Services_G_to_T` (`69.02%` of B). | RESOLVED |
| **14. Zero-hardcode report generation** | Eliminate hardcoded empirical numbers in report builder. | Refactored `scripts/build_gate1_4_reports.py` to read 100% of metrics from `outputs/*`, verified via automated perturbation test (`scripts/run_hardcode_audit.py`). | RESOLVED |
| **15. ICIO 2026 LIC coverage & Literature depth** | Verify whether ICIO 2026 actually adds LICs; clarify bibliographic vs full-text reading depth. | Verified from `ReadMe_ICIO2026_small.xlsx` + `OGHIST.xlsx`: added countries `KEN` (LMIC), `MUS` (UMIC), `ZMB` (LMIC) -> **0 new LICs** (still `COD` only). Updated `GATE2_MINIMAL_PLAN.md` and `LITERATURE_AND_NOVELTY.md`. | RESOLVED |
| **16. Tariff on Label addendum** | Do not mix into Gate 1.5 quantitative accounting; hand off formally to Gate 2+. | Kept strictly out of Gate 1.5 numbers; documented as a formal Gate 2+ behavioral/tariff-comparison module in `reports/GATE2_MINIMAL_PLAN.md`. | RESOLVED |

## 2. Before/After & Denominator Comparison Table (HFCE 2022)

| Metric | Gate 1 Label | Gate 1.5 Exact Definition | Value (USD) | Share of Total `B` | Share of Foreign `C+D+E` | Share of Direct Imported Final `B+C+E` |
|---|---|---|---:|---:|---:|---:|
| **Set A** (`i=k=j`) | Pure domestic | Pure domestic (`i=k=j`) | $39,432.95B | 79.00% | — | — |
| **Set B** (`i=j!=k`) | Returning domestic | Returning domestic (`i=j!=k`) | $107.63B | 0.22% | — | 1.84% |
| **Set C** (`i=k!=j`) | Foreign direct | Foreign direct supplier (`i=k!=j`) | $4,451.66B | 8.92% | 42.90% | 76.01% |
| **Set D** (`i!=j, k=j`) | *(merged into third-country)* | **2-area foreign upstream via domestic direct supplier** | $4,626.95B | 9.27% | 44.59% | — |
| **Set E** (`i!=j!=k!=i`) | *(merged into third-country)* | **Strict 3-distinct-area upstream via foreign direct supplier** | $1,297.02B | 2.60% | 12.50% | 22.15% |
| **Set D+E** (`i!=j, i!=k`) | Third-country upstream | **Broad foreign upstream outside destination & direct supplier** | $5,923.97B | 11.87% | 57.10% | — |

### `ROW` Separation (All Areas vs 80 Individual Economies Only)

| Scope | Total Embodied VA | Foreign VA (`C+D+E`) | Set D (% of Foreign) | Set E (% of Foreign) | Set D+E (% of Foreign) |
|---|---:|---:|---:|---:|---:|
| **All 81 areas (incl. `ROW`)** | $49.916T | $10,375.63B | $4,626.95B (44.59%) | $1,297.02B (12.50%) | $5,923.97B (57.10%) |
| **80 individual economies only (`i,k,j != ROW`)** | $46.484T | $8,662.64B | $3,999.89B (46.17%) | $1,018.51B (11.76%) | $5,018.39B (57.93%) |
| **Flows involving `ROW` on any axis** | $3.432T | $1,712.99B | $627.07B (36.61%) | $278.51B (16.26%) | $905.58B (52.87%) |

## 3. Observed OECD `5111` VAT Pool 5-Set Redistribution (`lambda = 5%`, 66 Donors, `R = $3,435.11B`)

| Scenario | Cross-Border Gross (`C+D+E`) | Set C (Direct Supplier) | Set D (2-Area Upstream) | Set E (3-Area Upstream) | Set D+E (Broad Upstream) |
|---|---:|---:|---:|---:|---:|
| **Baseline (all 81 recipients)** | $44.02B | $17.86B (40.57%) | $20.48B (46.52%) | $5.68B (12.91%) | $26.16B (59.43%) |
| **Symmetric (66 participants only)** | $30.94B | $13.62B (44.03%) | $13.43B (43.41%) | $3.89B (12.57%) | $17.32B (55.97%) |

## 4. OECD `5111` USD vs `%GDP x WDI GDP` Implied-GDP Reconciliation (Top 3 Gaps)

| Area | OECD `5111` USD | OECD `5111` %GDP | OECD-Implied GDP | WDI 2022 GDP | OECD/WDI GDP Ratio | Rel. Diff (`USD` vs `%GDP*WDI`) |
|---|---:|---:|---:|---:|---:|---:|
| `PAK` | $16.92B | 3.60% | $470.41B | $374.89B | 1.255 | 20.31% |
| `BGD` | $15.11B | 2.90% | $520.35B | $460.13B | 1.131 | 11.57% |
| `AGO` | $2.30B | 1.65% | $139.17B | $128.23B | 1.085 | 7.86% |

The top gaps (`PAK`, `BGD`, `AGO`, etc.) are quantitatively documented via the observed ratio of OECD-implied GDP (`vat_usd / (pct_gdp / 100)`) to World Bank WDI calendar-year GDP (`outputs/VAT_IMPLIED_GDP_RECONCILIATION.csv`). Potential drivers such as fiscal-year vs. calendar-year alignment, exchange-rate conversion, or national-accounts vintage differences are recorded as *hypothesized causes* unless verified by country-specific official documentation. Untouched OECD `5111` USD receipts are preserved without substitution or exclusion.

## 5. Remaining Limitations Carried Forward to Gate 2

1. **LIC coverage**: OECD ICIO 2025 (and ICIO 2026) contains only **1 individual LIC (`COD`)**; evaluating LICs requires an additional MRIO database (e.g., Eora2 pending academic license verification).
2. **Observed VAT missingness**: 10 ICIO economies are absent from OECD `5111 S13 2022` (`ARE, BLR, CYP, IND, JOR, MMR, RUS, SAU, STP, TWN`); observed-pool net balances remain strictly conditional on the 66-donor pool.
3. **Static accounting scope**: No price pass-through, behavioral responses, or statutory VAT rate/exemption differentiation yet (deferred to Gate 2).
4. **Full-text literature verification**: Detailed full-text equation-by-equation comparison of `Li & Whalley (2017)` and `Michelena et al. (2026)` is scheduled at Gate 2 start.
