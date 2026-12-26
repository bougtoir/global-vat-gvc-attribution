# Gate 1.0 Literature Search Log

- **Date (UTC)**: 2026-12-15T14:25:04.406928+00:00
- **Databases / APIs queried**: Crossref REST API (`api.crossref.org/works`), OpenAlex REST API (`api.openalex.org/works`), Web search (official sites: `common-fund.org`, `southcentre.int`, `oecd.org`, `rednie.eco.unc.edu.ar`, `ideas.repec.org`, `doi.org`).
- **Scope & inclusion**: Origin vs. destination VAT revenue allocation, cross-border VAT revenue recycling, interjurisdictional VAT clearing (VIVAT/CVAT/ICMS/HST), MRIO/TiVA value-added trade accounting, subnational MRIO indirect-tax allocation, and global formulary tax allocation as adjacent benchmark.
- **Exclusions**: Purely domestic household VAT regressivity without cross-border allocation, pure corporate income tax studies unrelated to cross-border revenue sharing, and non-fiscal trade studies.
- **Limitations**: Direct subscription queries to EconLit and Scopus were not executed in this environment; OpenAlex and Crossref provide broad open bibliographic coverage, supplemented by targeted web searches on official policy domains (`common-fund.org`, `southcentre.int`). Absence of a matching study in these queries is **not** proof of absolute novelty.

## 1. Targeted Web Queries (2026-12-15 UTC)

| # | Query | Target / Domain | Key outcome |
|---|---|---|---|
| W1 | `"Cross-Border VAT Revenue Recycling" "Common Fund" OR "South Centre" concept paper OR presentation OR PDF` | General web | Confirmed CFC/South Centre 9 Sep 2026 webinar announcement and LinkedIn posts; **no public PDF of the concept paper or workshop slides found**. |
| W2 | `filetype:pdf "Cross-Border VAT Revenue Recycling" OR "VAT revenue recycling" "Common Fund" OR "South Centre"` | General web (PDF) | No public PDF of the CFC/South Centre VAT concept paper found. |
| W3 | `"VAT" "revenue recycling" OR "concept paper" OR "avocados"` | `common-fund.org` | Found 9 Sep 2026 webinar report, 17 Oct 2025 CFC–South Centre meeting note, and 23 Jun 2025 Humanizing Value Chains Concept Note PDF; no VAT concept paper PDF posted. |
| W4 | `"VAT" "revenue recycling" OR "value chains" OR "Common Fund"` | `southcentre.int` | No 2026 VAT revenue recycling concept paper or slides posted on South Centre website. |
| W5 | `"Bye Bye Cascada" "Herrera" OR "Michelena" OR "Elosegui" MRIO VAT Argentina` | General web | Located full working paper: Michelena, Elosegui & Herrera-Gómez (Aug 2026), RedNIE WP No. 404 (`rednie.eco.unc.edu.ar/files/DT/404.pdf`) and Research Square preprint (`doi:10.21203/rs.3.rs-10921806/v1`). Confirmed subnational Argentina 5-region x 20-sector turnover-tax-to-VAT replacement, not international VAT clearing. |
| W6 | `"VAT" "revenue" "redistribution" OR "allocation" "multi-regional input-output" OR "MRIO" OR "TiVA" "global value chains"` | General web | No global all-sector MRIO 3-way (D/S/O) VAT revenue redistribution paper found. Found Djob (2025) theoretical 2-country optimal commodity tax WP and Eurostat (2024) GVC business statistics framework. |
| W7 | `"origin principle" "VAT" "global value chains" OR "input-output" "upstream" revenue sharing countries` | General web | Found ITPF (2025/2026) theoretical upstream monopolist paper (`10.1007/s10797-025-09915-7`), World Bank Brazil ICMS note, and Michelena et al. (2026). No global MRIO VAT clearing paper. |
| W8 | `"VAT" "revenue sharing" OR "fiscal transfers" "value added" "input-output" "developing countries" OR "producer countries"` | General web | Found domestic central-local VAT sharing papers (China 2016 reform, Pakistan GST, theoretical derivation sharing). No global MRIO cross-border VAT clearing study. |

## 2. OpenAlex API Queries (`api.openalex.org/works`)

