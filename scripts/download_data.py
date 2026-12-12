"""Download and extract the UCI Online Retail dataset (CC BY 4.0)."""

from __future__ import annotations

from pathlib import Path
import sys
import urllib.error
import urllib.request
import zipfile

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import RAW_DATA_DIR, RAW_XLSX_PATH, UCI_DATASET_URL


def download_uci_online_retail(
    url: str = UCI_DATASET_URL,
    destination: Path = RAW_XLSX_PATH,
    force: bool = False,
) -> Path:
    """Download the UCI Online Retail archive and extract `Online Retail.xlsx`."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not force:
        print(f"Dataset already present at {destination} ({destination.stat().st_size:,} bytes).")
        return destination

    zip_path = destination.parent / "online_retail.zip"
    print(f"Downloading UCI Online Retail dataset from {url}...")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "SalesIQ-ETL-Fetcher/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            zip_bytes = response.read()
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Failed downloading dataset from {url}: {exc}") from exc

    zip_path.write_bytes(zip_bytes)

    with zipfile.ZipFile(zip_path, "r") as zf:
        xlsx_members = [m for m in zf.namelist() if m.lower().endswith(".xlsx")]
        if not xlsx_members:
            raise ValueError("Downloaded ZIP archive does not contain an .xlsx file.")
        extracted_bytes = zf.read(xlsx_members[0])
        destination.write_bytes(extracted_bytes)

    zip_path.unlink(missing_ok=True)
    print(f"Extracted {destination.name} ({destination.stat().st_size:,} bytes) into {RAW_DATA_DIR}.")
    return destination


if __name__ == "__main__":
    force_flag = "--force" in sys.argv
    download_uci_online_retail(force=force_flag)
