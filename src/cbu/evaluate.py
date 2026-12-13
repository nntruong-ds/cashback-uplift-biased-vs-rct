"""Bước 8: đánh giá policy trên RCT — LẦN ĐÁNH GIÁ DUY NHẤT, làm đúng PREREG mục 3–7 và 11.1–11.4.

Chạy: python -m cbu.evaluate   (hoặc make evaluate)

Đọc: data/interim/rct.parquet (label, is_treat, feature), scores_rct.parquet (Bước 6), train.parquet
     (chỉ để tìm dòng trùng và học propensity cho phân tích theo vùng e).
Ghi: reports/evaluation.md, reports/figures/budget_curve.png, reports/figures/gates.png,
     data/interim/eval_bootstrap.parquet (Δ* của mọi so sánh, Bước 9–10 dùng lại)

Sửa file này SAU khi đã chạy trên RCT thì phải ghi vào PREREG mục 11 và gắn nhãn "ngoài tiền đăng ký".
(Đã sửa một lần sau Bước 8, chỉ phần báo cáo và cấu trúc code, mọi con số giữ nguyên: PREREG 11.5.)
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm

from cbu.config import set_seed
from cbu.diagnose import FEATS, make_lgbm
from cbu.learners import MODELS, load_rct_scores, tie_key, top_k_mask
from cbu.prereg import locked_config


# ---------- công thức (PREREG mục 3) ----------

def arm_rates(masks: np.ndarray, y: np.ndarray, t: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Tỷ lệ mua (có trọng số w) của người nhận (Y1) và người không nhận (Y0) trong nhiều tập khách cùng lúc.

    masks: ma trận (số tập × n) gồm 0/1. w: số lần mỗi dòng được rút (bootstrap) hoặc 1 (dữ liệu gốc).
    Một phép nhân ma trận cho cả bốn tổng của mọi tập → nhanh khi lặp 1.000 lần. Nhóm rỗng → NaN.
    """
    v = np.column_stack([w * t * y, w * t, w * (1 - t) * y, w * (1 - t)])
    s = masks @ v
    with np.errstate(invalid="ignore", divide="ignore"):
        return s[:, 0] / s[:, 1], s[:, 2] / s[:, 3]


def tau_hat(masks: np.ndarray, y: np.ndarray, t: np.ndarray, w: np.ndarray) -> np.ndarray:
    """τ̂ = Y1 − Y0 của từng tập (PREREG mục 3)."""
    y1, y0 = arm_rates(masks, y, t, w)
    return y1 - y0


def bootstrap_rates(masks: np.ndarray, y: np.ndarray, t: np.ndarray, n_boot: int,
                    seed: int) -> tuple[np.ndarray, np.ndarray]:
    """PREREG 11.2: default_rng(seed); mỗi lần rút có hoàn lại trong nhóm nhận TRƯỚC, rồi nhóm không nhận,
    giữ nguyên cỡ từng nhóm. Cùng một bộ chỉ số cho mọi tập (paired). Trả về Y1*, Y0* (n_boot × số tập).

    Bước 11 (tiền) dùng chính hàm này → cùng các "thế giới giả định" với Bước 8.
    """
    rng = np.random.default_rng(seed)
    it, ic = np.flatnonzero(t == 1), np.flatnonzero(t == 0)
    y1, y0 = np.empty((n_boot, masks.shape[0])), np.empty((n_boot, masks.shape[0]))
    w = np.zeros(len(y))
    for b in range(n_boot):
        w[it] = np.bincount(rng.integers(0, len(it), len(it)), minlength=len(it))
        w[ic] = np.bincount(rng.integers(0, len(ic), len(ic)), minlength=len(ic))
        y1[b], y0[b] = arm_rates(masks, y, t, w)
    return y1, y0


def bootstrap_tau(masks: np.ndarray, y: np.ndarray, t: np.ndarray, n_boot: int, seed: int) -> np.ndarray:
    """τ* = Y1* − Y0* của mọi tập, mọi lần rút (n_boot × số tập)."""
    y1, y0 = bootstrap_rates(masks, y, t, n_boot, seed)
    return y1 - y0


