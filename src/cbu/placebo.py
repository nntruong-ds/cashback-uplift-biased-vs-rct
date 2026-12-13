"""Bước 10: placebo — xáo trộn `is_treat` trong RCT thì lợi ích của so sánh chính phải về quanh 0.

Chạy: python -m cbu.placebo   (hoặc make placebo)

Làm đúng PREREG mục 7.3 và 11.2 (điểm 8): 200 lần hoán vị `is_treat`, `default_rng(seed)`, tập S giữ nguyên;
QUA nếu khoảng 2,5%–97,5% của Δ placebo chứa 0; báo thêm tỷ lệ Δ placebo ≥ Δ quan sát.
Thêm (mô tả): độ rộng placebo so với SE bootstrap, và tỷ lệ người nhận voucher trong từng tập S.

Placebo này chỉ kiểm CÁCH TÍNH τ̂ (thống kê có về 0 khi voucher vô nghĩa không). Nó KHÔNG phát hiện được điểm số
bị rò rỉ thông tin (vd điểm "biết" ai nhận voucher và mua): khi S cố định mà is_treat bị xáo, Δ placebo luôn quanh 0
(test test_placebo_cannot_detect_score_leakage). Bảo vệ chống rò rỉ nằm ở thiết kế: Bước 6 không đọc label RCT.
Ghi: reports/placebo.md, reports/figures/placebo.png
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cbu.config import set_seed
from cbu.evaluate import tau_hat
from cbu.learners import MODELS, load_rct_scores, tie_key, top_k_mask
from cbu.prereg import locked_config


def placebo_deltas(s_mask: np.ndarray, y: np.ndarray, t: np.ndarray, k: float, n_perm: int, seed: int) -> np.ndarray:
    """Δ = 100·k·[τ̂(S) − τ̂(toàn bộ)] khi `is_treat` bị xáo trộn n_perm lần (S, y giữ nguyên).

    Xáo trộn cắt mọi liên hệ thật giữa voucher và việc mua, nhưng giữ nguyên số người nhận, tập S và y.
    Nếu CÔNG THỨC tạo ra lợi ích "ảo" (vd quên tách người nhận / không nhận trong S), Δ placebo sẽ lệch khỏi 0.
    """
    rng = np.random.default_rng(seed)
    masks = np.vstack([s_mask, np.ones(len(y))]).astype(float)
    ones = np.ones(len(y))
    out = np.empty(n_perm)
    for i in range(n_perm):
        tau = tau_hat(masks, y, rng.permutation(t), ones)
        out[i] = 100 * k * (tau[0] - tau[1])
    return out


def treated_share(s_mask: np.ndarray, t: np.ndarray) -> dict:
    """Trong S, tỷ lệ người nhận có khác toàn RCT không? z dùng hiệu chỉnh quần thể hữu hạn (S là một phần của RCT).

    RCT sạch → điểm số (chỉ dựa trên feature) không biết ai nhận voucher → |z| nhỏ. Chỉ bắt được rò rỉ mạnh.
    """
    n, m, p = len(t), int(s_mask.sum()), t.mean()
    share = t[s_mask].mean()
    se = np.sqrt(p * (1 - p) / m * (n - m) / (n - 1))
    return {"m": m, "share": float(share), "p": float(p), "z": float((share - p) / se)}


def plot_placebo(d_perm: np.ndarray, d_obs: float, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, surface, blue, orange = "#0b0b0b", "#52514e", "#fcfcfb", "#2a78d6", "#eb6834"
    fig, ax = plt.subplots(figsize=(8, 4), facecolor=surface)
    ax.set_facecolor(surface)
    ax.hist(d_perm, bins=30, color=blue, alpha=0.85, edgecolor=surface, linewidth=1,
            label=f"Δ khi xáo trộn is_treat ({len(d_perm)} lần)")
    ax.axvline(0, color=muted, lw=1)
    ax.axvline(d_obs, color=orange, lw=2, label=f"Δ thật = {d_obs:.3f}")
    ax.set_xlabel("Δ của so sánh chính (chuyển đổi tăng thêm / 100 khách)", color=ink)
    ax.set_ylabel("số lần", color=ink)
    ax.set_title("Placebo: bỏ liên hệ giữa voucher và việc mua thì lợi ích về quanh 0", color=ink, fontsize=11, loc="left")
    ax.grid(axis="y", color="#e6e5e1", lw=0.6)
    ax.tick_params(colors=muted)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(frameon=False, fontsize=9, labelcolor=ink)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=surface)
    plt.close(fig)


def write_report(path: Path, r: dict) -> None:
    f = lambda v: f"{v:.3f}"  # noqa: E731
    lines = [
        "# Placebo (Bước 10)",
        "",
        "*File này do `make placebo` sinh ra; đừng sửa tay. Làm đúng PREREG mục 7.3 và 11.2 (điểm 8).*",
        "",
        "## 1. Kiểm tra đã khoá",
        "Placebo này kiểm **cách tính τ̂**: khi voucher vô nghĩa, thống kê phải về 0. Nó **không** phát hiện được điểm "
        "số rò rỉ thông tin (S cố định thì Δ placebo luôn quanh 0); chống rò rỉ là việc của thiết kế (Bước 6 không đọc "
        "label RCT, có test).",
        "",
        f"- Hoán vị `is_treat` trong RCT {r['n_perm']} lần (seed {r['seed']}), giữ nguyên S = top {r['k']:.0%} theo "
        f"{MODELS[r['policy']]}.",
        f"- Δ placebo: trung bình {f(r['mean'])}, khoảng 2,5%–97,5% [{f(r['lo'])}; {f(r['hi'])}] → "
        f"**{'QUA' if r['pass'] else 'KHÔNG QUA'}** (khoảng phải chứa 0).",
        f"- Tỷ lệ Δ placebo ≥ Δ thật ({f(r['d_obs'])}): **{r['share_ge']:.3f}** "
        f"({r['n_ge']}/{r['n_perm']}). Mô tả, không phải kiểm định đã khoá; cũng giả định các dòng độc lập.",
        "",
        "## 2. Mô tả thêm",
        f"- Độ lệch chuẩn của Δ placebo: {f(r['sd'])}; SE bootstrap của Bước 8: {f(r['se_boot'])} "
        f"(tỷ số {r['sd'] / r['se_boot']:.2f}). Hai cách đo độ dao động **cùng giả định các dòng độc lập**, nên "
        "khớp nhau không chứng minh được dòng độc lập (PREREG 11.1).",
        "",
        "**Tỷ lệ người nhận voucher trong S** (điểm số chỉ dựa trên feature, nên trong RCT sạch phải ≈ toàn RCT; "
        "chỉ bắt được rò rỉ mạnh):",
        "",
        "| Mô hình | Ngân sách | Số khách trong S | Tỷ lệ nhận trong S | Toàn RCT | z |",
        "|---|---:|---:|---:|---:|---:|",
        *[f"| {MODELS[b['model']]} | {b['k']:.0%} | {b['m']:,} | {b['share']:.2%} | {b['p']:.2%} | {b['z']:+.2f} |"
          for b in r["balance"]],
        "",
        "Hình: `reports/figures/placebo.png`.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or locked_config()  # chạy thật: kiểm PREREG trước khi đọc dữ liệu
    pr, pl = cfg["prereg"], cfg["placebo"]
    seed, k, policy = pr["seed"], pr["primary"]["budget"], pr["primary"]["policy"]
    set_seed(seed)
    pq, rep = cfg["paths"]["parquet"], cfg["paths"]["reports"]
    rct, scores = load_rct_scores(pq, ["label", "is_treat"])
    y, t = rct.label.to_numpy(float), rct.is_treat.to_numpy(float)
    key = tie_key(seed, len(y))  # cùng khoá phá hoà với Bước 8 → cùng tập S

    s_mask = top_k_mask(scores[policy].to_numpy(), k, key)
    tau = tau_hat(np.vstack([s_mask, np.ones(len(y))]).astype(float), y, t, np.ones(len(y)))
    d_obs = float(100 * k * (tau[0] - tau[1]))
    d_perm = placebo_deltas(s_mask, y, t, k, pl["n_perm"], seed)
    lo, hi = np.percentile(d_perm, [2.5, 97.5])
    boot_path = pq / "eval_bootstrap.parquet"
    if boot_path.stat().st_mtime < (pq / "scores_rct.parquet").stat().st_mtime:
        raise ValueError("eval_bootstrap.parquet cũ hơn scores_rct.parquet — chạy lại make evaluate trước")
    se_boot = float(pd.read_parquet(boot_path)["chính"].std(ddof=1))

    balance = [{"model": m, "k": b, **treated_share(top_k_mask(scores[m].to_numpy(), b, key), t)}
               for m in MODELS for b in pl["balance_budgets"]]
    r = {"n_perm": pl["n_perm"], "seed": seed, "k": k, "policy": policy, "d_obs": d_obs,
         "mean": float(d_perm.mean()), "sd": float(d_perm.std(ddof=1)), "lo": lo, "hi": hi,
         "pass": bool(lo <= 0 <= hi), "n_ge": int((d_perm >= d_obs).sum()),
         "share_ge": float((d_perm >= d_obs).mean()), "se_boot": se_boot, "balance": balance}
    rep.mkdir(parents=True, exist_ok=True)
    plot_placebo(d_perm, d_obs, rep / "figures" / "placebo.png")
    write_report(rep / "placebo.md", r)
    print(f"Placebo: Δ trung bình {r['mean']:.3f}, [{lo:.3f}; {hi:.3f}] → {'QUA' if r['pass'] else 'KHÔNG QUA'}")
    print(f"Δ thật {d_obs:.3f}; tỷ lệ Δ placebo ≥ Δ thật: {r['n_ge']}/{r['n_perm']}")
    print(f"SD placebo {r['sd']:.3f} | SE bootstrap {se_boot:.3f}")
    print(f"max |z| tỷ lệ nhận trong S: {max(abs(b['z']) for b in balance):.2f}")
    print(f"Ghi {rep / 'placebo.md'}")
    return r


if __name__ == "__main__":
    main()
