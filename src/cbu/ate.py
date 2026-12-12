"""Bước 5: ATE — ước lượng từ train thiên lệch (ngây thơ / plug-in / IPW / AIPW) đặt cạnh ATE của RCT.

Chạy: python -m cbu.ate   (hoặc make ate)

Lần đầu tiên CODE của dự án so sánh tỷ lệ mua giữa nhóm nhận và không nhận (được phép vì PREREG đã commit).
Số đếm theo nhóm của RCT đã được tác giả công bố từ trước (config, Bước 1), nên ATE của RCT không phải điều mới.
Đây là phân tích MÔ TẢ (PREREG mục 6): không kiểm định, không dùng để chọn gì cho Bước 6–8.
Đọc: data/interim/propensity_train.parquet (Bước 4).
Ghi: data/interim/outcome_train.parquet (μ0, μ1 out-of-fold), reports/ate.md, reports/figures/ate.png
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from cbu.config import set_seed
from cbu.prereg import locked_config
from cbu.diagnose import FEATS, domain_classifier, ess, make_lgbm


def load(pq: Path) -> pd.DataFrame:
    return pd.read_parquet(pq, columns=["data_id", "label", "is_treat", *FEATS])


def wmean_se(v: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    """Trung bình có trọng số Σwv/Σw và sai số chuẩn tuyến tính hoá √Σw²(v − m)² / Σw.

    w = 1 → trung bình thường và sd/√n.
    """
    m = float(np.sum(w * v) / np.sum(w))
    return m, float(np.sqrt(np.sum(w ** 2 * (v - m) ** 2)) / np.sum(w))


def crossfit_outcome(x: np.ndarray, y: np.ndarray, t: np.ndarray, params: dict, folds: int, seed: int,
                     threads: int) -> tuple[np.ndarray, np.ndarray]:
    """μ1(x) = P(mua | x, nhận), μ0(x) = P(mua | x, không nhận), out-of-fold cho MỌI dòng.

    Mỗi phần: μ1 học trên khách nhận, μ0 trên khách không nhận ở các phần còn lại,
    rồi dự đoán CẢ HAI cho phần giữ ra. Chia phần phân tầng theo (is_treat, label).
    """
    mu0, mu1 = np.zeros(len(y)), np.zeros(len(y))
    for fit_idx, pred_idx in StratifiedKFold(folds, shuffle=True, random_state=seed).split(x, 2 * t + y):
        for arm, out in [(0, mu0), (1, mu1)]:
            idx = fit_idx[t[fit_idx] == arm]
            out[pred_idx] = make_lgbm(params, seed, threads).fit(x[idx], y[idx]).predict_proba(x[pred_idx])[:, 1]
    return mu0, mu1


def aipw_pseudo(y: np.ndarray, t: np.ndarray, e: np.ndarray, mu0: np.ndarray,
                mu1: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """φ1, φ0 của AIPW cho từng dòng: dự đoán μ + phần dư cân bằng 1/e. φ1 − φ0 = pseudo-outcome DR."""
    return mu1 + t * (y - mu1) / e, mu0 + (1 - t) * (y - mu0) / (1 - e)


def estimators(y: np.ndarray, t: np.ndarray, e: np.ndarray, mu0: np.ndarray, mu1: np.ndarray,
               w: np.ndarray | None = None) -> dict:
    """Bốn cách ước lượng ATE. Mỗi cách trả về Y(1), Y(0), ATE và sai số chuẩn (se).

    w: trọng số quần thể (mặc định 1 = quần thể của chính dữ liệu; Bước 5 dùng để "chuyển" sang RCT).
    e phải đã được cắt / lọc trước khi gọi.
    """
    w = np.ones(len(y)) if w is None else w
    t1, t0 = t == 1, t == 0
    out = {}
    # ngây thơ: so thẳng hai nhóm như đang có
    (m1, s1), (m0, s0) = wmean_se(y[t1], w[t1]), wmean_se(y[t0], w[t0])
    out["naive"] = {"y1": m1, "y0": m0, "ate": m1 - m0, "se": np.hypot(s1, s0)}
    # plug-in (g-computation): hỏi mô hình "nếu ai cũng nhận / không ai nhận thì sao"; se bỏ qua sai số mô hình
    out["plugin"] = {"y1": wmean_se(mu1, w)[0], "y0": wmean_se(mu0, w)[0],
                     "ate": wmean_se(mu1 - mu0, w)[0], "se": np.nan}
    # IPW chuẩn hoá (Hájek): mỗi nhóm cân về quần thể chung bằng 1/e hoặc 1/(1 − e)
    (m1, s1), (m0, s0) = wmean_se(y[t1], (w / e)[t1]), wmean_se(y[t0], (w / (1 - e))[t0])
    out["ipw"] = {"y1": m1, "y0": m0, "ate": m1 - m0, "se": np.hypot(s1, s0)}
    # AIPW (doubly robust): plug-in + phần dư được cân bằng 1/e; đúng nếu μ ĐÚNG hoặc e ĐÚNG
    phi1, phi0 = aipw_pseudo(y, t, e, mu0, mu1)
    ate, se = wmean_se(phi1 - phi0, w)
    out["aipw"] = {"y1": wmean_se(phi1, w)[0], "y0": wmean_se(phi0, w)[0], "ate": ate, "se": se}
    return out


def rct_ate(y: np.ndarray, t: np.ndarray, deffs: list[float]) -> dict:
    """ATE của RCT = chênh tỷ lệ mua hai nhóm; se Neyman. Thêm CI nếu dòng không độc lập (design effect)."""
    r = estimators(y, t, np.full(len(y), 0.5), np.zeros(len(y)), np.zeros(len(y)))["naive"]
    r["deff"] = [(d, r["ate"] - 1.96 * r["se"] * np.sqrt(d), r["ate"] + 1.96 * r["se"] * np.sqrt(d)) for d in deffs]
    return r


def plot_forest(rows: list[dict], rct: dict, out: Path) -> None:
    """Mỗi dòng một ước lượng ATE ± 95% CI; dải cam = CI của RCT.

    Hai dòng cuối (cân về RCT, RCT) cùng quần thể RCT — chỉ chúng so trực tiếp được; vạch ngang tách hai nhóm.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, muted, surface, blue, orange = "#0b0b0b", "#52514e", "#fcfcfb", "#2a78d6", "#eb6834"
    fig, ax = plt.subplots(figsize=(8, 0.42 * len(rows) + 1.4), facecolor=surface)
    ax.set_facecolor(surface)
    lo, hi = 100 * (rct["ate"] - 1.96 * rct["se"]), 100 * (rct["ate"] + 1.96 * rct["se"])
    ax.axvspan(lo, hi, color=orange, alpha=0.15, lw=0)
    ax.axvline(100 * rct["ate"], color=orange, lw=2)
    ax.axvline(0, color=muted, lw=0.8)
    ax.axhline(1.5, color=muted, lw=0.8, ls=":")
    side = ax.get_yaxis_transform()  # x theo tỷ lệ trục (0–1), y theo dữ liệu → chữ luôn nằm sát mép phải
    ax.text(0.99, 1.45, "↓ cùng quần thể RCT: so trực tiếp được", transform=side, ha="right", va="top",
            fontsize=8, color=muted)
    ax.text(0.99, 1.55, "↑ quần thể train", transform=side, ha="right", va="bottom", fontsize=8, color=muted)
    for i, r in enumerate(rows):
        yv, a = len(rows) - 1 - i, 100 * r["ate"]
        color = orange if r["label"] == "RCT" else blue
        if np.isfinite(r["se"]):
            ax.plot([a - 196 * r["se"], a + 196 * r["se"]], [yv, yv], color=color, lw=2, solid_capstyle="round")
        ax.plot(a, yv, "o", ms=8, color=color, mec=surface, mew=2)
        ax.text(a, yv + 0.28, f"{a:.2f}", ha="center", fontsize=8, color=ink)
    ax.set_yticks(range(len(rows)), [r["label"] for r in rows][::-1], color=ink, fontsize=9)
    ax.set_xlabel("ATE (điểm phần trăm) ± 95% CI — dải cam: RCT (CI theo dòng)", color=ink)
    ax.set_title("Hiệu chỉnh giảm mạnh thiên lệch,\nnhưng so cùng quần thể vẫn chưa tái tạo được RCT",
                 color=ink, fontsize=11, loc="left")
    ax.grid(axis="x", color="#e6e5e1", lw=0.6)
    ax.tick_params(colors=muted)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, facecolor=surface)
    plt.close(fig)


