# Tariff on Label: Formal Three-Layer Design Specification (Design-Only Module)

> **Module Separation Notice**: This document is a **strictly separate, design-only policy and information-architecture module** (Gate 2.L). It does **not** enter, modify, or contaminate the quantitative OECD ICIO / OECD `5111` VAT clearing estimates produced in Gate 1 and Gate 2.1–2.3. Whether product-level value-added visibility reduces perceived national barriers is treated as a **testable empirical hypothesis** (see `reports/CONSUMER_STUDY_PROTOCOL_DRAFT.md`), not an established effect. This is **not** a national-origin boycott proposal, a tax-rate optimization scheme, or a claim that sovereign fiscal revenues automatically benefit workers.

---

## 1. Three-Layer Architecture and Explicit Interfaces

To prevent confusion between supply-chain measurement, tax administration, and consumer communication, the system is separated into three decoupled layers with explicit interfaces:

| Layer | Name | Responsibility | Interface to Adjacent Layers |
|---|---|---|---|
| **Layer 1** | **Empirical Product-Level VA & Provenance Layer** | Estimates or verifies the geographic distribution of value added embodied in a product SKU (goods + services + transport + IP) over a defined reference period, plus explicit unverified residual share \(u \in [0, 1]\). | Outputs signed provenance vector \((w_1, \dots, w_M, u)\) with \(\sum_m w_m + u = 1\), audit tier, and reference period to Layers 2 and 3. |
| **Layer 2** | **Statutory Tax, Clearing & Audit Layer** | Operates macro/ex-post fiscal clearing of fraction \(\lambda\) of existing destination-collected VAT receipts without altering the firm-facing invoice-credit chain, enforcing anti-avoidance constraints and due-process appeals. | Consumes verified macro-MRIO weights (baseline) or audited Layer-1 weights (future optional extension); never grants tax advantages to unverified or concealed claims. |
| **Layer 3** | **Consumer-Facing Information Layer** | Displays verified value-added contribution shares, uncertainty/unverified residuals, and audit status to consumers in an informed-consumer, international-cooperation framing. | Read-only consumer of Layer-1 summary vector; strictly decoupled from statutory customs origin markings and punitive trade measures. |

---

## 2. Explicit Accounting Rules (Layer 1)

1. **Denominator**: Total value added embodied in the final consumer unit at basic prices (excluding destination-country statutory VAT itself to avoid circularity), normalized so \(\sum_{m=1}^{M} w_m + u = 100\%\).
2. **Double-Counting Prevention**: Each supply-chain tier reports *incremental value added* (output revenue minus purchased intermediate inputs, analogous to the VAT invoice-credit subtraction identity) rather than gross invoice values, preventing cumulative double counting across border crossings.
3. **Services, Transport, IP, and Returns**:
   - **Services & Transport**: International freight, insurance, wholesale/retail margins, and embedded software/engineering services are included as value-added inputs attributed to the jurisdiction where the service value added is generated (consistent with MRIO `E_{ikj}`), not collapsed into physical assembly.
   - **Intellectual Property (IP) & Royalties**: Treated under explicit arm's-length / economic-substance attribution rules; where IP residency is contested or opaque, the disputed portion is classified into **`Unverified`** rather than arbitrarily assigned.
   - **Returns & Refurbishment**: Period-level net sales accounting adjusts for product returns in the reference period.
4. **Rounding & Reference Period**: Percentages are rounded to whole integers (largest-remainder method summing strictly to 100%) with an explicit reference period (e.g., `FY2025` or `Rolling 4Q`).
5. **Audit Status Tiers (Strict Separation of Verified Product Provenance vs. Sector Benchmarks)**: Every label carries a machine-readable and human-readable audit tier:
   - `Tier A (Independently Audited Product Provenance)`: Third-party verified invoice-level VA trail for the specific SKU.
   - `Tier B (Supplier Self-Declared + Spot-Checked Product Provenance)`: Tier-1/Tier-2 SKU declarations with statistical audit.
   - `Tier C (Sector-MRIO Benchmark — NOT Product Provenance)`: Fallback to harmonized MRIO sector averages where firm-level SKU data are unavailable. **Hard display rule**: Tier C sector averages must **never** be presented as verified product origin; even under SME-accommodating regimes, any Tier C display must explicitly state **`sector benchmark, product origin unverified`** so consumers and auditors can never confuse industry averages with product-specific provenance.