def p_boot(d_star: np.ndarray) -> float:
    """p hai phía = 2·min(tỷ lệ Δ* ≤ 0, tỷ lệ Δ* ≥ 0), chặn ở 1 (PREREG mục 5).

    NaN bị bỏ trước: NaN không ≤ 0 mà cũng không ≥ 0, để lại thì p bị kéo về 0 một cách sai.
    """
    d_star = d_star[np.isfinite(d_star)]
    return min(1.0, 2 * min(np.mean(d_star <= 0), np.mean(d_star >= 0)))


def holm(p: list[float], alpha: float) -> tuple[list[float], list[bool]]:
    """Holm từng bước xuống: p đã hiệu chỉnh (max tích luỹ) và bác bỏ hay không. p = 0 được thay bằng 0,001."""
    p = np.maximum(np.asarray(p, float), 0.001)
    order = np.argsort(p)
    m, adj, run = len(p), np.empty(len(p)), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * p[i]))
        adj[i] = run
    return adj.tolist(), (adj <= alpha).tolist()


def verdict(lo: float, hi: float) -> str:
    """PREREG mục 4: ba kết cục."""
    return "thắng" if lo > 0 else ("thua" if hi < 0 else "không phân biệt được")


def deff_ci(d: float, lo: float, hi: float, deff: float) -> tuple[float, float]:
    """PREREG 11.1: nới CI theo dòng ra √deff lần, quanh cùng ước lượng điểm (giữ độ lệch hai phía).

    Cần lo ≤ d ≤ hi: nếu ước lượng điểm nằm ngoài CI, "nới" sẽ làm cận dịch sai chiều → dừng thay vì báo sai.
    """
    if not lo <= d <= hi:
        raise ValueError(f"ước lượng điểm {d} nằm ngoài CI [{lo}; {hi}] — không nới theo deff được")
    r = np.sqrt(deff)
    return d - r * (d - lo), d + r * (hi - d)


def n_needed(n: int, se: float, d: float, alpha: float, power: float) -> float | None:
    """PREREG 11.2: số khách cần để phát hiện Δ quan sát được; chỉ khi Δ > 0 (không thì None = "không ước lượng")."""
    z = norm.ppf(1 - alpha / 2) + norm.ppf(power)
    return n * (z * se / d) ** 2 if d > 0 else None


# ---------- chuẩn bị ----------

def duplicate_ids(train_pq: Path, rct_pq: Path) -> set[str]:
    """Dòng RCT có 83 feature giống hệt một dòng train (so bằng hash, như Bước 1)."""
    h = "hash(" + ", ".join(FEATS) + ")"
    rows = duckdb.sql(f"""SELECT data_id FROM (SELECT data_id, {h} AS k FROM '{rct_pq}')
                          WHERE k IN (SELECT {h} FROM '{train_pq}')""").fetchall()
    return {r[0] for r in rows}


def e_train_on_rct(train: pd.DataFrame, x_rct: np.ndarray, params: dict, seed: int, threads: int) -> np.ndarray:
    """Propensity học trên TOÀN train (chỉ feature + is_treat), dự đoán cho khách RCT (PREREG 11.3)."""
    m = make_lgbm(params, seed, threads).fit(train[FEATS].to_numpy(), train.is_treat.to_numpy())
    return m.predict_proba(x_rct)[:, 1]


class MaskBook:
    """Sổ ghi các tập khách cần τ̂: mỗi tập một tên, một hàng trong ma trận."""

    def __init__(self, n: int):
        self.n, self.names, self.rows = n, [], []

    def add(self, name, mask: np.ndarray) -> None:
        self.names.append(name)
        self.rows.append(mask.astype(np.float64))  # float64 sẵn: nhân với vector float64 không phải đổi kiểu mỗi lần

    def matrix(self) -> np.ndarray:
        return np.vstack(self.rows)

    def idx(self, name) -> int:
        return self.names.index(name)


