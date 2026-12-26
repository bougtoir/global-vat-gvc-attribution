# Gate 2 Minimal Plan (Updated After Gate 1.5 Audit — NOT STARTED)

**Status**: Planning document only. Gate 2 execution, manuscript drafting, public repository synchronization, and PR merge are explicitly deferred until author approval.

## 1. Multi-Year & Edition Robustness (2016–2022)
- Run the exact Gate 1.5 5-set (`A/B/C/D/E`) and observed-VAT clearing pipeline across 2016–2022 in OECD ICIO 2025 regular to test pre-/post-COVID stability (energy price shock sensitivity in 2022).
- Evaluate **OECD ICIO 2026 regular** for `ROW` regional sub-aggregate resolution (12 new regional blocks + `KEN`, `MUS`, `ZMB`), while explicitly recognizing our Gate 1.5 verification that **ICIO 2026 adds zero new individual LICs** (`KEN`=LMIC, `MUS`=UMIC, `ZMB`=LMIC; individual LIC remains `COD` only).

## 2. Low-Income Country (LIC) & Unobserved VAT Coverage Extension
- Assess **Eora2** (subject to academic license verification) or harmonized UN Comtrade/EXIOBASE extensions specifically to test whether LIC patterns generalize beyond `COD`.
- Cross-validate missing OECD `5111` countries (`IND`, `RUS`, `SAU`, `ARE`, `TWN`, etc.) against official national treasury / IMF GFS VAT-only series where legally comparable.

## 3. Statutory Tax-Base & Rate Heterogeneity
- Move beyond uniform `tau = 10%` and basic-price `HFCE` by incorporating country-specific standard/reduced VAT rates, exemptions (imputed rent, financial/health/education services), and `TLS_fd` purchasers'-price bridges.

## 4. Formal Handoff: "Tariff on Label" Addendum (Deferred from Gate 1.5)
- **Strict separation**: Behavioral/price-pass-through hypotheses from the *Tariff on Label* addendum were NOT mixed into Gate 1.5 static MRIO accounting.
- In Gate 2+, evaluate as a separate comparative module: contrasting origin-blind ad-valorem tariffs levied on direct-exporter (`k`) customs labels against full-origin (`i`) value-added attribution (`Set C` vs `Set D` vs `Set E`), including rerouting/transshipment exposure.

## 5. Full-Text Literature Audit
- Complete full-text equation-by-equation comparison of `Li & Whalley (2017)` (`10.1093/cesifo/ifw013`), `Michelena, Elosegui & Herrera-Gómez (2026)` (RedNIE WP 404), and `Keen & Smith (1996)` / `Keen (2000)` before manuscript drafting.
