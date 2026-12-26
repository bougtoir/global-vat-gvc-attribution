# Gate 2 / Gate 2.5 Reproducible Multi-Year, Coverage, Tax-Base Sensitivity & Policy Design Report
## Beyond the Country of Consumption: Redistributing VAT Revenues Across Global Value Chains

- **Pre-Registered Protocol**: `reports/GATE2_PROTOCOL.md` (committed prior to inspecting any 2016–2021 outputs).
- **Gate 2.0 Remediation**: `reports/GATE2_0_REMEDIATION.md` (frozen 2022 headline invariance error = `0.00e+00` USD million).
- **Per-Year Fail-Closed Solver Diagnostics (`outputs/GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv`)**: All 7 years verified for 81-area / 50-sector concordance, zero-output integrity, `rho(A) < 1`, adjoint residual `< 1e-12`, forward check `<= 2.79e-09`, and independent GMRES check `<= 4.51e-08` USD million.
- **Nominal Unit & Interpretive Discipline**: All monetary values are in **current nominal USD** (price vs. real-volume effects are **not** separately identified). Set A (`i=k=j`) does **not** exclude intermediate foreign routing along the supply chain; direct supplier `k` is **not** automatically physical assembly or customs country of origin.
- **No Fabricated Inference**: Deterministic accounting population (81 MRIO areas); sensitivity is reported via transparent scenarios, never invented i.i.d. cross-country p-values.

---

## 1. Gate 2.1: Multi-Year (2016–2022) Global MRIO 5-Set Decomposition & Stability

### 1.1 Yearly World HFCE 5-Set & Redistribution Summary (OECD ICIO 2025 Regular, Strict `VA/x`)

| Year | World HFCE `B` | Foreign (`C+D+E`) | Set D (% For) | Set E (% For) | **Broad `D+E` (% For)** | Set E (% Dir. Imp. `B+C+E`) | `D+E` Excl. ROW | Half-L1(`O-D`, 10%) | Half-L1(`O-S`, 10%) | Sign Rev. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2016 | $38.619T | 18.33% | 42.10% | 11.48% | **53.57%** | 19.46% | 54.58% | $118.47B | $50.83B | 20 |
| 2017 | $40.877T | 18.92% | 42.56% | 11.83% | **54.40%** | 20.21% | 55.30% | $126.92B | $59.42B | 24 |
| 2018 | $42.947T | 19.36% | 43.23% | 12.13% | **55.36%** | 20.97% | 56.21% | $134.68B | $70.83B | 18 |
| 2019 | $43.436T | 18.67% | 43.58% | 11.94% | **55.52%** | 20.76% | 56.01% | $127.64B | $66.14B | 16 |
| 2020 | $42.313T | 18.30% | 41.86% | 11.75% | **53.60%** | 19.84% | 54.81% | $128.17B | $49.24B | 13 |
| 2021 | $48.195T | 19.94% | 41.79% | 12.40% | **54.19%** | 20.93% | 56.29% | $183.01B | $77.57B | 16 |
| 2022 | $49.916T | 20.79% | 44.59% | 12.50% | **57.10%** | 22.15% | 57.93% | $193.89B | $112.41B | 18 |

- **Pre-Pandemic (2016–2019 Mean) vs. 2020–2022 Mean**:
  - Broad foreign upstream share (`D+E / Foreign VA`): **54.71%** (2016–2019) vs. **54.96%** (2020–2022), spanning **53.57% – 57.10%** across all 7 years — confirming that >50% upstream invisibility is a persistent structural feature of global value chains, not a 2022-only anomaly.
  - Nominal redistribution scale (`Half-L1(O-D)` at `tau=10%`): **$126.93B** (2016–2019 mean) vs. **$168.36B** (2020–2022 mean; 2021–2022 elevated in current nominal USD; price and quantity components are not separately identified).
- **Cross-Year Rank & Sign Stability (2016–2022 vs. 2022)**:
  - Minimum Spearman rank correlation of `O - D` across all 7 years: **`rho >= 0.7389`**; of `O - S`: **`rho >= 0.8268`**; minimum sign agreement of `O - D` vs. 2022: **`83.95%`** (in 2020, approximately 84% of all 81 areas).
