# cashback-uplift-biased-vs-rct

**Who should get a cashback offer?** I learn causal (uplift) models from a **biased campaign log**, then evaluate them once, under a pre-registered plan, on a **randomized experiment** that is never used for tuning.

Data: the public Lazada voucher dataset (DESCN, KDD 2022). It is used as a stand-in for a bank cashback campaign, and every number below belongs to that voucher setting.

**TL;DR**
1. **Campaign logs mislead.** Treated vs untreated differ by 4.72 pp. Even after causal adjustment, the estimate is about 2× what the experiment measures (0.84 vs 0.37 pp).
2. **Model targeting beat random targeting** under the locked rule: +0.126 pp, CI [0.033; 0.224]. The result is **not robust** if the experiment was randomized by user, and the uplift model was **not distinguishable** from a plain purchase-propensity model.
3. **Profitability is set by the cashback level.** Cashback per purchase must stay below ≈10% of the margin per purchase. Targeting by purchase propensity lowers that threshold, because it rewards more people who would have bought anyway.

*Units: **pp** = percentage points of purchase rate = extra buyers per 100 customers.*

## Results in one screen
| Question | Answer | Source |
|---|---|---|
| Does the campaign log tell the truth about the offer's effect? | **No.** Treated vs untreated differ by **4.72 pp**. AIPW on the same log gives **0.53 pp**, but that is a different population. Reweighted to the experiment's population, AIPW gives **0.84 pp**, against **0.37 pp** [0.20; 0.54] measured by the experiment. | [`ate.md`](reports/ate.md) |
| Primary (pre-registered): does targeting the top 30% by a DR-learner beat random targeting? | **+0.126 pp**, 95% CI [0.033; 0.224]. That is a **win** under the locked rule: about 2.1× the incremental purchases of random targeting at the same budget (ratio CI [1.3; 3.1]). But it is **not robust**: if rows are clustered by user (see Limitations), the CI touches 0 already at design effect 2 ([−0.006; 0.264]). | [`evaluation.md`](reports/evaluation.md) |
| Is the uplift model better than a plain purchase-propensity model, P(buy)? | **Not distinguishable.** DR-learner vs P(buy): **−0.002** [−0.092; 0.099]. This experiment cannot detect differences smaller than about 0.13 pp, so this is *no evidence of a difference*, not evidence of equality. | [`evaluation.md`](reports/evaluation.md) |
| Other secondary comparisons (Holm-adjusted) | T-learner vs random, and DR-learner at 10% and 50% budgets: none rejected (50%: raw p 0.032 → Holm 0.128). | [`evaluation.md`](reports/evaluation.md) |
| Where is the uplift? (descriptive, GATES) | It rises with the DR score: top quintile 1.09 pp [0.56; 1.66], 4th 0.37 [0.03; 0.72], bottom three 0.12–0.18 pp (CIs include 0). Relative lift is wide and uneven across quintiles (DR: +4% to +15%; P(buy): +8% to +44%), so the data do not pin down whether uplift is proportional to base rate. | [`evaluation.md`](reports/evaluation.md) |
| Placebo (pre-registered) | Permuting treatment 200 times: mean gain **0.000** [−0.095; 0.098]. Pass. This checks the *estimator* only. It cannot detect leaky scores; that protection comes from the design (the models never read experiment labels, enforced by a test). | [`placebo.md`](reports/placebo.md) |
| Is the offer profitable? | Only if cashback per purchase is below **≈10% of the margin per purchase** (random: 10.1% [5.6; 14.5]; DR top 30%: 11.8%; P(buy) top 30%: 8.8%). Of 100 rewarded buyers, about 10 buy *because of* the offer. Profit differences between models have wide CIs (DR vs P(buy) in an illustrative scenario: +69M VND per 1M customers, CI [−17M; 166M]). | [`money.md`](reports/money.md) |
| How big must the next test be? | To show "P(buy) targeting beats random" at the observed effect: about **260k customers** (50/50) or **510k** (85/15), randomized **by customer**. The observed effect is probably optimistic; at 0.08 pp, about **670k**. Detecting uplift beating P(buy) by 0.05 pp needs **1.3M**. | [`power.md`](reports/power.md) |

![Gain over random targeting by budget](reports/figures/budget_curve.png)

*Figures are labelled in Vietnamese. Lines: DR-learner (blue), T-learner (green), P(buy) (orange). Shaded bands are row-level 95% CIs; the dotted band is the DR-learner CI at design effect 4.*

## What I would tell a bank
1. **Do not judge campaigns by "treated vs untreated"** on targeted data. Here it gave 4.72 pp. Adjusting for 83 features brought it to 0.84 pp on the experiment's population, still about 2× the 0.37 pp the experiment measured.
2. **Keep a random 5–10% control group in every campaign.** It is the only cheap way to know the true effect.
3. **Set the cashback level first.** Profitability is decided by cashback ÷ margin per purchase (break-even ≈ 10%). The targeting model only moves this threshold a little.
4. **Do not default to the purchase-propensity model.** It ties the uplift model on incremental purchases, but when cashback is paid on every purchase, it rewards more customers who would have bought anyway (break-even 8.8% vs 10.1% for random). Choose the model on **profit**, not on purchases.
5. **Next test:** randomize by customer, measure profit (incremental purchases and cashback paid), lock the plan in advance, and size it for a conservative effect (about 260k–670k customers).

