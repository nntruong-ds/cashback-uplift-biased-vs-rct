"""Bước 12: số viết tay trong README.md và MEMO.md phải khớp báo cáo do code sinh ra.

README và memo là chữ viết tay, nên dễ "trôi" khỏi số thật khi chạy lại hoặc khi sửa câu.
Test đọc số từ reports/*.md (nguồn sự thật duy nhất) rồi kiểm từng số xuất hiện đúng trong README / memo.
Báo cáo đổi số mà quên sửa README → test đỏ.
"""
import re

import pytest

from cbu.config import ROOT

REP = ROOT / "reports"


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8").replace("−", "-")  # dấu trừ Unicode → ASCII


def grab(text: str, pattern: str) -> tuple[str, ...]:
    m = re.search(pattern, text)
    assert m, f"không tìm thấy mẫu {pattern!r} trong báo cáo"
    return m.groups()


@pytest.fixture(scope="module")
def docs():
    return {"readme": read("README.md"), "memo": read("MEMO.md")}


def test_primary_and_h2_match_evaluation(docs):
    ev = read("reports/evaluation.md")
    d, lo, hi = grab(ev, r"Δ = ([\d.]+), CI 95% \[([-\d.]+); ([-\d.]+)\]")
    lo2, hi2 = grab(ev, r"\| 2 \| \[([-\d.]+); ([-\d.]+)\] \|")
    h2, h2lo, h2hi = grab(ev, r"\| H2 \|[^|]+\|[^|]+\| ([-\d.]+) \| \[([-\d.]+); ([-\d.]+)\]")
    for s in [f"+{d}", f"[{lo}; {hi}]", f"[{lo2}; {hi2}]", h2, f"[{h2lo}; {h2hi}]"]:
        assert s in docs["readme"], s
    # memo làm tròn 2 chữ số, kiểu Việt
    for v in [d, lo, hi]:
        assert f"{float(v):.2f}".replace(".", ",") in docs["memo"], v


def test_ate_numbers_match(docs):
    ate = read("reports/ate.md")
    rct, rlo, rhi = grab(ate, r"\| \*\*RCT\*\* \|[^|]+\|[^|]+\|[^|]+\| \*\*([\d.]+)\*\* \| \[([\d.]+); ([\d.]+)\]")
    transport = grab(ate, r"cân về quần thể RCT \| AIPW \|[^|]+\|[^|]+\| \*\*([\d.]+)\*\*")[0]
    aipw = grab(ate, r"train, cắt e 0.05 \| AIPW \|[^|]+\|[^|]+\| \*\*([\d.]+)\*\*")[0]
    naive = grab(ate, r"train, cắt e 0.05 \| ngây thơ \|[^|]+\|[^|]+\| \*\*([\d.]+)\*\*")[0]
    for s in [f"{rct} pp** [{rlo}; {rhi}]", f"**{transport} pp**", f"**{aipw} pp**", f"**{naive} pp**"]:
        assert s in docs["readme"], s


def test_placebo_money_power_match(docs):
    pl = read("reports/placebo.md")
    mean, lo, hi = grab(pl, r"trung bình ([-\d.]+), khoảng 2,5%–97,5% \[([-\d.]+); ([-\d.]+)\]")
    n_ge = grab(pl, r"\((\d+/\d+)\)")[0]
    assert f"**{mean}** [{lo}; {hi}]" in docs["readme"] and n_ge in docs["readme"]
    be, belo, behi, dr = grab(read("reports/money.md"), r"\| 30% \| ([\d.]+)% \[([\d.]+)%; ([\d.]+)%\] \| ([\d.]+)%")
    assert f"{be}% [{belo}; {behi}]" in docs["readme"] and f"{dr}%" in docs["readme"]
    n50 = grab(read("reports/power.md"), r"vững cả khi gán theo cụm\*\*\? \|[^|]+\|[^|]+\| (\d+) nghìn")[0]
    assert abs(int(n50) - 200) <= 5      # README / memo viết "about 200k" / "khoảng 200 nghìn"
    assert "200k" in docs["readme"] and "200 nghìn" in docs["memo"]
