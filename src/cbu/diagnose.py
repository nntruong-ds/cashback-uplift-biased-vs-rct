"""Bước 3: chẩn đoán dữ liệu — cân bằng trong RCT, tỷ lệ nhận voucher, lệch train ↔ RCT, tỷ lệ mua nền.

Chạy: python -m cbu.diagnose   (hoặc make diagnose)

Chỉ nhìn feature, `is_treat`, và `label` của nhóm KHÔNG nhận voucher (tỷ lệ nền).
Không so tỷ lệ mua giữa nhóm nhận và không nhận — việc đó là Bước 5.
Ghi: reports/diagnostics.md, reports/smd.csv, reports/figures/smd.png
"""
from __future__ import annotations

from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

from cbu.config import set_seed
from cbu.prereg import locked_config

N_FEATURES = 83
FEATS = [f"f{i}" for i in range(N_FEATURES)]


def load(pq: Path) -> pd.DataFrame:
    return pd.read_parquet(pq, columns=["label", "is_treat", *FEATS])


def smd(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Chênh trung bình chuẩn hoá cho từng cột: (mean_a − mean_b) / sqrt((var_a + var_b) / 2).

    Cột hằng số ở cả hai nhóm → 0 (không chia cho 0).
    """
    a, b = a.astype(np.float64), b.astype(np.float64)
    pooled = np.sqrt((a.var(axis=0) + b.var(axis=0)) / 2)
    diff = a.mean(axis=0) - b.mean(axis=0)
    return np.divide(diff, pooled, out=np.zeros_like(diff), where=pooled > 0)


def smd_table(train: pd.DataFrame, rct: pd.DataFrame) -> pd.DataFrame:
    """Bốn phép so: trong RCT (T vs C), trong train (T vs C), train vs RCT, khách không nhận của train vs RCT."""
    def arm(df, t):
        return df.loc[df.is_treat == t, FEATS].to_numpy()
    return pd.DataFrame({
        "feature": FEATS,
        "rct_t_vs_c": smd(arm(rct, 1), arm(rct, 0)),
        "train_t_vs_c": smd(arm(train, 1), arm(train, 0)),
        "train_vs_rct": smd(train[FEATS].to_numpy(), rct[FEATS].to_numpy()),
        "train_c_vs_rct": smd(arm(train, 0), rct[FEATS].to_numpy()),
    })


def smd_z2(smd_values: np.ndarray, n_t: int, n_c: int) -> dict:
    """SMD chia cho sai số chuẩn của nó khi gán ngẫu nhiên theo dòng (√(1/n_t + 1/n_c)) → z.

    Gán theo dòng: z² trung bình ≈ 1. Gán theo cụm m dòng gần giống nhau: z² ≈ m (cận trên của design effect).
    Bỏ feature hằng (SMD = 0). Bản "trung vị" ít nhạy với vài feature cực đoan: trung vị z² / 0,455.
    """
    z = np.asarray(smd_values)[np.asarray(smd_values) != 0] / np.sqrt(1 / n_t + 1 / n_c)
    return {"se": np.sqrt(1 / n_t + 1 / n_c), "n": len(z), "mean": float(np.mean(z ** 2)),
            "median": float(np.median(z ** 2) / 0.455), "over3": int((np.abs(z) > 3).sum())}


def share_ci(k: int, n: int) -> tuple[float, float, float]:
    """Tỷ lệ k/n và CI 95% (xấp xỉ chuẩn — n ở đây rất lớn)."""
    p = k / n
    h = 1.96 * np.sqrt(p * (1 - p) / n)
    return p, p - h, p + h


def ess(w: np.ndarray) -> float:
    """Cỡ mẫu hiệu dụng của trọng số: (Σw)² / Σw². Trọng số đều → bằng n."""
    return w.sum() ** 2 / (w ** 2).sum()


def make_lgbm(params: dict, seed: int, threads: int) -> lgb.LGBMClassifier:
    return lgb.LGBMClassifier(**params, random_state=seed, n_jobs=threads, verbose=-1)


def domain_classifier(x_train: np.ndarray, x_rct: np.ndarray, params: dict, folds: int,
                      seed: int, threads: int) -> dict:
    """Học phân biệt "dòng này thuộc RCT hay train" chỉ từ feature.

    AUC ≈ 0,5: hai tập giống nhau. AUC càng gần 1: càng dễ phân biệt → càng lệch.
    Trả về xác suất out-of-fold P(rct|x) cho MỌI dòng (cross-fit), AUC và độ quan trọng feature.
    """
    x = np.vstack([x_train, x_rct])
    y = np.r_[np.zeros(len(x_train)), np.ones(len(x_rct))]
    oof, gain = np.zeros(len(y)), np.zeros(x.shape[1])
    for fit_idx, pred_idx in StratifiedKFold(folds, shuffle=True, random_state=seed).split(x, y):
        m = make_lgbm(params, seed, threads).fit(x[fit_idx], y[fit_idx])
        oof[pred_idx] = m.predict_proba(x[pred_idx])[:, 1]
        gain += m.booster_.feature_importance("gain")
    return {"auc": roc_auc_score(y, oof), "p_train": oof[:len(x_train)],
            "gain": gain / gain.sum()}


def base_rates(train: pd.DataFrame, rct: pd.DataFrame, p_c: np.ndarray, clip: list[float],
               params: dict, seed: int, threads: int) -> dict:
    """Tỷ lệ mua nền (nhóm KHÔNG nhận) và hai cách hỏi: "nếu chỉ khác feature thì nền RCT là bao nhiêu?"

    (a) Cân lại: trọng số w = P(rct|x) / P(train_C|x) cho khách không nhận của train.
        p_c PHẢI đến từ domain classifier "khách không nhận của train vs RCT" — không phải "toàn bộ train
        vs RCT": ta cân lại nhóm không nhận, mà nhóm này khác hẳn nhóm nhận (SMD tới 0,9).
    (b) Mô hình: học P(mua|x) trên khách không nhận của train, dự đoán cho khách không nhận của RCT.
    """
    c_tr, c_rct = train.is_treat == 0, rct.is_treat == 0
    y_tr = train.loc[c_tr, "label"].to_numpy()
    p = np.clip(p_c, *clip)
    w = p / (1 - p)
    m = make_lgbm(params, seed, threads).fit(train.loc[c_tr, FEATS].to_numpy(), y_tr)
    return {
        "train": y_tr.mean(),
        "rct": rct.loc[c_rct, "label"].mean(),
        "reweighted": np.average(y_tr, weights=w),
        "ess": ess(w), "n_control_train": len(w),
        "clipped_share": np.mean((p_c < clip[0]) | (p_c > clip[1])),
        "max_w_ratio": w.max() / w.mean(),
        "model_on_rct": m.predict_proba(rct.loc[c_rct, FEATS].to_numpy())[:, 1].mean(),
        "model_on_train": m.predict_proba(train.loc[c_tr, FEATS].to_numpy())[:, 1].mean(),
    }


def plot_smd(tab: pd.DataFrame, threshold: float, out: Path) -> None:
    """Love plot: |SMD| của 83 feature, xếp theo độ lệch train ↔ RCT."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, surface = "#0b0b0b", "#52514e", "#fcfcfb"
    series = [("train_vs_rct", "train vs RCT (toàn bộ)", "#2a78d6", "o"),
              ("train_t_vs_c", "train: nhận vs không nhận", "#eb6834", "s"),
              ("rct_t_vs_c", "RCT: nhận vs không nhận", "#1baf7a", "D")]
    t = tab.assign(order=tab.train_vs_rct.abs()).sort_values("order")
    y = np.arange(len(t))
    fig, ax = plt.subplots(figsize=(7, 13), facecolor=surface)
    ax.set_facecolor(surface)
    for col, label, color, marker in series:
        ax.scatter(t[col].abs(), y, s=22, color=color, marker=marker, label=label,
                   edgecolors=surface, linewidths=0.8, zorder=3)
    ax.axvline(threshold, color=muted, lw=1, ls="--", zorder=2)
    ax.text(threshold, len(t) + 0.3, f" ngưỡng {threshold}", color=muted, fontsize=8, va="bottom")
    ax.set_yticks(y, t.feature, fontsize=6, color=muted)
    ax.set_ylim(-1, len(t) + 2)
    ax.set_xlabel("|SMD| (chênh trung bình chuẩn hoá)", color=ink)
    ax.set_title("Độ lệch feature: chọn lọc ở train, sạch trong RCT", color=ink, fontsize=11, loc="left")
    ax.grid(axis="x", color="#e6e5e1", lw=0.6, zorder=0)
    ax.tick_params(colors=muted)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend(loc="lower right", frameon=False, fontsize=8, labelcolor=ink)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=surface)
    plt.close(fig)


