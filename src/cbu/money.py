"""Bước 11: quy ra tiền — hoàn tiền bao nhiêu thì còn lãi, và chọn khách cách nào lãi nhất.

Chạy: python -m cbu.money   (hoặc make money)

Phân tích MÔ TẢ (PREREG mục 6): không kiểm định, chỉ báo CI bootstrap.
Dữ liệu KHÔNG có giá trị đơn hàng → mọi số tiền dựa trên GIẢ ĐỊNH (configs/config.yaml, mục money).

Mô hình tiền cho một cách chọn khách S (chiếm k khách), so với không gửi ai:
  - tiền hoàn trả cho MỌI người nhận có mua (kể cả người đằng nào cũng mua): c · Y1(S)
  - lợi nhuận thêm chỉ từ giao dịch TĂNG THÊM:                             m · [Y1(S) − Y0(S)]
  → lãi trên 100 khách = 100 · k · [m · (Y1 − Y0) − c · Y1]
  → hoà vốn khi c / m = (Y1 − Y0) / Y1 = tỷ lệ người mua "nhờ voucher" trong số người nhận có mua
Ghi: reports/money.md, reports/figures/break_even.png
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cbu.config import set_seed
from cbu.evaluate import arm_rates, bootstrap_rates  # cùng công thức, cùng cách rút với Bước 8
from cbu.learners import MODELS, load_rct_scores, tie_key, top_k_mask
from cbu.prereg import locked_config

POLICIES = {"random": "chọn ngẫu nhiên", **MODELS}


def break_even(y1, y0):
    """c/m hoà vốn = (Y1 − Y0) / Y1: phần người mua thật sự NHỜ voucher trong số người được hoàn tiền."""
    return (y1 - y0) / y1


def profit_per100(y1, y0, k: float, m: float, c: float):
    """Lãi (so với không gửi ai) trên 100 khách khi gửi cho k khách thuộc tập có tỷ lệ Y1, Y0."""
    return 100 * k * (m * (y1 - y0) - c * y1)


def ci(a) -> tuple[float, float]:
    lo, hi = np.nanpercentile(a, [2.5, 97.5])  # bỏ qua lần rút làm rỗng một nhóm (nếu có), thay vì trả NaN
    return float(lo), float(hi)


def plot_break_even(curves: dict, budgets: list[float], out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, surface = "#0b0b0b", "#52514e", "#fcfcfb"
    colors = {"random": muted, "dr_learner": "#2a78d6", "t_learner": "#1baf7a", "p_buy": "#eb6834"}
    x = [100 * b for b in budgets]
    fig, ax = plt.subplots(figsize=(8, 4.4), facecolor=surface)
    ax.set_facecolor(surface)
    for p, c in curves.items():
        if p in ("random", "dr_learner"):  # chỉ hai dải của phép so chính, bốn dải chồng nhau thì không đọc được
            ax.fill_between(x, 100 * np.array(c["lo"]), 100 * np.array(c["hi"]), color=colors[p], alpha=0.12, lw=0)
        ax.plot(x, 100 * np.array(c["be"]), color=colors[p], lw=2, marker="o", ms=4,
                ls="--" if p == "random" else "-", label=POLICIES[p])
    ax.axhline(0, color=muted, lw=0.8)
    ax.set_xlabel("ngân sách: % khách được hoàn tiền", color=ink)
    ax.set_ylabel("tiền hoàn tối đa để còn lãi\n(% lợi nhuận của một giao dịch)", color=ink)
    ax.set_title("Hoàn tiền phải nhỏ hơn đường này thì mới có lãi (dải: CI 95% của ngẫu nhiên và DR)", color=ink, fontsize=11, loc="left")
    ax.set_xlim(0, 102)
    ax.grid(axis="y", color="#e6e5e1", lw=0.6)
    ax.tick_params(colors=muted)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(frameon=False, fontsize=9, labelcolor=ink, loc="upper right")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=surface)
    plt.close(fig)


def write_report(path: Path, r: dict) -> None:
    vnd = lambda v: f"{v:,.0f}".replace(",", ".") + " đ"  # noqa: E731  (kiểu Việt: dấu chấm ngăn nghìn)
    pct = lambda v: f"{100 * v:.1f}%"  # noqa: E731
    sc, k = r["scenario"], r["k"]
    lines = [
        "# Quy ra tiền: hoàn tiền bao nhiêu thì còn lãi (Bước 11)",
        "",
        "*File này do `make money` sinh ra; đừng sửa tay. Mô tả (PREREG mục 6), không kiểm định. "
        "**Dữ liệu không có giá trị đơn hàng: mọi số tiền là giả định.***",
        "",
        "## 0. Mô hình tiền",
        "- Gửi ưu đãi cho tập khách S. **Tiền hoàn trả cho mọi người nhận có mua**, kể cả người đằng nào cũng mua.",
        "- **Lợi nhuận thêm chỉ đến từ giao dịch tăng thêm** (Y1 − Y0).",
        "- Lãi trên 100 khách = 100 · k · [m · (Y1 − Y0) − c · Y1], với m = lợi nhuận một giao dịch, "
        "c = tiền hoàn một giao dịch.",
        "- **Hoà vốn khi c / m = (Y1 − Y0) / Y1**: chỉ phụ thuộc tỷ số c/m, không phụ thuộc đơn vị tiền.",
        "",
        "## 1. Tiền hoàn tối đa để còn lãi (c/m hoà vốn)",
        "| Ngân sách | " + " | ".join(POLICIES[p] for p in r["policies"]) + " |",
        "|---:|" + "---:|" * len(r["policies"]),
        *[f"| {b:.0%} | " + " | ".join(
            f"{pct(r['curves'][p]['be'][i])} [{pct(r['curves'][p]['lo'][i])}; {pct(r['curves'][p]['hi'][i])}]"
            for p in r["policies"]) + " |" for i, b in enumerate(r["budgets"])],
        "",
        "Đọc: ở ngân sách 30% theo DR-learner, tiền hoàn mỗi giao dịch phải nhỏ hơn khoảng "
        f"**{pct(r['curves']['dr_learner']['be'][r['i_k']])}** lợi nhuận của giao dịch đó. "
        "Hình: `reports/figures/break_even.png`.",
        "",
        f"## 2. Lãi trên 1.000 khách ở ngân sách {k:.0%} (giả định m, c)",
        "Các mức m, c được chọn **sau khi** đã thấy điểm hoà vốn ở mục 1; cột cuối là cách chọn có lãi cao nhất "
        "**theo ước lượng điểm**, chưa tính độ bất định (CI của từng ô rất rộng, xem mục 3).",
        "",
        "| m (lợi nhuận / giao dịch) | c (hoàn / giao dịch) | c/m | " + " | ".join(POLICIES[p] for p in r["policies"]) +
        " | Cao nhất (ước lượng điểm) |",
        "|---:|---:|---:|" + "---:|" * len(r["policies"]) + "---|",
        *[f"| {vnd(g['m'])} | {vnd(g['c'])} | {g['c'] / g['m']:.0%} | " +
          " | ".join(vnd(g['profit'][p]) for p in r["policies"]) +
          f" | {POLICIES[g['best']] if g['profit'][g['best']] > 0 else 'không gửi ai'} |" for g in r["grid"]],
        "",
        f"## 3. Kịch bản minh hoạ: m = {vnd(sc['margin_vnd'])}, c = {vnd(sc['cashback_vnd'])} "
        f"(c/m = {sc['cashback_vnd'] / sc['margin_vnd']:.0%}), {vnd(sc['customers'])[:-2]} khách",
        "",
        "c/m = 10% được chọn sau khi đã thấy điểm hoà vốn; nó nằm sát điểm hoà vốn của mọi cách chọn (mục 1), "
        "nên dấu của lãi đổi theo từng điểm % của c/m. Đây là ví dụ, không phải dự báo.",
        "",
        "| Cách chọn khách (ngân sách 30%) | Lãi | CI 95% |",
        "|---|---:|---:|",
        *[f"| {POLICIES[p]} | {vnd(v['d'])} | [{vnd(v['lo'])}; {vnd(v['hi'])}] |" for p, v in r["scenario_profit"].items()],
        "",
        "**Chênh lệch có cặp (cùng các lần rút bootstrap):**",
        "",
        "| So sánh | **Chênh lãi** [CI 95%] | = m × chênh giao dịch tăng thêm [CI] | + c × chênh số người được hoàn có mua [CI] |",
        "|---|---:|---:|---:|",
        *[f"| {d['label']} | {vnd(d['d'])} [{vnd(d['lo'])}; {vnd(d['hi'])}] | {vnd(d['gain'])} "
          f"[{vnd(d['gain_ci'][0])}; {vnd(d['gain_ci'][1])}] | {vnd(d['saved'])} [{vnd(d['saved_ci'][0])}; {vnd(d['saved_ci'][1])}] |"
          for d in r["diffs"]],
        "",
        "Kết luận phải dựa trên cột **Chênh lãi**. Thành phần thứ hai có CI hẹp gần như tất yếu: chọn theo khả năng mua "
        "thì tập được chọn có tỷ lệ mua cao hơn, nên phải hoàn tiền cho nhiều người hơn.",
        "",
        "**Ngân sách có lãi cao nhất theo ước lượng điểm** (argmax trên chính dữ liệu đánh giá, không có CI → "
        "không dùng để chọn ngân sách):",
        "",
        "| Cách chọn | Ngân sách | Lãi |",
        "|---|---:|---:|",
        *[f"| {POLICIES[p]} | {b['k']:.0%} | {vnd(b['profit'])} |" for p, b in r["best_budget"].items()],
        "",
        "## 4. Giả định và giới hạn",
        "- m và c là **giả định**: dữ liệu không có giá trị đơn hàng. Mọi khách được coi có cùng m.",
        "- Tiền hoàn chỉ trả khi có giao dịch; không tính chi phí vận hành, gửi tin, hay tác động dài hạn "
        "(thói quen, khách rời đi).",
        "- Số liệu thuộc quần thể RCT (voucher Lazada); ngân hàng chỉ là phép tương tự.",
        "- CI theo dòng; nếu dữ liệu gán theo cụm thì CI thật rộng hơn (PREREG 11.1).",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or locked_config()  # chạy thật: kiểm PREREG trước khi đọc dữ liệu
    pr, mo = cfg["prereg"], cfg["money"]
    seed, k = pr["seed"], pr["primary"]["budget"]
    set_seed(seed)
    pq, rep = cfg["paths"]["parquet"], cfg["paths"]["reports"]
    rct, scores = load_rct_scores(pq, ["label", "is_treat"])
    y, t = rct.label.to_numpy(float), rct.is_treat.to_numpy(float)
    key = tie_key(seed, len(y))  # cùng khoá phá hoà với Bước 8 → cùng các tập S
    budgets = sorted(set(mo["budgets"]) | {k})

    # tập khách: "random" = toàn RCT (chọn ngẫu nhiên k khách thì Y1, Y0 kỳ vọng bằng toàn RCT)
    names, rows = [], []
    for p in POLICIES:
        for b in budgets:
            names.append((p, b))
            rows.append(np.ones(len(y), bool) if p == "random" else top_k_mask(scores[p].to_numpy(), b, key))
    masks = np.vstack(rows).astype(float)
    y1, y0 = arm_rates(masks, y, t, np.ones(len(y)))
    y1b, y0b = bootstrap_rates(masks, y, t, pr["bootstrap"]["n"], seed)
    idx = {nm: i for i, nm in enumerate(names)}

    curves = {}
    for p in POLICIES:
        cols = [idx[(p, b)] for b in budgets]
        be_b = break_even(y1b[:, cols], y0b[:, cols])
        curves[p] = {"be": break_even(y1[cols], y0[cols]).tolist(),
                     "lo": np.nanpercentile(be_b, 2.5, axis=0).tolist(), "hi": np.nanpercentile(be_b, 97.5, axis=0).tolist()}

    grid = []
    for m in mo["margin_vnd"]:
        for c in mo["cashback_vnd"]:
            prof = {p: 10 * float(profit_per100(y1[idx[(p, k)]], y0[idx[(p, k)]], k, m, c)) for p in POLICIES}
            grid.append({"m": m, "c": c, "profit": prof, "best": max(prof, key=prof.get)})

    sc = mo["scenario"]
    scale = sc["customers"] / 100
    sp = {}
    for p in POLICIES:
        i = idx[(p, k)]
        b = scale * profit_per100(y1b[:, i], y0b[:, i], k, sc["margin_vnd"], sc["cashback_vnd"])
        sp[p] = {"d": scale * float(profit_per100(y1[i], y0[i], k, sc["margin_vnd"], sc["cashback_vnd"])),
                 "lo": ci(b)[0], "hi": ci(b)[1]}
    diffs = []
    for a, b_ in [("dr_learner", "random"), ("dr_learner", "p_buy"), ("p_buy", "random")]:
        ia, ib = idx[(a, k)], idx[(b_, k)]
        f = lambda Y1, Y0, j: profit_per100(Y1[..., j], Y0[..., j], k, sc["margin_vnd"], sc["cashback_vnd"])  # noqa: E731
        d_b = scale * (f(y1b, y0b, ia) - f(y1b, y0b, ib))
        # tách chênh lãi thành hai phần: thêm giao dịch (×m) và bớt tiền hoàn cho người nhận có mua (×c)
        gain_of = lambda Y1, Y0: scale * 100 * k * sc["margin_vnd"] * ((Y1[..., ia] - Y0[..., ia]) - (Y1[..., ib] - Y0[..., ib]))  # noqa: E731
        saved_of = lambda Y1: scale * 100 * k * sc["cashback_vnd"] * (Y1[..., ib] - Y1[..., ia])  # noqa: E731
        gain, saved = float(gain_of(y1, y0)), float(saved_of(y1))
        diffs.append({"label": f"{POLICIES[a]} − {POLICIES[b_]}", "d": gain + saved,
                      "lo": ci(d_b)[0], "hi": ci(d_b)[1], "gain": gain, "saved": saved,
                      "gain_ci": ci(gain_of(y1b, y0b)), "saved_ci": ci(saved_of(y1b))})
    best_budget = {}
    for p in POLICIES:
        prof = [scale * float(profit_per100(y1[idx[(p, b)]], y0[idx[(p, b)]], b, sc["margin_vnd"], sc["cashback_vnd"]))
                for b in budgets]
        j = int(np.argmax(prof))
        best_budget[p] = {"k": budgets[j], "profit": prof[j]}

    r = {"k": k, "budgets": budgets, "policies": list(POLICIES), "curves": curves, "i_k": budgets.index(k),
         "grid": grid, "scenario": sc, "scenario_profit": sp, "diffs": diffs, "best_budget": best_budget}
    rep.mkdir(parents=True, exist_ok=True)
    plot_break_even(curves, budgets, rep / "figures" / "break_even.png")
    write_report(rep / "money.md", r)
    for p in POLICIES:
        print(f"{POLICIES[p]:>16}: hoà vốn ở {k:.0%} khi c/m < {100 * curves[p]['be'][budgets.index(k)]:.1f}%")
    for d in diffs:
        print(f"{d['label']}: {d['d']:,.0f} đ [{d['lo']:,.0f}; {d['hi']:,.0f}] (kịch bản)")
    print(f"Ghi {rep / 'money.md'}")
    return r


if __name__ == "__main__":
    main()
