"""Bước 6: ba mô hình chấm điểm khách, học CHỈ trên train — T-learner, DR-learner, P(mua).

Chạy: python -m cbu.learners   (hoặc make learners)

Luật (PREREG mục 8): LightGBM cho mọi thành phần; tối đa 12 cấu hình mỗi mô hình, chấm trên 20% train
giữ lại (uplift: lợi ích policy AIPW ở k = 30%; P(mua): log loss); chọn xong học lại trên toàn train.
RCT: chỉ đọc data_id + feature để chấm điểm — KHÔNG đọc label, không tính lợi ích (để dành Bước 8).
Đọc: data/interim/propensity_train.parquet, outcome_train.parquet (e, μ0, μ1 cross-fit, Bước 4–5).
Ghi: data/interim/scores_rct.parquet, reports/learners.md, reports/figures/learners_holdout.png
"""
from __future__ import annotations

from itertools import product
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss
from sklearn.model_selection import train_test_split

from cbu.ate import aipw_pseudo, crossfit_outcome
from cbu.config import set_seed
from cbu.diagnose import FEATS, make_lgbm
from cbu.prereg import locked_config
from cbu.propensity import crossfit_propensity

MODELS = {"dr_learner": "DR-learner", "t_learner": "T-learner", "p_buy": "P(mua)"}


def make_lgbm_reg(params: dict, seed: int, threads: int) -> lgb.LGBMRegressor:
    return lgb.LGBMRegressor(**params, random_state=seed, n_jobs=threads, verbose=-1)


def config_grid(grid: dict, fixed: dict, max_configs: int) -> list[dict]:
    """Mọi tổ hợp của lưới; quá số cấu hình PREREG cho phép thì dừng chứ không tự cắt bớt."""
    cfgs = [{**fixed, **dict(zip(grid, v))} for v in product(*grid.values())]
    if len(cfgs) > max_configs:
        raise ValueError(f"lưới có {len(cfgs)} cấu hình, PREREG chỉ cho phép {max_configs}")
    return cfgs


