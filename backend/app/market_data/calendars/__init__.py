"""Version-controlled official NSE and BSE candidate calendar manifests (inactive pending audit)."""

from pathlib import Path

CALENDAR_MANIFESTS_DIR = Path(__file__).resolve().parent

NSE_CANDIDATE_MANIFEST_PATHS: dict[int, Path] = {
    2023: CALENDAR_MANIFESTS_DIR / "nse_2023_candidate_manifest.json",
    2024: CALENDAR_MANIFESTS_DIR / "nse_2024_candidate_manifest.json",
    2025: CALENDAR_MANIFESTS_DIR / "nse_2025_candidate_manifest.json",
}

BSE_CANDIDATE_MANIFEST_PATHS: dict[int, Path] = {
    2023: CALENDAR_MANIFESTS_DIR / "bse_2023_candidate_manifest.json",
    2024: CALENDAR_MANIFESTS_DIR / "bse_2024_candidate_manifest.json",
    2025: CALENDAR_MANIFESTS_DIR / "bse_2025_candidate_manifest.json",
}

__all__ = [
    "BSE_CANDIDATE_MANIFEST_PATHS",
    "CALENDAR_MANIFESTS_DIR",
    "NSE_CANDIDATE_MANIFEST_PATHS",
]
