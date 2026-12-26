# Gate 1 & Gate 1.5 Reproducible Research Report
## Beyond the Country of Consumption: Redistributing VAT Revenues Across Global Value Chains

- **Frozen Data Edition**: OECD ICIO 2025 regular (reference year **2022**, 80 individual economies + `ROW` = 81 areas × 50 ISIC Rev.4 industries), OECD TiVA 2025 v1.1, OECD Global Revenue Statistics `T_5111 S13`, World Bank WDI & historical 2022 `OGHIST.xlsx`.
- **Gate 1.5 Verdict**: **GO (with explicit scope boundaries on LIC coverage, 66-donor conditional VAT pool, and static accounting bounds)**.

## 1. Five-Set Exhaustive Value-Added Decomposition of World HFCE (`B = $49.916T`)

Every dollar of embodied value added in household final consumption (`HFCE`, strict `v = VA/x`) is partitioned into five mutually exclusive, exhaustive sets (`A + B + C + D + E = 100.00%`):

- **Set A (`i = k = j`, same-area origin/direct-supplier/destination; does not exclude foreign intermediate routing along the path)**: **$39,432.95B** (79.00% of `B`).
- **Set B (`i = j != k`, returning domestic VA)**: **$107.63B** (0.22% of `B`).
- **Set C (`i = k != j`, foreign direct supplier)**: **$4,451.66B** (8.92% of `B` | **42.90%** of foreign VA).
- **Set D (`i != j, k = j`, 2-area foreign upstream via domestic direct supplier)**: **$4,626.95B** (9.27% of `B` | **44.59%** of foreign VA).
- **Set E (`i != j, i != k, k != j`, strict 3-distinct-area upstream via foreign direct supplier)**: **$1,297.02B** (2.60% of `B` | **12.50%** of foreign VA | **22.15%** of directly imported final goods `B+C+E`).
- **Set D+E (broad foreign upstream outside destination & direct supplier)**: **$5,923.97B** (11.87% of `B` | **57.10%** of foreign VA).
- **`ROW`-excluded robustness (80 individual economies only, `i, k, j != ROW`)**: `D = 46.17%`, `E = 11.76%`, `D+E = 57.93%` of foreign VA (`outputs/FIVE_SET_WORLD_AND_ROW_SUMMARY.csv`).

## 2. Three-Way Allocation Rules (`D` vs `S` vs `O`, Uniform `tau = 10%` Benchmark)

- **`O - D` net reallocation (half-L1)**: **$193.89B**.
- **`O - S` net reallocation (half-L1)**: **$112.41B** (distinct from gross upstream flow `D+E`), with **18 sign reversals** between `S - D` and `O - D`.
- Top `O - S` net beneficiaries: `ROW` (+19.49B), `SAU` (+15.43B), `RUS` (+14.07B), `NOR` (+12.52B), `AUS` (+8.89B).

### Historical 2022 World Bank Income Group Summary (`tau = 10%`)

| Income Group (2022) | Areas | `O - D` Net | Gainers (`O > D`) | `O - S` Net | Observed VAT Donors |
|---|---:|---:|---:|---:|---:|
| `LMIC` | 19 | -15.48B | 6/19 | -24.38B | 15 |
| `HIC` | 44 | -32.29B | 24/44 | -6.76B | 37 |
| `UMIC` | 16 | +86.89B | 11/16 | +11.84B | 13 |
| `LIC` | 1 | -1.21B | 0/1 | -0.20B | 1 |
| `RESIDUAL_REGION` | 1 | -37.92B | 0/1 | +19.49B | 0 |

*Note*: OECD ICIO 2025 includes only **1 LIC (`COD`)**, and our inspection of `ReadMe_ICIO2026_small.xlsx` + `OGHIST.xlsx` confirms that ICIO 2026 adds `KEN` (LMIC), `MUS` (UMIC), and `ZMB` (LMIC) — **0 additional LICs**. Low-income countries do not automatically gain under origin-based VAT allocation, and no global LIC generalization is claimed.

## 3. Five-Group Sector Decomposition (Separating Utilities & Construction `D/E/F` from Services `G-T`)

| Broad Sector (5-Group) | Share of World HFCE VA | Set C (% Foreign) | Set D (% Foreign) | Set E (% Foreign) | Broad Upstream `D+E` (% Foreign) |
|---|---:|---:|---:|---:|---:|
| `Resources` | 11.21% | 24.67% | 60.65% | 14.68% | 75.33% |
| `Materials` | 5.07% | 36.36% | 49.31% | 14.33% | 63.64% |
| `Manufacturing` | 11.07% | 61.40% | 28.75% | 9.85% | 38.60% |
| `Utilities_Construction` | 3.64% | 41.61% | 45.13% | 13.26% | 58.39% |
| `Services_G_to_T` | 69.02% | 44.30% | 43.46% | 12.24% | 55.70% |

*(Legacy 4-group table with `Services_incl_DEF` explicitly labeled is retained in `outputs/SECTOR_DECOMPOSITION.csv`.)*

## 4. Observed OECD `5111 S13` VAT Pool (`R = $3,435.11B`, 66 Observed Donors)

- **Coverage**: **66** observed positive VAT donors covering **64.83%** of 79 WDI-observed countries' GDP (`TWN` missing from WDI) and **54.12%** of world HFCE `B`. **10** economies are `MISSING_IN_OECD_5111` (never zero-imputed); **4** are confirmed non-VAT (`BRN, HKG, MYS, USA`).
- **Conditional nature**: Observed-pool net balances are strictly conditional on the 66-donor pool, not full-world fiscal balances.
- **At `lambda = 5%` (baseline, all 81 recipients)**: Cross-border gross = **$44.02B**, of which **`D+E = $26.16B` (59.43%)** — decomposed into **`D = $20.48B` (46.52%)** and **`E = $5.68B` (12.91%)**; non-donor inflow = **$13.09B**.
- **At `lambda = 5%` (symmetric, 66 participants only)**: Cross-border gross = **$30.94B**, of which **`D+E = $17.32B` (55.97%)** (`D = $13.43B`, `E = $3.89B`).

## 5. Verification & Integrity Summary

- **Gate 0 81-cell SDMX XML**: `PASS_EXACT_81_OF_81` (81/81, max diff = `0`).
- **Official TiVA 2025 v1.1 (6,561 cells)**: `(VA+TLS_interm)/x` world diff = `0.000031%`, Pearson `r = 0.99999951`.
- **Parquet independent check (`E_IKJ_HFCE_2022.parquet`)**: 531,441 rows, `max_abs_diff = 7.451e-09` USD million.
- **Source lock (`outputs/SOURCE_LOCK.json`)**: 15 files locked & verified fail-closed.
- **Real-code mutation audit**: 4/4 mutants KILLED by `pytest`.
