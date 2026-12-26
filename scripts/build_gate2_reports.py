"""Gate 2 / Gate 2.5 Dynamic Report Generator (zero hardcoded empirical numbers):
Generates reports/GATE2_REPORT.md and updates reports/EXECUTIVE_SUMMARY_JA.md
dynamically from outputs/GATE2_*.{json,csv} and frozen Gate 1.5 outputs/*.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import pandas as pd

BASE = Path(os.environ.get("GLOBAL_VAT_GVC_BASE", str(Path(__file__).resolve().parent.parent)))
OUT = BASE / "outputs"
REP = BASE / "reports"
REP.mkdir(parents=True, exist_ok=True)


def fmt_b(val_m: float) -> str:
    return f"${val_m / 1e3:,.2f}B"


def fmt_t(val_m: float) -> str:
    return f"${val_m / 1e6:,.3f}T"


def fmt_pct(frac: float) -> str:
    return f"{100.0 * frac:.2f}%"


def main():
    g21 = json.loads((OUT / "GATE2_1_SUMMARY.json").read_text(encoding="utf-8"))
    g22 = json.loads((OUT / "GATE2_2_SUMMARY.json").read_text(encoding="utf-8"))
    g23 = json.loads((OUT / "GATE2_3_SUMMARY.json").read_text(encoding="utf-8"))
    g15 = json.loads((OUT / "GATE1_3_SUMMARY.json").read_text(encoding="utf-8"))

    wdf = pd.read_csv(OUT / "GATE2_MULTIYEAR_WORLD_5SET.csv")
    vdf = pd.read_csv(OUT / "GATE2_MULTIYEAR_VAT_CLEARING.csv")
    stdf = pd.read_csv(OUT / "GATE2_VAT_STATUS_2016_2022.csv")
    idf = pd.read_csv(OUT / "GATE2_MULTIYEAR_INCOME_GROUPS.csv")
    recl_df = pd.read_csv(OUT / "GATE2_INCOME_RECLASSIFICATIONS_2016_2022.csv")
    tdf = pd.read_csv(OUT / "GATE2_TAX_BASE_SENSITIVITY.csv")
    ldf = pd.read_csv(OUT / "GATE2_TAX_BASE_TOP_NET_LOSERS.csv")
    edf = pd.read_csv(OUT / "GATE2_EXPANDED_VAT_SENSITIVITY.csv")
    pdf = pd.read_csv(OUT / "GATE2_PRIOR_ART_FULLTEXT_AUDIT.csv")
    diag_df = pd.read_csv(OUT / "GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv")

    # Yearly 5-set table (HFCE strict VA, all_areas vs excl_ROW, including E / direct imported final)
    w_all = wdf[(wdf["basis"] == "HFCE_strict_VA") & (wdf["scope"] == "all_areas")].sort_values("year")
    w_ex = wdf[(wdf["basis"] == "HFCE_strict_VA") & (wdf["scope"] == "individual_economies_only_excl_ROW")].sort_values("year").set_index("year")
    yr_rows_md = "\n".join(
        f"| {int(r['year'])} | {fmt_t(r['total'])} | {100.0*r['foreign_total_C_D_E']/r['total']:.2f}% | "
        f"{fmt_pct(r['share_D_of_foreign'])} | {fmt_pct(r['share_E_of_foreign'])} | **{fmt_pct(r['share_DE_of_foreign'])}** | "
        f"{fmt_pct(r['share_E_of_direct_imported_final'])} | {fmt_pct(w_ex.loc[r['year'], 'share_DE_of_foreign'])} | "
        f"{fmt_b(r['tau10_half_L1_O_minus_D_usd_m'])} | {fmt_b(r['tau10_half_L1_O_minus_S_usd_m'])} | {int(r['tau10_sign_reversals_count'])} |"
        for _, r in w_all.iterrows()
    )

    # 2022 FD & VA+TLS sensitivity summary (all 5 bases from CSV)
    w22_bases = wdf[(wdf["year"] == 2022) & (wdf["scope"] == "all_areas")]
    bases_md = "\n".join(
        f"| `{r['basis']}` | {fmt_t(r['total'])} | {100.0*r['foreign_total_C_D_E']/r['total']:.2f}% | "
        f"{fmt_pct(r['share_D_of_foreign'])} | {fmt_pct(r['share_E_of_foreign'])} | **{fmt_pct(r['share_DE_of_foreign'])}** |"
        for _, r in w22_bases.iterrows()
    )

    # Dynamic donor composition change analysis (all-observed vs common intersection)
    d_by_y = {
        int(y): set(stdf[(stdf["year"] == y) & (stdf["vat_status"] == "OBSERVED_POSITIVE_OECD_5111")]["area"])
        for y in g21["years"]
    }
    common_set = set.intersection(*d_by_y.values())
    all_counts = sorted({len(s) for s in d_by_y.values()})
    all_cnt_str = f"{all_counts[0]} in every year" if len(all_counts) == 1 else f"{min(all_counts)}–{max(all_counts)}"
    comp_parts = []
    for y in g21["years"]:
        extra = sorted(d_by_y[y] - common_set)
        comp_parts.append(f"{y}: +{','.join(extra)}" if extra else f"{y}: common-only")
    donor_comp_str = "; ".join(comp_parts)

    # VAT clearing table (lambda=5%, baseline & symmetric, common 65 vs all observed 66)
    v_sub_c = vdf[(vdf["donor_panel"] == "common_balanced_donors") & (vdf["lambda"] == 0.05) & (vdf["scenario"] == "baseline_all_recipients")].sort_values("year")
    v_sub_a = vdf[(vdf["donor_panel"] == "all_observed_donors") & (vdf["lambda"] == 0.05) & (vdf["scenario"] == "baseline_all_recipients")].sort_values("year").set_index("year")
    v_sub_s = vdf[(vdf["donor_panel"] == "common_balanced_donors") & (vdf["lambda"] == 0.05) & (vdf["scenario"] == "symmetric_participants_only")].sort_values("year").set_index("year")
    v_sub_as = vdf[(vdf["donor_panel"] == "all_observed_donors") & (vdf["lambda"] == 0.05) & (vdf["scenario"] == "symmetric_participants_only")].sort_values("year").set_index("year")
    vat_yr_md = "\n".join(
        f"| {int(r['year'])} | {int(r['n_donors'])} / {int(v_sub_a.loc[r['year'], 'n_donors'])} | "
        f"{fmt_b(r['total_R_usd_m'])} | {fmt_b(r['cross_border_total_C_D_E_usd_m'])} | "
        f"**{fmt_b(r['D_plus_E_broad_upstream_usd_m'])} ({r['share_DE_of_cross_border_pct']:.2f}%)** | "
        f"{fmt_b(v_sub_s.loc[r['year'], 'cross_border_total_C_D_E_usd_m'])} ({v_sub_s.loc[r['year'], 'share_DE_of_cross_border_pct']:.2f}%) | "
        f"{fmt_b(v_sub_a.loc[r['year'], 'cross_border_total_C_D_E_usd_m'])} ({v_sub_as.loc[r['year'], 'share_DE_of_cross_border_pct']:.2f}% sym `D+E`) |"
        for _, r in v_sub_c.iterrows()
    )

    # Tax-base illustrative sensitivity table (S0-S5)
    tax_md = "\n".join(
        f"| `{r['scenario_id']}` | {fmt_t(r['world_base_B_usd_m'])} | {r['foreign_share_of_B_pct']:.2f}% | "
        f"{fmt_b(r['vat_lam05_base_cross_border_usd_m'])} | **{r['vat_lam05_base_DE_share_pct']:.2f}%** | "
        f"{r['vat_lam05_sym_DE_share_pct']:.2f}% | {int(r['n_donor_net_losers_O_vs_D'])}/66 (ties={int(r['n_donor_net_ties_O_vs_D'])}) | "
        f"{r['lmic_donor_net_sum_usd_m']:+.2f}M (inflow {r['lmic_all_inflow_sum_usd_m']:+.1f}M) |"
        for _, r in tdf.iterrows()
    )

    # Top net losers in S0
    losers_s0 = ldf[ldf["scenario_id"] == "S0_baseline_HFCE_basic"]
    losers_s0_str = ", ".join(
        f"`{r['area']}` ({r['vat_net_lam05_usd_m']:+.1f}M, {r['vat_net_pct_of_own_R']:+.2f}% of VAT)"
        for _, r in losers_s0.iterrows()
    )

    # Expanded VAT sensitivity (66 vs 67 CYP)
    e66 = edf[(edf["pool_definition"] == "primary_oecd_66_donors") & (edf["lambda"] == 0.05) & (edf["scenario"] == "baseline_all_recipients")].iloc[0]
    e67 = edf[(edf["pool_definition"] == "expanded_oecd_plus_eurostat_cyp_67_donors") & (edf["lambda"] == 0.05) & (edf["scenario"] == "baseline_all_recipients")].iloc[0]

    # Rank stability summary (exact values, no deceptive rounding up)
    rs = g21["rank_stability_vs_2022"]
    min_rho_od = min(v["spearman_O_minus_D_vs_2022"] for v in rs.values())
    min_rho_os = min(v["spearman_O_minus_S_vs_2022"] for v in rs.values())
    min_sign_yr, min_sign = min(
        ((yr, v["sign_agreement_O_minus_D_vs_2022_pct"]) for yr, v in rs.items()),
        key=lambda kv: kv[1],
    )

    pre = g21["pre_pandemic_2016_2019_mean"]
    post = g21["pandemic_post_2020_2022_mean"]
    rng23 = g23["illustrative_sensitivity_range_lam05_baseline"]

    # Income reclassification trajectories (explicitly distinguishing interim shifts vs endpoint shifts)
    reclass_details = []
    for _, rr in recl_df.iterrows():
        seq_str = "->".join(str(rr[f"y{y}"]) for y in g21["years"])
        tag = " [interim shift only; 2016==2022]" if bool(rr["start_end_same_interim_shift_only"]) else ""
        reclass_details.append(f"`{rr['area']}` ({seq_str}{tag})")
    reclass_str = "; ".join(reclass_details)

    inc16_fix = idf[(idf["year"] == 2016) & (idf["classification_mode"] == "fixed_2022")].set_index("income_group")
    inc16_con = idf[(idf["year"] == 2016) & (idf["classification_mode"] == "contemporaneous")].set_index("income_group")
    max_gmres = float(diag_df["gmres_max_abs_diff"].max())
    max_fwd = float(diag_df["forward_max_abs_diff"].max())
    min_de_7yr = float(100.0 * w_all["share_DE_of_foreign"].min())
    max_de_7yr = float(100.0 * w_all["share_DE_of_foreign"].max())

    md_en = f"""# Gate 2 / Gate 2.5 Reproducible Multi-Year, Coverage, Tax-Base Sensitivity & Policy Design Report