- **Fixed 2022 vs. Contemporaneous WB Income Groups (`outputs/GATE2_INCOME_RECLASSIFICATIONS_2016_2022.csv`)**:
  - **6** economies experienced at least one WB income-group reclassification during 2016–2022, of which **2 (`ARG`, `JOR`) returned to their 2016 group by 2022** (interim shifts only): `ARG` (UMIC->HIC->UMIC->UMIC->UMIC->UMIC->UMIC [interim shift only; 2016==2022]); `HRV` (UMIC->HIC->HIC->HIC->HIC->HIC->HIC); `IDN` (LMIC->LMIC->LMIC->UMIC->LMIC->LMIC->UMIC); `JOR` (LMIC->UMIC->UMIC->UMIC->UMIC->UMIC->LMIC [interim shift only; 2016==2022]); `ROU` (UMIC->UMIC->UMIC->HIC->UMIC->HIC->HIC); `SEN` (LIC->LIC->LMIC->LMIC->LMIC->LMIC->LMIC).
  - In 2016, UMIC net `O - D` (`tau=10%`) is **$51.86B** (fixed 2022) vs. **$49.63B** (contemporaneous). Year-by-year income-group tables are in `outputs/GATE2_MULTIYEAR_INCOME_GROUPS.csv`.

### 1.2 Final-Demand & Valuation Sensitivity (2022 Across All 5 Pre-Registered Bases)

| Basis | World `B` | Foreign (`C+D+E`) | Set D (% For) | Set E (% For) | **Broad `D+E` (% For)** |
|---|---:|---:|---:|---:|---:|
| `HFCE_strict_VA` | $49.916T | 20.79% | 44.59% | 12.50% | **57.10%** |
| `HFCE_plus_NPISH_strict_VA` | $51.091T | 20.49% | 45.04% | 12.40% | **57.44%** |
| `HFCE_plus_NPISH_plus_DPABR_strict_VA` | $51.920T | 21.73% | 41.80% | 12.59% | **54.40%** |
| `ALL_FD_strict_VA` | $93.808T | 20.90% | 47.88% | 11.88% | **59.76%** |
| `HFCE_VA_plus_TLS` | $51.015T | 20.99% | 44.46% | 12.50% | **56.96%** |

