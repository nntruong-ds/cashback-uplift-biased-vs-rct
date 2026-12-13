"""Fixture dùng chung cho test Bước 8–11: một RCT giả biết trước đáp án.

Đặt ở conftest.py để pytest tự tìm, không cần import giữa các file test
(import kiểu `from tests.test_evaluate import cfg` chỉ chạy được qua `python -m pytest`, gõ `pytest` trần thì hỏng).
"""
import numpy as np
import pandas as pd
import pytest

from cbu import diagnose as D

PARAMS = {"n_estimators": 30, "learning_rate": 0.1, "num_leaves": 7, "min_child_samples": 20}


@pytest.fixture
def rct_cfg(tmp_path):
    """RCT giả: uplift = 0,15 khi f0 > 0, ngược lại 0. Điểm DR ≈ f0 (xếp đúng), T = nhiễu, P(mua) = f1 (vô ích).

    Δ thật của so sánh chính = 100 · 0,3 · (0,15 − 0,075) = 2,25.
    """
    pq = tmp_path / "interim"
    pq.mkdir()
    rng = np.random.default_rng(7)
    n = 6000
    rct = pd.DataFrame(rng.normal(size=(n, D.N_FEATURES)).astype("float32"), columns=D.FEATS)
    t = rng.integers(0, 2, n)
    y = rng.random(n) < 0.05 + 0.15 * (rct.f0.to_numpy() > 0) * t
    rct.insert(0, "is_treat", t.astype("int8"))
    rct.insert(0, "label", y.astype("int8"))
    rct.insert(0, "data_id", [f"test_{i}" for i in range(n)])
    rct.to_parquet(pq / "rct.parquet")
    train = pd.DataFrame(rng.normal(size=(2000, D.N_FEATURES)).astype("float32"), columns=D.FEATS)
    train.iloc[:25] = rct[D.FEATS].iloc[:25].to_numpy()     # 25 dòng RCT có bản sao trong train
    train.insert(0, "is_treat", rng.integers(0, 2, 2000).astype("int8"))
    train.to_parquet(pq / "train.parquet")
    pd.DataFrame({"data_id": rct.data_id, "dr_learner": rct.f0 + rng.normal(0, 0.1, n),
                  "t_learner": rng.normal(size=n), "p_buy": rct.f1}).to_parquet(pq / "scores_rct.parquet")
    return {"paths": {"parquet": pq, "reports": tmp_path / "reports"}, "duckdb": {"threads": 1},
            "propensity": {"lgbm": PARAMS},
            "prereg": {"seed": 42, "propensity_clip": [0.05, 0.95], "planning": {"power": 0.8},
                       "primary": {"policy": "dr_learner", "baseline": "random", "budget": 0.3, "alpha": 0.05},
                       "secondary": {"alpha": 0.05, "comparisons": [["dr_learner", "p_buy", 0.3], ["t_learner", "random", 0.3],
                                                                    ["dr_learner", "random", 0.1], ["dr_learner", "random", 0.5]]},
                       "bootstrap": {"n": 200}},
            "evaluate": {"curve_budgets": [0.1, 0.3, 1.0], "deff_grid": [1, 4], "gates_bins": 5, "expected_duplicates": 25}}
