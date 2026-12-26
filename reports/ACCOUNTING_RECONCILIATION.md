# Gate 1.2 MRIO Accounting Reconciliation & Independent Verification

## 1. Input Structure & Accounting Balance Audit (`2022_SML.csv`, OECD ICIO 2025 Regular)

- **Dimensions**: 81 areas (80 individual economies + `ROW`) × 50 ISIC Rev.4 industries = **4,050** country-industry nodes; 6 final demand categories (`HFCE`, `NPISH`, `GGFC`, `GFCF`, `INVNT`, `DPABR`).
- **Zero-output audit**: 51 country-industry entries have `x_n = 0`; **0 violations** (every zero-output node has strictly zero VA, TLS, Z row/col, and Y).
- **Row / column balance (source statistical table rounding/balancing discrepancy — distinct from solver accuracy)**:
  - `max |x_col - x_row|` = `0.000e+00` USD million
  - `max |x - (Z 1 + Y 1)|` = `2.386e+02` USD million (max relative = `1.8700%`, worst: `USA_L`; preserved unmodified without RAS rebalancing)
  - `max |x - (1^T Z + TLS + VA)|` = `8.203e+01` USD million (max relative = `1.1200%`, worst: `CHN_L`; preserved unmodified)
- **Negative entries audit (no clipping, no absolute values, no zeroing)**:
  - Negative `VA` cells: **2** (min = `-16.698` USD million; e.g., subsidies/operating losses in specific industries).
  - Negative `TLS` (intermediate taxes less subsidies) cells: **134** (min = `-6589.079` USD million — net product subsidies).
  - Negative `HFCE` cells: **0** (min = `0.000` USD million).
  - Negative `INVNT` cells: **189** (expected for inventory drawdowns; not in primary `HFCE` basis).
  - Resulting `HFCE` attribution sign check: `E_{ikj} < -1e-9`: **0** cells (min = `0.000000` USD million); `a_{ij} < -1e-9`: **0** cells (min = `0.000698` USD million).

## 2. Numerical Solvability & Independent Algorithm Cross-Checks

- **Leontief matrix `(I - A)`**: factored via LAPACK LU (`scipy.linalg.lu_factor`, no explicit dense inverse `L`).
  - Power-iteration dominant eigenvalue estimate `rho_est(A)` = `0.594702` (< 1; diagnostic estimate only — solvability and accuracy are formally verified via LU factorization success, 1-norm condition estimate, adjoint/forward relative residuals, and independent GMRES agreement).
  - Estimated 1-norm condition number `cond_1(I - A)` = `8.80` (`rcond_1 = 1.1369e-01`; fail-closed threshold `< 1e4`).
  - Adjoint solve relative residual `||(I - A)^T W - V^T||_inf / ||V^T||_inf` = `1.554e-15` (fail-closed threshold `< 1e-11`).
- **Identity `sum_k E_{ikj} == a_{ij}` (adjoint `E` vs. independent forward solve `(I - A) X = Y`)**:
  - Primary `HFCE`: `max |sum_k E - a_fwd|` = `1.863e-09` USD million (rel = `2.182e-15`).
  - Benchmark `ALL_FD`: `max |sum_k E - a_fwd|` = `3.725e-09` USD million.
- **Independent iterative solver check (`scipy.sparse.linalg.gmres`, rtol=1e-12) on 5 sampled destinations (`USA, JPN, CHN, SEN, ROW`)**:
  - `max |a_GMRES - a_dense_solve|` = `2.649e-06` USD million.

## 3. Tax-Base & Valuation Bridge (`F_j` vs `B_j` for `HFCE`)

- World `HFCE` at basic prices: `sum_j F_j` = **51,015,156.913** USD million.
- World embodied VA in `HFCE`: `sum_j B_j` = **49,916,214.014** USD million.
- World gap `sum_j (F_j - B_j)` = **1,098,942.898** USD million, accounted for by embodied intermediate product taxes less subsidies `sum_j t^T L y_j` = **1,098,871.794** USD million.
- Maximum unexplained bridge residual across all 81 areas: `max |F_j - B_j - t^T L y_j|` = **`5.676e+01`** USD million.
- Separate direct product taxes less subsidies on final `HFCE` (`TLS` row in `HFCE` columns): **3,107,169.950** USD million (approximate purchasers'-price bridge; actual statutory VAT base still differs due to exemptions, reduced rates, imputed rents, financial/health/education services, thresholds, and tourism location).

## 4. Independent Benchmark Against Official OECD TiVA 2025 v1.1 (`FDVA`, 6,561 Bilateral Cells)

- Official OECD TiVA 2025 v1.1 is computed from the **extended ICIO** (splitting China and Mexico into processing/non-processing exporters) and uses the TiVA value-added-plus-intermediate-product-taxes coefficient `v_TiVA = (VA + TLS_interm) / x = 1 - sum_m A_{mn}` so that bilateral `FDVA` sums to basic-price final demand `F_j`.
- **World total**:
  - Primary strict `VA`-only (`v = VA / x`): **93,808,254.739** USD million vs. Official TiVA = **96,281,170.974** USD million (gap = **`2.5684%`**, fully explained by `TLS_interm` = 2,472,880.732 USD million).
  - TiVA-equivalent `(VA + TLS_interm) / x`: **96,281,140.665** USD million vs. Official TiVA = **96,281,170.974** USD million (relative difference = **`0.000031%`**).
- **All 6,561 bilateral cells (`VA + TLS_interm` benchmark)**: Pearson `r = 0.99999951`, median relative difference = **`0.1304%`**, 95th percentile = `1.1055%`.
- **Excluding `CHN`/`MEX` pairs** (isolating regular-vs-extended ICIO heterogeneity): median relative difference = **`0.1185%`**, 95th percentile = **`0.8260%`**, max absolute difference = **`5,079.81`** USD million.
- **TiVA `CONS_VA` note (`outputs/TIVA_CONSVA_COMPARISON.csv`)**: Official TiVA `CONS_VA` measures value added embodied in **total final consumption (`CONS = HFCE + NPISH + GGFC`)**, not household-only `HFCE`; our primary Gate 1 basis intentionally isolates `HFCE` while reporting `HFCE+NPISH`, `HFCE+NPISH+DPABR`, `GGFC`, `GFCF`, and `ALL_FD` sensitivities separately.
- Full 81-area marginal comparison: `outputs/TIVA_BENCHMARK_MARGINALS_81.csv`; Gate 0 8-country subset comparison: `outputs/TIVA_BENCHMARK_GATE0_SUBSET.csv`.

## 5. External Balance Negative Control (`ALL_FD`)

- Under `ALL_FD`, `origin_VA_i` matches direct ICIO `VA` row sums to `max |diff| = 2.424e+02` USD million.
- Exact accounting identity verified across all 81 areas:
  `origin_VA_i - dest_VA_i == (Gross Exports_i - Gross Imports_i)_basic + (embodied_TLS_i - direct_TLS_interm_i)`
  with `max |residual| = 3.069e+00` USD million.
- Correlation between uniform-rate `ALL_FD` net allocation and basic-price net exports: **`r = 0.998471`**.
- This confirms the Gate 0 negative control: a standalone `ALL_FD` uniform-rate origin-minus-destination net index is nearly identical to the trade balance and is NOT a standalone empirical contribution. The empirical contribution must rest on the household-consumption `E_{ikj}` three-way (`D`, `S`, `O`) and third-country upstream decomposition in Gate 1.3.
