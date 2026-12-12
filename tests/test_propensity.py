"""Bước 4: test propensity, trọng số, cân bằng sau cân — dữ liệu giả biết trước đáp án."""
import numpy as np
import pandas as pd
import pytest

from cbu import diagnose as D
from cbu import propensity as P

PARAMS = {"n_estimators": 30, "learning_rate": 0.1, "num_leaves": 7, "min_child_samples": 20}


def test_ipw_weights_and_clip():
    e, t = np.array([0.5, 0.25, 0.001]), np.array([1, 0, 1])
    assert P.ipw_weights(e, t, 0.01) == pytest.approx([2.0, 1 / 0.75, 100.0])  # 0,001 bị chặn lên 0,01


def test_weighted_smd_with_unit_weights_equals_smd():
    rng = np.random.default_rng(0)
    x, t = rng.normal(size=(500, 3)), rng.integers(0, 2, 500)
    assert P.weighted_smd(x, t, np.ones(500)) == pytest.approx(D.smd(x[t == 1], x[t == 0]))


def test_true_propensity_weights_remove_confounding():
    rng = np.random.default_rng(1)
    x = rng.normal(size=(20_000, 1))
    e = 1 / (1 + np.exp(-x[:, 0]))          # x càng lớn càng dễ được chọn
    t = (rng.random(20_000) < e).astype(int)
    before = abs(P.weighted_smd(x, t, np.ones(len(t)))[0])
    after = abs(P.weighted_smd(x, t, P.ipw_weights(e, t, 0.0))[0])
    assert before > 0.5 and after < 0.05


def test_overlap_table_by_hand():
    e, t = np.array([0.001, 0.02, 0.5, 0.97, 0.999]), np.array([0, 0, 1, 1, 1])
    row = P.overlap_table(e, t, [0.05]).iloc[0]
    assert (row["all"], row.treated, row.control, row.below, row.above) == pytest.approx((0.2, 1 / 3, 0, 0.4, 0.4))


def test_calibration_of_true_probabilities():
    rng = np.random.default_rng(2)
    e = rng.uniform(0, 1, 50_000)
    cal = P.calibration(e, (rng.random(50_000) < e).astype(int), 5)
    assert np.abs(cal.e_mean - cal.t_rate).max() < 0.02


def test_rct_check_random_vs_clustered():
    rng = np.random.default_rng(3)
    x = rng.normal(size=(4000, 5))
    t = rng.integers(0, 2, 4000)
    rnd = P.rct_assignment_check(x, t, PARAMS, 2, 0, 1, n_query=1000)
    assert rnd["lgbm"] < 0.56 and abs(rnd["nn_agree"] - rnd["nn_random"]) < 0.05
    # mỗi "người" có 2 dòng gần giống nhau và cùng nhóm → láng giềng gần nhất thường cùng nhóm
    base, tu = rng.normal(size=(2000, 5)), rng.integers(0, 2, 2000)
    xc = np.vstack([base, base + rng.normal(0, 0.01, base.shape)])
    clu = P.rct_assignment_check(xc, np.r_[tu, tu], PARAMS, 2, 0, 1, n_query=1000)
    assert clu["nn_agree"] > 0.9


@pytest.fixture
def cfg(tmp_path):
    pq = tmp_path / "interim"
    pq.mkdir()
    rng = np.random.default_rng(4)
    for name, n, chosen in [("train", 4000, True), ("rct", 2000, False)]:
        df = pd.DataFrame(rng.normal(size=(n, D.N_FEATURES)).astype("float32"), columns=D.FEATS)
        e = 1 / (1 + np.exp(-2 * df.f0)) if chosen else np.full(n, 0.5)
        df.insert(0, "is_treat", (rng.random(n) < e).astype("int8"))
        df.insert(0, "label", 0)
        df.insert(0, "data_id", [f"{name}_{i}" for i in range(n)])
        df.to_parquet(pq / f"{name}.parquet")
    return {"seed": 42, "paths": {"parquet": pq, "reports": tmp_path / "reports"},
            "duckdb": {"threads": 1}, "prereg": {"crossfit_folds": 2, "propensity_clip": [0.05, 0.95]},
            "propensity": {"clip_grid": [0.01, 0.05], "bins": 5, "lgbm": PARAMS}}


def test_main_end_to_end(cfg):
    r = P.main(cfg)
    assert r["auc"] > 0.75                    # train chọn theo f0 → đoán được
    trim = next(s for s in r["sensitivity"] if s["how"] == "trim" and s["clip"] == 0.05)
    assert trim["smd_max"] < r["smd_raw"]     # chỉ giữ vùng chồng lấn + cân → cân bằng hơn
    saved = pd.read_parquet(cfg["paths"]["parquet"] / "propensity_train.parquet")
    assert len(saved) == 4000 and saved.e.between(0, 1).all()
    for f in ["propensity.md", "figures/propensity.png"]:
        assert (cfg["paths"]["reports"] / f).exists()
