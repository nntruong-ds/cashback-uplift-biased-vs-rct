"""Bước 2: kiểm khối khoá trong PREREG.md khớp config + tính lực thống kê TRƯỚC khi đánh giá.

Chạy: python -m cbu.prereg   (hoặc make prereg)

Không đọc dữ liệu. Chỉ dùng cỡ mẫu và tỷ lệ mua của nhóm KHÔNG nhận voucher trong RCT,
đều lấy từ bảng tác giả công bố → không nhìn thấy hiệu quả voucher.
Mọi bước từ Bước 3 lấy config qua locked_config(): config lệch PREREG, mục 1–10 bị sửa so với commit
khoá, hoặc seed khác seed đã khoá → dừng trước khi đọc dữ liệu.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import yaml
from scipy.stats import norm

from cbu.config import ROOT, load_config

PREREG = ROOT / "PREREG.md"
LOCK_COMMIT = "0367556"  # commit khoá PREREG (Bước 2)
CHANGELOG_COMMIT = "9f11b1f"  # bản mục 11 cuối cùng TRƯỚC Bước 8 (11.1–11.4); sau đó mục 11 chỉ được ghi thêm
# Các số PREREG 11.2 chốt bằng chữ nhưng nằm ngoài khối LOCKED → kiểm riêng ở locked_config()
PINNED_11_2 = {("placebo", "n_perm"): 200, ("evaluate", "expected_duplicates"): 4388}
_BLOCK = re.compile(r"<!-- LOCKED:BEGIN -->\s*```yaml\n(.*?)```\s*<!-- LOCKED:END -->", re.S)


class PreregMismatch(Exception):
    """config.yaml khác khối đã khoá trong PREREG.md."""


def load_locked(path: Path = PREREG) -> dict:
    """Đọc khối YAML nằm giữa hai dấu LOCKED:BEGIN / LOCKED:END."""
    m = _BLOCK.search(path.read_text(encoding="utf-8"))
    if m is None:
        raise PreregMismatch(f"Không thấy khối LOCKED trong {path}")
    return yaml.safe_load(m.group(1))


def _flat(d: dict, prefix: str = "") -> dict:
    """{'primary': {'budget': 0.3}} → {'primary.budget': 0.3}, để báo lệch tới tận khoá con."""
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(_flat(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


def check_locked(cfg: dict, path: Path = PREREG) -> None:
    """Báo lỗi nếu config['prereg'] lệch PREREG.md; thông báo nêu đúng khoá bị lệch và hai giá trị."""
    locked, cur = _flat(load_locked(path)), _flat(cfg["prereg"])
    diffs = [f"{k} (PREREG {locked.get(k)!r}, config {cur.get(k)!r})"
             for k in sorted(set(locked) | set(cur)) if locked.get(k) != cur.get(k)]
    if diffs:
        raise PreregMismatch("config.yaml lệch PREREG.md ở: " + "; ".join(diffs))


def frozen_part(text: str) -> str:
    """Phần không được sửa sau khi khoá: từ mục 1 tới hết khối LOCKED (trước mục 11)."""
    return text[text.index("## 1. "):text.index("## 11. ")]


def changelog_part(text: str) -> str:
    """Mục 11 (nhật ký thay đổi), từ tiêu đề tới hết file."""
    return text[text.index("## 11. "):]


def _git_show(path: Path, commit: str) -> str:
    """Nội dung file ở một commit. Clone nông (--depth 1) hay tải ZIP thì không có commit cũ → báo rõ cách sửa."""
    res = subprocess.run(["git", "-C", str(path.parent), "show", f"{commit}:{path.name}"],
                         capture_output=True, text=True)
    if res.returncode != 0:
        raise PreregMismatch(f"không đọc được {path.name} ở commit {commit}: cần bản clone đủ lịch sử git "
                             "(không dùng --depth 1, không tải ZIP) để kiểm khoá PREREG")
    return res.stdout


def check_frozen(path: Path = PREREG, commit: str = LOCK_COMMIT, log_commit: str = CHANGELOG_COMMIT) -> None:
    """So với git, không so với chính file đang mở:
    (1) mục 1–10 + khối LOCKED phải giống hệt bản trong commit khoá;
    (2) mục 11 hiện tại phải BẮT ĐẦU bằng đúng mục 11 của log_commit, tức chỉ được ghi thêm ở cuối.

    Sửa cả config lẫn PREREG.md cho khớp nhau thì check_locked vẫn qua — hàm này bắt được trường hợp đó.
    """
    now = path.read_text(encoding="utf-8")
    if frozen_part(_git_show(path, commit)) != frozen_part(now):
        raise PreregMismatch(f"{path.name}: mục 1–10 hoặc khối LOCKED khác bản trong commit khoá {commit}")
    if not changelog_part(now).startswith(changelog_part(_git_show(path, log_commit)).rstrip("\n")):
        raise PreregMismatch(f"{path.name}: mục 11 đã bị sửa (không chỉ ghi thêm) so với commit {log_commit}")


def locked_config() -> dict:
    """Config cho mọi lần chạy thật từ Bước 3: kiểm đủ ba điều rồi mới trả về.

    Test truyền config giả thẳng vào main(cfg) nên không đi qua hàm này.
    """
    cfg = load_config()
    check_locked(cfg)
    check_frozen()
    if cfg["seed"] != cfg["prereg"]["seed"]:
        raise PreregMismatch(f"seed {cfg['seed']} khác seed đã khoá {cfg['prereg']['seed']}")
    for (sec, key), want in PINNED_11_2.items():
        if cfg.get(sec, {}).get(key) != want:
            raise PreregMismatch(f"{sec}.{key} = {cfg.get(sec, {}).get(key)!r}, PREREG 11.2 chốt {want}")
    return cfg


def _z(alpha: float, power: float) -> float:
    return norm.ppf(1 - alpha / 2) + norm.ppf(power)


def mde_ate(n_treat: int, n_control: int, q: float, alpha: float, power: float) -> float:
    """MDE (đ%) của chênh tỷ lệ mua giữa hai nhóm, khi tỷ lệ nền là q."""
    return 100 * _z(alpha, power) * (q * (1 - q) * (1 / n_treat + 1 / n_control)) ** 0.5


def mde_policy_vs_random(n: int, p_treat: float, budget: float, q_top: float, q_rest: float,
                         alpha: float, power: float) -> float:
    """MDE (đ%, tính trên toàn khách) của Δ = lợi ích policy top-k − lợi ích chọn ngẫu nhiên k.

    Var(Δ) ≈ [k(1−k)²·q_top(1−q_top) + (1−k)k²·q_rest(1−q_rest)] / (n·p(1−p))
    q_top / q_rest: tỷ lệ mua nền trong nhóm được chọn / phần còn lại.
    """
    k = budget
    var = (k * (1 - k) ** 2 * q_top * (1 - q_top)
           + (1 - k) * k ** 2 * q_rest * (1 - q_rest)) / (n * p_treat * (1 - p_treat))
    return 100 * _z(alpha, power) * var ** 0.5


def split_rate(q_mean: float, budget: float, ratio: float) -> tuple[float, float] | None:
    """Kịch bản: nhóm top-k có tỷ lệ nền gấp `ratio` lần trung bình. None nếu không thể (q_rest < 0)."""
    q_top = ratio * q_mean
    q_rest = (q_mean - budget * q_top) / (1 - budget)
    return (q_top, q_rest) if q_rest >= 0 else None


def power_table(cfg: dict) -> dict:
    """Bảng MDE theo ngân sách × mức tập trung, cho quần thể RCT."""
    pub, pr = cfg["data"]["published"]["rct"], cfg["prereg"]
    n_t, n_c = pub["n_treat"], pub["n_control"]
    n, q = n_t + n_c, pub["y_control"] / n_c          # q: tỷ lệ mua nền của nhóm không nhận
    alpha, power = pr["primary"]["alpha"], pr["planning"]["power"]
    budgets = [pr["primary"]["budget"]] + sorted({c[2] for c in pr["secondary"]["comparisons"]}
                                                  - {pr["primary"]["budget"]})
    rows = {}
    for k in budgets:
        rows[k] = {}
        for r in pr["planning"]["concentration"]:
            s = split_rate(q, k, r)
            rows[k][r] = None if s is None else mde_policy_vs_random(n, n_t / n, k, *s, alpha, power)
    return {"n": n, "p_treat": n_t / n, "q": q, "alpha": alpha, "power": power,
            "mde_ate": mde_ate(n_t, n_c, q, alpha, power), "rows": rows}


def write_report(path: Path, t: dict) -> None:
    ratios = list(next(iter(t["rows"].values())))
    head = "| Ngân sách | " + " | ".join(f"top gấp {r:g}× nền" for r in ratios) + " |"
    rows = []
    for i, (k, row) in enumerate(t["rows"].items()):
        cells = " | ".join("—" if v is None else f"{v:.3f}" for v in row.values())
        rows.append(f"| {k:.0%}{' (chính)' if i == 0 else ''} | {cells} |")
    lines = [
        "# Lực thống kê dự kiến — tính TRƯỚC khi đánh giá",
        "",
        "*File này do `make prereg` sinh ra; đừng sửa tay.*",
        "",
        f"- Quần thể RCT: n = {t['n']:,}; tỷ lệ nhận voucher p = {t['p_treat']:.3f}.",
        f"- Tỷ lệ mua nền (nhóm **không** nhận, số tác giả công bố): q = {t['q']:.4f}.",
        f"- α = {t['alpha']} (hai phía), power = {t['power']:.0%}.",
        "",
        "## MDE của chênh tỷ lệ mua toàn RCT (ATE)",
        f"**{t['mde_ate']:.3f} đ%** — tác động trung bình nhỏ hơn mức này thì RCT khó phát hiện.",
        "",
        "## MDE của so sánh chính: policy top-k so với chọn ngẫu nhiên k (đ% trên toàn khách)",
        "Cột = giả định nhóm được chọn có tỷ lệ mua nền gấp bao nhiêu lần trung bình. "
        "Mô hình càng dồn khách hay mua lên đầu, phương sai càng lớn, MDE càng lớn. "
        "\"—\" = kịch bản không thể (phần còn lại sẽ có tỷ lệ âm).",
        "",
        head,
        "|---|" + "---:|" * len(ratios),
        *rows,
        "",
        "Đây là xấp xỉ để lập kế hoạch (bỏ qua chính hiệu ứng voucher). "
        "Bước 9 sẽ so với độ rộng CI bootstrap thật.",
        "",
        "**Giả định các dòng độc lập.** Nếu voucher được gán theo cụm (PREREG mục 11.1) thì MDE thật lớn hơn "
        "√deff lần: gấp 1,41 lần ở deff = 2, gấp 2 lần ở deff = 4.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    if cfg is None:
        cfg = locked_config()
        print(f"OK  config.yaml khớp khối LOCKED; mục 1–10 giống commit khoá {LOCK_COMMIT}; seed đúng")
    else:
        check_locked(cfg)
    t = power_table(cfg)
    rep = cfg["paths"]["reports"]
    rep.mkdir(parents=True, exist_ok=True)
    write_report(rep / "prereg_power.md", t)
    k = cfg["prereg"]["primary"]["budget"]
    print(f"MDE ATE toàn RCT: {t['mde_ate']:.3f} đ%")
    for r, v in t["rows"][k].items():
        print(f"MDE so sánh chính (top {k:.0%}, nền gấp {r:g}×): {v:.3f} đ%")
    print(f"Ghi {rep / 'prereg_power.md'}")
    return t


if __name__ == "__main__":
    main()