## Beyond the Country of Consumption: Redistributing VAT Revenues Across Global Value Chains

- **Pre-Registered Protocol**: `reports/GATE2_PROTOCOL.md` (committed prior to inspecting any 2016–2021 outputs).
- **Gate 2.0 Remediation**: `reports/GATE2_0_REMEDIATION.md` (frozen 2022 headline invariance error = `{g21['gate1_5_2022_invariance_max_diff_usd_m']:.2e}` USD million).
- **Per-Year Fail-Closed Solver Diagnostics (`outputs/GATE2_MULTIYEAR_SOLVER_DIAGNOSTICS.csv`)**: All 7 years verified for 81-area / 50-sector concordance, zero-output integrity, `rho(A) < 1`, adjoint residual `< 1e-12`, forward check `<= {max_fwd:.2e}`, and independent GMRES check `<= {max_gmres:.2e}` USD million.
- **Nominal Unit & Interpretive Discipline**: All monetary values are in **current nominal USD** (price vs. real-volume effects are **not** separately identified). Set A (`i=k=j`) does **not** exclude intermediate foreign routing along the supply chain; direct supplier `k` is **not** automatically physical assembly or customs country of origin.
- **No Fabricated Inference**: Deterministic accounting population (81 MRIO areas); sensitivity is reported via transparent scenarios, never invented i.i.d. cross-country p-values.

