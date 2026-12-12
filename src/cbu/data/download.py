"""Bước 1a: tải zip Lazada, kiểm tra checksum, giải nén 2 file CSV.

Chạy: python -m cbu.data.download   (hoặc make download)
Chạy lại nhiều lần không sao: file đã có và đúng checksum thì bỏ qua.
"""
from __future__ import annotations

import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

from cbu.config import load_config

ZIP_DIR = "lzd_data_public"  # thư mục bên trong file zip


class ChecksumError(RuntimeError):
    """File tải về không khớp checksum đã công bố → không được dùng."""


def file_hash(path: Path, algo: str) -> str:
    """Băm file theo từng khúc 1 MB → không phải nạp cả file 500 MB vào RAM."""
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(path: Path, expected: str, algo: str) -> None:
    got = file_hash(path, algo)
    if got != expected:
        raise ChecksumError(f"{path.name}: {algo} = {got}, mong đợi {expected}")


def download(url: str, dest: Path) -> None:
    """Tải vào file .part trước, xong mới đổi tên → tải hỏng giữa chừng không để lại file 'trông như đúng'."""
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"Tải {url}")
    with urllib.request.urlopen(url, timeout=60) as resp, open(tmp, "wb") as out:
        shutil.copyfileobj(resp, out, length=1 << 20)
    tmp.rename(dest)


def extract(zip_path: Path, raw_dir: Path, files: dict) -> None:
    """Chỉ lấy đúng 2 file CSV + LICENSE (bỏ thư mục rác __MACOSX của máy Mac)."""
    wanted = [f["csv"] for f in files.values()] + ["LICENSE"]
    with zipfile.ZipFile(zip_path) as z:
        for name in wanted:
            with z.open(f"{ZIP_DIR}/{name}") as src, open(raw_dir / name, "wb") as dst:
                shutil.copyfileobj(src, dst, length=1 << 20)


def main(cfg: dict | None = None) -> None:
    cfg = cfg or load_config()
    d, raw = cfg["data"], cfg["paths"]["raw"]
    raw.mkdir(parents=True, exist_ok=True)
    zip_path = raw / d["zip_name"]

    if not zip_path.exists():
        download(d["url"], zip_path)
    verify(zip_path, d["zip_sha256"], "sha256")  # khớp bản phát hành của scikit-uplift
    verify(zip_path, d["zip_md5"], "md5")        # khớp bản gốc tác giả công bố
    print(f"OK  {zip_path.name}: sha256 + md5 khớp")

    csvs = [raw / f["csv"] for f in d["files"].values()]
    if not all(p.exists() for p in csvs):
        extract(zip_path, raw, d["files"])
    for part, f in d["files"].items():
        verify(raw / f["csv"], f["md5"], "md5")
        print(f"OK  {f['csv']} ({part}): md5 khớp")


if __name__ == "__main__":
    main()
