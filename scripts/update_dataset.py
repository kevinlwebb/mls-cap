#!/usr/bin/env python3
"""Fetch and normalize latest public MLSPA salary and MLS roster profile exports.

Designed to run in scheduled GitHub Actions workflows (zero-cost) or locally.
Supports `--dry-run` and graceful offline handling so CI and local tests never
fail when upstream URLs are unavailable.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Allow running directly from repo root without installing the package
REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from mls_cap.calculator import evaluate_roster
from mls_cap.loaders import load_roster_profile_json, normalize_player_name

DEFAULT_ROSTER_PROFILES_URL = (
    "https://raw.githubusercontent.com/American-Soccer-Analysis/"
    "mls-roster-profiles/main/data/roster_profiles.json"
)
DEFAULT_MLSPA_CSV_URL = (
    "https://raw.githubusercontent.com/kevinwebb/mls-cap/main/data/mlspa_latest.csv"
)


def fetch_url(url: str, timeout: int = 15) -> bytes | None:
    """Download raw bytes from a URL, returning None on network or HTTP error."""
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "mls-cap-dataset-updater/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"[warn] Could not fetch {url}: {exc}", file=sys.stderr)
        return None


def validate_local_samples(data_dir: Path) -> list[dict[str, Any]]:
    """Validate bundled roster JSON files and produce summary metadata."""
    summaries: list[dict[str, Any]] = []
    for json_file in sorted(data_dir.glob("sample_*_roster.json")):
        roster = load_roster_profile_json(json_file)
        report = evaluate_roster(roster)
        summaries.append(
            {
                "file": json_file.name,
                "team_name": roster.team_name,
                "season": roster.season,
                "model": roster.model.value,
                "players": len(roster.players),
                "total_budget_charge": report.summary.total_budget_charge,
                "remaining_cap_space": report.summary.remaining_cap_space,
                "is_compliant": report.is_compliant,
            }
        )
    return summaries


def build_manifest(
    data_dir: Path,
    roster_profiles_fetched: bool,
    mlspa_fetched: bool,
    sample_summaries: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build dataset freshness manifest."""
    return {
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sources": {
            "mls_roster_profiles": {
                "url": DEFAULT_ROSTER_PROFILES_URL,
                "fetched": roster_profiles_fetched,
            },
            "mlspa_salaries": {
                "url": DEFAULT_MLSPA_CSV_URL,
                "fetched": mlspa_fetched,
            },
        },
        "validated_samples": sample_summaries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Update and validate mls-cap datasets."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=REPO_ROOT / "data",
        help="Target data directory (default: ./data)",
    )
    parser.add_argument(
        "--roster-profiles-url",
        default=DEFAULT_ROSTER_PROFILES_URL,
        help="Upstream mls-roster-profiles JSON URL",
    )
    parser.add_argument(
        "--mlspa-url",
        default=DEFAULT_MLSPA_CSV_URL,
        help="Upstream MLSPA CSV URL",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate local files and print manifest without writing changes.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip network requests and validate local datasets only.",
    )
    args = parser.parse_args(argv)

    data_dir: Path = args.data_dir
    data_dir.mkdir(parents=True, exist_ok=True)

    roster_profiles_fetched = False
    mlspa_fetched = False

    if not args.offline:
        raw_profiles = fetch_url(args.roster_profiles_url)
        if raw_profiles:
            try:
                parsed = json.loads(raw_profiles.decode("utf-8"))
                roster_profiles_fetched = True
                if not args.dry_run:
                    out_path = data_dir / "roster_profiles_latest.json"
                    out_path.write_text(
                        json.dumps(parsed, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8",
                    )
                    print(f"[ok] Wrote {out_path}")
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                print(f"[warn] Invalid JSON from roster profiles: {exc}", file=sys.stderr)

        raw_mlspa = fetch_url(args.mlspa_url)
        if raw_mlspa:
            mlspa_fetched = True
            if not args.dry_run:
                out_csv = data_dir / "mlspa_latest.csv"
                out_csv.write_bytes(raw_mlspa)
                print(f"[ok] Wrote {out_csv}")

    sample_summaries = validate_local_samples(data_dir)
    manifest = build_manifest(
        data_dir=data_dir,
        roster_profiles_fetched=roster_profiles_fetched,
        mlspa_fetched=mlspa_fetched,
        sample_summaries=sample_summaries,
    )

    if args.dry_run:
        print(json.dumps(manifest, indent=2))
        return 0

    manifest_path = data_dir / "dataset_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"[ok] Updated {manifest_path} ({len(sample_summaries)} samples validated)")

    # Touch normalize_player_name to confirm loader import integrity
    _ = normalize_player_name("MLS Cap")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