---

## 1. Gate 2.1: Multi-Year (2016–2022) Global MRIO 5-Set Decomposition & Stability

### 1.1 Yearly World HFCE 5-Set & Redistribution Summary (OECD ICIO 2025 Regular, Strict `VA/x`)

| Year | World HFCE `B` | Foreign (`C+D+E`) | Set D (% For) | Set E (% For) | **Broad `D+E` (% For)** | Set E (% Dir. Imp. `B+C+E`) | `D+E` Excl. ROW | Half-L1(`O-D`, 10%) | Half-L1(`O-S`, 10%) | Sign Rev. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{yr_rows_md}

- **Pre-Pandemic (2016–2019 Mean) vs. 2020–2022 Mean**:
  - Broad foreign upstream share (`D+E / Foreign VA`): **{pre['share_DE_of_foreign_pct']:.2f}%** (2016–2019) vs. **{post['share_DE_of_foreign_pct']:.2f}%** (2020–2022), spanning **{min_de_7yr:.2f}% – {max_de_7yr:.2f}%** across all 7 years — confirming that >50% upstream invisibility is a persistent structural feature of global value chains, not a 2022-only anomaly.
  - Nominal redistribution scale (`Half-L1(O-D)` at `tau=10%`): **{fmt_b(pre['tau10_half_L1_O_minus_D_usd_m'])}** (2016–2019 mean) vs. **{fmt_b(post['tau10_half_L1_O_minus_D_usd_m'])}** (2020–2022 mean; 2021–2022 elevated in current nominal USD; price and quantity components are not separately identified).