---

## 3. Anti-Avoidance Incentive Design Constraint, Unverified Shares, and Due Process (Layer 2)

### 3.1 Incentive Design Constraint (Not a General Anti-Avoidance Theorem)
Let \(w^{\text{true}}\) be a product's true value-added vector and \((\tilde{w}, \tilde{u})\) be a firm's reported vector with unverified residual \(\tilde{u}\). Let \(\tau_j^{\text{VAT}}\) be the destination statutory VAT rate paid by the consumer.

1. **Fixed-Facts Statutory VAT Invariance**: Under the defined ex-post sovereign clearing mechanism, given fixed commercial facts, statutory destination VAT liability \(\tau_j^{\text{VAT}}\) owed by firms and consumers is unchanged by construction. **Scope boundary**: this is a definitional property of ex-post clearing under fixed facts — **not** a blanket guarantee that all forms of tax avoidance, profit shifting, customs misclassification, or strategic reporting are impossible.
2. **Firm Profit Inequality as a Design Constraint (Not a Derived Theorem)**: A well-designed clearing and audit regime aims to satisfy the *incentive design constraint*:
   \[
   \Pi(\text{conceal / artificial origin}) \le \Pi(\text{truthful disclosure}) - c_{\text{audit}}(\text{misstatement})
   \]
   **Explicit unmodeled factors**: This inequality does *not* automatically follow from unchanged \(\tau_j^{\text{VAT}}\) alone. Truthful disclosure carries positive compliance costs \(c_{\text{comp}} > 0\); firms may face non-VAT avoidance incentives (corporate income tax transfer pricing, customs tariffs, sanctions/export controls, reputational gaming); and destination governments themselves may face fiscal incentives if they benefit from opaque origin records.

### 3.2 Governance of Unverified Shares \(\tilde{u}\): Destination Retention vs. Neutral Reserve / Escrow
Because **uncertainty is not wrongdoing** (especially for SMEs and upstream commodity producers), assigning \(\tilde{u}\) requires guarding against information suppression by *both* firms and destination jurisdictions:

| Option for Unverified Share \(\tilde{u}\) | Mechanism | Firm Incentive Effect | Destination-Jurisdiction Incentive Effect |
|---|---|---|---|
| **Option 1: Destination Retention** | Destination \(j\) retains the clearing share corresponding to \(\tilde{u}\). | Firm gets no VAT rate reduction from concealment. | **Risk**: Destination \(j\) retains more revenue when upstream origin remains unverified, creating a potential sovereign disincentive to facilitate upstream verification. |
| **Option 2: Neutral Reserve / Escrow with Post-Audit Correction** | Clearing share for \(\tilde{u}\) is placed in a neutral multilateral escrow/reserve for a defined correction window; released to verified origins upon late audit evidence, or allocated by pre-agreed transparent fallback rule after window expiry. | Firm gets no VAT rate reduction and cannot direct \(\tilde{u}\) to a preferred haven. | Removes destination \(j\)'s direct windfall from keeping upstream shares unverified, while preserving due-process correction. |

*Institutional Toy Checks*:
- *Toy Case 1 (Pass-through re-invoicing via low-tax hub H with zero local VA)*: Under incremental-VA subtraction (Layer 1 Rule 2), hub H's output minus purchased input equals 0, so H receives 0% VA weight; misstating H's margin triggers audit penalty without lowering destination VAT.
- *Toy Case 2 (SME commodity supplier unable to document Tier-2 inputs)*: Unverified share \(\tilde{u} > 0\) is labeled honestly as `Unverified` (or `sector benchmark, product origin unverified` if Tier C is displayed), incurs zero punitive surcharge, and under Option 2 remains eligible for later correction when cooperative/registry evidence is filed.

