"""Bước 8: test công thức đánh giá trên dữ liệu giả biết trước đáp án — chạy TRƯỚC khi đụng RCT thật."""
import numpy as np
import pandas as pd
import pytest

from cbu import diagnose as D
from cbu import evaluate as E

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


def test_guards_nan_ties_and_invalid_ci():
    assert E.p_boot(np.array([np.nan, 1.0, 2.0, -1.0])) == pytest.approx(2 / 3)  # NaN bị bỏ, không kéo p về 0
    adj, _ = E.holm([0.02, 0.02, 0.02], 0.05)                                     # p bằng nhau → cùng p hiệu chỉnh
    assert adj == pytest.approx([0.06, 0.06, 0.06])
    with pytest.raises(ValueError, match="ngoài CI"):
        E.deff_ci(0.1, 0.12, 0.3, 4)                    # ước lượng điểm nằm ngoài CI → không nới được


def test_main_recovers_known_answer(rct_cfg):
    r = E.main(rct_cfg)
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
        assert (rct_cfg["paths"]["reports"] / f).exists()


def test_main_stops_when_duplicate_count_differs(rct_cfg):
    rct_cfg["evaluate"]["expected_duplicates"] = 4388
    with pytest.raises(ValueError, match="dòng trùng"):
        E.main(rct_cfg)


def test_main_stops_when_scores_misaligned(rct_cfg):
    pq = rct_cfg["paths"]["parquet"]
    s = pd.read_parquet(pq / "scores_rct.parquet")
    s.iloc[::-1].reset_index(drop=True).to_parquet(pq / "scores_rct.parquet")
    with pytest.raises(ValueError, match="lệch thứ tự"):
        E.main(rct_cfg)


def test_ratio_matches_primary_sets(rct_cfg):
    r = E.main(rct_cfg)
    # tỷ số τ̂(S)/τ̂(toàn bộ) phải suy ngược đúng ra Δ chính: Δ = 100·k·τ̂(all)·(tỷ số − 1)
    assert r["results"][0]["d"] == pytest.approx(100 * 0.3 * r["tau_all"] * (r["ratio"] - 1))
