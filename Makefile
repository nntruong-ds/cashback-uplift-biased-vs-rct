# Mỗi target = một bước trong kế hoạch. Target mới được thêm khi làm tới bước đó.
# máy khác / CI: make test PY=python
PY   ?= .venv/bin/python
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c

.PHONY: all setup download data prereg diagnose propensity ate learners evaluate power placebo money test

## Bước 12: chạy lại TOÀN BỘ chuỗi theo đúng thứ tự (khoảng 18 phút, RAM tối đa 3,1 GB). Cần make setup trước.
## Mọi bước dùng seed cố định → báo cáo trong reports/ phải ra giống hệt bản đã commit (git status không đổi).
all: download data prereg diagnose propensity ate learners evaluate power placebo money test

## Bước 0: tạo môi trường đúng phiên bản đã pin
setup:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt
	.venv/bin/pip install -e .

## Bước 1a: tải zip + kiểm checksum + giải nén
download:
	$(PY) -m cbu.data.download

## Bước 1b: CSV → parquet + data card
data:
	$(PY) -m cbu.data.ingest

## Bước 2: kiểm config khớp PREREG.md + lực thống kê dự kiến
prereg:
	$(PY) -m cbu.prereg

## Bước 3: cân bằng RCT, lệch train ↔ RCT, tỷ lệ nền
diagnose:
	$(PY) -m cbu.diagnose

## Bước 4: propensity, vùng chồng lấn, ESS, cân bằng sau cân
propensity:
	$(PY) -m cbu.propensity

## Bước 5: ATE ngây thơ / IPW / AIPW trên train cạnh ATE của RCT (cần make propensity trước)
ate:
	$(PY) -m cbu.ate

## Bước 6: T-learner, DR-learner, P(mua) — chọn cấu hình trên train, chấm điểm RCT (cần make ate trước)
learners:
	$(PY) -m cbu.learners

## Bước 8: đánh giá policy trên RCT — LẦN DUY NHẤT, đúng PREREG 11.2 (cần make learners trước)
evaluate:
	$(PY) -m cbu.evaluate

## Bước 9: MDE thật của RCT + cỡ mẫu cho đợt thử sau (cần make evaluate trước)
power:
	$(PY) -m cbu.power

## Bước 10: placebo — xáo trộn is_treat 200 lần, Δ phải về quanh 0 (cần make evaluate trước)
placebo:
	$(PY) -m cbu.placebo

## Bước 11: quy ra tiền — c/m hoà vốn, lãi theo giả định m, c (cần make learners trước)
money:
	$(PY) -m cbu.money

test:
	$(PY) -m pytest -q
