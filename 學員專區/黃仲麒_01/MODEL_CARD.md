# Model Card — IT Job Family Classifier (G3-A)

## 1. Model Overview
- **Model Name:** `job_family_classifier_g3a.pkl`
- **Architecture:** `LinearSVC (C=0.3)` wrapped with `CalibratedClassifierCV` (Sigmoid probability calibration)
- **Task:** Multi-class classification across **6 IT Job Families**
- **Primary Extension:** `RidgeCV` regression on US valid salary subset (`n = 7,635`) for controlled marginal salary premium estimation

## 2. Training & Evaluation Data
- **Source Dataset:** Kaggle *1.3M LinkedIn Jobs & Skills (2024)* (`1,348,454` raw postings)
- **Data Governance Pipeline:** 5-stage funnel filtering (inner join with skills, IT whitelist, cross-field noise removal, near-zero variance feature drop)
- **Final Modeling Corpus (v4):** `72,700` IT job postings
- **Leakage-Free Split:** Stratified 80/20 split
  - **Train Set:** `58,160` rows (all `min_df=100` vocabulary selection, IDF fitting, and CV strictly confined here)
  - **Hold-out Test Set:** `14,540` rows (isolated for single final evaluation)

## 3. Feature Schema (G3-A, 1,595 Dimensions)
- **Track A — Certifications & Management Frameworks (44 dims):** Binary (`0/1`) regex-extracted features (`cert_*`, `std_*`); zero-variance feature `std_ISO_42001` automatically dropped.
- **Track B — Practical Skills (1,551 dims):** L2-normalized TF-IDF matrix (`min_df=100` on training corpus).

## 4. Hold-out Test Performance (`n = 14,540`)
| Metric | Score | Notes |
| :--- | :---: | :--- |
| **Macro F1-Score** | `0.7741` | Equal-weighted average across all 6 IT job families |
| **Accuracy** | `0.7801` | Overall classification accuracy |
| **Log Loss** | `0.6763` | Calibrated probability quality |
| **Threshold Sensitivity (`α = 0.40`)** | `80.36%` Acc / `94.41%` Cov | Production retains 100% coverage to avoid dead-end UX |

### Feature Ablation (5-Fold CV, LogisticRegression Baseline)
- Certifications/Frameworks only (44 dims): Macro F1 = `0.2758`
- Practical Skills only (1,551 dims): Macro F1 = `0.7369`
- Dual-Track Fusion (1,595 dims): Macro F1 = `0.7486`

## 5. Intended Use, Limitations & Boundaries
- **Intended Use:** Career exploration, competency gap analysis, and decision support for IT professionals and career transitioners.
- **Key Limitations:**
  - Model probabilities reflect similarity to historical job-posting feature distributions, not hiring probability.
  - Salary insights (`n = 7,635`) are strictly scoped to the **United States** market and must not be extrapolated directly to Taiwan or other regions.
  - Future validation roadmap: `GroupKFold` (by company) and `Time-based Split` (by `first_seen`) to further guard against template repetition and temporal drift.
