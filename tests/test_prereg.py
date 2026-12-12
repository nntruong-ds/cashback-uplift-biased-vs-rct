"""Bước 2: khối khoá khớp config, và công thức MDE đúng — không cần dữ liệu."""
import copy

import pytest
from scipy.stats import norm

from cbu import prereg
from cbu.config import load_config


@pytest.fixture
def cfg():
    return load_config()


def test_repo_config_matches_prereg(cfg):
    prereg.check_locked(cfg)  # không lỗi = khớp


def test_changed_budget_is_caught(cfg):
    bad = copy.deepcopy(cfg)
    bad["prereg"]["primary"]["budget"] = 0.20
    with pytest.raises(prereg.PreregMismatch, match="primary"):
        prereg.check_locked(bad)


def test_missing_block_is_caught(tmp_path, cfg):
    f = tmp_path / "PREREG.md"
    f.write_text("# không có khối khoá")
    with pytest.raises(prereg.PreregMismatch, match="LOCKED"):
        prereg.check_locked(cfg, f)


def test_mde_uniform_matches_hand_formula():
    # tỷ lệ nền đều → Var = k(1−k)·q(1−q) / (n·p(1−p))
    n, p, k, q = 10_000, 0.5, 0.3, 0.05
    z = norm.ppf(0.975) + norm.ppf(0.8)
    hand = 100 * z * (k * (1 - k) * q * (1 - q) / (n * p * (1 - p))) ** 0.5
    assert prereg.mde_policy_vs_random(n, p, k, q, q, 0.05, 0.8) == pytest.approx(hand)


def test_mde_shrinks_with_sqrt_n():
    a = prereg.mde_policy_vs_random(10_000, 0.5, 0.3, 0.05, 0.05, 0.05, 0.8)
    b = prereg.mde_policy_vs_random(40_000, 0.5, 0.3, 0.05, 0.05, 0.05, 0.8)
    assert b == pytest.approx(a / 2)  # gấp 4 lần khách → MDE còn một nửa


def test_split_rate_keeps_mean_and_rejects_impossible():
    q_top, q_rest = prereg.split_rate(0.04, 0.3, 2.0)
    assert 0.3 * q_top + 0.7 * q_rest == pytest.approx(0.04)
    assert prereg.split_rate(0.04, 0.5, 2.5) is None  # top 50% gấp 2,5× trung bình là vô lý


def test_main_writes_report(tmp_path, cfg):
    cfg["paths"]["reports"] = tmp_path
    t = prereg.main(cfg)
    assert (tmp_path / "prereg_power.md").exists()
    concentrated = t["rows"][0.30]
    assert concentrated[2.5] > concentrated[1.0]  # dồn khách hay mua lên đầu → MDE lớn hơn
