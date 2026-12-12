"""Bước 6: test chọn cấu hình, chọn top k, lợi ích policy, và ba mô hình trên dữ liệu giả biết trước ai nhạy voucher."""
import numpy as np
import pandas as pd
import pytest

from cbu import diagnose as D
from cbu import learners as Lr

PARAMS = {"n_estimators": 50, "learning_rate": 0.1, "num_leaves": 7, "min_child_samples": 20}


def test_config_grid_counts_and_refuses_too_many():
    grid = {"num_leaves": [15, 63], "min_child_samples": [200, 2000], "n_estimators": [100, 300, 600]}
    cfgs = Lr.config_grid(grid, {"learning_rate": 0.05}, 12)
    assert len(cfgs) == 12 and all(c["learning_rate"] == 0.05 for c in cfgs)
    with pytest.raises(ValueError, match="PREREG chỉ cho phép 8"):
        Lr.config_grid(grid, {}, 8)


def test_top_k_mask_breaks_ties_with_key():
    score = np.array([1.0, 1.0, 1.0, 0.0])
    m = Lr.top_k_mask(score, 0.5, key=np.array([0.9, 0.1, 0.5, 0.0]))
    assert m.tolist() == [False, True, True, False]  # cùng điểm → khoá nhỏ hơn đứng trước


def test_policy_gain_by_hand():
    gamma, key = np.array([4.0, 0, 0, 0]), np.zeros(4)
    # top 25% = người có Γ = 4: k·τ(S) − k·τ(tất cả) = 0,25·4 − 0,25·1 = 0,75 → 75 trên 100 khách
    assert Lr.policy_gain(np.array([3.0, 2, 1, 0]), gamma, 0.25, key)[0] == pytest.approx(75)
    assert Lr.policy_gain(np.array([0.0, 1, 2, 3]), gamma, 0.25, key)[0] == pytest.approx(-25)


@pytest.fixture
def cfg(tmp_path):
    """f1 > 0: khách VỐN hay mua (chiến dịch chọn theo f1) nhưng voucher không đổi gì ("sure things").
    Khách nhạy voucher: f1 < 0 và f0 > 0 (25% khách). P(mua) sẽ chọn nhầm nhóm thứ nhất."""
    pq = tmp_path / "interim"
    pq.mkdir()
    rng = np.random.default_rng(5)
    for name, n in [("train", 20000), ("rct", 4000)]:
        df = pd.DataFrame(rng.normal(size=(n, D.N_FEATURES)).astype("float32"), columns=D.FEATS)
        f0, f1 = df.f0.to_numpy(), df.f1.to_numpy()
        e = 1 / (1 + np.exp(-f1)) if name == "train" else np.full(n, 0.5)
        t = (rng.random(n) < e).astype("int8")
        mu0 = 0.05 + 0.40 * (f1 > 0)
        mu1 = mu0 + 0.30 * ((f1 < 0) & (f0 > 0))
        df.insert(0, "is_treat", t)
        if name == "train":
            df.insert(0, "label", (rng.random(n) < np.where(t == 1, mu1, mu0)).astype("int8"))
        df.insert(0, "data_id", [f"{name}_{i}" for i in range(n)])
        df.to_parquet(pq / f"{name}.parquet")  # RCT KHÔNG có cột label → main không được đọc nó
        if name == "train":  # thay cho Bước 4–5: e, μ thật
            pd.DataFrame({"data_id": df.data_id, "e": e}).to_parquet(pq / "propensity_train.parquet")
            pd.DataFrame({"data_id": df.data_id, "mu0": mu0, "mu1": mu1}).to_parquet(pq / "outcome_train.parquet")
    return {"seed": 42, "paths": {"parquet": pq, "reports": tmp_path / "reports"}, "duckdb": {"threads": 1},
            "prereg": {"crossfit_folds": 2, "propensity_clip": [0.05, 0.95], "primary": {"budget": 0.3},
                       "train_holdout": 0.2, "max_configs_per_model": 12},
            "propensity": {"lgbm": PARAMS}, "ate": {"lgbm": PARAMS},
            "learners": {"fixed": {"learning_rate": 0.1}, "grid": {"num_leaves": [7], "min_child_samples": [20, 100],
                                                                   "n_estimators": [50]},
                         "curve_budgets": [0.1, 0.3, 1.0]}}


def test_main_uplift_models_find_responders_pbuy_finds_buyers(cfg):
    r = Lr.main(cfg)
    assert all(len(r["rows"][m]) == 2 for m in Lr.MODELS)
    # phần giữ lại: top 30% theo uplift tạo thêm chuyển đổi; theo P(mua) chọn "sure things" → thua ngẫu nhiên
    assert r["chosen"]["dr_learner"][0] > 3 and r["chosen"]["p_buy"][0] < 0
    s = pd.read_parquet(cfg["paths"]["parquet"] / "scores_rct.parquet")
    rct = pd.read_parquet(cfg["paths"]["parquet"] / "rct.parquet")
    assert list(s.columns) == ["data_id", "dr_learner", "t_learner", "p_buy"] and len(s) == 4000
    responder = (rct.f1 < 0) & (rct.f0 > 0)
    assert s.dr_learner[responder].mean() > s.dr_learner[~responder].mean() + 0.1
    assert s.p_buy.corr(rct.f1) > 0.5
    assert r["overlap"][("dr_learner", "p_buy")] < 0.3  # hai mô hình chọn hai nhóm khách khác nhau
    for f in ["learners.md", "figures/learners_holdout.png"]:
        assert (cfg["paths"]["reports"] / f).exists()


def test_top_k_rounds_half_up_as_prereg():
    m = Lr.top_k_mask(np.arange(5.0), 0.5, np.zeros(5))  # 0,5 × 5 = 2,5 → 3 (round() sẽ cho 2)
    assert m.sum() == 3 and m[2:].all()
