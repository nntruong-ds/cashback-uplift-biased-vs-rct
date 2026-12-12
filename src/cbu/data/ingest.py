"""Bước 1b: CSV → parquet (kiểu dữ liệu gọn) + kiểm kê dữ liệu → reports/data_card.md.

Chạy: python -m cbu.data.ingest   (hoặc make data)

Chỉ ĐẾM (số dòng, số người nhận voucher, số người mua) và so với số tác giả công bố.
Không tính hiệu quả voucher ở bước này: mọi phép so sánh có ý nghĩa đều chờ PREREG.md (Bước 2).
"""
from __future__ import annotations

from pathlib import Path

import duckdb

from cbu.config import load_config

N_FEATURES = 83


def connect(cfg: dict) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{cfg['duckdb']['memory_limit']}'")
    con.execute(f"SET threads={cfg['duckdb']['threads']}")
    return con


def to_parquet(con, csv: Path, out: Path) -> None:
    """Ép kiểu rõ ràng: label, is_treat → TINYINT (0/1); f0..f82 → FLOAT (4 byte thay vì 8)."""
    feats = ", ".join(f"CAST(f{i} AS FLOAT) AS f{i}" for i in range(N_FEATURES))
    con.execute(f"""
        COPY (
            SELECT data_id,                      -- chuỗi dạng "train_123" / "test_123"
                   CAST(label AS TINYINT) AS label,
                   CAST(is_treat AS TINYINT) AS is_treat,
                   {feats}
            FROM read_csv('{csv}', header=true)
        ) TO '{out}' (FORMAT parquet, COMPRESSION zstd)
    """)


def profile(con, pq: Path) -> dict:
    """Các con số kiểm kê cho một file."""
    row = con.execute(f"""
        SELECT count(*)                                    AS n_rows,
               count(DISTINCT data_id)                     AS n_ids,
               count(*) FILTER (WHERE is_treat = 1)        AS n_treat,
               count(*) FILTER (WHERE is_treat = 0)        AS n_control,
               count(*) FILTER (WHERE is_treat = 1 AND label = 1) AS y_treat,
               count(*) FILTER (WHERE is_treat = 0 AND label = 1) AS y_control,
               count(*) FILTER (WHERE is_treat NOT IN (0, 1) OR label NOT IN (0, 1)) AS bad_01
        FROM '{pq}'
    """).fetchone()
    keys = ["n_rows", "n_ids", "n_treat", "n_control", "y_treat", "y_control", "bad_01"]
    out = dict(zip(keys, row))
    # số ô trống trên toàn bộ 83 feature
    nulls = " + ".join(f"count(*) FILTER (WHERE f{i} IS NULL)" for i in range(N_FEATURES))
    out["null_cells"] = con.execute(f"SELECT {nulls} FROM '{pq}'").fetchone()[0]
    out["n_cols"] = len(con.execute(f"DESCRIBE SELECT * FROM '{pq}'").fetchall())
    return out


def feature_overlap(con, train_pq: Path, rct_pq: Path) -> int:
    """Số dòng RCT có 83 feature giống hệt một dòng train (data_id hai tập đặt tên khác nhau nên không so được)."""
    h = "hash(" + ", ".join(f"f{i}" for i in range(N_FEATURES)) + ")"
    return con.execute(f"""
        SELECT count(*) FROM (SELECT {h} AS k FROM '{rct_pq}')
        WHERE k IN (SELECT {h} FROM '{train_pq}')
    """).fetchone()[0]


def check_published(prof: dict, published: dict) -> list[str]:
    """So với bảng tác giả công bố; trả về danh sách chỗ lệch (rỗng = khớp hết)."""
    return [f"{k}: có {prof[k]}, công bố {v}" for k, v in published.items() if prof[k] != v]