def holdout_split(y: np.ndarray, t: np.ndarray, frac: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Chia train thành phần học / phần giữ lại, phân tầng theo (is_treat, label) như PREREG mục 8."""
    return train_test_split(np.arange(len(y)), test_size=frac, stratify=2 * t + y, random_state=seed)


def tie_key(seed: int, n: int) -> np.ndarray:
    """Khoá phá hoà dùng chung (PREREG mục 3, 11.2): default_rng(seed).random(n) theo THỨ TỰ DÒNG của bảng.

    Mọi bước chọn top k trên RCT (6, 8, 9, 10, 11) gọi đúng hàm này → cùng một tập S ở mọi nơi.
    """
    return np.random.default_rng(seed).random(n)


def load_rct_scores(pq: Path, columns: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Đọc rct.parquet (các cột yêu cầu) và scores_rct.parquet, kiểm hai bảng cùng thứ tự và số dòng.

    .equals (không dùng ==) để lệch số dòng cũng báo bằng thông báo dễ hiểu.
    """
    rct = pd.read_parquet(pq / "rct.parquet", columns=["data_id", *columns])
    scores = pd.read_parquet(pq / "scores_rct.parquet")
    if not scores.data_id.equals(rct.data_id):
        raise ValueError("scores_rct.parquet lệch thứ tự hoặc số dòng với rct.parquet — chạy lại make learners")
    return rct, scores


def top_k_mask(score: np.ndarray, k: float, key: np.ndarray) -> np.ndarray:
    """Chọn floor(k·n + 0,5) dòng điểm cao nhất (PREREG 11.2); cùng điểm thì xếp theo khoá ngẫu nhiên `key`.

    Không dùng round(): Python làm tròn ,5 về số chẵn (round(90834,5) = 90834).
    """
    order = np.lexsort((key, -score))  # khoá cuối là khoá chính: điểm giảm dần, rồi tới key
    mask = np.zeros(len(score), bool)
    mask[order[:int(np.floor(k * len(score) + 0.5))]] = True
    return mask


def policy_gain(score: np.ndarray, gamma: np.ndarray, k: float, key: np.ndarray) -> tuple[float, float]:
    """Lợi ích AIPW của "top k theo điểm" so với "k ngẫu nhiên", tính trên 100 khách; kèm sai số chuẩn.

    gamma = φ1 − φ0 (pseudo-outcome AIPW). Lợi ích = mean(Γ·π) − k·mean(Γ) = mean(Γ·(π − k)).
    """
    pi = top_k_mask(score, k, key)
    v = gamma * (pi - pi.mean())
    return 100 * float(v.mean()), 100 * float(v.std() / np.sqrt(len(v)))


def fit_t(x, y, t, params, seed, threads):
    """T-learner: μ1 học trên người nhận, μ0 trên người không nhận."""
    return tuple(make_lgbm(params, seed, threads).fit(x[t == a], y[t == a]) for a in (0, 1))


def score_t(models, x):
    m0, m1 = models
    return m1.predict_proba(x)[:, 1] - m0.predict_proba(x)[:, 1]


def fit_dr(x, phi, params, seed, threads):
    """DR-learner: hồi quy pseudo-outcome φ theo feature; dự đoán = uplift ước lượng."""
    return make_lgbm_reg(params, seed, threads).fit(x, phi)


def fit_pbuy(x, y, params, seed, threads):
    """P(mua): phân loại label trên MỌI khách, không dùng is_treat (cách làm kiểu Dự án 1)."""
    return make_lgbm(params, seed, threads).fit(x, y)


def holdout_nuisances(x_fit, y_fit, t_fit, x_ho, prop_params, out_params, seed, threads):
    """e, μ0, μ1 học trên phần học, dự đoán cho phần giữ lại → chấm cấu hình mà không rò rỉ."""
    e = make_lgbm(prop_params, seed, threads).fit(x_fit, t_fit).predict_proba(x_ho)[:, 1]
    mu0, mu1 = (make_lgbm(out_params, seed, threads).fit(x_fit[t_fit == a], y_fit[t_fit == a])
                .predict_proba(x_ho)[:, 1] for a in (0, 1))
    return e, mu0, mu1


def select(cfgs: list[dict], fit_score, metric, better: str) -> tuple[list[dict], int, np.ndarray]:
    """Thử từng cấu hình: fit_score(c) → điểm phần giữ lại; metric(điểm) → dict chỉ số.

    better: tên chỉ số để chọn; "-" đứng trước = càng nhỏ càng tốt. Trả về bảng, chỉ số cấu hình chọn,
    điểm phần giữ lại của cấu hình chọn.
    """
    rows, scores = [], []
    for i, c in enumerate(cfgs):
        s = fit_score(c)
        m = metric(s)
        rows.append({"i": i + 1, **c, **m})
        scores.append(s)
        print(f"  cấu hình {i + 1}/{len(cfgs)}: " + ", ".join(f"{a} {b:.4f}" for a, b in m.items()), flush=True)
    sign, key = (-1, better[1:]) if better.startswith("-") else (1, better)
    best = int(np.argmax([sign * r[key] for r in rows]))
    return rows, best, scores[best]


def plot_curves(curves: dict, budgets: list[float], k: float, out: Path) -> None:
    """Lợi ích AIPW (so với chọn ngẫu nhiên) theo ngân sách, trên 20% train giữ lại."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, surface = "#0b0b0b", "#52514e", "#fcfcfb"
    colors = {"dr_learner": "#2a78d6", "t_learner": "#1baf7a", "p_buy": "#eb6834"}
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor=surface)
    ax.set_facecolor(surface)
    ax.axhline(0, color=muted, lw=0.8)
    ax.axvline(100 * k, color=muted, lw=1, ls="--")
    for m, g in curves.items():
        ax.plot([100 * b for b in budgets], g, color=colors[m], lw=2, marker="o", ms=4, label=MODELS[m])
    ax.set_xlabel("ngân sách: % khách được hoàn tiền (vạch đứt = 30%, so sánh chính)", color=ink)
    ax.set_ylabel("chuyển đổi tăng thêm / 100 khách\nso với chọn ngẫu nhiên", color=ink)
    ax.set_title("Train, 20% giữ lại — chỉ để chọn cấu hình; đỉnh ở 30% một phần do chọn đúng tại k = 30%",
                 color=ink, fontsize=10, loc="left")
    ax.set_xlim(0, 102)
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
    grid_keys = list(r["grid"])
    head = " | ".join(grid_keys)

    def table(rows, best, cols):
        out = [f"| # | {head} | {' | '.join(c for c, _ in cols)} |",
               "|---:|" + "---:|" * (len(grid_keys) + len(cols))]
        for j, row in enumerate(rows):
            mark = " ✅" if j == best else ""
            vals = " | ".join(fmt.format(row[c]) for c, fmt in cols)
            out.append(f"| {row['i']}{mark} | {' | '.join(str(row[g]) for g in grid_keys)} | {vals} |")
        return out

    gain_cols = [("gain", "{:.3f}"), ("se", "{:.3f}")]
    ov, cor = r["overlap"], r["spearman"]
    lines = [
        "# Ba mô hình chấm điểm khách (Bước 6)",
        "",
        "*File này do `make learners` sinh ra; đừng sửa tay. Mọi số ở đây tính trên **train**; "
        "RCT chỉ được chấm điểm (không đọc label).*",
        "",
        f"- Phần học {r['n_fit']:,} dòng · phần giữ lại {r['n_ho']:,} dòng (20%, phân tầng is_treat × label, seed {r['seed']}).",
        f"- Lưới: {len(r['cfgs'])} cấu hình mỗi mô hình (PREREG cho phép tối đa {r['max_configs']}); "
        f"cố định {r['fixed']}.",
        f"- Chấm uplift: lợi ích AIPW của top {r['k']:.0%} so với {r['k']:.0%} ngẫu nhiên, trên 100 khách phần giữ lại; "
        f"e cắt {r['clip']}. **Thiên lệch** như mọi ước lượng trên train (Bước 5) — chỉ dùng để xếp hạng cấu hình.",
        "",
        "## 1. DR-learner (so sánh chính)",
        *table(r["rows"]["dr_learner"], r["best"]["dr_learner"], gain_cols),
        "",
        "## 2. T-learner",
        *table(r["rows"]["t_learner"], r["best"]["t_learner"], gain_cols),
        "",
        "## 3. P(mua) — chọn theo log loss; cột lợi ích chỉ để tham khảo",
        *table(r["rows"]["p_buy"], r["best"]["p_buy"], [("logloss", "{:.5f}"), ("gain", "{:.3f}")]),
        "",
        "## 4. Cấu hình được chọn, so trên cùng phần giữ lại",
        "**Không dùng bảng này để kết luận mô hình nào tốt hơn.** (1) Số của DR và T là max trong 12 cấu hình "
        "trên chính phần giữ lại này nên lạc quan (winner's curse); P(mua) chọn theo log loss nên không. "
        "(2) Γ dùng μ học trên cùng phần học và e bị cắt, nên thước chấm thiên về mô hình giống μ "
        "(PREREG mục 11.3). Chỉ RCT (Bước 8) trả lời câu hỏi này.",
        "",
        "| Mô hình | Cấu hình | Lợi ích top 30% / 100 khách | SE |",
        "|---|---:|---:|---:|",
        *[f"| {MODELS[m]} | #{r['best'][m] + 1} | {r['chosen'][m][0]:.3f} | {r['chosen'][m][1]:.3f} |" for m in MODELS],
        "",
        "## 5. Trên feature RCT (không có label): ba mô hình chọn ai?",
        "| Cặp | Tương quan hạng (Spearman) | Tỷ lệ chung trong top 30% |",
        "|---|---:|---:|",
        *[f"| {MODELS[a]} – {MODELS[b]} | {cor[(a, b)]:.3f} | {ov[(a, b)]:.1%} |" for a, b in ov],
        "",
        "Hai mô hình chọn ngẫu nhiên độc lập thì tỷ lệ chung ≈ 30%; giống hệt nhau thì 100%.",
        "",
        "## 6. Feature quan trọng nhất (gain, mô hình cuối)",
        "| Hạng | DR-learner | P(mua) |",
        "|---:|---|---|",
        *[f"| {i + 1} | {a} ({ga:.0%}) | {b} ({gb:.0%}) |"
          for i, ((a, ga), (b, gb)) in enumerate(zip(r["importance"]["dr_learner"], r["importance"]["p_buy"]))],
        "",
        "Hình: `reports/figures/learners_holdout.png`. Điểm RCT: `data/interim/scores_rct.parquet` (Bước 8 đọc).",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def top_gain(model, n: int = 8) -> list[tuple[str, float]]:
    g = model.booster_.feature_importance("gain")
    order = np.argsort(-g)[:n]
    return [(FEATS[i], g[i] / g.sum()) for i in order]


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or locked_config()  # chạy thật: kiểm PREREG trước khi đọc dữ liệu
    L, pr = cfg["learners"], cfg["prereg"]
    seed, threads, folds = cfg["seed"], cfg["duckdb"]["threads"], pr["crossfit_folds"]
    clip, k = pr["propensity_clip"], pr["primary"]["budget"]
    prop_p, out_p = cfg["propensity"]["lgbm"], cfg["ate"]["lgbm"]
    set_seed(seed)
    pq, rep = cfg["paths"]["parquet"], cfg["paths"]["reports"]
    train = pd.read_parquet(pq / "train.parquet", columns=["data_id", "label", "is_treat", *FEATS])
    rct = pd.read_parquet(pq / "rct.parquet", columns=["data_id", *FEATS])  # KHÔNG đọc label của RCT
    x, y, t = train[FEATS].to_numpy(), train.label.to_numpy(), train.is_treat.to_numpy()
    x_rct = rct[FEATS].to_numpy()

    # --- chọn cấu hình trên phần giữ lại ---
    fit, ho = holdout_split(y, t, pr["train_holdout"], seed)
    print("Nuisance cho phần giữ lại (học trên phần học)...", flush=True)
    e_ho, mu0_ho, mu1_ho = holdout_nuisances(x[fit], y[fit], t[fit], x[ho], prop_p, out_p, seed, threads)
    p1, p0 = aipw_pseudo(y[ho], t[ho], np.clip(e_ho, *clip), mu0_ho, mu1_ho)
    gamma_ho = p1 - p0
    print("Nuisance cross-fit trong phần học (pseudo-outcome cho DR-learner)...", flush=True)
    e_f = crossfit_propensity(x[fit], t[fit], prop_p, folds, seed, threads)
    mu0_f, mu1_f = crossfit_outcome(x[fit], y[fit], t[fit], out_p, folds, seed, threads)
    p1, p0 = aipw_pseudo(y[fit], t[fit], np.clip(e_f, *clip), mu0_f, mu1_f)
    phi_f = p1 - p0

    key_ho = tie_key(seed, len(ho))
    cfgs = config_grid(L["grid"], L["fixed"], pr["max_configs_per_model"])

    def gain_metric(s):
        g, se = policy_gain(s, gamma_ho, k, key_ho)
        return {"gain": g, "se": se}

    rows, best, ho_scores = {}, {}, {}
    print("DR-learner:", flush=True)
    rows["dr_learner"], best["dr_learner"], ho_scores["dr_learner"] = select(
        cfgs, lambda c: fit_dr(x[fit], phi_f, c, seed, threads).predict(x[ho]), gain_metric, "gain")
    print("T-learner:", flush=True)
    rows["t_learner"], best["t_learner"], ho_scores["t_learner"] = select(
        cfgs, lambda c: score_t(fit_t(x[fit], y[fit], t[fit], c, seed, threads), x[ho]), gain_metric, "gain")
    print("P(mua):", flush=True)
    rows["p_buy"], best["p_buy"], ho_scores["p_buy"] = select(
        cfgs, lambda c: fit_pbuy(x[fit], y[fit], c, seed, threads).predict_proba(x[ho])[:, 1],
        lambda s: {"logloss": log_loss(y[ho], s), "gain": policy_gain(s, gamma_ho, k, key_ho)[0]}, "-logloss")

    # --- học lại cấu hình đã chọn trên TOÀN train, chấm điểm RCT ---
    print("Học lại trên toàn train...", flush=True)
    prop = pd.read_parquet(pq / "propensity_train.parquet")
    outc = pd.read_parquet(pq / "outcome_train.parquet")
    ids = train.data_id.to_numpy()
    if not ((prop.data_id.to_numpy() == ids).all() and (outc.data_id.to_numpy() == ids).all()):
        raise ValueError("propensity/outcome_train.parquet lệch thứ tự với train — chạy lại make propensity, make ate")
    p1, p0 = aipw_pseudo(y, t, np.clip(prop.e.to_numpy(float), *clip), outc.mu0.to_numpy(float),
                         outc.mu1.to_numpy(float))
    dr = fit_dr(x, p1 - p0, cfgs[best["dr_learner"]], seed, threads)
    tl = fit_t(x, y, t, cfgs[best["t_learner"]], seed, threads)
    pb = fit_pbuy(x, y, cfgs[best["p_buy"]], seed, threads)
    scores = pd.DataFrame({"data_id": rct.data_id, "dr_learner": dr.predict(x_rct),
                           "t_learner": score_t(tl, x_rct), "p_buy": pb.predict_proba(x_rct)[:, 1]})

    pairs = [("dr_learner", "p_buy"), ("dr_learner", "t_learner"), ("t_learner", "p_buy")]
    key_rct = tie_key(seed, len(rct))
    top = {m: top_k_mask(scores[m].to_numpy(), k, key_rct) for m in MODELS}
    budgets = L["curve_budgets"]
    r = {"seed": seed, "k": k, "clip": clip, "n_fit": len(fit), "n_ho": len(ho), "grid": L["grid"],
         "fixed": L["fixed"], "cfgs": cfgs, "max_configs": pr["max_configs_per_model"],
         "rows": rows, "best": best,
         "chosen": {m: policy_gain(ho_scores[m], gamma_ho, k, key_ho) for m in MODELS},
         "curves": {m: [policy_gain(ho_scores[m], gamma_ho, b, key_ho)[0] for b in budgets] for m in MODELS},
         "spearman": {(a, b): scores[a].corr(scores[b], method="spearman") for a, b in pairs},
         "overlap": {(a, b): (top[a] & top[b]).sum() / top[a].sum() for a, b in pairs},
         "importance": {"dr_learner": top_gain(dr), "p_buy": top_gain(pb)}}

    scores.to_parquet(pq / "scores_rct.parquet", compression="zstd")
    rep.mkdir(parents=True, exist_ok=True)
    plot_curves(r["curves"], budgets, k, rep / "figures" / "learners_holdout.png")
    write_report(rep / "learners.md", r)
    for m in MODELS:
        g, se = r["chosen"][m]
        print(f"{MODELS[m]:>10}: cấu hình #{best[m] + 1}, lợi ích top {k:.0%} trên phần giữ lại {g:.3f} ± {1.96 * se:.3f}")
    print(f"Top {k:.0%} RCT chung: DR–P(mua) {r['overlap'][('dr_learner', 'p_buy')]:.1%} | "
          f"DR–T {r['overlap'][('dr_learner', 't_learner')]:.1%}")
    print(f"Ghi {rep / 'learners.md'}")
    return r


if __name__ == "__main__":
    main()
