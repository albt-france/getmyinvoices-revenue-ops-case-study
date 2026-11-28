# Experiment readout: guided portal-setup e-mail (M13)

SIMULATED data, fictional scale. Query: `sql/11_experiment_readout.sql` → `data/output/experiment_readout.csv`,
`data/output/experiment_srm.csv`.

## Design
- **Change evaluated.** A "guided portal setup" e-mail sent during the trial, walking the user through connecting their
  first portals.
- **Assignment.** 50/50 random split of all new trials, **2026-03-02 to 2026-05-31** (`onboarding_variant` in product data).
- **Primary metric.** Trial-to-paid conversion (billing truth, trial end + 10 days). **Secondary.** Activation
  (≥ 3 portals connected in the first 7 days).
- **Pre-registered slices.** Company size 0-49 vs 50+ staff (the e-mail targets firms without an IT contact).
- **Method.** Difference of proportions with a 95 % normal-approximation CI; sample-ratio mismatch (SRM) chi-square test.

## Results

| Slice | Control (n) | Treatment (n) | Conversion control | Conversion treatment | Difference | 95 % CI | Activation difference |
|---|---:|---:|---:|---:|---:|---|---:|
| All trials | 2,382 | 2,406 | 17.0 % | 19.9 % | +2.9 pts | [+0.7, +5.1] | +23.0 pts |
| **0-49 staff** | 1,955 | 1,973 | 12.8 % | 16.6 % | **+3.8 pts** | **[+1.6, +6.0]** | +28.4 pts |
| 0-9 staff | 1,330 | 1,330 | 7.3 % | 10.3 % | +3.0 pts | [+0.9, +5.2] | +32.0 pts |
| 10-49 staff | 625 | 643 | 24.6 % | 29.7 % | +5.1 pts | [+0.2, +10.0] | +20.6 pts |
| **50+ staff** | 427 | 433 | 36.3 % | 34.9 % | **-1.4 pts** | [-7.8, +5.0] | -1.6 pts |

- **Validity.** Treatment share 50.25 %, SRM chi² = 0.12: no sample-ratio mismatch.
- **Mechanism.** In 0-49 the e-mail raises activation by 28.4 pts and conversion by 3.8 pts: about **13.3 pts of
  conversion per extra activated trial** (Wald ratio). That is close to the 14.4-pt segment-adjusted observational gap
  and well below the 21.5-pt raw gap (`activation_gap.csv`): part of the "activation effect" seen in dashboards is
  company size.
- **50+ staff.** No detectable effect; these firms already activate without help.

## Decision
**Extend the guided-setup e-mail to every trial with 0-49 staff; do not send it to 50+.** Expected impact €33,745 MRR
after 12 monthly cohorts (€13,979-€53,422), see `impact_and_prioritisation.md`.

## Follow-up plan
1. Keep a **10 % holdout** of 0-49 trials for 12 weeks after the roll-out.
2. Weekly readout of conversion (complete cohorts only) and activation, treatment vs holdout.
3. Keep the roll-out if the holdout gap is above **+1.5 pts** at week 8; stop and investigate if the CI includes 0 at week 12.
4. Guardrails: 90-day logo churn of converted accounts and support tickets per trial must not rise versus the holdout.
5. Re-test for 50+ staff only with a different treatment (e.g. a call offer), since the e-mail had no effect.
