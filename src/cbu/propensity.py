"""Bước 4: propensity e(x) = P(nhận voucher | x) trên train — vùng chồng lấn, ESS, cân bằng sau khi cân.

Chạy: python -m cbu.propensity   (hoặc make propensity)

Chỉ dùng feature và `is_treat` — KHÔNG đụng `label`.
Ghi: data/interim/propensity_train.parquet (e out-of-fold, Bước 5–6 dùng lại),
     reports/propensity.md, reports/figures/propensity.png
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

from cbu.config import set_seed
from cbu.prereg import locked_config
from cbu.diagnose import FEATS, ess, make_lgbm, smd


def load(pq: Path) -> pd.DataFrame:
    return pd.read_parquet(pq, columns=["data_id", "is_treat", *FEATS])


def crossfit_propensity(x: np.ndarray, t: np.ndarray, params: dict, folds: int, seed: int,
                        threads: int) -> np.ndarray:
    """e(x) out-of-fold: mỗi dòng được dự đoán bởi mô hình KHÔNG học trên dòng đó."""
    e = np.zeros(len(t))
    for fit_idx, pred_idx in StratifiedKFold(folds, shuffle=True, random_state=seed).split(x, t):
        m = make_lgbm(params, seed, threads).fit(x[fit_idx], t[fit_idx])
        e[pred_idx] = m.predict_proba(x[pred_idx])[:, 1]
    return e


def rct_assignment_check(x: np.ndarray, t: np.ndarray, params: dict, folds: int, seed: int,
                         threads: int, n_query: int = 20_000) -> dict:
    """Trong RCT, feature có đoán được ai nhận voucher không? Bốn góc nhìn:

    - lgbm: AUC out-of-fold của LightGBM (bắt được quan hệ phi tuyến, vùng nhỏ)
    - logit: AUC out-of-fold của hồi quy logistic (chỉ quan hệ tuyến tính)
    - perm: như lgbm nhưng xáo trộn is_treat → mức "không có tín hiệu" (≈ 0,5)
    - nn_agree: dòng gần nhất (theo feature chuẩn hoá) có cùng nhóm không; ngẫu nhiên ≈ p² + (1 − p)²
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import cross_val_predict
    from sklearn.neighbors import NearestNeighbors
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    rng = np.random.default_rng(seed)
    t_perm = rng.permutation(t)
    cv = StratifiedKFold(folds, shuffle=True, random_state=seed)
    logit = cross_val_predict(make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)),
                              x, t, cv=cv, method="predict_proba")[:, 1]
    z = StandardScaler().fit_transform(x).astype(np.float32)
    q = rng.choice(len(z), min(n_query, len(z)), replace=False)
    _, idx = NearestNeighbors(n_neighbors=2, n_jobs=threads).fit(z).kneighbors(z[q])
    nb = np.where(idx[:, 0] == q, idx[:, 1], idx[:, 0])  # bỏ chính nó
    p = t.mean()
    return {"lgbm": roc_auc_score(t, crossfit_propensity(x, t, params, folds, seed, threads)),
            "logit": roc_auc_score(t, logit),
            "perm": roc_auc_score(t_perm, crossfit_propensity(x, t_perm, params, folds, seed, threads)),
            "nn_agree": float((t[nb] == t[q]).mean()), "nn_random": p ** 2 + (1 - p) ** 2}


def overlap_table(e: np.ndarray, t: np.ndarray, clips: list[float]) -> pd.DataFrame:
    """Với mỗi mức c: tỷ lệ khách có e trong [c, 1 − c] — toàn bộ, nhóm nhận, nhóm không nhận."""
    rows = []
    for c in clips:
        inside = (e >= c) & (e <= 1 - c)
        rows.append({"clip": c, "all": inside.mean(), "treated": inside[t == 1].mean(),
                     "control": inside[t == 0].mean(), "below": (e < c).mean(), "above": (e > 1 - c).mean()})
    return pd.DataFrame(rows)


