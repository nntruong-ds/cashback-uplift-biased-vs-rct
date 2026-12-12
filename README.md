# cashback-uplift-biased-vs-rct

**Who should get a cashback offer?** I learn causal (uplift) models from a **biased campaign log**, then evaluate them once, under a pre-registered plan, on a **randomized experiment** that is never used for tuning.

Data: the public Lazada voucher dataset (DESCN, KDD 2022). It is used as a stand-in for a bank cashback campaign, and every number below belongs to that voucher setting.

## Results in one screen
| Question | Answer | Source |
|---|---|---|
| Does the campaign log tell the truth about the offer's effect? | **No.** Treated vs untreated differ by **4.72 pp** in purchase rate. AIPW on the same log shrinks this to **0.53 pp**. Reweighted to the experiment's population, AIPW still gives **0.84 pp** against **0.37 pp** [0.20; 0.54] measured by the experiment. | [`ate.md`](reports/ate.md) |
| Primary (pre-registered): does targeting the top 30% by a DR-learner beat random targeting? | **+0.126** extra purchases per 100 customers, 95% CI [0.033; 0.224]. That is a **win** under the locked rule, about twice the incremental purchases of random targeting at the same budget. But it is **not robust**: if rows are clustered by user (evidence below), the CI already touches 0 at design effect 2 ([−0.006; 0.264]). | [`evaluation.md`](reports/evaluation.md) |
| Is the uplift model better than a plain purchase-propensity model? | **No.** DR-learner vs P(buy): **−0.002** [−0.092; 0.099]. GATES shows a nearly constant *relative* lift (+12–15%) across score quintiles, so uplift is proportional to base rate and "who buys most" ≈ "who responds most". | [`evaluation.md`](reports/evaluation.md) |
| Other secondary comparisons (Holm-adjusted) | T-learner vs random, and the DR-learner at 10% and 50% budgets: none rejected (50%: raw p 0.032 → Holm 0.128). | [`evaluation.md`](reports/evaluation.md) |
| Placebo (pre-registered) | Permuting treatment 200 times: mean gain **0.000** [−0.095; 0.098]; only 2/200 permutations reach the observed gain. **Pass.** | [`placebo.md`](reports/placebo.md) |
| Is the offer profitable? | Only if cashback per purchase is below **≈10% of the margin per purchase** (random: 10.1% [5.6; 14.5]; DR top 30%: 11.8%). Of 100 rewarded buyers, about 10 buy *because of* the offer. Targeting moves this threshold very little. | [`money.md`](reports/money.md) |
| How big must the next test be? | To confirm "model beats random" robustly: about **200k customers** (50/50) or **400k** (85/15), randomized **by customer**. To detect uplift beating P(buy) by 0.05 per 100: **1.3M**, not worth it without a reason to expect heterogeneous response. | [`power.md`](reports/power.md) |

![Gain over random targeting by budget](reports/figures/budget_curve.png)

*Figures are labelled in Vietnamese. Lines: DR-learner (blue), T-learner (green), P(buy) (orange). Shaded bands are row-level 95% CIs; the dotted band is the DR-learner CI at design effect 4.*

## What I would tell a bank
1. **Do not judge campaigns by "treated vs untreated"** on targeted data. Here that comparison overstates the effect about 9× on the same data, and adjusting for 83 features still leaves it about 2× too high.
2. **Keep a random 5–10% control group in every campaign.** It is the only cheap way to know the true effect.
3. **Set the cashback level before choosing a model.** Profitability is decided by cashback ÷ margin (break-even ≈ 10%), not by the targeting model.
4. **Use the propensity (P(buy)) model you already have**; building an uplift model added nothing here. Descriptively, P(buy) pays more cashback to customers who would have bought anyway (+71M VND per 1M customers in an illustrative scenario, CI [64M; 78M]). That is a hypothesis for the next test, not a finding.
5. **Next test:** randomize by customer, about 200k customers, plan locked in advance.

## How the evaluation was protected
- **Pre-registration.** [`PREREG.md`](PREREG.md) fixes the estimand, the single primary comparison, the win rule, α, Holm for 4 secondary comparisons, model-selection rules (≤ 12 configs, chosen on a train holdout) and the placebo.
  - Locked in commit `0367556`. `make` refuses to run if sections 1–10 differ from that commit, if the config differs from the LOCKED block, or if the seed was changed.
- **Amendments only appended, all before evaluation** (§11), committed in `164fe8d` and `9f11b1f`:
  - the computation details of the evaluation;
  - reporting under design effects;
  - dropping a leakage-prone step.
- **Evaluation code committed before it ran** (`0e93aad`); results in `93606f3`. Re-running gives byte-identical reports.
- **Independent review** before evaluation, by four reviewers (statistics, process, engineering, hiring manager). It found no numerical errors, but it found two issues that changed how results are reported:
  - the cluster design effect can be estimated;
  - holdout model scores are biased toward outcome-model-like rankers.
- **Honesty about what was seen:** exploratory results on the experiment existed before the lock (PREREG §10). Every final number is lower than its exploratory counterpart.

## Limitations
- **The "randomized" test set looks clustered.** A model predicts treatment from features with AUC 0.69 (0.50 after permuting labels). Feature imbalance between arms is 5.6× what row-level randomization allows, so the design effect may reach about 3.4–5.6.
  - Likely cause: assignment per user, with several rows per user and no user ID. Estimates stay unbiased, but row-level CIs are too narrow.
  - Assignment that depends on features cannot be fully ruled out, although the selected sets are balanced on treatment share (|z| ≤ 1.72).
- **Two populations.** The campaign log and the experiment differ (domain AUC 0.69; base purchase rate 0.94% vs 3.33%). Conclusions apply to the experiment's population.
- **Poor overlap in the campaign log.** Only 47% of customers have a propensity in [0.05, 0.95].
- **No order values.** Money figures use stated assumptions; only the cashback/margin ratio is assumption-free.
- **Anonymous features; a voucher is not a bank cashback.** The bank framing is an analogy.

## Reproduce
```bash
make setup      # venv + pinned packages (Python 3.10)
make all        # download → … → money, then tests: about 18 min, 3.1 GB peak RAM
git status      # reports/ must be unchanged
```
Or run single steps: `make download data prereg diagnose propensity ate learners evaluate power placebo money test`. Tests run on synthetic data with known answers and need no download.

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