def build_masks(scores: pd.DataFrame, key: np.ndarray, budgets: list[float], gates_bins: int,
                regions: np.ndarray | None, k: float) -> MaskBook:
    n = len(scores)
    book = MaskBook(n)
    book.add("all", np.ones(n, bool))
    for m in MODELS:
        s = scores[m].to_numpy()
        for b in budgets:
            book.add((m, b), top_k_mask(s, b, key))
        rank = np.empty(n, int)
        rank[np.lexsort((key, -s))] = np.arange(n)          # 0 = điểm cao nhất
        group = gates_bins - 1 - (rank * gates_bins) // n   # nhóm cao nhất = gates_bins − 1
        for g in range(gates_bins):
            book.add(("gates", m, g), group == g)
    if regions is not None:
        top = top_k_mask(scores["dr_learner"].to_numpy(), k, key)
        for r in sorted(set(regions.tolist())):  # chỉ những vùng có khách
            book.add(("region", r, "S"), top & (regions == r))
            book.add(("region", r, "notS"), ~top & (regions == r))
            book.add(("region", r, "all"), regions == r)
    return book


# ---------- so sánh ----------

def comparisons(pr: dict) -> list[dict]:
    """So sánh chính + H2–H5, đọc thẳng từ khối LOCKED (không viết cứng)."""
    p = pr["primary"]
    out = [{"name": "chính", "a": p["policy"], "b": p["baseline"], "k": p["budget"]}]
    out += [{"name": f"H{i + 2}", "a": a, "b": b, "k": k} for i, (a, b, k) in enumerate(pr["secondary"]["comparisons"])]
    return out


def delta(tau: np.ndarray, book: MaskBook, a: str, b: str, k: float) -> np.ndarray:
    """Δ = 100·k·[τ̂(S_a) − τ̂(S_b)]; "random" nghĩa là τ̂(toàn RCT). tau: (…, số tập)."""
    ta = tau[..., book.idx((a, k))]
    tb = tau[..., book.idx("all" if b == "random" else (b, k))]
    return 100 * k * (ta - tb)


def summarize(d0: float, d_star: np.ndarray, deffs: list[float]) -> dict:
    d_star = d_star[np.isfinite(d_star)]  # tập mô tả (đường ngân sách) có thể có NaN nếu một lần rút làm rỗng nhóm
    lo, hi = np.percentile(d_star, [2.5, 97.5])
    out = {"d": d0, "lo": lo, "hi": hi, "se": float(d_star.std(ddof=1)), "p": p_boot(d_star),
           "verdict": verdict(lo, hi)}
    out["deff"] = {f: deff_ci(d0, lo, hi, f) for f in deffs}
    return out


def evaluate(y, t, scores, key, cfg_eval, pr, regions=None) -> dict:
    """Toàn bộ phép tính trên một bộ dữ liệu RCT (dùng cho bản chính và cho độ nhạy bỏ dòng trùng)."""
    k_main = pr["primary"]["budget"]
    budgets = sorted(set(cfg_eval["curve_budgets"]) | {c[2] for c in pr["secondary"]["comparisons"]} | {k_main})
    book = build_masks(scores, key, budgets, cfg_eval["gates_bins"], regions, k_main)
    masks = book.matrix()
    tau0 = tau_hat(masks, y, t, np.ones(len(y)))
    tau_b = bootstrap_tau(masks, y, t, pr["bootstrap"]["n"], pr["seed"])
    # PREREG 11.2: lần rút có nhóm rỗng trong một tập của so sánh đã khoá → bỏ cả lần đó (giữ paired).
    # Tập chỉ để mô tả (GATES, vùng e) không được làm rơi lần rút; chúng tự bỏ NaN khi tính CI.
    locked = [book.idx("all")] + [book.idx((c["a"], c["k"])) for c in comparisons(pr)] + \
             [book.idx((c["b"], c["k"])) for c in comparisons(pr) if c["b"] != "random"]
    ok = np.isfinite(tau_b[:, locked]).all(axis=1)
    tau_b = tau_b[ok]
    return {"book": book, "tau0": tau0, "tau_b": tau_b, "dropped": int((~ok).sum()), "budgets": budgets,
            "n": len(y), "base": masks @ ((1 - t) * y) / (masks @ (1 - t))}


