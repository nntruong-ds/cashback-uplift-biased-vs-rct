"""Bước 10: test placebo và kiểm tra tỷ lệ người nhận trong S, trên dữ liệu giả biết trước đáp án."""
import numpy as np
import pytest

from cbu import evaluate as E
from cbu import placebo as PL
from tests.test_evaluate import cfg  # noqa: F401  (dùng lại RCT giả của Bước 8)


def test_placebo_centered_even_when_s_has_high_base_rate():
    """S chọn đúng khách hay mua (nền 30% so với 5%), voucher KHÔNG có tác dụng → Δ thật và placebo đều ≈ 0.

    Đây là điều placebo kiểm: thống kê so người nhận với người không nhận BÊN TRONG S, nên nền cao không lọt vào Δ.
    """
    rng = np.random.default_rng(0)
    n = 20_000
    x = rng.normal(size=n)
    y = (rng.random(n) < np.where(x > 0.5, 0.30, 0.05)).astype(float)
    t = rng.integers(0, 2, n).astype(float)
    s = x > np.quantile(x, 0.7)
    d = PL.placebo_deltas(s, y, t, 0.3, 200, 1)
    assert abs(d.mean()) < 0.1 and np.percentile(d, 2.5) < 0 < np.percentile(d, 97.5)
    assert np.array_equal(d, PL.placebo_deltas(s, y, t, 0.3, 200, 1))  # cùng seed → cùng kết quả
    # sai lầm thường gặp: lấy tỷ lệ mua trong S trừ toàn bộ (không tách nhận / không nhận) → "lợi ích" ảo rất lớn
    wrong = 100 * 0.3 * (y[s].mean() - y.mean())
    assert wrong > 5


def test_real_effect_is_far_outside_placebo():
    rng = np.random.default_rng(1)
    n = 20_000
    x = rng.normal(size=n)
    t = rng.integers(0, 2, n).astype(float)
    y = (rng.random(n) < 0.05 + 0.10 * (x > 0) * t).astype(float)   # voucher chỉ tác dụng khi x > 0
    s = x > np.quantile(x, 0.7)
    tau = E.tau_hat(np.vstack([s, np.ones(n)]).astype(float), y, t, np.ones(n))
    d_obs = 100 * 0.3 * (tau[0] - tau[1])
    assert (PL.placebo_deltas(s, y, t, 0.3, 200, 2) >= d_obs).mean() == 0


def test_treated_share_flags_scores_that_know_treatment():
    rng = np.random.default_rng(2)
    n = 10_000
    t = rng.integers(0, 2, n).astype(float)
    clean = rng.random(n) > 0.7
    leaky = (t + rng.normal(0, 1, n)) > 1.0      # điểm "biết" ai nhận voucher
    assert abs(PL.treated_share(clean, t)["z"]) < 3
    assert PL.treated_share(leaky, t)["z"] > 10


def test_main_end_to_end(cfg):  # noqa: F811
    E.main(cfg)
    cfg["placebo"] = {"n_perm": 100, "balance_budgets": [0.3]}
    r = PL.main(cfg)
    assert r["pass"] and r["d_obs"] == pytest.approx(E.main(cfg)["results"][0]["d"])
    assert r["n_ge"] == 0                         # RCT giả có hiệu ứng thật lớn → không lần placebo nào vượt
    for f in ["placebo.md", "figures/placebo.png"]:
        assert (cfg["paths"]["reports"] / f).exists()
