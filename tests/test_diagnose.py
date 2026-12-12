"""Bước 3: test các phép chẩn đoán trên dữ liệu giả — biết trước đáp án nên kiểm được."""
import numpy as np
import pandas as pd
import pytest

from cbu import diagnose as D


def test_smd_matches_hand_calculation():
    a, b = np.array([[0.0], [2.0]]), np.array([[1.0], [3.0]])
    # mean 1 vs 2, var 1 vs 1 → (1 − 2) / sqrt((1 + 1) / 2) = −1
    assert D.smd(a, b) == pytest.approx([-1.0])


def test_smd_constant_column_is_zero_not_nan():
    a, b = np.ones((5, 1)), np.ones((4, 1))
    assert D.smd(a, b)[0] == 0.0


def test_ess_equal_weights_is_n_and_one_huge_weight_is_about_one():
    assert D.ess(np.ones(100)) == pytest.approx(100)
    assert D.ess(np.r_[np.ones(99), 1e6]) == pytest.approx(1, abs=0.01)


def test_share_ci_contains_share():
    p, lo, hi = D.share_ci(521, 1000)
    assert lo < p == 0.521 < hi


PARAMS = {"n_estimators": 30, "learning_rate": 0.1, "num_leaves": 7, "min_child_samples": 20}


def test_domain_classifier_auc_detects_shift():
    rng = np.random.default_rng(0)
    same = D.domain_classifier(rng.normal(size=(2000, 3)), rng.normal(size=(1000, 3)), PARAMS, 2, 0, 1)
    shifted = D.domain_classifier(rng.normal(size=(2000, 3)), rng.normal(1.5, 1, size=(1000, 3)),
                                  PARAMS, 2, 0, 1)
    assert same["auc"] < 0.6 < 0.8 < shifted["auc"]
    assert len(same["p_train"]) == 2000  # xác suất out-of-fold cho mọi dòng train


def fake(n, treat, seed, shift=0.0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(rng.normal(shift, 1, size=(n, D.N_FEATURES)).astype("float32"), columns=D.FEATS)
    df.insert(0, "is_treat", treat(df, rng).astype("int8"))
    df.insert(0, "label", (rng.random(n) < 0.05).astype("int8"))
    return df


@pytest.fixture
def cfg(tmp_path):
    pq = tmp_path / "interim"
    pq.mkdir()
    # train: voucher chọn theo f0 (thiên lệch); RCT: tung đồng xu, và feature lệch 0,5 so với train
    fake(4000, lambda df, r: (df.f0 + r.normal(0, 0.5, len(df))) > 0.8, 1).to_parquet(pq / "train.parquet")
    fake(2000, lambda df, r: r.random(len(df)) < 0.5, 2, shift=0.5).to_parquet(pq / "rct.parquet")
    return {"seed": 42, "paths": {"parquet": pq, "reports": tmp_path / "reports"},
            "duckdb": {"threads": 1}, "prereg": {"balance_max_smd": 0.1},
            "diagnose": {"folds": 2, "domain_clip": [0.01, 0.99], "lgbm": PARAMS}}


def test_main_finds_selection_in_train_and_balance_in_rct(cfg):
    r = D.main(cfg)
    smd = r["smd"].set_index("feature")
    assert abs(smd.loc["f0", "train_t_vs_c"]) > 1      # chọn theo f0 → lệch mạnh
    assert abs(smd.loc["f0", "rct_t_vs_c"]) < 0.15     # ngẫu nhiên → gần 0
    assert r["domain_auc"] > 0.8                        # lệch 0,5 trên 83 feature → dễ phân biệt
    rep = cfg["paths"]["reports"]
    for f in ["diagnostics.md", "smd.csv", "figures/smd.png"]:
        assert (rep / f).exists()


def test_smd_z2_is_about_one_when_rows_independent_and_m_when_clustered():
    rng = np.random.default_rng(1)
    x, t = rng.normal(size=(4000, 60)), rng.integers(0, 2, 4000)
    assert D.smd_z2(D.smd(x[t == 1], x[t == 0]), (t == 1).sum(), (t == 0).sum())["mean"] == pytest.approx(1, abs=0.4)
    # 1.000 "người", mỗi người 4 dòng giống hệt nhau và cùng nhóm → z² ≈ 4
    base, tu = rng.normal(size=(1000, 60)), rng.integers(0, 2, 1000)
    xc, tc = np.repeat(base, 4, axis=0), np.repeat(tu, 4)
    assert D.smd_z2(D.smd(xc[tc == 1], xc[tc == 0]), (tc == 1).sum(), (tc == 0).sum())["mean"] == pytest.approx(4, rel=0.4)