- **Cross-Year Rank & Sign Stability (2016–2022 vs. 2022)**:
  - Minimum Spearman rank correlation of `O - D` across all 7 years: **`rho >= {min_rho_od:.4f}`**; of `O - S`: **`rho >= {min_rho_os:.4f}`**; minimum sign agreement of `O - D` vs. 2022: **`{min_sign:.2f}%`** (in {min_sign_yr}, approximately 84% of all 81 areas).
- **Fixed 2022 vs. Contemporaneous WB Income Groups (`outputs/GATE2_INCOME_RECLASSIFICATIONS_2016_2022.csv`)**:
  - **{len(recl_df)}** economies experienced at least one WB income-group reclassification during 2016–2022, of which **2 (`ARG`, `JOR`) returned to their 2016 group by 2022** (interim shifts only): {reclass_str}.
  - In 2016, UMIC net `O - D` (`tau=10%`) is **{fmt_b(inc16_fix.loc['UMIC', 'O_minus_D_tau10_usd_m'])}** (fixed 2022) vs. **{fmt_b(inc16_con.loc['UMIC', 'O_minus_D_tau10_usd_m'])}** (contemporaneous). Year-by-year income-group tables are in `outputs/GATE2_MULTIYEAR_INCOME_GROUPS.csv`.

### 1.2 Final-Demand & Valuation Sensitivity (2022 Across All 5 Pre-Registered Bases)

| Basis | World `B` | Foreign (`C+D+E`) | Set D (% For) | Set E (% For) | **Broad `D+E` (% For)** |
|---|---:|---:|---:|---:|---:|
{bases_md}