NAMES = {"naive": "ngây thơ", "plugin": "plug-in (μ1 − μ0)", "ipw": "IPW", "aipw": "AIPW"}


def write_report(path: Path, r: dict) -> None:
    pp = lambda v: f"{100 * v:.2f}"  # noqa: E731
    ci = lambda d: "—" if not np.isfinite(d["se"]) else f"[{pp(d['ate'] - 1.96 * d['se'])}; {pp(d['ate'] + 1.96 * d['se'])}]"  # noqa: E731
    lift = lambda d: f"{d['ate'] / d['y0']:+.0%}" if d["y0"] > 0 else "—"  # noqa: E731

    def row(pop, name, d, extra=""):
        return (f"| {pop} | {name} | {pp(d['y1'])} | {pp(d['y0'])} | **{pp(d['ate'])}** | {ci(d)} | "
                f"{lift(d)} | {extra} |")

    rct, c = r["rct"], r["clip"]
    lines = [
        "# ATE: train thiên lệch so với RCT (Bước 5)",
        "",
        "*File này do `make ate` sinh ra; đừng sửa tay. Phân tích **mô tả** (PREREG mục 6), không kiểm định.*",
        "",
        "Đơn vị: điểm phần trăm (đ%). Y(1), Y(0): tỷ lệ mua ước lượng nếu **mọi** khách trong quần thể "
        "nhận / không nhận voucher. Lift tương đối = ATE / Y(0).",
        "",
        f"**Tóm tắt.** Trên train, hiệu chỉnh co chênh lệch từ {pp(r['full']['naive']['ate'])} (ngây thơ) "
        f"về {pp(r['full']['aipw']['ate'])} đ% (AIPW). Nhưng chỉ dòng *cân về quần thể RCT* mới so trực tiếp được "
        f"với RCT, và ở đó AIPW cho {pp(r['transport']['aipw']['ate'])} so với {pp(rct['ate'])} đ% của RCT: "
        "hiệu chỉnh theo feature quan sát được **chưa đủ**. Các dòng train khác thuộc quần thể khác, "
        "nên việc chúng rơi gần RCT không chứng minh phương pháp đúng.",
        "",
        "## 1. Cùng quần thể RCT — so trực tiếp được",
        "| Quần thể | Cách ước lượng | Y(1) | Y(0) | ATE | 95% CI | Lift tương đối | Ghi chú |",
        "|---|---|---:|---:|---:|---:|---:|---|",
        row("**RCT**", "chênh hai nhóm", rct, f"n = {r['n_rct']:,}; CI theo dòng (xem mục 4)"),
        row("train → cân về quần thể RCT", "AIPW", r["transport"]["aipw"],
            f"ESS {r['transport_ess']:,.0f} / {r['n_train']:,}; CI chưa tính sai số của trọng số"),
        row("train → cân về quần thể RCT", "plug-in (μ1 − μ0)", r["transport"]["plugin"], ""),
        "",
        "## 2. Quần thể train — chỉ để thấy hiệu chỉnh co thiên lệch tới đâu",
        "| Quần thể | Cách ước lượng | Y(1) | Y(0) | ATE | 95% CI | Lift tương đối | Ghi chú |",
        "|---|---|---:|---:|---:|---:|---:|---|",
        *[row(f"train, cắt e {c:g}", NAMES[k], r["full"][k], f"n = {r['n_train']:,}") for k in NAMES],
        *[row(f"train vùng chồng lấn [{c:g}; {1 - c:g}]", NAMES[k], r["trim"][k], f"n = {r['n_trim']:,}")
          for k in NAMES],
        "",
        "- *cắt*: giữ mọi khách train, chặn e về [c, 1 − c] → mục tiêu là quần thể train (nhưng còn lệch, Bước 4).",
        "- *vùng chồng lấn*: chỉ giữ khách có e trong [c, 1 − c] → mục tiêu là **quần thể khác** (47% train).",
        "- *cân về RCT*: AIPW trên mọi khách train, mỗi dòng nhân trọng số P(rct|x)/(1 − P(rct|x)) "
        f"(domain classifier cross-fit, cắt {r['domain_clip']}). CI coi trọng số là cố định nên **hẹp hơn thật**.",
        f"- ESS {r['transport_ess']:,.0f} ở đây khác ESS ở `diagnostics.md` mục 4a: ở đây cân **mọi** khách train "
        "bằng bộ phân loại \"toàn bộ train vs RCT\" (AUC 0,69, trọng số đều hơn); ở Bước 3 chỉ cân **khách không nhận** "
        "bằng bộ phân loại riêng (AUC 0,77, trọng số rất lệch).",
        "",
        "## 3. Độ nhạy theo mức cắt e (train)",
        "| Cách | c | Số khách | IPW | AIPW | AIPW 95% CI |",
        "|---|---:|---:|---:|---:|---:|",
        *[f"| {'cắt' if s['how'] == 'clip' else 'bỏ'} | {s['clip']:g} | {s['n']:,} | {pp(s['est']['ipw']['ate'])} | "
          f"{pp(s['est']['aipw']['ate'])} | {ci(s['est']['aipw'])} |" for s in r["sensitivity"]],
        "",
        "## 4. CI của RCT nếu các dòng không độc lập",
        "Bước 3–4 thấy dấu hiệu voucher được gán theo cụm. Khi đó phương sai thật = phương sai theo dòng × "
        "design effect (deff). PREREG mục 11.1 ước lượng gián tiếp deff nằm trong khoảng 1 đến khoảng 3,4–5,6.",
        "",
        "| deff | 95% CI của ATE RCT |",
        "|---:|---:|",
        *[f"| {d:g}{' (giả định dòng độc lập)' if d == 1 else ''} | [{pp(a)}; {pp(b)}] |" for d, a, b in rct["deff"]],
        "",
        "## 5. Kiểm tra mô hình kết quả μ (out-of-fold)",
        f"- Nhóm nhận: μ1 trung bình {pp(r['cal']['mu1_t'])} đ% · tỷ lệ mua thật {pp(r['cal']['y_t'])} đ%.",
        f"- Nhóm không nhận: μ0 trung bình {pp(r['cal']['mu0_c'])} đ% · tỷ lệ mua thật {pp(r['cal']['y_c'])} đ%.",
        f"- Cân về RCT, Y(0) ước lượng {pp(r['transport']['aipw']['y0'])} đ% · RCT thật {pp(rct['y0'])} đ% "
        "(phép cân có tái tạo được tỷ lệ nền của RCT không?).",
        "",
        "Hình: `reports/figures/ate.png`. μ0, μ1 out-of-fold lưu ở `data/interim/outcome_train.parquet`.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or locked_config()  # chạy thật: kiểm PREREG trước khi đọc dữ liệu
    seed, a, d, pr = cfg["seed"], cfg["ate"], cfg["diagnose"], cfg["prereg"]
    threads, folds, clip = cfg["duckdb"]["threads"], pr["crossfit_folds"], pr["propensity_clip"][0]
    set_seed(seed)
    pq, rep = cfg["paths"]["parquet"], cfg["paths"]["reports"]
    train, rct = load(pq / "train.parquet"), load(pq / "rct.parquet")
    prop = pd.read_parquet(pq / "propensity_train.parquet")
    if not (prop.data_id.to_numpy() == train.data_id.to_numpy()).all():
        raise ValueError("propensity_train.parquet lệch thứ tự với train — chạy lại make propensity")
    x, y, t, e = train[FEATS].to_numpy(), train.label.to_numpy(), train.is_treat.to_numpy(), prop.e.to_numpy(float)

    mu0, mu1 = crossfit_outcome(x, y, t, a["lgbm"], folds, seed, threads)
    rct_r = rct_ate(rct.label.to_numpy(), rct.is_treat.to_numpy(), a["deff_grid"])

    sens = []
    for c in cfg["propensity"]["clip_grid"]:
        keep = (e >= c) & (e <= 1 - c)
        for how, rows in [("clip", np.ones(len(t), bool)), ("trim", keep)]:
            est = estimators(y[rows], t[rows], np.clip(e[rows], c, 1 - c), mu0[rows], mu1[rows])
            sens.append({"clip": c, "how": how, "n": int(rows.sum()), "est": est})
    full = next(s for s in sens if s["clip"] == clip and s["how"] == "clip")
    trim = next(s for s in sens if s["clip"] == clip and s["how"] == "trim")

    # chuyển sang quần thể RCT: cân MỌI dòng train (không chỉ một nhóm) theo P(rct|x)
    dom = domain_classifier(x, rct[FEATS].to_numpy(), d["lgbm"], d["folds"], seed, threads)
    p_rct = np.clip(dom["p_train"], *d["domain_clip"])
    w = p_rct / (1 - p_rct)
    transport = estimators(y, t, np.clip(e, clip, 1 - clip), mu0, mu1, w)

    r = {"rct": rct_r, "full": full["est"], "trim": trim["est"], "transport": transport,
         "sensitivity": sens, "clip": clip, "n_train": len(t), "n_trim": trim["n"], "n_rct": len(rct),
         "domain_auc": dom["auc"], "domain_clip": d["domain_clip"], "transport_ess": ess(w),
         "cal": {"mu1_t": mu1[t == 1].mean(), "y_t": y[t == 1].mean(),
                 "mu0_c": mu0[t == 0].mean(), "y_c": y[t == 0].mean()}}

    pd.DataFrame({"data_id": train.data_id, "mu0": mu0.astype("float32"), "mu1": mu1.astype("float32")}).to_parquet(
        pq / "outcome_train.parquet", compression="zstd")
    rep.mkdir(parents=True, exist_ok=True)
    forest = [{"label": f"train, {NAMES[k]}", **r["full"][k]} for k in ["naive", "ipw", "aipw"]]
    forest += [{"label": f"vùng chồng lấn, {NAMES[k]}", **r["trim"][k]} for k in ["naive", "ipw", "aipw"]]
    forest += [{"label": "train → cân về RCT, AIPW", **transport["aipw"]}, {"label": "RCT", **rct_r}]
    plot_forest(forest, rct_r, rep / "figures" / "ate.png")
    write_report(rep / "ate.md", r)
    f = lambda v: f"{100 * v:.2f}"  # noqa: E731
    print(f"RCT: ATE {f(rct_r['ate'])} đ% ± {f(1.96 * rct_r['se'])} (CI theo dòng)")
    for k in NAMES:
        print(f"train {NAMES[k]:>18}: cắt {clip} → {f(full['est'][k]['ate'])} | "
              f"vùng chồng lấn → {f(trim['est'][k]['ate'])}")
    print(f"train → cân về RCT, AIPW: {f(transport['aipw']['ate'])} (ESS {r['transport_ess']:,.0f}); "
          f"Y(0) {f(transport['aipw']['y0'])} vs RCT {f(rct_r['y0'])}")
    print(f"Ghi {rep / 'ate.md'}")
    return r


if __name__ == "__main__":
    main()
