"""Bước 10: test placebo và kiểm tra tỷ lệ người nhận trong S, trên dữ liệu giả biết trước đáp án."""
import numpy as np
import pytest

from cbu import evaluate as E
from cbu import placebo as PL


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


def test_placebo_cannot_detect_score_leakage():
    """Giới hạn của placebo, ghi lại bằng test: điểm số "biết" ai nhận voucher VÀ mua (rò rỉ), voucher vô dụng.
    Δ thật bị thổi phồng, nhưng placebo vẫn QUA — vì S cố định thì xáo is_treat luôn cho Δ ≈ 0.
    Chống rò rỉ phải bằng thiết kế (Bước 6 không đọc label RCT), không bằng placebo."""
    rng = np.random.default_rng(3)
    n = 50_000
    t = (rng.random(n) < 0.5).astype(float)
    y = (rng.random(n) < 0.05).astype(float)              # KHÔNG có hiệu ứng thật
    s = (0.3 * t * y + rng.normal(0, 0.1, n)) > 0.15      # điểm rò rỉ
    s = s | (rng.random(n) < 0.3 - s.mean())              # đủ khoảng 30% khách
    tau = E.tau_hat(np.vstack([s, np.ones(n)]).astype(float), y, t, np.ones(n))
    d_obs = 100 * s.mean() * (tau[0] - tau[1])
    d = PL.placebo_deltas(s, y, t, s.mean(), 200, 4)
    assert d_obs > 1                                       # lợi ích "ảo" rất lớn
    assert np.percentile(d, 2.5) < 0 < np.percentile(d, 97.5)   # placebo vẫn qua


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


def test_main_end_to_end(rct_cfg):
    E.main(rct_cfg)
    rct_cfg["placebo"] = {"n_perm": 100, "balance_budgets": [0.3]}
    r = PL.main(rct_cfg)
    assert r["pass"] and r["d_obs"] == pytest.approx(E.main(rct_cfg)["results"][0]["d"])
    assert r["n_ge"] == 0                         # RCT giả có hiệu ứng thật lớn → không lần placebo nào vượt
    for f in ["placebo.md", "figures/placebo.png"]:
        assert (rct_cfg["paths"]["reports"] / f).exists()