def write_report(path: Path, r: dict, thr: float) -> None:
    tab, b = r["smd"], r["base"]
    n_over = {c: int((tab[c].abs() > thr).sum()) for c in tab.columns[1:]}
    top = r["top_domain"]
    lines = [
        "# Chẩn đoán dữ liệu (Bước 3)",
        "",
        "*File này do `make diagnose` sinh ra; đừng sửa tay. Chỉ mô tả — không thuộc so sánh tiền đăng ký.*",
        "",
        "## 1. Tỷ lệ nhận voucher",
        "| Tập | Nhận / tổng | Tỷ lệ | CI 95% |",
        "|---|---:|---:|---|",
        *[f"| {k} | {v['k']:,} / {v['n']:,} | {v['p']:.2%} | [{v['lo']:.2%}; {v['hi']:.2%}] |"
          for k, v in r["share"].items()],
        "",
        "Tỷ lệ thiết kế của RCT không được công bố → **không kiểm SRM** (PREREG mục 7).",
        "",
        "## 2. Cân bằng feature (SMD, ngưỡng " f"{thr})",
        "| So sánh | max \\|SMD\\| | Số feature \\|SMD\\| > " f"{thr} |",
        "|---|---:|---:|",
        f"| RCT: nhận vs không nhận | {tab.rct_t_vs_c.abs().max():.3f} | {n_over['rct_t_vs_c']} / {N_FEATURES} |",
        f"| train: nhận vs không nhận | {tab.train_t_vs_c.abs().max():.3f} | {n_over['train_t_vs_c']} / {N_FEATURES} |",
        f"| train vs RCT (toàn bộ) | {tab.train_vs_rct.abs().max():.3f} | {n_over['train_vs_rct']} / {N_FEATURES} |",
        f"| train (không nhận) vs RCT | {tab.train_c_vs_rct.abs().max():.3f} | {n_over['train_c_vs_rct']} / {N_FEATURES} |",
        "",
        f"- Kiểm tra PREREG mục 7.1 (cân bằng trong RCT, max |SMD| < {thr}): "
        f"**{'QUA' if r['balance_ok'] else 'KHÔNG QUA'}**.",
        f"- Nhưng với n lớn, ngưỡng {thr} rất lỏng. Nếu gán ngẫu nhiên theo dòng, SMD trong RCT chỉ dao động "
        f"với sai số chuẩn {r['z2']['se']:.4f}. Đo được: z² trung bình **{r['z2']['mean']:.1f}** "
        f"(qua trung vị {r['z2']['median']:.1f}; gán theo dòng thì ≈ 1), {r['z2']['over3']}/{r['z2']['n']} feature "
        "có |z| > 3 → dấu hiệu các dòng **không độc lập** (Bước 4; PREREG mục 11.1).",
        "- Chi tiết từng feature: `reports/smd.csv`; hình: `reports/figures/smd.png`.",
        "",
        "## 3. Domain classifier: phân biệt train với RCT chỉ từ feature",
        f"- Toàn bộ train vs RCT — AUC out-of-fold: **{r['domain_auc']:.3f}** (0,5 = không phân biệt được).",
        f"- Khách không nhận của train vs RCT — AUC: **{r['domain_auc_c']:.3f}** (dùng làm trọng số ở mục 4a).",
        "- Feature đóng góp nhiều nhất (tỷ trọng gain): "
        + ", ".join(f"`{f}` {g:.0%}" for f, g in top) + ".",
        "",
        "## 4. Tỷ lệ mua nền (nhóm KHÔNG nhận voucher)",
        "| Cách tính | Tỷ lệ |",
        "|---|---:|",
        f"| train, thực tế | {b['train']:.2%} |",
        f"| RCT, thực tế | {b['rct']:.2%} |",
        f"| (a) train cân lại theo feature của RCT | {b['reweighted']:.2%} |",
        f"| (b) mô hình học trên train, dự đoán cho RCT | {b['model_on_rct']:.2%} |",
        "",
        f"- (a): ESS của trọng số = **{b['ess']:,.0f}** / {b['n_control_train']:,} dòng "
        f"({b['ess'] / b['n_control_train']:.1%}); trọng số lớn nhất gấp {b['max_w_ratio']:,.0f} lần trung bình; "
        f"{b['clipped_share']:.2%} dòng có P(rct|x) bị cắt. ESS nhỏ → con số này dao động mạnh.",
        f"- (b): kiểm tra mô hình — trung bình dự đoán trên chính train = {b['model_on_train']:.2%} "
        f"(thực tế {b['train']:.2%}).",
        "- Nếu (a) và (b) gần 3,33% → chênh nền chủ yếu do **khác feature**. "
        "Nếu còn xa → phần còn lại do thứ feature không thấy (thời điểm, chiến dịch, cách thu thập).",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or locked_config()  # chạy thật: kiểm PREREG trước khi đọc dữ liệu
    seed, d = cfg["seed"], cfg["diagnose"]
    threads = cfg["duckdb"]["threads"]
    set_seed(seed)
    pq, rep = cfg["paths"]["parquet"], cfg["paths"]["reports"]
    train, rct = load(pq / "train.parquet"), load(pq / "rct.parquet")

    share = {}
    for name, df in [("train", train), ("rct", rct)]:
        k, n = int(df.is_treat.sum()), len(df)
        p, lo, hi = share_ci(k, n)
        share[name] = {"k": k, "n": n, "p": p, "lo": lo, "hi": hi}

    tab = smd_table(train, rct)
    thr = cfg["prereg"]["balance_max_smd"]
    dom = domain_classifier(train[FEATS].to_numpy(), rct[FEATS].to_numpy(), d["lgbm"], d["folds"],
                            seed, threads)
    top = sorted(zip(FEATS, dom["gain"]), key=lambda t: -t[1])[:5]
    c = train.is_treat == 0
    dom_c = domain_classifier(train.loc[c, FEATS].to_numpy(), rct[FEATS].to_numpy(), d["lgbm"],
                              d["folds"], seed, threads)
    base = base_rates(train, rct, dom_c["p_train"], d["domain_clip"], d["lgbm"], seed, threads)

    r = {"share": share, "smd": tab, "balance_ok": bool(tab.rct_t_vs_c.abs().max() < thr),
         "z2": smd_z2(tab.rct_t_vs_c.to_numpy(), share["rct"]["k"], share["rct"]["n"] - share["rct"]["k"]),
         "domain_auc": dom["auc"], "domain_auc_c": dom_c["auc"], "top_domain": top, "base": base}
    rep.mkdir(parents=True, exist_ok=True)
    tab.round(4).to_csv(rep / "smd.csv", index=False)
    plot_smd(tab, thr, rep / "figures" / "smd.png")
    write_report(rep / "diagnostics.md", r, thr)
    print(f"Cân bằng RCT: max |SMD| = {tab.rct_t_vs_c.abs().max():.3f} → {'QUA' if r['balance_ok'] else 'KHÔNG QUA'}")
    print(f"Domain AUC train ↔ RCT: {dom['auc']:.3f}")
    print(f"Nền: train {base['train']:.2%} | RCT {base['rct']:.2%} | "
          f"cân lại {base['reweighted']:.2%} | mô hình {base['model_on_rct']:.2%}")
    print(f"Ghi {rep / 'diagnostics.md'}")
    return r


if __name__ == "__main__":
    main()