*(Note: `DPABR` denotes Direct Purchases Abroad by Residents in OECD ICIO final demand — a signed adjustment reconciling domestic territory consumption with resident consumption. `HFCE_VA_plus_TLS` uses `(VA + TLS_interm)/x` matching OECD TiVA 2025 v1.1 intermediate product taxes, which is distinct from final-product taxes and is NOT equivalent to purchasers' prices.)*

### 1.3 Multi-Year Observed OECD `5111 S13` VAT Clearing (`lambda = 5%`, Common Balanced 65 Donors vs. All-Observed 66 in every year)

- **Observed Donor Composition**: All-observed positive OECD `5111` donors total **66 in every year**, with a **65-economy** common intersection across all 7 years. Composition changes reflect verified policy changes (2016: +MYS; 2017: +MYS; 2018: +MYS; 2019: +AGO; 2020: +AGO; 2021: +AGO; 2022: +AGO: Malaysia had GST in 2016–2018 before repealing it in Sept 2018; Angola introduced VAT in Oct 2019).

| Year | Donors (Common / All) | Common Pool `R` | Common Base Cross-Border | **Common Base `D+E` (%)** | Common Sym Cross-Border (`D+E` %) | All-Obs Base Cross-Border (Sym `D+E` %) |
|---|---:|---:|---:|---:|---:|---:|
| 2016 | 65 / 66 | $2,706.73B | $28.36B | **$16.07B (56.67%)** | $20.13B (53.66%) | $28.52B (53.77% sym `D+E`) |
| 2017 | 65 / 66 | $3,092.39B | $32.30B | **$18.71B (57.94%)** | $22.70B (54.61%) | $32.47B (54.72% sym `D+E`) |
| 2018 | 65 / 66 | $3,303.23B | $35.58B | **$20.90B (58.75%)** | $24.83B (55.14%) | $35.66B (55.25% sym `D+E`) |
| 2019 | 65 / 66 | $3,213.26B | $34.58B | **$20.08B (58.05%)** | $24.30B (54.50%) | $34.59B (54.63% sym `D+E`) |
| 2020 | 65 / 66 | $3,065.04B | $32.25B | **$18.35B (56.90%)** | $23.51B (53.93%) | $32.26B (54.00% sym `D+E`) |
| 2021 | 65 / 66 | $3,598.45B | $40.64B | **$23.66B (58.22%)** | $29.43B (55.08%) | $40.65B (55.18% sym `D+E`) |
| 2022 | 65 / 66 | $3,432.81B | $44.00B | **$26.15B (59.43%)** | $30.83B (55.85%) | $44.02B (55.97% sym `D+E`) |

*(Full 5-lambda grid `lambda in {0.00, 0.01, 0.05, 0.10, 1.00}` for both panels and both scenarios is in `outputs/GATE2_MULTIYEAR_VAT_CLEARING.csv`; yearly country VAT statuses without zero-imputation are in `outputs/GATE2_VAT_STATUS_2016_2022.csv`.)*

---

## 2. Gate 2.2: ICIO 2026 Crosswalk, Alternative MRIO Feasibility & Missing 10-Economy VAT Audit

1. **ICIO 2025 vs. ICIO 2026 Structural Audit (`outputs/GATE2_ICIO2025_VS_2026_CROSSWALK.csv`)**:
   - ICIO 2025: **80** individual economies + 1 `ROW` (**1 LIC: `COD`**).
   - ICIO 2026 (structural crosswalk only from persisted official `ReadMe_ICIO2026_small.xlsx`; numerical overlap could not run because CSV ZIP endpoints returned HTTP 403): **83** individual economies + **13** regional residual aggregates (**never labeled as individual countries**).
   - The 3 newly added individual economies are **`KEN` (LMIC), `MUS` (UMIC), and `ZMB` (LMIC)**. **Individual LIC count remains unchanged at 1 (`COD` only).**
2. **Alternative MRIO Feasibility (`outputs/GATE2_ALTERNATIVE_MRIO_FEASIBILITY.csv`)**:
   - Open public MRIOs (FIGARO, EXIOBASE 3, ADB-MRIO) contain **0 Sub-Saharan African LICs**; Eora26/Eora2 requires a separate license not provisioned on this VM; UN Comtrade alone is **prohibited** as an MRIO/VA substitute.
   - **Verdict**: **`NO_GO_FOR_GLOBAL_LIC_CLAIMS (narrow scope preserved: LIC=COD only in ICIO 2025 & 2026; Eora2 requires separate license).`** (do not generalize to developing/low-income economies globally).
3. **Missing 10-Economy VAT Audit (`outputs/GATE2_MISSING_VAT_AUDIT_10_ECONOMIES.csv` & `GATE2_EXPANDED_VAT_SENSITIVITY.csv`)**:
   - **1 economy verified via official equivalent source**: **Cyprus (`CYP`)** via Eurostat ESA 2010 `gov_10a_taxag` (`S13`, `D211`) + Eurostat `ert_bil_eur_a` EUR/USD FX = **$2,849.10M** (2022).
   - **9 economies remain unverified (`IND, RUS, SAU, ARE, TWN, BLR, JOR, MMR, STP`)**: IMF GFS SDMX API returned HTTP 403; never synthetically imputed.
   - **Strictly Separate Expanded Sensitivity (`lambda = 5%`, baseline)**: Primary 66-donor OECD pool cross-border = **$44.02B** (`D+E = 59.43%`) vs. Expanded 67-donor (OECD + Eurostat `CYP`) = **$44.09B** (`D+E = 59.41%`).

---

## 3. Gate 2.3: Illustrative Tax-Base Sensitivity Scenarios & Primary-Source-Verified Prior-Art Audit

- **Institutional Baseline**: Existing destination VAT collection and firm-level invoice-credit chains remain **unchanged**; fraction `lambda` of observed receipts `R_j` is cleared ex-post on identical budget-balanced pools.
- **Basic vs. Purchasers' Price Audit (2022 HFCE)**: World HFCE basic-price total = **$51.015T**; HFCE Taxes Less Subsidies on Products (`TLS`) = **$3.107T** (**6.09%** of basic).
- **Illustrative Taxability Sensitivity Scenarios** (NOT estimated statutory effective VAT rates and NOT mathematically guaranteed formal bounds; country-specific statutory rates/exemptions remain unimplemented):

| Scenario | World Base `B` | Foreign % | VAT `lam=5%` Base CB | **Base `D+E` %** | Sym `D+E` % | Donor Net Losers | LMIC Donor Net (All-LMIC Gross Inflow) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `S0_baseline_HFCE_basic` | $49.916T | 20.79% | $44.02B | **59.43%** | 55.97% | 52/66 (ties=0) | -344.83M (inflow +2445.0M) |
| `S1_exempt_excluded_bound` | $32.693T | 27.74% | $57.59B | **56.76%** | 52.98% | 48/66 (ties=0) | -49.41M (inflow +3255.9M) |
| `S2_reduced_and_partial_exempt` | $31.370T | 26.47% | $54.50B | **56.75%** | 52.91% | 52/66 (ties=0) | -244.59M (inflow +3036.4M) |
| `S3_VA_plus_TLS_benchmark` | $51.015T | 20.99% | $44.09B | **59.24%** | 55.85% | 52/66 (ties=0) | -360.68M (inflow +2449.5M) |
| `S4_HFCE_NPISH_GGFC` | $67.205T | 17.73% | $36.15B | **63.95%** | 60.75% | 53/66 (ties=0) | -479.87M (inflow +1963.3M) |
| `S5_full_final_demand` | $93.808T | 20.90% | $43.00B | **61.63%** | 58.88% | 54/66 (ties=0) | -628.42M (inflow +2176.7M) |

- **Sensitivity Range Across All 6 Scenarios (`lambda=5%`, baseline)**: Cross-border clearing spans **$36.15B – $57.59B**, and broad upstream share `D+E` spans **56.75% – 63.95%** (exceeding 50% in every scenario; minimum **56.75%** in `S2_reduced_and_partial_exempt`).
- **Net Losers & Low-Income Groups (Explicit Disclosure)**: **48–54** of 66 observed donors are net losers under baseline `O` vs `D` (top 5 in `S0`: `DEU` (-2210.6M, -0.72% of VAT), `JPN` (-1756.4M, -0.80% of VAT), `GBR` (-1720.2M, -0.77% of VAT), `FRA` (-1684.9M, -0.80% of VAT), `ITA` (-935.8M, -0.64% of VAT)), and LMIC observed donors in aggregate are net losers across all 6 scenarios (**-628.42M** to **-49.41M**; gross inflows to all 19 LMICs are positive while conditional net balances of participating LMIC donors are negative, and non-participating LMICs' net balances are unknown/`NaN`). Full 81-area × 6-scenario country allocations (baseline and symmetric) are exported in `outputs/GATE2_TAX_BASE_COUNTRY_ALLOCATIONS.csv`. Only 1 individual LIC (`COD`) exists in ICIO 2025. No welfare, poverty, pass-through, trade-incentive, or WTO/treaty compliance claims are made.
- **Primary-Source-Verified Prior-Art Audit (`outputs/GATE2_5_VERIFIED_PRIOR_ART_MATRIX.csv` & `outputs/GATE2_5_LITERATURE_SEARCH_LOG.json`)**: All **14** core references were directly verified against primary publishers/repositories (Crossref, OpenAlex, NBER, RePEc, CFC). The erroneous Gate 2 citation `w23167` (Chousakos & Gorton 2017, unrelated) was permanently retracted and replaced with verified **Li & Whalley (2012 NBER `w17919` / 2017 *CESifo Economic Studies* 63(1), 24–44, DOI `10.1093/cesifo/ifw013`)**; **Michelena, Elosegui & Herrera-Gómez (2026 RedNIE WP 404 / AAEP 4897 / Research Square `10.21203/rs.3.rs-10921806/v1`)** was verified from the full working paper PDF; and **CFC & South Centre (9 Sep 2026)** is placed front-and-center as the closest prior policy initiative. We make zero claims of "first origin taxation", "first VAT revenue recycling", or "first destination-preserving concept".

---

## 4. Gate 2.L: Separate Design-Only Modules (Tariff on Label & Consumer Study)

Strictly decoupled from the quantitative accounting estimates above (not an established implementation and not required for the primary accounting paper):
- **`reports/TARIFF_ON_LABEL_DESIGN.md`**: Three-layer architecture, explicit voluntary/pilot vs. mandatory policy decision flag, strict Tier C `sector benchmark, product origin unverified` separation, destination retention vs. neutral escrow/reserve comparison, firm profit inequality framed strictly as an incentive design constraint (not a theorem), and high-level legal boundary notes (offshore/high-seas/Svalbard/Antarctica; treaty compliance unproven).
- **`reports/CONSUMER_STUDY_PROTOCOL_DRAFT.md`**: Pre-registerable 4-arm + optional fiscal-explanation factorial protocol, primary comprehension & calibration outcomes, secondary interdependence/psychological-distance outcomes, unintended exclusion/stereotyping safeguards, bidirectional hypotheses, Holm/FDR multiplicity, pilot-to-MDE power design (no invented effect sizes, no participant recruitment, no positive-effect claims).