3. **Administrative Costs, Correction & Appeal**:
   - SMEs and small-volume exporters may report `Unverified` or `Tier C` (`sector benchmark, product origin unverified`) without prohibitive compliance costs.
   - Firms and jurisdictions have a formal **correction and appeal procedure** with published timelines and independent review.

---

## 4. Legal Boundary Cases & Customs Origin vs. MRIO Direct Supplier `k`

| Concept | Definition | Relationship to Layer 1 / MRIO |
|---|---|---|
| **Customs / Legal Country of Origin** | Statutory non-preferential or preferential origin (e.g., substantial transformation / tariff-shift rule under WCO/WTO rules of origin). | Often assigns 100% of a product to the final assembly country; **distinct** from both MRIO `k` and VA origin `i`. |
| **MRIO Direct Supplier `k`** | Economy-industry supplying final demand `Y` in the ICIO table (includes domestic retail/wholesale/service wrappers in Set D). | **Not** identical to customs exporter or physical factory location. |
| **VA Origin `i` (Layer 1)** | Economy where primary factor income (labor + capital) is generated along the entire GVC. | Captures invisible upstream contributors (Set D and Set E) without invalidating statutory customs markings. |

- **Policy Adoption Mode — Open Author Decision (NOT Yet Selected)**:
  - **Option A (Voluntary / Pilot Standard)**: Coexists alongside mandatory statutory customs origin marks; lower immediate WTO TBT friction and allows empirical testing before scale-up, but faces partial adoption and self-selection.
  - **Option B (Mandatory Future Policy Regime)**: Uniform coverage across SKUs, but triggers stricter WTO TBT Agreement Articles 2.1–2.2 (non-discrimination and least-trade-restrictive necessity), SME compliance-cost, and domestic constitutional/labeling-law scrutiny.
  - *Status*: Neither option is pre-approved by the author; selection requires explicit author and legal-policy decision. **No claim of WTO or treaty compliance is made.**
- **High-Level Jurisdictional & Extra-Territorial Boundary Cases (Attribution Design Only — Unresolved Legal Questions Retained)**:
  - **High Seas & Exclusive Economic Zones (UNCLOS 1982)**: Resource extraction within an EEZ (UNCLOS Part V) maps to the coastal state's sovereign rights, whereas high-seas fishing/shipping/seabed activity (UNCLOS Part VII & Part XI) lacks a single territorial sovereign; attribution via flag state vs. operator tax residence vs. `Unverified / International Waters` remains an open legal-accounting choice.
  - **Special Treaty Territories (e.g., Svalbard Treaty 1920; Antarctic Treaty 1959)**: Special fiscal/non-sovereign regimes cannot be mechanically assigned to standard national VAT jurisdictions without primary treaty-law analysis; any disputed or non-sovereign production share should be tagged explicitly rather than silently folded into an arbitrary state.
  - **Offshore Platforms, Free Zones & Digital/Cloud Infrastructure**: Require economic-substance and statistical-residence definitions aligned with SNA 2008 / BPM6; specific jurisdictional edge cases remain **unresolved** in this design note and require dedicated international-law analysis (no avoidance techniques are discussed).

---

## 5. Fictional Mock Example (Illustrative Only — Not Empirical Data)

> *Note: The numbers below are a strictly **fictional mock example** for interface specification and consumer-study stimulus prototyping.*

```text
+----------------------------------------------------------+
|  GLOBAL VALUE-ADDED CONTRIBUTION (FICTIONAL MOCK SKU)    |
|  Reference Period: FY2025 | Audit Status: Tier B         |
+----------------------------------------------------------+
|  Japan       [################........]  42%             |
|  Vietnam     [###########.............]  28%             |
|  Korea       [#######.................]  18%             |
|  Unverified  [#####...................]  12%             |
|  ------------------------------------------------------  |
|  Total Embodied Value Added:            100%             |
|  * "Unverified" indicates upstream inputs without        |
|    audited firm-level origin records (not wrongdoing).   |
|  * Statutory customs mark remains unchanged.             |
+----------------------------------------------------------+
```

- **Framing Principle**: The label communicates **shared cross-border production and international interdependence** (informed-consumer and international-cooperation framing). It explicitly avoids boycott language, nationality rankings, or normative labels ("good/bad origin").
