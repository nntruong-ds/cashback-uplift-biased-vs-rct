# cashback-uplift-biased-vs-rct

**Who should get a cashback?** Learn uplift (causal) models from a *biased* campaign log, then validate them on a *randomized* experiment that is never used for tuning.
Data: Lazada voucher dataset (DESCN, KDD 2022) — used as a stand-in for a bank cashback campaign.

> Pre-registration: [`PREREG.md`](PREREG.md) — primary comparison, win rule and α locked before evaluation.
>
> Work in progress. Results will appear here after the pre-registered evaluation (step 2 → step 8).

```bash
make setup      # venv + pinned packages
make download   # ~100 MB zip, checksums verified against the published ones
make data       # CSV → parquet + reports/data_card.md
make prereg     # config must match the locked block in PREREG.md; planned power
make diagnose   # RCT balance, train vs RCT shift, base rates
make propensity # overlap, ESS, balance after weighting
make ate        # naive / IPW / AIPW on the campaign log vs the RCT ATE
make learners   # T-learner, DR-learner, P(buy): tuned on a train holdout, scores for the RCT
make evaluate   # the one pre-registered evaluation on the RCT (paired bootstrap, Holm, cluster sensitivity)
make power      # realised MDE of this RCT and sample size for the next test
make placebo    # permute is_treat 200 times: the gain must vanish
make money      # break-even cashback (as % of margin per purchase) and profit under stated assumptions
make test
```
