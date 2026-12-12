"""Bước 11: test mô hình tiền — công thức tính tay, điểm hoà vốn, và bootstrap trùng "thế giới" với Bước 8."""
import numpy as np
import pytest

from cbu import evaluate as E
from cbu import money as M
from tests.test_evaluate import cfg  # noqa: F401  (dùng lại RCT giả của Bước 8)


def test_formulas_by_hand():
    # Y1 = 4%, Y0 = 3% → 1/4 người mua có voucher là mua NHỜ voucher → hoà vốn ở c/m = 25%
    assert M.break_even(0.04, 0.03) == pytest.approx(0.25)
    # 100 · 0,3 · (100 · 0,01 − 10 · 0,04) = 30 · 0,6 = 18
    assert M.profit_per100(0.04, 0.03, 0.3, 100, 10) == pytest.approx(18)
    assert M.profit_per100(0.04, 0.03, 0.3, 100, 25) == pytest.approx(0)   # đúng ở điểm hoà vốn → lãi 0


def test_same_uplift_but_more_sure_buyers_costs_more():
    """Hai cách chọn cùng tạo thêm 1 điểm % người mua; cách thứ hai chọn khách vốn hay mua hơn
    → trả tiền hoàn cho nhiều người đằng nào cũng mua → hoà vốn thấp hơn, lãi ít hơn."""
    assert M.break_even(0.04, 0.03) > M.break_even(0.11, 0.10)
    assert M.profit_per100(0.04, 0.03, 0.3, 100, 5) > M.profit_per100(0.11, 0.10, 0.3, 100, 5)


def test_bootstrap_matches_step8_worlds():
    rng = np.random.default_rng(0)
    t = rng.integers(0, 2, 3000).astype(float)
    y = (rng.random(3000) < 0.1 + 0.05 * t).astype(float)
    masks = np.vstack([np.ones(3000), rng.random(3000) > 0.5]).astype(float)
    y1, y0 = M.bootstrap_rates(masks, y, t, 50, 42)
    assert np.allclose(y1 - y0, E.bootstrap_tau(masks, y, t, 50, 42))  # cùng seed, cùng thứ tự rút → cùng τ*


def test_main_end_to_end(cfg):  # noqa: F811
    cfg["money"] = {"budgets": [0.1, 0.3, 1.0], "margin_vnd": [100], "cashback_vnd": [1, 50],
                    "scenario": {"margin_vnd": 100, "cashback_vnd": 1, "customers": 1000}}
    r = M.main(cfg)
    assert r["curves"]["dr_learner"]["be"][r["i_k"]] > r["curves"]["random"]["be"][r["i_k"]]  # DR chọn đúng người nhạy
    for d in r["diffs"]:
        assert d["d"] == pytest.approx(d["gain"] + d["saved"])
    cheap, dear = r["grid"]
    assert cheap["profit"]["dr_learner"] > dear["profit"]["dr_learner"]
    for f in ["money.md", "figures/break_even.png"]:
        assert (cfg["paths"]["reports"] / f).exists()
