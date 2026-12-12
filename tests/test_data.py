"""Bước 1: test trên dữ liệu giả cùng cấu trúc với Lazada — không cần tải dữ liệu thật."""
import hashlib
import zipfile

import numpy as np
import pandas as pd
import pytest

from cbu.data import download, ingest


def fake_csv(path, prefix, treat, label, seed):
    """CSV giả: data_id, label, is_treat, f0..f82 — đúng thứ tự cột của file thật."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"data_id": [f"{prefix}_{i}" for i in range(len(treat))],
                       "label": label, "is_treat": treat})
    for i in range(ingest.N_FEATURES):
        df[f"f{i}"] = rng.normal(size=len(treat)).round(3)
    df.to_csv(path, index=False)
    return df


def md5(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


@pytest.fixture
def cfg(tmp_path):
    raw, src = tmp_path / "raw", tmp_path / "src"
    raw.mkdir(); src.mkdir()
    tr = fake_csv(src / "full_trainset.csv", "train", [1, 1, 0, 0, 0], [1, 0, 1, 0, 0], seed=1)
    fake_csv(src / "full_testset.csv", "test", [1, 0, 1, 0], [0, 0, 1, 0], seed=2)
    (src / "LICENSE").write_text("BSD-2")
    # dòng RCT số 0 có feature giống hệt dòng train số 0 → feature_overlap phải đếm được 1
    rct = pd.read_csv(src / "full_testset.csv")
    rct.loc[0, [f"f{i}" for i in range(ingest.N_FEATURES)]] = tr.loc[0, [f"f{i}" for i in range(ingest.N_FEATURES)]].values
    rct.to_csv(src / "full_testset.csv", index=False)

    zpath = raw / "lzd_data_public.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        for name in ["full_trainset.csv", "full_testset.csv", "LICENSE"]:
            z.write(src / name, f"lzd_data_public/{name}")
        z.writestr("__MACOSX/lzd_data_public/._full_trainset.csv", "rác")
    return {
        "paths": {"raw": raw, "parquet": tmp_path / "interim", "reports": tmp_path / "reports"},
        "data": {
            "url": "khong-duoc-tai", "zip_name": zpath.name,
            "zip_sha256": hashlib.sha256(zpath.read_bytes()).hexdigest(), "zip_md5": md5(zpath),
            "files": {"train": {"csv": "full_trainset.csv", "md5": md5(src / "full_trainset.csv")},
                      "rct": {"csv": "full_testset.csv", "md5": md5(src / "full_testset.csv")}},
            "published": {"train": {"n_treat": 2, "y_treat": 1, "n_control": 3, "y_control": 1},
                          "rct": {"n_treat": 2, "y_treat": 1, "n_control": 2, "y_control": 0}},
        },
        "duckdb": {"memory_limit": "1GB", "threads": 1},
    }


def test_download_verifies_and_extracts_only_needed_files(cfg):
    download.main(cfg)  # zip đã có sẵn → không tải mạng
    names = sorted(p.name for p in cfg["paths"]["raw"].iterdir())
    assert names == ["LICENSE", "full_testset.csv", "full_trainset.csv", "lzd_data_public.zip"]


def test_tampered_zip_is_rejected(cfg):
    zpath = cfg["paths"]["raw"] / "lzd_data_public.zip"
    with open(zpath, "ab") as f:
        f.write(b"x")  # sửa 1 byte cuối file
    with pytest.raises(download.ChecksumError):
        download.main(cfg)


def test_ingest_counts_match_and_card_written(cfg):
    download.main(cfg)
    out = ingest.main(cfg)
    tr, rct = out["profiles"]["train"], out["profiles"]["rct"]
    assert (tr["n_rows"], tr["n_cols"], tr["null_cells"], tr["bad_01"]) == (5, 86, 0, 0)
    assert ingest.check_published(tr, cfg["data"]["published"]["train"]) == []
    assert ingest.check_published(rct, cfg["data"]["published"]["rct"]) == []
    assert out["overlap"] == 1
    assert "khớp bảng tác giả công bố: **có**" in (cfg["paths"]["reports"] / "data_card.md").read_text()


def test_check_published_reports_mismatch():
    prof = {"n_treat": 10, "y_treat": 3}
    assert ingest.check_published(prof, {"n_treat": 10, "y_treat": 4}) == ["y_treat: có 3, công bố 4"]


def test_verify_rejects_wrong_md5(tmp_path):
    f = tmp_path / "nho.txt"
    f.write_text("xin chào")
    download.verify(f, md5(f), "md5")  # đúng md5 → không lỗi
    with pytest.raises(download.ChecksumError):
        download.verify(f, "0" * 32, "md5")