# ---------- báo cáo ----------

def plot_curves(curves: dict, budgets: list[float], deff_band: dict, k: float, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, surface = "#0b0b0b", "#52514e", "#fcfcfb"
    colors = {"dr_learner": "#2a78d6", "t_learner": "#1baf7a", "p_buy": "#eb6834"}
    x = [100 * b for b in budgets]
    fig, ax = plt.subplots(figsize=(8, 4.4), facecolor=surface)
    ax.set_facecolor(surface)
    ax.axhline(0, color=muted, lw=0.8)
    ax.axvline(100 * k, color=muted, lw=1, ls="--")
    for m, c in curves.items():
        ax.fill_between(x, c["lo"], c["hi"], color=colors[m], alpha=0.12, lw=0)
        ax.plot(x, c["d"], color=colors[m], lw=2, marker="o", ms=4, label=f"{MODELS[m]} (dải: CI 95% theo dòng)")
    ax.plot(x, deff_band["lo"], color=colors["dr_learner"], lw=1, ls=":", label="DR-learner: CI ở deff = 4")
    ax.plot(x, deff_band["hi"], color=colors["dr_learner"], lw=1, ls=":")
    ax.set_xlabel("ngân sách: % khách được hoàn tiền (vạch đứt = 30%, so sánh chính)", color=ink)
    ax.set_ylabel("chuyển đổi tăng thêm / 100 khách\nso với chọn ngẫu nhiên", color=ink)
    ax.set_title("RCT: lợi ích của chọn khách theo mô hình so với chọn ngẫu nhiên", color=ink, fontsize=11, loc="left")
    ax.set_xlim(0, 102)
    ax.grid(axis="y", color="#e6e5e1", lw=0.6)
    ax.tick_params(colors=muted)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(frameon=False, fontsize=8, labelcolor=ink, loc="upper right")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=surface)
    plt.close(fig)


def plot_gates(gates: dict, bins: int, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, surface = "#0b0b0b", "#52514e", "#fcfcfb"
    colors = {"dr_learner": "#2a78d6", "p_buy": "#eb6834"}
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor=surface)
    ax.set_facecolor(surface)
    ax.axhline(0, color=muted, lw=0.8)
    for j, (m, g) in enumerate(gates.items()):
        xs = np.arange(1, bins + 1) + (j - 0.5) * 0.2
        for xi, row in zip(xs, g):
            ax.plot([xi, xi], [row["lo"], row["hi"]], color=colors[m], lw=2, solid_capstyle="round")
        ax.plot(xs, [r["tau"] for r in g], "o", ms=8, color=colors[m], mec=surface, mew=2,
                label=f"nhóm theo điểm {MODELS[m]}")
    ax.set_xticks(range(1, bins + 1), [f"Q{i}" + (" (điểm thấp)" if i == 1 else " (điểm cao)" if i == bins else "")
                                         for i in range(1, bins + 1)], color=muted)
    ax.set_ylabel("uplift trong nhóm (điểm %) ± 95% CI", color=ink)
    ax.set_title("RCT: uplift thật theo nhóm điểm mô hình (GATES)", color=ink, fontsize=11, loc="left")
    ax.grid(axis="y", color="#e6e5e1", lw=0.6)
    ax.tick_params(colors=muted)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(frameon=False, fontsize=9, labelcolor=ink, loc="upper left")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=surface)
    plt.close(fig)


