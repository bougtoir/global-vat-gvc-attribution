# Gate 2 Pre-Registered Research Protocol (`GATE2_PROTOCOL.md`)

- **Project**: *Beyond the Country of Consumption: Redistributing VAT Revenues Across Global Value Chains*
- **Pre-Registration Commit Timing**: Committed **BEFORE** inspecting or solving any new-year ICIO (2016–2021), ICIO 2026, or multi-year OECD `5111` VAT outcomes.
- **Frozen Gate 1.5 Baseline**: OECD ICIO 2025 regular, reference year 2022 (`36f1aadfb` / Gate 2.0 `c023caf6f`). All Gate 1.5 outputs remain preserved; Gate 2 outputs are written to dedicated Gate 2 files (`outputs/gate2_*` and `reports/GATE2_*`).

---

## 1. Primary Outcomes, Denominators, and Accounting Definitions

1. **Core 3-Index Embodied Value-Added Tensor**:
   For each year \(t \in \{2016, 2017, 2018, 2019, 2020, 2021, 2022\}\) in OECD ICIO 2025 regular (80 individual economies + `ROW` = 81 areas × 50 ISIC Rev.4 industries, current USD million):
   \[
   E_{ikj}^{(t)} = \sum_{s \in S} \sum_{r \in S} v_{i,s}^{(t)} \, L_{(i,s),(k,r)}^{(t)} \, Y_{(k,r), j}^{(t)}
   \]
   - Primary final-demand basis: **HFCE** (Household Final Consumption Expenditure).
   - Primary VA coefficient: strict \(v = \text{VA} / x\) (zero where \(x = 0\)).
   - Benchmark VA coefficient: TiVA-equivalent \(v_{\text{TiVA}} = (\text{VA} + \text{TLS}_{\text{interm}}) / x\).
   - Sensitivity final-demand bases: **HFCE + NPISH**, **HFCE + NPISH + DPABR**, and **Full Final Demand (All 6 FD categories)**.

2. **Exhaustive Disjoint 5-Set Partition of \(E_{ikj}^{(t)}\)**:
   - **Set A** (\(i = k = j\)): Same-area VA origin, direct supplier, and destination (does *not* exclude foreign intermediate routing along the path).
   - **Set B** (\(i = j \ne k\)): Returning domestic VA via a foreign direct supplier.
   - **Set C** (\(i = k \ne j\)): Foreign direct supplier.
   - **Set D** (\(i \ne j, k = j\)): Two-area foreign upstream VA routed via a domestic direct supplier.
   - **Set E** (\(i \ne j, i \ne k, k \ne j\)): Strict three distinct MRIO areas (not a count of border crossings).
   - **Broad Foreign Upstream**: \(\text{Set D} + \text{Set E}\).

3. **Explicit Denominators (Reported Simultaneously, Never Conflated)**:
   - Total embodied HFCE VA: \(B_j = A + B + C + D + E\).
   - Foreign-origin VA pool: \(C + D + E\) (\(i \ne j\)).
   - Direct imported final-supply VA: \(B + C + E\) (\(k \ne j\); includes services, not gross customs imports).
   - Every headline metric is reported both for **all 81 areas** and **excluding `ROW` on all three axes** (80 individual economies only).

4. **Three Budget-Balanced Allocation Rules on Identical Pool \(P_j\)**:
   - **Rule D** (Destination): \(D_{ij} = \mathbf{1}[i=j]\).
   - **Rule S** (Direct final-demand supplier \(k\)): \(S_{kj} = \sum_i E_{ikj} / B_j\).
   - **Rule O** (Full VA origin \(i\)): \(O_{ij} = \sum_k E_{ikj} / B_j\).
   - Uniform benchmark: \(P_j = \tau B_j\) with \(\tau = 10\%\) (and \(\tau = 100\%\) linearity check).
   - Redistribution metrics: half-\(L_1(O - D) = \frac{1}{2}\sum_i |T_i^O - T_i^D|\), half-\(L_1(O - S)\), sign reversals between \((S - D)\) and \((O - D)\), and rank stability (Spearman \(\rho\) and top-gainer/loser persistence across 2016–2022).