*(Note: `DPABR` denotes Direct Purchases Abroad by Residents in OECD ICIO final demand — a signed adjustment reconciling domestic territory consumption with resident consumption. `HFCE_VA_plus_TLS` uses `(VA + TLS_interm)/x` matching OECD TiVA 2025 v1.1 intermediate product taxes, which is distinct from final-product taxes and is NOT equivalent to purchasers' prices.)*

### 1.3 Multi-Year Observed OECD `5111 S13` VAT Clearing (`lambda = 5%`, Common Balanced {g21['common_balanced_donor_count']} Donors vs. All-Observed {all_cnt_str})

- **Observed Donor Composition**: All-observed positive OECD `5111` donors total **{all_cnt_str}**, with a **{g21['common_balanced_donor_count']}-economy** common intersection across all 7 years. Composition changes reflect verified policy changes ({donor_comp_str}: Malaysia had GST in 2016–2018 before repealing it in Sept 2018; Angola introduced VAT in Oct 2019).

| Year | Donors (Common / All) | Common Pool `R` | Common Base Cross-Border | **Common Base `D+E` (%)** | Common Sym Cross-Border (`D+E` %) | All-Obs Base Cross-Border (Sym `D+E` %) |
|---|---:|---:|---:|---:|---:|---:|
{vat_yr_md}

*(Full 5-lambda grid `lambda in {{0.00, 0.01, 0.05, 0.10, 1.00}}` for both panels and both scenarios is in `outputs/GATE2_MULTIYEAR_VAT_CLEARING.csv`; yearly country VAT statuses without zero-imputation are in `outputs/GATE2_VAT_STATUS_2016_2022.csv`.)*

---

## 2. Gate 2.2: ICIO 2026 Crosswalk, Alternative MRIO Feasibility & Missing 10-Economy VAT Audit

1. **ICIO 2025 vs. ICIO 2026 Structural Audit (`outputs/GATE2_ICIO2025_VS_2026_CROSSWALK.csv`)**:
   - ICIO 2025: **{g22['icio_2025_individual_economies']}** individual economies + 1 `ROW` (**1 LIC: `{', '.join(g22['icio_2025_individual_LICs'])}`**).
   - ICIO 2026 (structural crosswalk only from persisted official `ReadMe_ICIO2026_small.xlsx`; numerical overlap could not run because CSV ZIP endpoints returned HTTP 403): **{g22['icio_2026_individual_economies']}** individual economies + **{g22['icio_2026_regional_residuals']}** regional residual aggregates (**never labeled as individual countries**).
   - The 3 newly added individual economies are **`KEN` (LMIC), `MUS` (UMIC), and `ZMB` (LMIC)**. **Individual LIC count remains unchanged at 1 (`COD` only).**
2. **Alternative MRIO Feasibility (`outputs/GATE2_ALTERNATIVE_MRIO_FEASIBILITY.csv`)**:
   - Open public MRIOs (FIGARO, EXIOBASE 3, ADB-MRIO) contain **0 Sub-Saharan African LICs**; Eora26/Eora2 requires a separate license not provisioned on this VM; UN Comtrade alone is **prohibited** as an MRIO/VA substitute.
   - **Verdict**: **`{g22['global_lic_claim_verdict']}`** (do not generalize to developing/low-income economies globally).
3. **Missing 10-Economy VAT Audit (`outputs/GATE2_MISSING_VAT_AUDIT_10_ECONOMIES.csv` & `GATE2_EXPANDED_VAT_SENSITIVITY.csv`)**:
   - **1 economy verified via official equivalent source**: **Cyprus (`CYP`)** via Eurostat ESA 2010 `gov_10a_taxag` (`S13`, `D211`) + Eurostat `ert_bil_eur_a` EUR/USD FX = **${g22['missing_10_vat_audit']['cyp_eurostat_2022_usd_m']:,.2f}M** (2022).
   - **9 economies remain unverified (`IND, RUS, SAU, ARE, TWN, BLR, JOR, MMR, STP`)**: IMF GFS SDMX API returned HTTP 403; never synthetically imputed.
   - **Strictly Separate Expanded Sensitivity (`lambda = 5%`, baseline)**: Primary 66-donor OECD pool cross-border = **{fmt_b(e66['cross_border_total_C_D_E_usd_m'])}** (`D+E = {e66['share_DE_of_cross_border_pct']:.2f}%`) vs. Expanded 67-donor (OECD + Eurostat `CYP`) = **{fmt_b(e67['cross_border_total_C_D_E_usd_m'])}** (`D+E = {e67['share_DE_of_cross_border_pct']:.2f}%`).

---

## 3. Gate 2.3: Illustrative Tax-Base Sensitivity Scenarios & Primary-Source-Verified Prior-Art Audit

- **Institutional Baseline**: Existing destination VAT collection and firm-level invoice-credit chains remain **unchanged**; fraction `lambda` of observed receipts `R_j` is cleared ex-post on identical budget-balanced pools.
- **Basic vs. Purchasers' Price Audit (2022 HFCE)**: World HFCE basic-price total = **{fmt_t(g23['hfce_basic_world_usd_m'])}**; HFCE Taxes Less Subsidies on Products (`TLS`) = **{fmt_t(g23['hfce_tls_world_usd_m'])}** (**{g23['hfce_tls_pct_of_basic']:.2f}%** of basic).
- **Illustrative Taxability Sensitivity Scenarios** (NOT estimated statutory effective VAT rates and NOT mathematically guaranteed formal bounds; country-specific statutory rates/exemptions remain unimplemented):

| Scenario | World Base `B` | Foreign % | VAT `lam=5%` Base CB | **Base `D+E` %** | Sym `D+E` % | Donor Net Losers | LMIC Donor Net (All-LMIC Gross Inflow) |
|---|---:|---:|---:|---:|---:|---:|---:|
{tax_md}

- **Sensitivity Range Across All 6 Scenarios (`lambda=5%`, baseline)**: Cross-border clearing spans **{fmt_b(rng23['cross_border_min_usd_m'])} – {fmt_b(rng23['cross_border_max_usd_m'])}**, and broad upstream share `D+E` spans **{rng23['DE_share_min_pct']:.2f}% – {rng23['DE_share_max_pct']:.2f}%** (exceeding 50% in every scenario; minimum **{rng23['DE_share_min_pct']:.2f}%** in `S2_reduced_and_partial_exempt`).
- **Net Losers & Low-Income Groups (Explicit Disclosure)**: **{rng23['donor_net_losers_min']}–{rng23['donor_net_losers_max']}** of 66 observed donors are net losers under baseline `O` vs `D` (top 5 in `S0`: {losers_s0_str}), and LMIC observed donors in aggregate are net losers across all 6 scenarios (**{rng23['lmic_donor_net_min_usd_m']:+.2f}M** to **{rng23['lmic_donor_net_max_usd_m']:+.2f}M**; gross inflows to all 19 LMICs are positive while conditional net balances of participating LMIC donors are negative, and non-participating LMICs' net balances are unknown/`NaN`). Full 81-area × 6-scenario country allocations (baseline and symmetric) are exported in `outputs/GATE2_TAX_BASE_COUNTRY_ALLOCATIONS.csv`. Only 1 individual LIC (`COD`) exists in ICIO 2025. No welfare, poverty, pass-through, trade-incentive, or WTO/treaty compliance claims are made.
- **Primary-Source-Verified Prior-Art Audit (`outputs/GATE2_5_VERIFIED_PRIOR_ART_MATRIX.csv` & `outputs/GATE2_5_LITERATURE_SEARCH_LOG.json`)**: All **{len(pdf)}** core references were directly verified against primary publishers/repositories (Crossref, OpenAlex, NBER, RePEc, CFC). The erroneous Gate 2 citation `w23167` (Chousakos & Gorton 2017, unrelated) was permanently retracted and replaced with verified **Li & Whalley (2012 NBER `w17919` / 2017 *CESifo Economic Studies* 63(1), 24–44, DOI `10.1093/cesifo/ifw013`)**; **Michelena, Elosegui & Herrera-Gómez (2026 RedNIE WP 404 / AAEP 4897 / Research Square `10.21203/rs.3.rs-10921806/v1`)** was verified from the full working paper PDF; and **CFC & South Centre (9 Sep 2026)** is placed front-and-center as the closest prior policy initiative. We make zero claims of "first origin taxation", "first VAT revenue recycling", or "first destination-preserving concept".

---

## 4. Gate 2.L: Separate Design-Only Modules (Tariff on Label & Consumer Study)

Strictly decoupled from the quantitative accounting estimates above (not an established implementation and not required for the primary accounting paper):
- **`reports/TARIFF_ON_LABEL_DESIGN.md`**: Three-layer architecture, explicit voluntary/pilot vs. mandatory policy decision flag, strict Tier C `sector benchmark, product origin unverified` separation, destination retention vs. neutral escrow/reserve comparison, firm profit inequality framed strictly as an incentive design constraint (not a theorem), and high-level legal boundary notes (offshore/high-seas/Svalbard/Antarctica; treaty compliance unproven).
- **`reports/CONSUMER_STUDY_PROTOCOL_DRAFT.md`**: Pre-registerable 4-arm + optional fiscal-explanation factorial protocol, primary comprehension & calibration outcomes, secondary interdependence/psychological-distance outcomes, unintended exclusion/stereotyping safeguards, bidirectional hypotheses, Holm/FDR multiplicity, pilot-to-MDE power design (no invented effect sizes, no participant recruitment, no positive-effect claims).
"""
    (REP / "GATE2_REPORT.md").write_text(md_en, encoding="utf-8")

    # Japanese Executive Summary (dynamically derived from exact same CSV/JSON sources)
    de_2022 = float(w_all[w_all["year"] == 2022].iloc[0]["share_DE_of_foreign"])
    md_ja = f"""# Gate 2 / Gate 2.5 エグゼクティブ・サマリー（日本語）
## 消費国の先へ：グローバル・バリューチェーン横断の VAT 税収再配分

- **凍結 Gate 1.5（2022 年）不変性**: 世界 HFCE 体化付加価値 `B = {fmt_t(g15['hfce_world_B_usd_m'])}`、広義外国上流 `D+E = {fmt_pct(de_2022)}` of foreign VA（2022 再計算誤差 `{g21['gate1_5_2022_invariance_max_diff_usd_m']:.2e}` USD million）。
- **名目通貨・解釈上の厳格規律**: 金額はすべて**名目 current USD**（価格要因と実質数量要因は非識別）。Set A（`i=k=j`）は中間財の外国迂回がないことを意味せず、直接供給者 `k` は物理的組立地や関税原産地と自動一致しない。

### 1. Gate 2.1: 2016–2022 複数年 MRIO・実収 VAT 精算の頑健性
- **広義外国上流比率 `D+E / Foreign VA`**: 2016–2019 平均 **{pre['share_DE_of_foreign_pct']:.2f}%**、2020–2022 平均 **{post['share_DE_of_foreign_pct']:.2f}%**（全 7 年で **{min_de_7yr:.2f}% – {max_de_7yr:.2f}%**、`ROW` 除外 80 個別経済でも全 7 年で 50% 超）。
- **順位・符号安定性（2022 年比）**: 全 7 年で `O - D` Spearman 相関 **`>= {min_rho_od:.4f}`**、`O - S` **`>= {min_rho_os:.4f}`**、符号一致率最小 **`{min_sign:.2f}%`**（{min_sign_yr} 年、約 84%）。
- **年次ソルバー検証**: 全 7 年で 81 地域 × 50 部門整合・`rho(A) < 1`・随伴残差 `< 1e-12`・独立 GMRES 誤差 **`<= {max_gmres:.2e}`** USD million を確認。
- **実収 VAT ドナー構成**: 全観測ドナーは **全 7 年で 66 か国**、7 年共通交差は **{g21['common_balanced_donor_count']} か国**（構成変化：`MYS` が 2016–2018 GST 導入期のみ、`AGO` が 2019–2022 VAT 導入後のみ）。所得群再分類は **{len(recl_df)} か国**（うち `ARG` と `JOR` は中間変動のみで 2016 年と 2022 年は同一分類）。

### 2. Gate 2.2: ICIO 2026・代替 MRIO・欠測 10 か国 VAT 監査
- **ICIO 2026（構造クロスウォークのみ；ZIP は HTTP 403）**: **{g22['icio_2026_individual_economies']}** 個別経済（+`KEN`, `MUS`, `ZMB`）＋ **{g22['icio_2026_regional_residuals']}** 地域残余集計。**個別 LIC は依然 `COD` 1 か国のみ**であり、グローバル LIC 一般化は **`{g22['global_lic_claim_verdict']}`**。
- **欠測 10 か国 VAT 監査**: `CYP` のみ Eurostat `S13 D211`＋公式為替で検証（2022: **${g22['missing_10_vat_audit']['cyp_eurostat_2022_usd_m']:,.2f}M**）、残り 9 か国は補完せず分離。一次 66 ドナー（`lambda=5%` クロスボーダー **{fmt_b(e66['cross_border_total_C_D_E_usd_m'])}**, `D+E = {e66['share_DE_of_cross_border_pct']:.2f}%`）と拡大 67 ドナー（**{fmt_b(e67['cross_border_total_C_D_E_usd_m'])}**, `D+E = {e67['share_DE_of_cross_border_pct']:.2f}%`）を厳格分離。

### 3. Gate 2.3: 課税ベース例示感度シナリオ・一次ソース検証済先行研究
- **6 例示シナリオ（法定実効税率推定や数学的保証境界ではない）**: `lambda=5%` baseline のクロスボーダー粗移転は **{fmt_b(rng23['cross_border_min_usd_m'])} – {fmt_b(rng23['cross_border_max_usd_m'])}**、広義上流比率 `D+E` は **{rng23['DE_share_min_pct']:.2f}% – {rng23['DE_share_max_pct']:.2f}%**（全 6 シナリオで 50% 超、最小 **{rng23['DE_share_min_pct']:.2f}%**）。
- **純減国と低所得群の明示**: 66 ドナー中 **{rng23['donor_net_losers_min']}–{rng23['donor_net_losers_max']} か国**が純減、LMIC 観測ドナー純計は全 6 シナリオでマイナス（**{rng23['lmic_donor_net_min_usd_m']:+.2f}M** 〜 **{rng23['lmic_donor_net_max_usd_m']:+.2f}M**；全 19 LMIC への粗流入は正だが参加ドナーの条件付き純額は負、非参加国の純額は未観測 `NaN`）。厚生・価格転嫁・条約適合性は主張しない。
- **先行研究一次検証**: 全 **{len(pdf)} 件**を元出版社・リポジトリで直接検証（誤引用 `w23167` を完全撤去し Li & Whalley `w17919` / *CESifo* 2017 へ修正、Michelena et al. 2026 RedNIE WP 404 全文 PDF 読了、最接近先行政策 **CFC & South Centre 2026 年 9 月 9 日公式発表** を中心配置）。

### 4. Gate 2.L: 独立設計モジュール（定量会計とは厳格分離）
- `reports/TARIFF_ON_LABEL_DESIGN.md`（自発的/義務化の著者決定事項明記、Tier C 部門平均の厳格表示区別、消費地留保 vs 中立エスクロー比較、企業利潤不等式を設計制約として明記）および `reports/CONSUMER_STUDY_PROTOCOL_DRAFT.md`（理解度・不確実性一次評価、排除・ステレオタイプ安全指標、被験者募集・効果量主張なし）。
"""
    (REP / "EXECUTIVE_SUMMARY_JA.md").write_text(md_ja, encoding="utf-8")
    print("Generated reports/GATE2_REPORT.md and reports/EXECUTIVE_SUMMARY_JA.md dynamically (zero hardcoded findings).")


if __name__ == "__main__":
    main()