**Bank translation (illustrative assumptions).** The margin of a card purchase is roughly the interchange revenue on it. If cashback is a percentage of spend that exceeds that margin, the program loses money on the transaction itself, however well customers are targeted. It can then only be justified by longer-term value (activation, share of wallet, retention), which needs its own experiment.

## How the evaluation was protected
- **Pre-registration.** [`PREREG.md`](PREREG.md) fixes the estimand, the single primary comparison, the win rule, α, Holm for 4 secondary comparisons, model-selection rules (≤ 12 configs, chosen on a train holdout) and the placebo.
  - Locked in commit `0367556`. `make` refuses to run if any of these hold:
    - sections 1–10 differ from that commit;
    - the change log (§11) was edited rather than appended to;
    - the config differs from the LOCKED block;
    - the seed or the pinned values were changed.
- **Not a blind confirmation.** The primary comparison and the 30% budget were chosen after exploratory results on this same experiment had been seen (PREREG §10). The final run re-tests a fixed pipeline on the same data. Its policy-gain estimates came out lower than the exploratory ones (DR vs random 0.17 → 0.126).
- **Amendments appended to §11** (`6569ba1`, `164fe8d`, `9f11b1f`) before the policy evaluation (Step 8), but after the experiment's average effect had been seen (Step 5). They covered:
  - the computation details;
  - reporting under design effects;
  - dropping a leakage-prone step.
- **Evaluation code committed before it ran** (`0e93aad`); results in `93606f3`.
- **Changes after the evaluation are logged in §11.5.** They complete the reporting and correct some interpretations; no reported number changed. Re-running gives byte-identical reports.
- **Structured review from four perspectives** (statistics, pre-registration audit, engineering, hiring manager), once before and once after the evaluation. It found no numerical errors in the estimators. It did change how several results are reported; the corrections are listed in §11.5.

## Limitations
- **The "randomized" test set looks clustered.** A model predicts treatment from features with AUC 0.69 (0.50 after permuting labels). Feature imbalance between arms has 5.6× the variance that row-level randomization allows. As a rough *indicator*, not a bound, the design effect may be several-fold.
  - Likely cause: assignment per user, with several rows per user and no user ID. Estimates stay unbiased, but row-level CIs are too narrow.
  - Assignment that depends on features cannot be fully ruled out, although the selected sets are balanced on treatment share (|z| ≤ 1.72).
- **Treated share is 52.1%, not 50%.** The design ratio is not published, so a sample-ratio-mismatch check is not possible.
- **Two populations.** The campaign log and the experiment differ (domain AUC 0.69; base purchase rate 0.94% vs 3.33%). Conclusions apply to the experiment's population.
- **Poor overlap in the campaign log.** Only 47% of customers have a propensity in [0.05, 0.95].
- **No order values.** Money figures use stated assumptions; only the cashback/margin ratio is assumption-free. The scenario values were chosen after seeing the break-even point.
- **Anonymous features; a voucher is not a bank cashback.** The bank framing is an analogy.

## Reproduce
```bash
make setup      # venv + pinned packages (Python 3.10)
make all        # download → … → money, then tests: about 18 min, 3.1 GB peak RAM
git status      # reports/ must be unchanged
```
- Needs a **full git clone**: the lock check reads the lock commit. `--depth 1` and ZIP downloads will stop with a clear message.
- Or run single steps: `make download data prereg diagnose propensity ate learners evaluate power placebo money test`.
- Tests run on synthetic data with known answers and need no download; plain `pytest` works.

| Step | Command | Output |
|---|---|---|
| 1 Data + checksums | `make download data` | [`data_card.md`](reports/data_card.md) |
| 2 Pre-registration + planned power | `make prereg` | [`PREREG.md`](PREREG.md), [`prereg_power.md`](reports/prereg_power.md) |
| 3 Diagnostics (balance, shift, base rates) | `make diagnose` | [`diagnostics.md`](reports/diagnostics.md) |
| 4 Propensity, overlap, RCT assignment check | `make propensity` | [`propensity.md`](reports/propensity.md) |
| 5 ATE: naive / IPW / AIPW vs RCT | `make ate` | [`ate.md`](reports/ate.md) |
| 6 T-learner, DR-learner, P(buy) | `make learners` | [`learners.md`](reports/learners.md) |
| 8 The one evaluation on the RCT | `make evaluate` | [`evaluation.md`](reports/evaluation.md) |
| 9 Realised MDE, next-test sample size | `make power` | [`power.md`](reports/power.md) |
| 10 Placebo | `make placebo` | [`placebo.md`](reports/placebo.md) |
| 11 Money: break-even, profit under assumptions | `make money` | [`money.md`](reports/money.md) |

Step 7 (learners trained on the RCT) was dropped before evaluation; see PREREG §11.4. A one-page decision memo in Vietnamese is in [`MEMO.md`](MEMO.md).

## Data and licence
- Zhong et al., *DESCN: Deep Entire Space Cross Networks for Individual Treatment Effect Estimation*, KDD 2022 (arXiv:2207.09920).
- Downloaded from the scikit-uplift release. Both the scikit-uplift sha256 and the authors' md5 are verified.
- The data is **not** redistributed here; `make download` fetches it.
- Code: MIT ([`LICENSE`](LICENSE)). The licence covers the code only, not the dataset.