def write_report(path: Path, r: dict) -> None:
    f = lambda v: f"{v:.3f}"  # noqa: E731
    pfmt = lambda p: "< 0.001" if p == 0 else f"{p:.3f}"  # noqa: E731
    main, sec = r["results"][0], r["results"][1:]
    d4 = main["deff"][4]
    lines = [
        "# Đánh giá policy trên RCT (Bước 8) — lần đánh giá duy nhất",
        "",
        "*File này do `make evaluate` sinh ra; đừng sửa tay. Làm đúng PREREG mục 3–7 và 11.1–11.4.*",
        "",
        f"- RCT: {r['n']:,} khách; bootstrap {r['n_boot']} lần trong từng nhóm, seed {r['seed']}; "
        f"số lần bị bỏ vì nhóm rỗng: {r['dropped']}.",
        f"- Đơn vị: chuyển đổi tăng thêm trên 100 khách (= điểm % trên toàn khách). "
        f"ATE toàn RCT τ̂ = {100 * r['tau_all']:.2f} đ%.",
        "- CI theo dòng giả định các dòng độc lập. PREREG 11.1: deff có thể tới khoảng 3,4–5,6; "
        "\"thắng vững\" = cận dưới vẫn > 0 ở deff = 4.",
        "",
        "## 1. So sánh chính (PREREG mục 4)",
        f"**{MODELS[main['a']]} top {main['k']:.0%} so với chọn ngẫu nhiên {main['k']:.0%}: "
        f"Δ = {f(main['d'])}, CI 95% [{f(main['lo'])}; {f(main['hi'])}] → {main['verdict'].upper()}.**",
        "",
        # câu bắt buộc theo PREREG 11.1
        *([f"**{'Thắng vững' if d4[0] > 0 else 'Thắng theo CI theo dòng, nhưng không vững nếu dòng không độc lập'}** "
           f"(cận dưới ở deff = 4: {f(d4[0])}; PREREG 11.1)."] if main["verdict"] == "thắng" else []),
        "",
        "| deff | CI 95% |",
        "|---:|---:|",
        *[f"| {d:g}{' (theo dòng)' if d == 1 else ''} | [{f(lo)}; {f(hi)}] |" for d, (lo, hi) in main["deff"].items()],
        "",
        f"- SE bootstrap {f(main['se'])}; p {pfmt(main['p'])}.",
        f"- Tỷ số τ̂(S) / τ̂(toàn RCT) = {r['ratio']:.2f}, CI 95% [{r['ratio_lo']:.2f}; {r['ratio_hi']:.2f}]: số giao dịch "
        "**tăng thêm** khi chọn theo mô hình gấp chừng này lần chọn ngẫu nhiên cùng ngân sách (mô tả).",
        *([f"- Không phân biệt được: cần khoảng **{r['n_need_main']:,.0f}** khách (power 80%) để phát hiện Δ = {f(main['d'])}."
           if r["n_need_main"] else "- Không phân biệt được, Δ ≤ 0: số khách cần → không ước lượng (PREREG 11.2)."]
          if main["verdict"] == "không phân biệt được" else []),
        "",
        "## 2. So sánh phụ (Holm, PREREG mục 5)",
        "| # | So sánh | k | Δ | CI 95% | p | p Holm | Bác bỏ ở α = 0,05 | p ở deff = 4 (mô tả) |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|",
        *[f"| {c['name']} | {MODELS[c['a']]} vs {'ngẫu nhiên' if c['b'] == 'random' else MODELS[c['b']]} | {c['k']:.0%} | "
          f"{f(c['d'])} | [{f(c['lo'])}; {f(c['hi'])}] | {pfmt(c['p'])} | {c['p_holm']:.3f} | "
          f"{'có' if c['reject'] else 'không'} | {c['p_deff4']:.3f} |" for c in sec],
        "",
        "CI của so sánh phụ không hiệu chỉnh; kết luận dựa trên cột \"Bác bỏ\". "
        "\"Không bác bỏ\" nghĩa là **không phân biệt được**, không có nghĩa là hai cách chọn bằng nhau.",
        "",
        "**CI của so sánh phụ khi dòng không độc lập (PREREG 11.1):**",
        "",
        "| # | " + " | ".join(f"deff {d:g}" for d in r["deffs"]) + " |",
        "|---|" + "---:|" * len(r["deffs"]),
        *[f"| {c['name']} | " + " | ".join(f"[{f(c['deff'][d][0])}; {f(c['deff'][d][1])}]" for d in r["deffs"]) + " |"
          for c in sec],
        "",
        "## 3. Lợi ích theo ngân sách (mô tả; thay đường Qini, PREREG 11.4)",
        "| Ngân sách | " + " | ".join(MODELS[m] for m in MODELS) + " |",
        "|---:|" + "---:|" * len(MODELS),
        *[f"| {b:.0%} | " + " | ".join(f"{f(r['curves'][m]['d'][i])} [{f(r['curves'][m]['lo'][i])}; {f(r['curves'][m]['hi'][i])}]"
                                          for m in MODELS) + " |" for i, b in enumerate(r["budgets"])],
        "",
        "Hình: `reports/figures/budget_curve.png`.",
        "",
        "## 4. GATES: uplift thật theo nhóm điểm (mô tả, PREREG mục 6)",
        *[line for m, g in r["gates"].items() for line in [
            f"**Nhóm theo điểm {MODELS[m]}** (Q1 = điểm thấp nhất)",
            "| Nhóm | Số khách | Tỷ lệ mua không voucher | Uplift (đ%) | CI 95% | Lift tương đối |",
            "|---|---:|---:|---:|---:|---:|",
            *[f"| Q{i + 1} | {row['n']:,} | {100 * row['base']:.2f}% | {row['tau']:.2f} | [{row['lo']:.2f}; {row['hi']:.2f}] | "
              f"{row['tau'] / (100 * row['base']):+.0%} |" for i, row in enumerate(g)],
            ""]],
        "Mô tả, không kiểm định. CI của từng nhóm rộng; lift tương đối của từng nhóm (cột cuối) không có CI và "
        "có thể khác nhau nhiều (vd nhóm thấp nhất).",
        "",
        "Hình: `reports/figures/gates.png`.",
        "",
        "## 5. Độ nhạy: bỏ dòng RCT trùng feature với train (PREREG mục 6, 11.2)",
        f"- Bỏ {r['dup']['n_dup']:,} dòng; chọn lại top {main['k']:.0%} trên {r['dup']['n']:,} dòng còn lại.",
        f"- So sánh chính: Δ = {f(r['dup']['d'])}, CI [{f(r['dup']['lo'])}; {f(r['dup']['hi'])}] → {r['dup']['verdict']}.",
        f"- Bootstrap lại với seed {r['seed']}; số lần bị bỏ vì nhóm rỗng: {r['dup']['dropped']}.",
        "",
        "## 6. Theo vùng propensity của train (ngoài tiền đăng ký, PREREG 11.3)",
        "S = top 30% theo DR-learner trên toàn RCT. Trong mỗi vùng: Δ_vùng = 100·k_vùng·[τ̂(S ∩ vùng) − τ̂(vùng)], "
        "k_vùng = tỷ lệ khách của vùng nằm trong S.",
        "",
        "| Vùng e_train(x) | Số khách | Tỷ lệ nằm trong S | Δ_vùng | CI 95% | Uplift trong S − ngoài S (đ%) | CI 95% |",
        "|---|---:|---:|---:|---:|---:|---:|",
        *[f"| {g['label']} | {g['n']:,} | {g['share']:.1%} | {f(g['d'])} | [{f(g['lo'])}; {f(g['hi'])}] | "
          f"{g['in_out']:.2f} | [{g['io_lo']:.2f}; {g['io_hi']:.2f}] |" for g in r["regions"]],
        "",
        "Chỉ mô tả, không kiểm định. Các Δ_vùng **không** cộng lại thành Δ tổng: một phần lợi ích đến từ việc S dồn "
        "vào vùng có uplift cao (phần \"giữa các vùng\"), và k_vùng chênh nhau nhiều nên Δ_vùng của vùng ít được chọn "
        "bị kéo về 0. Cột cuối (uplift của khách được chọn trừ khách không được chọn, cùng vùng) so được giữa các vùng.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or locked_config()  # chạy thật: kiểm PREREG trước khi đọc dữ liệu
    pr, ev = cfg["prereg"], cfg["evaluate"]
    seed, threads = pr["seed"], cfg["duckdb"]["threads"]
    set_seed(seed)
    pq, rep = cfg["paths"]["parquet"], cfg["paths"]["reports"]
    rct, scores = load_rct_scores(pq, ["label", "is_treat", *FEATS])
    y, t = rct.label.to_numpy(float), rct.is_treat.to_numpy(float)
    key = tie_key(seed, len(rct))

    dup = duplicate_ids(pq / "train.parquet", pq / "rct.parquet")
    if len(dup) != ev["expected_duplicates"]:
        raise ValueError(f"tìm thấy {len(dup)} dòng trùng, PREREG ghi {ev['expected_duplicates']} — dừng")
    print(f"Dòng trùng với train: {len(dup):,} (khớp PREREG)", flush=True)

    train = pd.read_parquet(pq / "train.parquet", columns=["is_treat", *FEATS])
    e_rct = e_train_on_rct(train, rct[FEATS].to_numpy(), cfg["propensity"]["lgbm"], seed, threads)
    lo_c, hi_c = pr["propensity_clip"]
    regions = np.where(e_rct < lo_c, 0, np.where(e_rct > hi_c, 2, 1))
    del train

    print(f"Bootstrap {pr['bootstrap']['n']} lần trên {len(y):,} khách...", flush=True)
    E = evaluate(y, t, scores, key, ev, pr, regions)
    book, tau0, tau_b = E["book"], E["tau0"], E["tau_b"]
    deffs = ev["deff_grid"]

    results = []
    for c in comparisons(pr):
        s = summarize(float(delta(tau0, book, c["a"], c["b"], c["k"])), delta(tau_b, book, c["a"], c["b"], c["k"]), deffs)
        p = max(s["p"], 0.001)
        s["p_deff4"] = float(2 * (1 - norm.cdf(norm.ppf(1 - p / 2) / 2)))  # z chia √4
        results.append({**c, **s})
    adj, rej = holm([c["p"] for c in results[1:]], pr["secondary"]["alpha"])
    for c, a_, r_ in zip(results[1:], adj, rej):
        c["p_holm"], c["reject"] = a_, r_
    main_r = results[0]
    n_need = (n_needed(E["n"], main_r["se"], main_r["d"], pr["primary"]["alpha"], pr["planning"]["power"])
              if main_r["verdict"] == "không phân biệt được" else None)

    curves = {}
    for m in MODELS:
        ds = [summarize(float(delta(tau0, book, m, "random", b)), delta(tau_b, book, m, "random", b), deffs)
              for b in E["budgets"]]
        curves[m] = {"d": [s["d"] for s in ds], "lo": [s["lo"] for s in ds], "hi": [s["hi"] for s in ds],
                     "lo4": [s["deff"][4][0] for s in ds], "hi4": [s["deff"][4][1] for s in ds]}

    gates = {}
    for m in ["dr_learner", "p_buy"]:
        gates[m] = []
        for g in range(ev["gates_bins"]):
            i = book.idx(("gates", m, g))
            lo, hi = np.nanpercentile(100 * tau_b[:, i], [2.5, 97.5])
            gates[m].append({"n": int(book.rows[i].sum()), "base": float(E["base"][i]), "tau": 100 * tau0[i],
                             "lo": lo, "hi": hi})

    # mô tả: "gấp bao nhiêu lần" chọn ngẫu nhiên, kèm CI (cùng các lần rút)
    i_top, i_all = book.idx((main_r["a"], main_r["k"])), book.idx("all")
    ratio_b = tau_b[:, i_top] / tau_b[:, i_all]
    ratio_lo, ratio_hi = np.nanpercentile(ratio_b, [2.5, 97.5])

    region_rows = []
    labels = {0: f"e < {lo_c}", 1: f"{lo_c}–{hi_c}", 2: f"e > {hi_c}"}
    for rg in sorted({nm[1] for nm in book.names if nm[0] == "region"}):
        iS, iA = book.idx(("region", rg, "S")), book.idx(("region", rg, "all"))
        share = book.rows[iS].sum() / book.rows[iA].sum()
        d_b = 100 * share * (tau_b[:, iS] - tau_b[:, iA])
        lo, hi = np.nanpercentile(d_b, [2.5, 97.5])
        iN = book.idx(("region", rg, "notS"))
        io_lo, io_hi = np.nanpercentile(100 * (tau_b[:, iS] - tau_b[:, iN]), [2.5, 97.5])
        region_rows.append({"label": labels[rg], "n": int(book.rows[iA].sum()), "share": float(share),
                            "d": float(100 * share * (tau0[iS] - tau0[iA])), "lo": lo, "hi": hi,
                            "in_out": float(100 * (tau0[iS] - tau0[iN])), "io_lo": io_lo, "io_hi": io_hi})

    print("Độ nhạy: bỏ dòng trùng, chọn lại S, bootstrap lại...", flush=True)
    keep = ~rct.data_id.isin(dup).to_numpy()
    ev_dup = {**ev, "curve_budgets": []}
    E2 = evaluate(y[keep], t[keep], scores[keep].reset_index(drop=True), key[keep], ev_dup, pr)
    c0 = results[0]
    s2 = summarize(float(delta(E2["tau0"], E2["book"], c0["a"], c0["b"], c0["k"])),
                   delta(E2["tau_b"], E2["book"], c0["a"], c0["b"], c0["k"]), deffs)

    r = {"n": E["n"], "n_boot": pr["bootstrap"]["n"], "seed": seed, "dropped": E["dropped"],
         "tau_all": float(tau0[book.idx("all")]), "results": results, "n_need_main": n_need,
         "ratio": float(tau0[i_top] / tau0[i_all]), "ratio_lo": ratio_lo, "ratio_hi": ratio_hi,
         "budgets": E["budgets"], "curves": curves, "gates": gates, "regions": region_rows,
         "dup": {"n_dup": len(dup), "n": int(keep.sum()), "dropped": E2["dropped"], **s2}, "deffs": deffs}

    rep.mkdir(parents=True, exist_ok=True)
    plot_curves(curves, E["budgets"], {"lo": curves["dr_learner"]["lo4"], "hi": curves["dr_learner"]["hi4"]},
                pr["primary"]["budget"], rep / "figures" / "budget_curve.png")
    plot_gates(gates, ev["gates_bins"], rep / "figures" / "gates.png")
    write_report(rep / "evaluation.md", r)
    k_main = pr["primary"]["budget"]
    boot_cols = {c["name"]: delta(tau_b, book, c["a"], c["b"], c["k"]) for c in results}
    # thêm Δ* của từng mô hình so với ngẫu nhiên ở ngân sách chính → Bước 9 có SE đúng cho từng câu hỏi
    boot_cols.update({f"{m}_vs_random": delta(tau_b, book, m, "random", k_main) for m in MODELS})
    pd.DataFrame(boot_cols).to_parquet(pq / "eval_bootstrap.parquet")

    m4 = main_r["deff"][4]
    print(f"SO SÁNH CHÍNH: Δ = {main_r['d']:.3f} [{main_r['lo']:.3f}; {main_r['hi']:.3f}] → {main_r['verdict']}"
          f" | deff 4: [{m4[0]:.3f}; {m4[1]:.3f}]")
    for c in results[1:]:
        print(f"{c['name']}: Δ = {c['d']:.3f} [{c['lo']:.3f}; {c['hi']:.3f}] p Holm {c['p_holm']:.3f}"
              f" → {'bác bỏ' if c['reject'] else 'không bác bỏ'}")
    print(f"Bỏ dòng trùng: Δ = {s2['d']:.3f} [{s2['lo']:.3f}; {s2['hi']:.3f}]")
    print(f"Ghi {rep / 'evaluation.md'}")
    return r


if __name__ == "__main__":
    main()
