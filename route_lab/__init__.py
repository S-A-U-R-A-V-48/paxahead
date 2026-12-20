"""Monthly traffic forecasts for domestic flights operated by United."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "data" / "united.parquet"
REPORT = ROOT / "report"