| Query ID | Search string | Total OpenAlex hits | Top-10 screening outcome |
|---|---|---:|---|
| `oa_q1_vat_mrio_redistribution` | `value+added+tax+revenue+redistribution+multi-regional+input-output+global+value+chains` | 9855 | Screened top 10 by relevance; no direct global MRIO VAT revenue redistribution duplicate found. |
| `oa_q2_origin_vat_gvc` | `origin+principle+VAT+revenue+allocation+global+value+chains` | 4116 | Screened top 10 by relevance; no direct global MRIO VAT revenue redistribution duplicate found. |
| `oa_q3_vat_revenue_recycling` | `cross-border+VAT+revenue+recycling+producer+countries` | 2217 | Screened top 10 by relevance; no direct global MRIO VAT revenue redistribution duplicate found. |
| `oa_q4_upstream_vat_allocation` | `upstream+value+added+tax+revenue+sharing+international+trade` | 32989 | Screened top 10 by relevance; no direct global MRIO VAT revenue redistribution duplicate found. |
| `oa_q5_destination_origin_fiscal_clearing` | `destination+origin+VAT+fiscal+clearing+international+trade+balance` | 858 | Screened top 10 by relevance; no direct global MRIO VAT revenue redistribution duplicate found. |

## 3. Forward Citation Check — Li & Whalley (2017) (`10.1093/cesifo/ifw013`)

- OpenAlex citing works count: **2**
- (2025) ЧИННИКИ РИНКОВОЇ РІВНОВАГИ ТА ЕКОНОМІЧНИЙ ДОБРОБУТ — `https://doi.org/10.32689/2523-4536/77-5` (not a global MRIO VAT clearing study)
- (2024) Studying the Impact of GST Adoption on Performance of Small-Scale Businesses in India: An Empirical Analysis Using Partial Least Squares Structural Equation Modeling — `https://doi.org/10.52783/eel.v14i3.1787` (not a global MRIO VAT clearing study)

## 4. Gate 1.0 Novelty Assessment

- **Closest five works**:
  1. **CFC & South Centre (9 Sep 2026)** — closest policy proposal (ex-post recycling of a share of destination VAT to producing countries without redesigning VAT). Concept paper is **UNAVAILABLE** publicly, leaving disclosed residual uncertainty on any undisclosed allocation formula.
  2. **OECD (2017) International VAT/GST Guidelines** (`10.1787/9789264271401-en`) — establishes origin vs. destination allocation principles; origin-based attribution is NOT claimed as our invention.
  3. **Li & Whalley (2017)** (`10.1093/cesifo/ifw013`) — CGE simulation of coordinated indirect tax regime switches across China, Germany, and the US; not a global 80-economy MRIO three-way (D/S/O) decomposition or ex-post clearing rule.
  4. **Baer, Summers & Sunley / IMF (1996)** (`10.5089/9781451978551.001`) — regional CIS analysis of origin vs. destination VAT and raw-material exporter effects; no global MRIO third-country upstream attribution.
  5. **Michelena, Elosegui & Herrera-Gómez (2026)** (`10.21203/rs.3.rs-10921806/v1`, RedNIE WP 404) — closest methodological MRIO analogue, but strictly subnational within Argentina (5 regions x 20 sectors, replacing cascading turnover tax IIBB with provincial VAT).
- **Exact remaining contribution**: Global 80-economy + ROW, 50-sector MRIO household-consumption decomposition `E_{ikj}` comparing destination (D), direct final supplier (S), and full VA origin (O) on identical pools, explicitly isolating foreign third-country upstream contributions (`i != j, i != k`), gross vs. net fiscal balances, and observed general-government VAT receipt pools (OECD 5111) across historical World Bank income groups.
- **Gate 1.0 Verdict**: **PARTIAL** (no direct duplicate found; proceed to empirical Gate 1.1–1.4, while disclosing CFC/South Centre concept paper unavailability as residual novelty uncertainty).

## 5. Gate 1.5 Verification Depth Disclosure
- Gate 1 / 1.5 bibliographic verification confirms DOIs, publication metadata, forward citation counts, and public abstracts via persisted Crossref/OpenAlex snapshots (`data/raw/lit_api/literature_verification_raw.json`, preserved unless `--overwrite`).
- Full-text equation-by-equation auditing of `Keen & Smith (1996)`, `Keen (2000)`, `Li & Whalley (2017)`, and `Michelena, Elosegui & Herrera-Gómez (2026)` is explicitly recorded as **not yet completed in Gate 1.5** and scheduled as a prerequisite at Gate 2 start (`reports/GATE2_MINIMAL_PLAN.md`).