def ipw_weights(e: np.ndarray, t: np.ndarray, clip: float) -> np.ndarray:
    """Trọng số IPW cho ATE: nhận → 1/e, không nhận → 1/(1 − e); e cắt về [clip, 1 − clip]."""
    e = np.clip(e, clip, 1 - clip)
    return np.where(t == 1, 1 / e, 1 / (1 - e))


def weighted_smd(x: np.ndarray, t: np.ndarray, w: np.ndarray) -> np.ndarray:
    """SMD sau khi cân: trung bình CÓ trọng số, mẫu số là độ lệch chuẩn gộp KHÔNG trọng số.

    Giữ mẫu số cố định để so trước / sau cân trên cùng một thước. w = 1 → bằng smd() thường.
    """
    a, b = x[t == 1].astype(np.float64), x[t == 0].astype(np.float64)
    pooled = np.sqrt((a.var(axis=0) + b.var(axis=0)) / 2)
    diff = np.average(a, axis=0, weights=w[t == 1]) - np.average(b, axis=0, weights=w[t == 0])
    return np.divide(diff, pooled, out=np.zeros_like(diff), where=pooled > 0)


def calibration(e: np.ndarray, t: np.ndarray, bins: int) -> pd.DataFrame:
    """Chia theo thập phân vị của e: e trung bình có khớp tỷ lệ nhận thực tế không?"""
    q = pd.qcut(e, bins, labels=False, duplicates="drop")
    return (pd.DataFrame({"bin": q, "e": e, "t": t}).groupby("bin")
            .agg(n=("t", "size"), e_mean=("e", "mean"), t_rate=("t", "mean")).reset_index())


