# Gate 1.1 Data Provenance & Edition Freeze Report

## 1. Edition Freeze Decision

- **Frozen Primary Edition**: **OECD Inter-Country Input-Output (ICIO) Tables, 2025 edition (regular, SML)**, reference year **2022**, paired with **OECD TiVA 2025 edition v1.1** (`DSD_TIVA_FDVA@DF_FDVA,1.1` and `DSD_TIVA_MAINLV@DF_MAINLV,1.1`).
- **Rationale**:
  1. Direct edition consistency with Gate 0's 81-cell TiVA 2025 v1.1 extraction (no version splicing between matrices and benchmark totals).
  2. Coverage: **80 individual economies + 1 Rest of World (`ROW` / `WXD`) = 81 areas × 50 ISIC Rev.4 industries = 4,050 country-industry rows/columns**, plus explicit `TLS` (taxes less subsidies on products), `VA` (value added at basic prices), `OUT` (gross output), and 6 separate final-demand columns per area (`HFCE`, `NPISH`, `GGFC`, `GFCF`, `INVNT`, `DPABR`).
  3. **2026 edition comparison (`ReadMe_ICIO2026_small.xlsx` inspected)**: OECD ICIO 2026 regular expands to 96 areas by adding **3 individual countries** (`KEN`, `MUS`, `ZMB`) and splitting the former `ROW` into **12 regional sub-aggregates** (`A2, A7, A9, E, F4, F6, O, S2, S3, S4, S7, S8`) plus residual `ROW`. Because the 12 new blocks are regional aggregates (not individual countries) and Gate 0 was anchored on 2025 v1.1, Gate 1 freezes **2025 regular ICIO + TiVA 2025 v1.1** for strict edition consistency, and documents 2026 edition (and Eora2 pending academic license verification) as Gate 2 robustness/coverage extensions.
- **Note on supplementary background**: `GLOBAL_VAT_ORIGIN_TIVA_GATE0_CHATGPT_PROMPT` was not included in the provided attachments; its contents are not fabricated and are recorded as unavailable.

## 2. Gate 0 81-Cell Independent Raw SDMX XML Verification

- Raw SDMX XML retrieved directly via HTTP 200 (`data/raw/gate0_sdmx_tiva2025_v1_1.xml`, 41,599 bytes, SHA-256 `610c9624baa9ce7bcaaceaea46cffb18968356c3ee5f934fddb3d86c0f184bf5`).
- Comparison against Gate 0 browser-extracted CSV (`gate0_archive/gate0/data/oecd_fdva_2022_browser_extract.csv`, SHA-256 `944f4c81fd4712b5b2a43df52b643e4c0a9dd37932e1bd5cf432aa50e4e843f8`):
  - **Status**: `PASS_EXACT_81_OF_81`
  - **Exact matches**: **81 / 81**
  - **Maximum absolute difference**: `0` USD million.
- Full 81-cell comparison table: `outputs/GATE0_REPLICATION.csv` and `outputs/GATE0_REPLICATION.log`.

## 3. Acquisition & Failure Exposure Log

- `webfs-sti.oecd.org` ZIP files returned HTTP 403 (Cloudflare challenge) to direct `curl`; acquired original untouched bytes via Chrome browser download (`2016-2022_SML.zip`, 166,241,019 bytes) and verified ZIP extraction of `2022_SML.csv` (90,120,552 bytes).
- `sdmx.oecd.org` APIs returned HTTP 200 directly for TiVA 2025 v1.1 (`FDVA` 82×82 in two 41×82 batches = 6,724 cells, zero truncation; `CONS_VA`) and Global Revenue Statistics v2.1 (`T_5111`, `S13`, `USD` and `PT_B1GQ`).
- **IMF GFS / WoRLD cross-check attempt**: `dataservices.imf.org/REST/SDMX_JSON.svc/Dataflow` returned empty/timeout, and `imf.org/external/datamapper/api/v1/indicators` contains macro WEO series only (no VAT-only GFS 11411 series). Recorded openly as unavailable via automated API; OECD Global Revenue Statistics `T_5111` (`S13`, General Government, strictly VAT-only, excluding `5110`/`5112` sales taxes) is used as the primary observed VAT receipt source, cross-checked internally against `PT_B1GQ × WDI GDP`.

