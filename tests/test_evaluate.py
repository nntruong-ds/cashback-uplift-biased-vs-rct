"""Bước 8: test công thức đánh giá trên dữ liệu giả biết trước đáp án — chạy TRƯỚC khi đụng RCT thật."""
import numpy as np
import pandas as pd
import pytest

from cbu import diagnose as D
from cbu import evaluate as E

PARAMS = {"n_estimators": 30, "learning_rate": 0.1, "num_leaves": 7, "min_child_samples": 20}


def test_tau_hat_by_hand_and_empty_arm_is_nan():
    y = np.array([1, 0, 1, 0, 0, 0.0])
    t = np.array([1, 1, 0, 0, 1, 0.0])
    masks = np.array([[1, 1, 1, 1, 0, 0], [1, 1, 0, 0, 1, 0]], float)
    tau = E.tau_hat(masks, y, t, np.ones(6))
    assert tau[0] == pytest.approx(0.5 - 0.5)  # nhận: 1/2 mua; không nhận: 1/2 mua
    assert np.isnan(tau[1])                     # tập thứ hai không có ai không nhận


def test_bootstrap_is_reproducible_and_centered():
    rng = np.random.default_rng(0)
    t = rng.integers(0, 2, 4000).astype(float)
    y = (rng.random(4000) < 0.1 + 0.05 * t).astype(float)
    masks = np.ones((1, 4000))
    a, b = E.bootstrap_tau(masks, y, t, 300, 42), E.bootstrap_tau(masks, y, t, 300, 42)
    assert np.array_equal(a, b)                                    # cùng seed → cùng kết quả
    assert a.mean() == pytest.approx(E.tau_hat(masks, y, t, np.ones(4000))[0], abs=0.003)


def test_p_holm_deff_and_n_needed_by_hand():
    assert E.p_boot(np.array([1.0, 2, 3, -1])) == pytest.approx(0.5)   # 2·min(1/4, 3/4)
    assert E.p_boot(np.array([1.0, 2, 3])) == 0
    adj, rej = E.holm([0.01, 0.04, 0.03, 0.005], 0.05)
    # xếp: 0,005·4 = 0,02; 0,01·3 = 0,03; 0,03·2 = 0,06; 0,04·1 → max tích luỹ 0,06
    assert adj == pytest.approx([0.03, 0.06, 0.06, 0.02]) and rej == [True, False, False, True]
    assert E.deff_ci(1.0, 0.6, 1.5, 4) == pytest.approx((0.2, 2.0))     # khoảng cách hai phía nhân √4
    z = 1.959964 + 0.841621
    assert E.n_needed(1000, 0.1, 0.2, 0.05, 0.8) == pytest.approx(1000 * (z * 0.5) ** 2, rel=1e-4)
    assert E.n_needed(1000, 0.1, -0.2, 0.05, 0.8) is None
    assert E.verdict(0.1, 0.5) == "thắng" and E.verdict(-0.5, -0.1) == "thua" and E.verdict(-0.1, 0.1).startswith("không")


@pytest.fixture
def cfg(tmp_path):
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


def test_main_recovers_known_answer(cfg):
    r = E.main(cfg)
    main = r["results"][0]
    assert main["d"] == pytest.approx(2.25, abs=1.0) and main["verdict"] == "thắng"
    h = {c["name"]: c for c in r["results"]}
    assert h["H2"]["reject"] and h["H2"]["d"] > 0          # DR hơn P(mua) vô ích
    assert not h["H3"]["reject"]                            # T-learner = nhiễu → không hơn ngẫu nhiên
    gates = r["gates"]["dr_learner"]
    assert gates[-1]["tau"] > 10 > abs(gates[0]["tau"])     # nhóm điểm cao uplift ≈ 15 đ%, nhóm thấp ≈ 0
    assert r["curves"]["dr_learner"]["d"][-1] == 0          # chọn 100% khách = chọn ngẫu nhiên 100%
    assert r["dup"]["n_dup"] == 25 and r["dup"]["n"] == 5975
    for f in ["evaluation.md", "figures/budget_curve.png", "figures/gates.png"]:
        assert (cfg["paths"]["reports"] / f).exists()


def test_main_stops_when_duplicate_count_differs(cfg):
    cfg["evaluate"]["expected_duplicates"] = 4388
    with pytest.raises(ValueError, match="dòng trùng"):
        E.main(cfg)


def test_main_stops_when_scores_misaligned(cfg):
    pq = cfg["paths"]["parquet"]
    s = pd.read_parquet(pq / "scores_rct.parquet")
    s.iloc[::-1].reset_index(drop=True).to_parquet(pq / "scores_rct.parquet")
    with pytest.raises(ValueError, match="lệch thứ tự"):
        E.main(cfg)
