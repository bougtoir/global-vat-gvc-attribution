# Consumer Study Protocol Draft: Value-Added Contribution Labels & Perceived Interdependence

> **Ethics & Governance Notice (Design-Only Draft)**: This is a **pre-registerable research protocol draft** (Gate 2.L). **No human participants have been recruited, no survey has been fielded, and no empirical effect sizes have been invented.** Any future data collection requires formal IRB/ethics approval, pre-registration on an open registry (e.g., OSF / AsPredicted), and explicit author approval.

---

## 1. Research Objective & Core Epistemic Principle

- **Objective**: Test how presenting product-level global value-added (VA) contribution shares — with and without explicit uncertainty (`Unverified`) and fiscal-clearing explanations — affects consumer comprehension, calibration of supply-chain uncertainty, perceived economic interdependence, and unintended nationalist/boycott reactions.
- **Core Epistemic Principle**: Whether VA visibility reduces perceived national barriers is a **testable empirical hypothesis, not an established effect**. Bidirectional hypotheses (positive, negative, and null effects) are pre-specified symmetrically.

---

## 2. Experimental Design (Pre-Registerable Multi-Arm + Optional Factorial)

### 2.1 Primary Label Factor (4 Arms, Between-Subjects Randomized)
Participants evaluate realistic, **fictional** multi-country consumer products (e.g., electronics, apparel, household appliance — explicitly randomized across product categories and country mixes to avoid single-country confounding):

1. **Arm 0 — Control (`Made in X`)**: Standard single-country statutory origin label (e.g., *"Made in Vietnam"*).
2. **Arm 1 — Multi-Location Assembly/Design**: Qualitative multi-country statement without numeric VA shares (e.g., *"Designed in Japan, components from Korea, assembled in Vietnam"*).
3. **Arm 2 — VA Contribution Label (Point Shares Only)**: Numeric VA percentages summing to 100% (e.g., *Japan 48%, Vietnam 32%, Korea 20%* — fictional stimulus without uncertainty disclosure).
4. **Arm 3 — VA Contribution + Uncertainty Label**: Numeric VA percentages including an explicit `Unverified` residual and audit-tier badge (e.g., fictional mock stimulus: *Japan 42%, Vietnam 28%, Korea 18%, Unverified 12%; Audit Status: Tier B*, with neutral footnote stating that `Unverified` reflects measurement limits, not wrongdoing).

### 2.2 Optional Factorial Factor (2 Levels, Crossed with Arms 0–3)
- **Fiscal Explanation Absent (0)**: Label shown alone.
- **Fiscal Explanation Present (1)**: Neutral 3-sentence factual box explaining that under a hypothetical ex-post VAT clearing mechanism, a small fraction \(\lambda\) of destination VAT receipts could be shared with contributing upstream countries without changing the retail price or statutory VAT rate paid at checkout.

---

## 3. Outcome Measures

### 3.1 Primary Outcomes (Confirmatory)
1. **Supply-Chain Comprehension Score (`Primary-1`)**: Objective multi-item quiz measuring whether respondents accurately recognize (a) that multiple countries contributed to the product's value, (b) the distinction between final assembly location and upstream VA origin, and (c) that the destination retail price includes embedded foreign services/components.
2. **Uncertainty Calibration (`Primary-2`)**: Accuracy of respondents' subjective confidence intervals / recognition of what `Unverified 12%` means (distinguishing measurement uncertainty from corporate wrongdoing or illegal origin).

### 3.2 Secondary Outcomes (Confirmatory / Exploratory)
3. **Perceived Economic Interdependence**: Multi-item validated scale of perceived cross-border production interdependence.
4. **Social Distance & Perceived National Barriers**: Adapted Bogardus social-distance / perceived-barrier items toward contributing producer countries.
5. **Attitudes Toward Foreign Producers & Workers**: Perceived fairness of recognizing upstream contributors.
6. **Purchase Intention & Willingness-to-Pay (Hypothetical)**: Standard 7-point purchase-intention item (explicitly noting hypothetical bias).

### 3.3 Unintended-Effect & Risk Safeguard Outcomes (Mandatory)
7. **Consumer Nationalism / Country-of-Origin Boycott Activation**: Explicit test of whether showing country percentages *increases* ethnocentric preference, stereotyping, or rejection of specific countries (adverse effect monitoring).
8. **Misleading Certainty / Suspicion Bias**: Test of whether Arm 2 (point shares without `Unverified`) induces false certainty, and whether Arm 3 (`Unverified 12%`) triggers unwarranted suspicion of fraud despite the neutral footnote.
9. **Cognitive Burden & Privacy/Compliance Perception**: Self-reported label clutter, decision fatigue, and perceived compliance burden on small producers.

---

## 4. Bidirectional Hypotheses, Nulls, and Multiplicity Control

- **H1 (Comprehension — Directional with Null)**: Arms 2 and 3 may increase objective comprehension relative to Arm 0 (`H1a`), show no difference (`H0`), or decrease comprehension via information overload (`H1b`).
- **H2 (Uncertainty Calibration — Arm 3 vs. Arm 2)**: Arm 3 may improve uncertainty calibration (`H2a`), show no difference (`H0`), or trigger unwarranted suspicion of wrongdoing (`H2b`).
- **H3 (Perceived National Barriers / Interdependence — Strictly Bidirectional)**: VA labels may *reduce* perceived national barriers by highlighting shared production (`H3a`), leave them unchanged (`H0`), or *increase* nationalist/boycott salience by making foreign shares explicit (`H3b`).
- **Multiplicity Control**:
  - Primary outcomes (`Primary-1`, `Primary-2`) are tested using **Holm-Bonferroni** family-wise error rate control at \(\alpha = 0.05\) across pre-specified pairwise contrasts (Arm 3 vs. Arm 0, Arm 2 vs. Arm 0, Arm 3 vs. Arm 2).
  - Secondary and unintended-effect outcomes are adjusted using **Benjamini-Hochberg FDR** (\(q = 0.05\)), with adverse-effect (boycott/stereotyping) tests reported prominently regardless of statistical significance.

---

## 5. Pilot Study, Power Design (No Invented Effect Sizes), and Ethics

1. **Two-Stage Pilot -> Main Study Architecture**:
   - **Stage 1 (Internal Pilot, \(n_{\text{pilot}}\) TBD after IRB)**: Assess item clarity, manipulation-check pass rates, comprehension-score variance \(\hat{\sigma}^2\), and response times. Pilot data are excluded from confirmatory main-study inference.
   - **Stage 2 (Main Study Sample Size via MDE Framework)**: Rather than assuming an invented Cohen's \(d\), sample size \(N\) will be determined from the pilot-estimated variance \(\hat{\sigma}^2\) to achieve 80%–90% power at Holm-adjusted \(\alpha\) for a pre-registered Minimum Detectable Effect (MDE) chosen by the authors prior to main-study launch.
2. **Pre-Specified Exclusions & Attention Checks**: Pre-treatment attention check only (no post-treatment conditioning that induces collider bias); intent-to-treat (ITT) primary analysis with sensitivity check for speeders.
3. **Ethics, Consent, and Data Protection**:
   - Full informed consent; explicit debriefing stating that all product labels and VA percentages shown are **fictional research stimuli** (no deception about real brands).
   - No personally identifiable information (PII) collected; anonymized replication dataset archived under IRB-approved terms.
   - **No recruitment or fielding permitted before IRB approval and explicit author sign-off.**