5. **Observed VAT Clearing Pool \(R_j^{(t)}\)**:
   - Primary source: OECD Global Revenue Statistics `TAX_REV`, `S13`, `T_5111`, `USD` (`UNIT_MULT=9`), `FREQ=A`, annual 2016–2022, validated fail-closed via `validate_oecd_rev_sdmx()`.
   - Explicit status per `(area, year)`: `OBSERVED_POSITIVE_OECD_5111`, `CONFIRMED_NON_VAT`, `MISSING_IN_OECD_5111`, `RESIDUAL_REGION`. **No zero-imputation of missing values.**
   - Two donor panels reported separately:
     1. **Common balanced donor panel** (economies observed positive in *all* 7 years 2016–2022);
     2. **All-observed yearly donor panel** (all economies observed positive in year \(t\)).
   - Clearing fractions: \(\lambda \in \{0.00, 0.01, 0.05, 0.10, 1.00\}\).
   - Scenarios: **baseline (all 81 recipients)** and **symmetric (participating donors only, non-participant weights returned to donor \(j\))**.

---

## 2. Nominal Units, Classification, and Statistical Discipline

- **Nominal Current USD**: All ICIO and OECD VAT figures are in **current nominal USD**. We explicitly do **not** claim real-volume trend identification or separate price vs. quantity effects (e.g., 2021–2022 energy/commodity price shocks vs. real volume shifts).
- **Period Comparison**: Pre-pandemic average (**2016–2019**) vs. pandemic/post-pandemic (**2020–2022**), reported deterministically by year and period mean/range.
- **Income Classifications**: Both **fixed 2022 World Bank historical income group** (`OGHIST.xlsx` 2022) and **contemporaneous year-\(t\) World Bank historical income group** (`OGHIST.xlsx` year \(t\)) are computed and compared to verify whether country reclassifications alter income-group patterns.
- **No Fabricated Inference**: Because the 81 MRIO areas are a full deterministic global accounting population (not an i.i.d. sample), we do **not** compute i.i.d. cross-country \(p\)-values or invented confidence intervals. Uncertainty is quantified exclusively via deterministic structural sensitivity bounds (FD basis, VA+TLS, donor panel, taxability proxies, and year-to-year range).

---

## 3. Gate 2.2, 2.3, and 2.L Scope Boundaries

- **Gate 2.2 (Coverage & Extensions)**: Reconcile ICIO 2026 vs. ICIO 2025 on overlapping years; separate new individual countries from regional residual splits; verify individual LIC counts; assess alternative MRIO feasibility (e.g., Eora/Eora2/EXIOBASE/FIGARO) without fabricating access or treating Comtrade as an MRIO; audit the 10 missing 2022 VAT economies using official national/IMF GFS 11411 sources and keep any expanded pool strictly separate from the primary OECD 5111 series.
- **Gate 2.3 (Tax-Base Sensitivity & Prior-Art Audit)**: Keep baseline as ex-post clearing of fraction \(\lambda\) of existing VAT receipts (no change to firm-facing invoice-credit chain); audit basic-price vs. purchasers'-price HFCE, TLS, exemptions (imputed rent, financial/health/education/government), reduced rates, and business/government/NPISH scope; construct **bounded taxability proxy scenarios** (explicitly labeled as bounds, not estimated effective statutory rates); report net losers and low-income groups; conduct full-text prior-art audit with exact accessible/inaccessible status.
- **Gate 2.L (Tariff on Label — Strictly Separate Design Module)**: Produce `reports/TARIFF_ON_LABEL_DESIGN.md` and `reports/CONSUMER_STUDY_PROTOCOL_DRAFT.md` as design-only modules with zero contamination of quantitative VAT accounting estimates, zero participant recruitment, and zero invented effect sizes.
