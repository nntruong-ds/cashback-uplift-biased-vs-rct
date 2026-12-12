"""Bước 5: test các ước lượng ATE trên dữ liệu giả biết trước ATE thật."""
import numpy as np
import pandas as pd
import pytest

from cbu import ate as A
from cbu import diagnose as D

PARAMS = {"n_estimators": 30, "learning_rate": 0.1, "num_leaves": 7, "min_child_samples": 20}


def test_wmean_se_unit_weights():
    v = np.array([0.0, 1.0, 1.0, 0.0])
    m, se = A.wmean_se(v, np.ones(4))
    assert (m, se) == pytest.approx((0.5, v.std() / 2))  # sd (ddof = 0) / √n


def test_rct_ate_by_hand_and_deff_widens_ci():
    y, t = np.array([1, 0, 0, 0, 1, 1, 0, 0]), np.array([1, 1, 1, 1, 0, 0, 0, 0])
    r = A.rct_ate(y, t, [1, 4])
    assert r["ate"] == pytest.approx(0.25 - 0.5)
    (_, lo1, hi1), (_, lo4, hi4) = r["deff"]
    assert hi4 - lo4 == pytest.approx(2 * (hi1 - lo1))  # deff 4 → CI rộng gấp √4 = 2 lần


def confounded(n=100_000, seed=0, hetero=False):
    """x lớn → dễ được chọn VÀ dễ mua sẵn → so thẳng hai nhóm bị phóng đại."""
    rng = np.random.default_rng(seed)
    x = rng.normal(size=n)
    e = 1 / (1 + np.exp(-x))
    t = (rng.random(n) < e).astype(int)
    mu0 = 0.05 + 0.10 * (x > 0)
    tau = 0.02 + 0.04 * (x > 0) if hetero else np.full(n, 0.04)
    mu1 = mu0 + tau
    y = (rng.random(n) < np.where(t == 1, mu1, mu0)).astype(int)
    return x, y, t, e, mu0, mu1, tau


def test_naive_is_biased_ipw_and_aipw_recover_truth():
    x, y, t, e, mu0, mu1, tau = confounded()
    r = A.estimators(y, t, e, mu0, mu1)
    assert r["naive"]["ate"] - 0.04 > 0.02
    for k in ["plugin", "ipw", "aipw"]:
        assert r[k]["ate"] == pytest.approx(0.04, abs=0.01)


def test_aipw_is_doubly_robust():
    x, y, t, e, mu0, mu1, tau = confounded(seed=1)
    wrong_e = A.estimators(y, t, np.full(len(y), 0.5), mu0, mu1)["aipw"]["ate"]        # μ đúng, e sai
    flat = np.full(len(y), y.mean())
    wrong_mu = A.estimators(y, t, e, flat, flat)["aipw"]["ate"]                         # e đúng, μ sai
    both_wrong = A.estimators(y, t, np.full(len(y), 0.5), flat, flat)["aipw"]["ate"]  # = ngây thơ
    assert wrong_e == pytest.approx(0.04, abs=0.01) and wrong_mu == pytest.approx(0.04, abs=0.01)
    assert both_wrong - 0.04 > 0.02


def test_population_weights_change_the_target():
    x, y, t, e, mu0, mu1, tau = confounded(seed=2, hetero=True)
    w = np.exp(x)                                   # quần thể đích nhiều x lớn hơn → hiệu ứng lớn hơn
    target = np.sum(w * tau) / np.sum(w)
    r = A.estimators(y, t, e, mu0, mu1, w)["aipw"]
    assert r["ate"] == pytest.approx(target, abs=0.01)
    assert target - tau.mean() > 0.01


def test_crossfit_outcome_is_calibrated_out_of_fold():
    x, y, t, *_ = confounded(n=20_000, seed=3)
    mu0, mu1 = A.crossfit_outcome(x[:, None], y, t, PARAMS, 2, 0, 1)
    assert mu1[t == 1].mean() == pytest.approx(y[t == 1].mean(), abs=0.01)
    assert mu0[t == 0].mean() == pytest.approx(y[t == 0].mean(), abs=0.01)


@pytest.fixture
def cfg(tmp_path):
    pq = tmp_path / "interim"
    pq.mkdir()
    rng = np.random.default_rng(4)
    for name, n in [("train", 6000), ("rct", 3000)]:
        df = pd.DataFrame(rng.normal(size=(n, D.N_FEATURES)).astype("float32"), columns=D.FEATS)
        e = 1 / (1 + np.exp(-df.f0.to_numpy())) if name == "train" else np.full(n, 0.5)
        t = (rng.random(n) < e).astype("int8")
        p = 0.05 + 0.15 * (df.f0.to_numpy() > 0) + 0.05 * t           # ATE thật = 0,05
        df.insert(0, "is_treat", t)
        df.insert(0, "label", (rng.random(n) < p).astype("int8"))
        df.insert(0, "data_id", [f"{name}_{i}" for i in range(n)])
        df.to_parquet(pq / f"{name}.parquet")
        if name == "train":  # thay cho Bước 4: e thật
            pd.DataFrame({"data_id": df.data_id, "e": e.astype("float32")}).to_parquet(pq / "propensity_train.parquet")
    return {"seed": 42, "paths": {"parquet": pq, "reports": tmp_path / "reports"},
            "duckdb": {"threads": 1}, "prereg": {"crossfit_folds": 2, "propensity_clip": [0.05, 0.95]},
            "propensity": {"clip_grid": [0.05]},
            "diagnose": {"folds": 2, "domain_clip": [0.01, 0.99], "lgbm": PARAMS},
            "ate": {"deff_grid": [1, 2], "lgbm": PARAMS}}


def test_main_end_to_end(cfg):
    r = A.main(cfg)
    assert r["rct"]["ate"] == pytest.approx(0.05, abs=0.03)
    assert abs(r["full"]["aipw"]["ate"] - 0.05) < abs(r["full"]["naive"]["ate"] - 0.05)
    saved = pd.read_parquet(cfg["paths"]["parquet"] / "outcome_train.parquet")
    assert len(saved) == 6000 and saved[["mu0", "mu1"]].stack().between(0, 1).all()
    for f in ["ate.md", "figures/ate.png"]:
        assert (cfg["paths"]["reports"] / f).exists()


def test_main_rejects_misaligned_propensity(cfg):
    pq = cfg["paths"]["parquet"]
    prop = pd.read_parquet(pq / "propensity_train.parquet")
    prop.iloc[::-1].to_parquet(pq / "propensity_train.parquet")
    with pytest.raises(ValueError, match="lệch thứ tự"):
        A.main(cfg)