def write_card(path: Path, cfg: dict, profs: dict, overlap: int) -> None:
    d = cfg["data"]
    rows = []
    for part, p in profs.items():
        rows.append(f"| {part} | {d['files'][part]['csv']} | {p['n_rows']:,} | {p['n_cols']} | "
                    f"{p['n_treat']:,} | {p['n_treat'] / p['n_rows']:.1%} | {p['n_control']:,} | "
                    f"{p['y_treat']:,} | {p['y_control']:,} | {p['null_cells']} |")
    lines = [
        "# Data card — Lazada voucher (DESCN, KDD 2022)",
        "",
        "*File này do `make data` sinh ra; đừng sửa tay.*",
        "",
        "## Nguồn",
        "- Bài báo: Zhong et al., *DESCN: Deep Entire Space Cross Networks for Individual Treatment Effect "
        "Estimation*, KDD 2022 (arXiv:2207.09920).",
        "- Bản gốc: README trong `kailiang-zhong/DESCN/data/Lazada_dataset` (Google Drive / Dropbox).",
        f"- Bản tải trong dự án: `{d['url']}` (bản sao do scikit-uplift phát hành).",
        f"- Kiểm tra: zip khớp sha256 của scikit-uplift **và** md5 tác giả công bố; 2 file CSV khớp md5 tác giả.",
        "- Giấy phép: file `LICENSE` trong zip (văn bản BSD-2). Dữ liệu **không** được commit vào repo; "
        "ai muốn chạy lại thì dùng `make download`.",
        "",
        "## Hai tập dữ liệu",
        "- **train**: voucher được gán **có chủ đích** (thiên lệch) — giống chiến dịch do RM/luật chọn khách.",
        "- **rct**: voucher được gán **ngẫu nhiên** — thử nghiệm có đối chứng. Chỉ dùng để **đánh giá**.",
        "",
        "## Kiểm kê",
        "| Tập | File | Số dòng | Số cột | Nhận voucher | Tỷ lệ nhận | Không nhận | Mua (nhận) | Mua (không nhận) | Ô trống |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        *rows,
        "",
        f"- Dòng RCT có 83 feature giống hệt một dòng train: **{overlap:,}** (so bằng hash; `data_id` hai tập đặt tên khác nhau).",
        f"- Mọi số đếm khớp bảng tác giả công bố: **{'có' if not any(check_published(profs[k], d['published'][k]) for k in profs) else 'KHÔNG'}**.",
        "",
        "## Cột",
        "- `data_id`: mã dòng · `label`: 1 = mua · `is_treat`: 1 = nhận voucher · `f0…f82`: 83 đặc trưng **ẩn danh** "
        "(không biết ý nghĩa; `f1`, `f2` nhận giá trị nguyên 0–365).",
        "",
        "## Giới hạn cần nhớ",
        "- Bối cảnh là voucher thương mại điện tử Lazada; \"hoàn tiền ngân hàng\" chỉ là phép tương tự.",
        "- Đặc trưng ẩn danh → không giải thích được *vì sao* một khách phản ứng với voucher.",
        "- Không có số tiền mua → lợi nhuận ở Bước 11 dựa trên giả định.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    raw, pq_dir, rep = cfg["paths"]["raw"], cfg["paths"]["parquet"], cfg["paths"]["reports"]
    pq_dir.mkdir(parents=True, exist_ok=True)
    rep.mkdir(parents=True, exist_ok=True)
    con = connect(cfg)

    profs = {}
    for part, f in cfg["data"]["files"].items():
        pq = pq_dir / f"{part}.parquet"
        to_parquet(con, raw / f["csv"], pq)
        profs[part] = profile(con, pq)
        diffs = check_published(profs[part], cfg["data"]["published"][part])
        status = "khớp số công bố" if not diffs else "LỆCH: " + "; ".join(diffs)
        print(f"{part}: {profs[part]['n_rows']:,} dòng, {profs[part]['n_cols']} cột → {status}")

    overlap = feature_overlap(con, pq_dir / "train.parquet", pq_dir / "rct.parquet")
    write_card(rep / "data_card.md", cfg, profs, overlap)
    print(f"Ghi {rep / 'data_card.md'}")
    return {"profiles": profs, "overlap": overlap}


if __name__ == "__main__":
    main()
