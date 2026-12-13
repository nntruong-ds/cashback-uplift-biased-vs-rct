"""Bước 9: lực thống kê nhìn lại (RCT này đủ lớn tới đâu?) và cỡ mẫu cho đợt thử tiếp theo.

Chạy: python -m cbu.power   (hoặc make power)

Không phải kiểm định mới: chỉ dùng Δ và SE bootstrap của Bước 8 để
  (1) so phương sai thật với công thức lập kế hoạch ở Bước 2,
  (2) tính MDE thật của RCT này (kể cả khi dòng không độc lập),
  (3) tính cần bao nhiêu khách cho đợt thử sau, theo cách chia nhóm và mức cụm.
Đọc: rct.parquet, scores_rct.parquet, eval_bootstrap.parquet (Bước 8). Ghi: reports/power.md, figures/sample_size.png
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from cbu.config import set_seed
from cbu.evaluate import build_masks, comparisons, delta, tau_hat
from cbu.learners import MODELS, load_rct_scores, tie_key
from cbu.prereg import locked_config, mde_policy_vs_random, power_table


def z_power(alpha: float, power: float) -> float:
    """z_{1−α/2} + z_{power}: Δ phải lớn gấp chừng này lần SE thì mới phát hiện được với xác suất `power`."""
    return norm.ppf(1 - alpha / 2) + norm.ppf(power)


def n_for(delta_target: float, se_now: float, n_now: int, p_now: float, p_new: float, deff: float,
          alpha: float, power: float) -> float:
    """Số khách cần để phát hiện `delta_target`, suy từ SE đo được trên n_now khách.

    SE ∝ 1/√n và ∝ 1/√(p(1−p)) (p = tỷ lệ nhận voucher); dòng không độc lập nhân phương sai lên deff lần.
    → n_new = n_now · (z·SE_now/Δ)² · [p_now(1−p_now) / (p_new(1−p_new))] · deff
    """
    return n_now * (z_power(alpha, power) * se_now / delta_target) ** 2 * \
        (p_now * (1 - p_now)) / (p_new * (1 - p_new)) * deff


def power_at(delta_true: float, se: float, alpha: float) -> float:
    """Xác suất CI 95% nằm hẳn trên 0 nếu Δ thật = delta_true (xấp xỉ chuẩn, bỏ phần đuôi âm rất nhỏ)."""
    return float(1 - norm.cdf(norm.ppf(1 - alpha / 2) - delta_true / se))


def plot_n(targets: list[float], rows: dict, n_now: int, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker

    ink, muted, surface = "#0b0b0b", "#52514e", "#fcfcfb"
    styles = {"50/50, dòng độc lập": ("#2a78d6", "-"), "50/50, deff = 4": ("#2a78d6", ":"),
              "85/15, dòng độc lập": ("#eb6834", "-"), "85/15, deff = 4": ("#eb6834", ":")}
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor=surface)
    ax.set_facecolor(surface)
    for name, ns in rows.items():
        c, ls = styles[name]
        ax.plot(targets, np.array(ns) / 1e6, color=c, ls=ls, lw=2, marker="o", ms=4, label=name)
    ax.axhline(n_now / 1e6, color=muted, lw=1, ls="--")
    ax.text(targets[-1], n_now / 1e6 * 1.1, "cỡ RCT hiện tại", ha="right", va="bottom", fontsize=8, color=muted)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))  # 0.1, 1, 10 thay vì 10⁻¹
    ax.set_xlabel("Δ muốn phát hiện (chuyển đổi tăng thêm / 100 khách), power 80%", color=ink)
    ax.set_ylabel("số khách cần (triệu, thang log)", color=ink)
    ax.set_title("Cần bao nhiêu khách để thấy P(mua) hơn chọn ngẫu nhiên", color=ink, fontsize=11, loc="left")
    ax.grid(axis="y", color="#e6e5e1", lw=0.6, which="both")
    ax.tick_params(colors=muted)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(frameon=False, fontsize=9, labelcolor=ink, title="tỷ lệ nhận / không nhận", title_fontsize=8)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=surface)
    plt.close(fig)


def write_report(path: Path, r: dict) -> None:
    f = lambda v: f"{v:.3f}"  # noqa: E731
    m = lambda v: f"{v / 1e6:.2f} triệu" if v >= 1e6 else f"{v / 1e3:,.0f} nghìn"  # noqa: E731
    c = r["check"]
    lines = [
        "# Lực thống kê nhìn lại và cỡ mẫu cho đợt thử tiếp theo (Bước 9)",
        "",
        "*File này do `make power` sinh ra; đừng sửa tay. Không có kiểm định mới: chỉ dùng Δ và SE bootstrap của Bước 8.*",
        "",
        f"α = {r['alpha']}, power = {r['power']:.0%} → Δ phải lớn gấp **{r['z']:.2f}** lần SE thì mới phát hiện được.",
        "",
        "## 1. Công thức lập kế hoạch ở Bước 2 có đúng không?",
        f"- Tỷ lệ mua không voucher trong top 30% theo DR-learner: **{c['q_top']:.2%}**, phần còn lại {c['q_rest']:.2%} "
        f"(gấp **{c['ratio']:.2f}×** trung bình {c['q_mean']:.2%}).",
        f"- SE theo công thức Bước 2 với đúng mức tập trung này: **{f(c['se_formula'])}**. SE bootstrap thật: **{f(c['se_boot'])}** "
        f"(chênh {c['se_boot'] / c['se_formula'] - 1:+.0%}).",
        f"- MDE đã dự kiến ở Bước 2: {r['planned'][0]:.3f}–{r['planned'][1]:.3f}. MDE thật = {r['z']:.2f} × SE bootstrap "
        f"= **{f(r['z'] * c['se_boot'])}**.",
        "",
        "## 2. RCT này phát hiện được chênh lệch nhỏ tới đâu (MDE thật)",
        "| So sánh | Δ quan sát | SE bootstrap | MDE (dòng độc lập) | MDE deff 2 | MDE deff 4 | Δ / MDE |",
        "|---|---:|---:|---:|---:|---:|---:|",
        *[f"| {x['label']} | {f(x['d'])} | {f(x['se'])} | {f(x['mde'][1])} | {f(x['mde'][2])} | {f(x['mde'][4])} | "
          f"{x['d'] / x['mde'][1]:.2f} |" for x in r["rows"]],
        "",
        f"- Nếu Δ thật đúng bằng Δ quan sát của so sánh chính ({f(r['rows'][0]['d'])}), một RCT y hệt chỉ có khoảng "
        f"**{r['power_main']:.0%}** cơ hội ra \"thắng\" (deff 1), và {r['power_main4']:.0%} ở deff = 4.",
        "  ⚠️ Đây **chính là** \"power quan sát\" (tính từ chính Δ vừa đo): nó chỉ là cách viết lại của p-value, "
        "không phải bằng chứng kết quả đáng tin. Chỉ dùng để minh hoạ \"nếu hiệu ứng thật đúng bằng chừng này\" — "
        "và vì Δ được báo là do nó vừa đủ có ý nghĩa, hiệu ứng thật nhiều khả năng **nhỏ hơn**.",
        "",
        "## 3. Cần bao nhiêu khách cho đợt thử tiếp theo",
        "Suy từ SE đo được **của đúng so sánh sẽ thử**: n_mới = n · (z·SE/Δ)² · [p(1−p) hiện tại / p(1−p) mới] · deff. "
        "Các mục tiêu Δ là **giả định chọn sau khi thấy kết quả**: Δ quan sát (lạc quan) và một Δ thận trọng nhỏ hơn.",
        "",
        "| Câu hỏi | Δ muốn thấy | SE tham chiếu | 50/50 | 50/50, deff 4 | 85/15 | 85/15, deff 4 | 90/10 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        *[f"| {q['label']} | {f(q['delta'])} | {q['se_from']} | {m(q['n'][(0.5, 1)])} | {m(q['n'][(0.5, 4)])} | "
          f"{m(q['n'][(0.85, 1)])} | {m(q['n'][(0.85, 4)])} | {m(q['n'][(0.9, 1)])} |" for q in r["needs"]],
        "",
        f"- Chia 85/15 (giữ 15% làm đối chứng) cần gấp **{r['split_factor'][0.85]:.2f}** lần số khách so với 50/50; "
        f"90/10 gấp {r['split_factor'][0.9]:.2f} lần.",
        "- \"deff 4\" = vẫn random theo dòng mà một khách có nhiều dòng tương quan. Random **theo khách** và phân tích "
        "**theo khách** thì deff ≈ 1, nhưng n tính bằng số khách, không phải số dòng.",
        "",
        "Hình: `reports/figures/sample_size.png`.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or locked_config()  # chạy thật: kiểm PREREG trước khi đọc dữ liệu
    pr, pw = cfg["prereg"], cfg["power"]
    alpha, power, seed = pr["primary"]["alpha"], pr["planning"]["power"], pr["seed"]
    set_seed(seed)
    pq, rep = cfg["paths"]["parquet"], cfg["paths"]["reports"]
    rct, scores = load_rct_scores(pq, ["label", "is_treat"])
    boot_path = pq / "eval_bootstrap.parquet"
    if boot_path.stat().st_mtime < (pq / "scores_rct.parquet").stat().st_mtime:
        raise ValueError("eval_bootstrap.parquet cũ hơn scores_rct.parquet — chạy lại make evaluate trước")
    boot = pd.read_parquet(boot_path)
    y, t = rct.label.to_numpy(float), rct.is_treat.to_numpy(float)
    n, p_now = len(y), t.mean()
    key = tie_key(seed, n)
    z = z_power(alpha, power)

    # Δ điểm: tính lại bằng đúng hàm của Bước 8 (không bootstrap) → khớp evaluation.md
    k = pr["primary"]["budget"]
    budgets = sorted({k} | {c[2] for c in pr["secondary"]["comparisons"]})
    book = build_masks(scores, key, budgets, cfg["evaluate"]["gates_bins"], None, k)
    tau0 = tau_hat(book.matrix(), y, t, np.ones(n))
    rows = []
    for c in comparisons(pr):
        se = float(boot[c["name"]].std(ddof=1))
        vs = "ngẫu nhiên" if c["b"] == "random" else MODELS[c["b"]]
        rows.append({"label": f"{c['name']}: {MODELS[c['a']]} vs {vs}, {c['k']:.0%}", "name": c["name"],
                     "d": float(delta(tau0, book, c["a"], c["b"], c["k"])), "se": se,
                     "mde": {d: z * se * np.sqrt(d) for d in (1, 2, 4)}})

    # (1) công thức Bước 2 với mức tập trung THẬT của top 30% DR-learner
    top = book.rows[book.idx(("dr_learner", k))].astype(bool)
    ctrl = t == 0
    q_top, q_rest, q_mean = y[top & ctrl].mean(), y[~top & ctrl].mean(), y[ctrl].mean()
    se_formula = mde_policy_vs_random(n, p_now, k, q_top, q_rest, alpha, power) / z
    main_r = rows[0]
    check = {"q_top": q_top, "q_rest": q_rest, "q_mean": q_mean, "ratio": q_top / q_mean,
             "se_formula": se_formula, "se_boot": main_r["se"]}

    # (3) cỡ mẫu cho đợt sau: SE tham chiếu lấy từ ĐÚNG so sánh sẽ thử (Bước 8 lưu Δ* của từng mô hình vs ngẫu nhiên)
    se_h2 = next(x["se"] for x in rows if x["name"] == "H2")
    se_pbuy = float(boot["p_buy_vs_random"].std(ddof=1))
    d_pbuy = float(delta(tau0, book, "p_buy", "random", k))
    questions = [
        {"label": "**P(mua)** top 30% có hơn ngẫu nhiên? (câu hỏi đề xuất; Δ = Δ quan sát của P(mua))",
         "delta": d_pbuy, "se": se_pbuy, "se_from": "P(mua) vs ngẫu nhiên"},
        {"label": f"Như trên, Δ thận trọng = {pw['shrunk_delta']:g} (giả định)", "delta": pw["shrunk_delta"],
         "se": se_pbuy, "se_from": "P(mua) vs ngẫu nhiên"},
        {"label": "DR-learner top 30% có hơn ngẫu nhiên? (Δ = Δ quan sát)", "delta": main_r["d"],
         "se": main_r["se"], "se_from": "chính"},
        *[{"label": f"Uplift có hơn P(mua) {dlt:g} / 100 khách?", "delta": dlt, "se": se_h2, "se_from": "H2"}
          for dlt in pw["h2_targets"]],
    ]
    splits, deffs = [0.5, 0.85, 0.9], [1, 4]
    for q in questions:
        q["n"] = {(s, d): n_for(q["delta"], q["se"], n, p_now, s, d, alpha, power) for s in splits for d in deffs}

    planned = list(power_table(cfg)["rows"][k].values())  # MDE đã dự kiến ở Bước 2 (các kịch bản tập trung)
    targets = pw["curve_targets"]
    curve = {f"{a}/{100 - a}, {lab}": [n_for(dl, se_pbuy, n, p_now, a / 100, d, alpha, power) for dl in targets]
             for a in (50, 85) for d, lab in [(1, "dòng độc lập"), (4, "deff = 4")]}

    r = {"alpha": alpha, "power": power, "z": z, "check": check, "rows": rows, "needs": questions,
         "planned": (min(v for v in planned if v), max(v for v in planned if v)),
         "power_main": power_at(main_r["d"], main_r["se"], alpha),
         "power_main4": power_at(main_r["d"], main_r["se"] * 2, alpha),
         "split_factor": {s: (0.5 * 0.5) / (s * (1 - s)) for s in splits}}
    rep.mkdir(parents=True, exist_ok=True)
    plot_n(targets, curve, n, rep / "figures" / "sample_size.png")
    write_report(rep / "power.md", r)
    print(f"SE so sánh chính: công thức Bước 2 {se_formula:.3f} | bootstrap {main_r['se']:.3f}")
    print(f"MDE thật so sánh chính: {z * main_r['se']:.3f} (deff 4: {2 * z * main_r['se']:.3f}); Δ quan sát {main_r['d']:.3f}")
    for q in questions:
        print(f"{q['label']}: 50/50 cần {q['n'][(0.5, 1)] / 1e6:.2f} triệu; deff 4: {q['n'][(0.5, 4)] / 1e6:.2f} triệu")
    print(f"Ghi {rep / 'power.md'}")
    return r


if __name__ == "__main__":
    main()
