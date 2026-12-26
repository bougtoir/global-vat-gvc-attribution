# Gate 1.5 Independent Adversarial Review

## 1. Critical & High-Priority Gate 1 Weaknesses Resolved
- **Conflated "third-country" definition**: Resolved by separating 2-area domestic-supplier upstream (`Set D`, 44.59% of foreign VA) from strict 3-area routing (`Set E`, 12.50% of foreign VA; 22.15% of direct-imported final goods).
- **`ROW` residual inflation risk**: Resolved by `ROW`-excluded decomposition showing `D+E = 57.93%` across 80 individual economies alone.
- **Unverified manifest/raw integrity**: Resolved by fail-closed `outputs/SOURCE_LOCK.json` and 4/4 KILLED real-code mutation tests.
- **OECD USD vs `%GDP x WDI` discrepancies**: Quantified via `outputs/VAT_IMPLIED_GDP_RECONCILIATION.csv` (observed gap between OECD-implied GDP and WDI calendar-year GDP; fiscal-year/FX/vintage drivers noted as hypothesized causes; original OECD USD retained untouched).

## 2. Non-Resolvable Structural Limits Within Frozen Single-Year Data (Must Stay Explicit)
1. **LIC coverage (`COD` only)** — even OECD ICIO 2026 adds zero LICs.
2. **Observed VAT pool conditionality** — 66 donors cover 64.83% of 79 WDI-observed countries' GDP (`TWN` missing from WDI; 10 economies missing from OECD `5111`).
3. **Static accounting identity** — no incidence, price pass-through, or behavioral reallocation.
4. **Fiscal revenue != worker welfare** — cross-border sovereign revenue redistribution does not automatically translate into household or labor welfare without domestic governance mechanisms.