## 4. Coverage by Historical World Bank Income Group (2022) and VAT Status

- Historical 2022 income classification from World Bank `OGHIST.xlsx` (Country Analytical History, calendar year 2022 column):
  - **LIC**: 1 country (`COD` — Democratic Republic of the Congo; **only 1 LIC in OECD ICIO 2025** — no global LIC generalization is possible!)
  - **LMIC**: 19 countries
  - **UMIC**: 16 countries
  - **HIC**: 44 countries
  - **UNCLASSIFIED**: 0 (`TWN` — Chinese Taipei, not classified in World Bank OGHIST)
  - **RESIDUAL_REGION**: 1 (`ROW` — not assigned an income class or fiscal aggregate)

### Cross-tabulation: Income Group × VAT Status (2022)

```
vat_status       CONFIRMED_NON_VAT_NOT_IN_OECD_5111  CONFIRMED_NON_VAT_ZERO_OECD_5111  MISSING_IN_OECD_5111  OBSERVED_POSITIVE_OECD_5111  RESIDUAL_REGION
wb_income_2022                                                                                                                                           
HIC                                               2                                 1                     4                           37                0
LIC                                               0                                 0                     0                            1                0
LMIC                                              0                                 0                     4                           15                0
RESIDUAL_REGION                                   0                                 0                     0                            0                1
UMIC                                              0                                 1                     2                           13                0
```

- **Confirmed non-VAT jurisdictions in 2022** (not included as positive VAT donors; US state sales taxes are NOT treated as VAT):
  - `USA` (OECD 5111 = 0.0, `OBS_STATUS=A`; no national VAT, subnational retail sales tax only)
  - `MYS` (OECD 5111 = 0.0, `OBS_STATUS=A`; GST repealed in 2018, replaced by SST)
  - `BRN`, `HKG` (no national VAT; absent from OECD 5111)
- **VAT/GST countries missing from OECD 5111 S13 2022** (10 countries; never imputed as zero):
  - `ARE, BLR, CYP, IND, JOR, MMR, RUS, SAU, STP, TWN`.

## 5. Raw Data Manifest Summary

| File | Size (bytes) | SHA-256 (prefix) | Excluded from Git/ZIP |
|---|---:|---|---|
| `data/raw/2016-2022_SML.zip` | 166,241,019 | `46db55c45747e26d...` | True |
| `data/raw/2022_SML.csv` | 90,120,552 | `fbab8fd2727bda9f...` | True |
| `data/raw/ReadMe_ICIO2025_small.xlsx` | 328,422 | `dec015b4d8919060...` | True |
| `data/raw/ReadMe_ICIO2026_small.xlsx` | 324,512 | `2808e636bcf94390...` | True |
| `data/raw/gate0_sdmx_tiva2025_v1_1.xml` | 41,599 | `610c9624baa9ce7b...` | True |
| `data/raw/tiva2025_v1_1_fdva_82x82_part1_2022.csv` | 272,148 | `7d24ff075127b2de...` | True |
| `data/raw/tiva2025_v1_1_fdva_82x82_part2_2022.csv` | 271,926 | `a88f0ba6e0184268...` | True |
| `data/raw/tiva2025_v1_1_consva_2022.csv` | 8,649 | `9a6f0e0d183a3263...` | True |
| `data/raw/oecd_rev_global_5111_s13_usd_2022.csv` | 44,927 | `1ffe99bbd10d01c8...` | True |
| `data/raw/oecd_rev_global_5111_s13_pctgdp_2022.csv` | 46,276 | `3e5a7e8f0a7986d1...` | True |
| `data/raw/wdi_gdp_2022.json` | 56,395 | `d0439757ef9c6bd8...` | True |
| `data/raw/wdi_pop_2022.json` | 53,608 | `df31912273b41667...` | True |
| `data/raw/OGHIST.xlsx` | 116,890 | `17eb9e67b2eaf7d4...` | True |
| `data/raw/lit_api/literature_verification_raw.json` | 35,538 | `a5a38a27432e3173...` | True |
| `data/gate0_reference/oecd_fdva_2022_browser_extract.csv` | 1,465 | `944f4c81fd4712b5...` | False |

Full manifest with complete SHA-256 hashes and URLs: `outputs/DATA_MANIFEST.json` and `outputs/DATA_MANIFEST.csv`.
