"""Bước 12: số viết tay trong README.md và MEMO.md phải khớp báo cáo do code sinh ra.

README và memo là chữ viết tay, nên dễ "trôi" khỏi số thật khi chạy lại hoặc khi sửa câu.
Test đọc số từ reports/*.md (nguồn sự thật duy nhất) rồi kiểm từng số xuất hiện đúng trong README / memo.
Báo cáo đổi số mà quên sửa README → test đỏ.
"""
import re

import pytest

from cbu.config import ROOT

NUM = r"-?[\d.]+"


def read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8").replace("−", "-")  # dấu trừ Unicode → ASCII


def grab(text: str, pattern: str) -> tuple[str, ...]:
    m = re.search(pattern, text)
    assert m, f"không tìm thấy mẫu {pattern!r} trong báo cáo"
    return m.groups()


def has(doc: str, s: str) -> bool:
    """s có mặt như một cụm trọn vẹn: không dính chữ số / dấu chấm ở hai đầu ("2/200" không khớp "12/200")."""
    return re.search(rf"(?<![\d.]){re.escape(s)}(?![\d])", doc) is not None


def vn(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace(".", ",")


@pytest.fixture(scope="module")
def docs():
    return {"readme": read("README.md"), "memo": read("MEMO.md")}


def test_primary_h2_ratio_gates_match_evaluation(docs):
    ev = read("reports/evaluation.md")
    d, lo, hi = grab(ev, rf"Δ = ({NUM}), CI 95% \[({NUM}); ({NUM})\]")
    lo2, hi2 = grab(ev, rf"\| 2 \| \[({NUM}); ({NUM})\] \|")
    h2, h2lo, h2hi = grab(ev, rf"\| H2 \|[^|]+\|[^|]+\| ({NUM}) \| \[({NUM}); ({NUM})\]")
    _, rlo, rhi = grab(ev, rf"Tỷ số [^=]+= ({NUM}), CI 95% \[({NUM}); ({NUM})\]")
    q5, q5lo, q5hi = grab(ev, rf"\| Q5 \|[^|]+\|[^|]+\| ({NUM}) \| \[({NUM}); ({NUM})\]")
    for s in [f"+{d} pp", f"[{lo}; {hi}]", f"[{lo2}; {hi2}]", h2, f"[{h2lo}; {h2hi}]",
              f"[{float(rlo):.1f}; {float(rhi):.1f}]", f"{q5} pp [{q5lo}; {q5hi}]"]:
        assert has(docs["readme"], s), s
    for v in [d, lo, hi]:                       # memo: 2 chữ số, kiểu Việt
        assert has(docs["memo"], vn(float(v))), v
    # khoảng lift tương đối của từng mô hình (GATES) phải là min–max thật
    for model, label in [("DR-learner", "DR"), ("P\\(mua\\)", "P(buy)")]:
        block = ev[re.search(rf"Nhóm theo điểm {model}", ev).start():]
        lifts = [int(x) for x in re.findall(r"\| ([+-]\d+)% \|$", block[:block.find("\n\n")], re.M)]
        assert f"{label}: +{min(lifts)}% to +{max(lifts)}%" in docs["readme"], (label, lifts)


def test_ate_numbers_match(docs):
    ate = read("reports/ate.md")
    rct, rlo, rhi = grab(ate, rf"\| \*\*RCT\*\* \|[^|]+\|[^|]+\|[^|]+\| \*\*({NUM})\*\* \| \[({NUM}); ({NUM})\]")
    transport = grab(ate, rf"cân về quần thể RCT \| AIPW \|[^|]+\|[^|]+\| \*\*({NUM})\*\*")[0]
    aipw = grab(ate, rf"train, cắt e 0.05 \| AIPW \|[^|]+\|[^|]+\| \*\*({NUM})\*\*")[0]
    naive = grab(ate, rf"train, cắt e 0.05 \| ngây thơ \|[^|]+\|[^|]+\| \*\*({NUM})\*\*")[0]
    for s in [f"**{rct} pp** [{rlo}; {rhi}]", f"**{transport} pp**", f"**{aipw} pp**", f"**{naive} pp**"]:
        assert s in docs["readme"], s
    assert has(docs["memo"], vn(float(transport))) and has(docs["memo"], vn(float(rct)))


def test_placebo_money_match(docs):
    pl = read("reports/placebo.md")
    mean, lo, hi = grab(pl, rf"trung bình ({NUM}), khoảng 2,5%–97,5% \[({NUM}); ({NUM})\]")
    assert f"**{mean}** [{lo}; {hi}]" in docs["readme"]
    money = read("reports/money.md")
    be, belo, behi, dr, _, pb = grab(money, rf"\| 30% \| ({NUM})% \[({NUM})%; ({NUM})%\] \| ({NUM})% \[[^|]+\| ({NUM})% \[[^|]+\| ({NUM})% \[")
    for s in [f"{be}% [{belo}; {behi}]", f"DR top 30%: {dr}%", f"P(buy) top 30%: {pb}%"]:
        assert s in docs["readme"], s
    # tổng chênh lãi DR − P(mua) (triệu đ, làm tròn) phải là con số README trích, không phải một thành phần
    tot, tlo, thi = grab(money, r"DR-learner - P\(mua\) \| ([\d.]+) đ \[(-?[\d.]+) đ; (-?[\d.]+) đ\]")
    mil = [round(int(x.replace(".", "")) / 1e6) for x in (tot, tlo, thi)]
    assert f"+{mil[0]}M VND per 1M customers, CI [{mil[1]}M; {mil[2]}M]" in docs["readme"], mil


def test_sample_sizes_match_power(docs):
    pw = read("reports/power.md")
    n_p, n_p85 = grab(pw, r"\*\*P\(mua\)\*\* top 30%[^|]*\|[^|]+\|[^|]+\| (\d+) nghìn \|[^|]+\| (\d+) nghìn")
    n_shrunk = grab(pw, r"Δ thận trọng = [\d.]+ \(giả định\) \|[^|]+\|[^|]+\| (\d+) nghìn")[0]
    n_up = grab(pw, r"Uplift có hơn P\(mua\) 0.05 / 100 khách\? \|[^|]+\|[^|]+\| ([\d.]+) triệu")[0]
    r10 = lambda x: round(int(x), -1)  # noqa: E731  README / memo làm tròn tới chục nghìn
    for s in [f"**{r10(n_p)}k customers**", f"**{r10(n_p85)}k**", f"**{r10(n_shrunk)}k**", f"**{float(n_up):.1f}M**"]:
        assert s in docs["readme"], s
    for s in [f"{r10(n_p)} nghìn", f"{r10(n_shrunk)} nghìn"]:
        assert has(docs["memo"], s), s
