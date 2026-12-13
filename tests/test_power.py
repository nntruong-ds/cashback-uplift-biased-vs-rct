"""Bước 9: test công thức cỡ mẫu, power, và công thức lập kế hoạch của Bước 2 so với bootstrap thật."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from cbu import evaluate as E
from cbu import power as P
from cbu import prereg


def test_n_for_scales_as_expected():
    base = P.n_for(0.1, 0.05, 100_000, 0.5, 0.5, 1, 0.05, 0.8)
    assert P.n_for(0.05, 0.05, 100_000, 0.5, 0.5, 1, 0.05, 0.8) == pytest.approx(4 * base)  # Δ nhỏ 2 lần → n gấp 4
    assert P.n_for(0.1, 0.05, 100_000, 0.5, 0.5, 4, 0.05, 0.8) == pytest.approx(4 * base)   # deff 4 → n gấp 4
    assert P.n_for(0.1, 0.05, 100_000, 0.5, 0.85, 1, 0.05, 0.8) == pytest.approx(base * 0.25 / (0.85 * 0.15))
    z = P.z_power(0.05, 0.8)
    assert P.n_for(z * 0.05, 0.05, 100_000, 0.5, 0.5, 1, 0.05, 0.8) == pytest.approx(100_000)  # Δ = z·SE → đúng n hiện tại


def test_power_at_landmarks():
    se = 0.05
    assert P.power_at(norm.ppf(0.975) * se, se, 0.05) == pytest.approx(0.5)   # Δ ngay ở ngưỡng → 50%
    assert P.power_at(P.z_power(0.05, 0.8) * se, se, 0.05) == pytest.approx(0.8)


def test_step2_formula_matches_bootstrap_se():
    """Công thức Var(Δ) của Bước 2 phải khớp độ lệch chuẩn bootstrap trên dữ liệu không có hiệu ứng."""
    rng = np.random.default_rng(3)
    n, k = 40_000, 0.3
    x = rng.normal(size=n)
    q = 0.02 + 0.06 * (x > 0.5)                       # khách điểm cao hay mua hơn → top 30% tập trung
    t = rng.integers(0, 2, n).astype(float)
    y = (rng.random(n) < q).astype(float)
    top = np.zeros(n, bool)
    top[np.argsort(-x)[:int(k * n)]] = True
    masks = np.vstack([top, np.ones(n)]).astype(float)
    tau_b = E.bootstrap_tau(masks, y, t, 300, 1)
    se_boot = np.std(100 * k * (tau_b[:, 0] - tau_b[:, 1]), ddof=1)
    se_formula = prereg.mde_policy_vs_random(n, t.mean(), k, y[top].mean(), y[~top].mean(), 0.05, 0.8) / P.z_power(0.05, 0.8)
    assert se_boot == pytest.approx(se_formula, rel=0.15)


def test_main_end_to_end(rct_cfg):
    E.main(rct_cfg)
    rct_cfg["data"] = {"published": {"rct": {"n_treat": 3000, "n_control": 3000, "y_control": 150}}}
    rct_cfg["prereg"]["planning"]["concentration"] = [1.0, 2.0]
    rct_cfg["power"] = {"h2_targets": [0.5], "curve_targets": [0.5, 1.0, 2.0], "shrunk_delta": 1.0}
    r = P.main(rct_cfg)
    main = r["rows"][0]
    assert main["d"] == pytest.approx(E.main(rct_cfg)["results"][0]["d"])   # Δ khớp đúng Bước 8
    ev = pd.read_parquet(rct_cfg["paths"]["parquet"] / "eval_bootstrap.parquet")
    assert main["se"] == pytest.approx(ev["chính"].std(ddof=1))
    assert main["mde"][4] == pytest.approx(2 * main["mde"][1])
    q = r["needs"][0]
    assert q["n"][(0.85, 1)] == pytest.approx(q["n"][(0.5, 1)] * r["split_factor"][0.85])
    assert q["se"] == pytest.approx(ev["p_buy_vs_random"].std(ddof=1))      # câu hỏi P(mua) dùng SE của P(mua)
    for f in ["power.md", "figures/sample_size.png"]:
        assert (rct_cfg["paths"]["reports"] / f).exists()


def test_stale_bootstrap_is_refused(rct_cfg):
    import os
    E.main(rct_cfg)
    pq = rct_cfg["paths"]["parquet"]
    os.utime(pq / "eval_bootstrap.parquet", (1, 1))     # giả như file bootstrap cũ hơn điểm số
    rct_cfg["power"] = {"h2_targets": [0.5], "curve_targets": [0.5], "shrunk_delta": 1.0}
    with pytest.raises(ValueError, match="chạy lại make evaluate"):
        P.main(rct_cfg)