def plot_e(e: np.ndarray, t: np.ndarray, clip: float, out: Path) -> None:
    """Phân phối e của hai nhóm trên trục logit — thấy rõ hai đuôi sát 0 và sát 1."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, surface = "#0b0b0b", "#52514e", "#fcfcfb"
    z = np.log(np.clip(e, 1e-5, 1 - 1e-5) / (1 - np.clip(e, 1e-5, 1 - 1e-5)))
    edges = np.linspace(z.min(), z.max(), 80)
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor=surface)
    ax.set_facecolor(surface)
    for arm, label, color in [(0, "không nhận", "#2a78d6"), (1, "nhận voucher", "#eb6834")]:
        ax.hist(z[t == arm], bins=edges, weights=np.full((t == arm).sum(), 1 / (t == arm).sum()),
                histtype="step", lw=2, color=color, label=f"{label} (n = {(t == arm).sum():,})")
    for c in [clip, 1 - clip]:
        ax.axvline(np.log(c / (1 - c)), color=muted, lw=1, ls="--")
    ticks = [0.001, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 0.999]
    ax.set_xticks([np.log(p / (1 - p)) for p in ticks], [f"{p:g}" for p in ticks], color=muted)
    ax.set_xlabel("propensity e(x) — trục logit; vạch đứt = mức cắt PREREG", color=ink)
    ax.set_ylabel("tỷ lệ khách trong nhóm", color=ink)
    ax.set_title("Train: phần lớn khách gần như không bao giờ được chọn", color=ink, fontsize=11, loc="left")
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
    ov, sens, cal = r["overlap"], r["sensitivity"], r["calibration"]
    pct = lambda v: f"{v:.1%}"  # noqa: E731
    lines = [
        "# Propensity trên train (Bước 4)",
        "",
        "*File này do `make propensity` sinh ra; đừng sửa tay. Chỉ dùng feature và `is_treat`.*",
        "",
        "## 1. Mô hình propensity",
        f"- AUC out-of-fold ({r['folds']} phần): **{r['auc']:.3f}** (0,5 = chọn khách ngẫu nhiên).",
        f"- Phân vị của e: 1% {r['q'][0]:.4f} · 25% {r['q'][1]:.4f} · trung vị {r['q'][2]:.4f} · "
        f"75% {r['q'][3]:.4f} · 99% {r['q'][4]:.4f}.",
        "",
        "## 1b. Kiểm tra: trong RCT, feature có đoán được ai nhận voucher không?",
        "| Phép thử | Kết quả | Nếu gán ngẫu nhiên theo từng dòng |",
        "|---|---:|---:|",
        f"| LightGBM, AUC out-of-fold | **{r['rct']['lgbm']:.3f}** | ≈ 0,5 |",
        f"| Logistic, AUC out-of-fold | {r['rct']['logit']:.3f} | ≈ 0,5 |",
        f"| LightGBM với is_treat bị xáo trộn | {r['rct']['perm']:.3f} | ≈ 0,5 |",
        f"| Dòng gần nhất cùng nhóm | **{r['rct']['nn_agree']:.1%}** | {r['rct']['nn_random']:.1%} |",
        "",
        "Quan hệ tuyến tính gần 0, nhưng những dòng **gần giống nhau** thường cùng nhóm. Hai cách giải thích:",
        "- **Gán theo cụm** (vd theo người dùng, mỗi người nhiều dòng): ước lượng vẫn không chệch, nhưng "
        "CI bootstrap theo dòng **hẹp quá mức**. Đây là cách giải thích được ủng hộ hơn: tín hiệu nằm ở vùng rất nhỏ "
        "(AUC tụt khi buộc lá lớn hơn), không ở quan hệ trơn với feature.",
        "- **Gán phụ thuộc feature** (không ngẫu nhiên): khi đó chênh hai nhóm trong RCT có thể **chệch**. "
        "Không loại trừ được hoàn toàn khi không có mã người dùng.",
        "",
        "Mức độ và cách báo: PREREG mục 11.1.",
        "",
        "## 2. Vùng chồng lấn",
        "| Mức cắt c | Trong [c, 1−c] — toàn bộ | nhóm nhận | nhóm không nhận | e < c | e > 1−c |",
        "|---:|---:|---:|---:|---:|---:|",
        *[f"| {o.clip:g} | {pct(o.all)} | {pct(o.treated)} | {pct(o.control)} | {pct(o.below)} | {pct(o.above)} |"
          for o in ov.itertuples()],
        "",
        "## 3. Trọng số IPW: ESS và cân bằng sau khi cân",
        "- **cắt (clip):** giữ mọi khách, chặn e về [c, 1 − c] → vẫn là quần thể train đầy đủ.",
        "- **bỏ (trim):** chỉ giữ khách có e trong [c, 1 − c] → quần thể **vùng chồng lấn**.",
        "",
        "| Cách | c | Số khách | ESS nhóm nhận | ESS nhóm không nhận | max \\|SMD\\| sau cân | Số feature \\|SMD\\| > 0,1 |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| chưa cân | — | {r['n_t'] + r['n_c']:,} | {r['n_t']:,} | {r['n_c']:,} | {r['smd_raw']:.3f} | "
        f"{r['n_raw']} / {len(FEATS)} |",
        *[f"| {'cắt' if s['how'] == 'clip' else 'bỏ'} | {s['clip']:g}{' (PREREG)' if s['clip'] == r['clip'] else ''} | "
          f"{s['n']:,} | {s['ess_t']:,.0f} | {s['ess_c']:,.0f} | {s['smd_max']:.3f} | {s['n_over']} / {len(FEATS)} |"
          for s in sens],
        "",
        "## 4. Hiệu chỉnh (calibration): e trung bình so với tỷ lệ nhận thực tế",
        "| Nhóm e | Số khách | e trung bình | Tỷ lệ nhận thực tế |",
        "|---:|---:|---:|---:|",
        *[f"| {int(c.bin) + 1} | {c.n:,} | {c.e_mean:.4f} | {c.t_rate:.4f} |" for c in cal.itertuples()],
        "",
        "Hình: `reports/figures/propensity.png`. e out-of-fold lưu ở `data/interim/propensity_train.parquet`.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or locked_config()  # chạy thật: kiểm PREREG trước khi đọc dữ liệu
    seed, p, pr = cfg["seed"], cfg["propensity"], cfg["prereg"]
    threads, folds, clip = cfg["duckdb"]["threads"], pr["crossfit_folds"], pr["propensity_clip"][0]
    set_seed(seed)
    pq, rep = cfg["paths"]["parquet"], cfg["paths"]["reports"]
    train, rct = load(pq / "train.parquet"), load(pq / "rct.parquet")
    x, t = train[FEATS].to_numpy(), train.is_treat.to_numpy()

    e = crossfit_propensity(x, t, p["lgbm"], folds, seed, threads)
    rct_chk = rct_assignment_check(rct[FEATS].to_numpy(), rct.is_treat.to_numpy(), p["lgbm"], folds,
                                   seed, threads)

    raw = smd(x[t == 1], x[t == 0])
    sens = []
    for c in p["clip_grid"]:
        # "cắt" (clip): giữ mọi khách, chặn e về [c, 1 − c]; "bỏ" (trim): chỉ giữ khách có e trong [c, 1 − c]
        keep = (e >= c) & (e <= 1 - c)
        for how, rows in [("clip", np.ones(len(t), bool)), ("trim", keep)]:
            w = ipw_weights(e[rows], t[rows], c)
            s = weighted_smd(x[rows], t[rows], w)
            sens.append({"clip": c, "how": how, "n": int(rows.sum()),
                         "ess_t": ess(w[t[rows] == 1]), "ess_c": ess(w[t[rows] == 0]),
                         "smd_max": float(np.abs(s).max()), "n_over": int((np.abs(s) > 0.1).sum())})
    r = {"auc": roc_auc_score(t, e), "rct": rct_chk, "folds": folds,
         "q": np.quantile(e, [0.01, 0.25, 0.5, 0.75, 0.99]), "clip": clip,
         "overlap": overlap_table(e, t, p["clip_grid"]), "sensitivity": sens,
         "calibration": calibration(e, t, p["bins"]),
         "n_t": int(t.sum()), "n_c": int((t == 0).sum()),
         "smd_raw": float(np.abs(raw).max()), "n_raw": int((np.abs(raw) > 0.1).sum())}

    pd.DataFrame({"data_id": train.data_id, "e": e.astype("float32")}).to_parquet(
        pq / "propensity_train.parquet", compression="zstd")
    rep.mkdir(parents=True, exist_ok=True)
    plot_e(e, t, clip, rep / "figures" / "propensity.png")
    write_report(rep / "propensity.md", r)
    main_ov = r["overlap"].set_index("clip").loc[clip]
    main_s = next(s for s in sens if s["clip"] == clip and s["how"] == "clip")
    trim_s = next(s for s in sens if s["clip"] == clip and s["how"] == "trim")
    print(f"AUC propensity train: {r['auc']:.3f}")
    print(f"RCT: AUC lgbm {rct_chk['lgbm']:.3f} | logit {rct_chk['logit']:.3f} | xáo trộn {rct_chk['perm']:.3f} | "
          f"láng giềng cùng nhóm {rct_chk['nn_agree']:.1%} (ngẫu nhiên {rct_chk['nn_random']:.1%})")
    print(f"Trong [{clip}, {1 - clip}]: {main_ov['all']:.1%} khách; e < {clip}: {main_ov['below']:.1%}")
    print(f"ESS (cắt {clip}): nhận {main_s['ess_t']:,.0f} / {r['n_t']:,} | "
          f"không nhận {main_s['ess_c']:,.0f} / {r['n_c']:,}")
    print(f"max |SMD|: trước cân {r['smd_raw']:.3f} → cắt e {main_s['smd_max']:.3f} | "
          f"chỉ giữ vùng chồng lấn {trim_s['smd_max']:.3f}")
    print(f"Ghi {rep / 'propensity.md'}")
    return r


if __name__ == "__main__":
    main()
