"""Data loaders and player-name normalization for MLSPA, ASA, and roster profiles."""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from mls_cap.models import (
    PlayerContract,
    RosterDesignation,
    RosterSlotType,
    TeamRoster,
)
from mls_cap.rules import DEFAULT_SEASON, RosterConstructionModel

_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)

_DESIGNATION_ALIASES: dict[str, RosterDesignation] = {
    "": RosterDesignation.STANDARD,
    "standard": RosterDesignation.STANDARD,
    "senior": RosterDesignation.STANDARD,
    "dp": RosterDesignation.DP,
    "designated player": RosterDesignation.DP,
    "designated_player": RosterDesignation.DP,
    "young dp": RosterDesignation.YOUNG_DP,
    "young_dp": RosterDesignation.YOUNG_DP,
    "ydp": RosterDesignation.YOUNG_DP,
    "midseason dp": RosterDesignation.MIDSEASON_DP,
    "midseason_dp": RosterDesignation.MIDSEASON_DP,
    "mid-season dp": RosterDesignation.MIDSEASON_DP,
    "u22": RosterDesignation.U22,
    "u-22": RosterDesignation.U22,
    "u22 initiative": RosterDesignation.U22,
    "u22_initiative": RosterDesignation.U22,
    "tam": RosterDesignation.TAM,
    "tam player": RosterDesignation.TAM,
    "homegrown": RosterDesignation.HOMEGROWN,
    "hg": RosterDesignation.HOMEGROWN,
    "hgp": RosterDesignation.HOMEGROWN,
    "generation adidas": RosterDesignation.GENERATION_ADIDAS,
    "generation_adidas": RosterDesignation.GENERATION_ADIDAS,
    "ga": RosterDesignation.GENERATION_ADIDAS,
}

_SLOT_TYPE_ALIASES: dict[str, RosterSlotType] = {
    "": RosterSlotType.SENIOR,
    "senior": RosterSlotType.SENIOR,
    "senior roster": RosterSlotType.SENIOR,
    "supplemental": RosterSlotType.SUPPLEMENTAL,
    "supplemental roster": RosterSlotType.SUPPLEMENTAL,
    "reserve": RosterSlotType.SUPPLEMENTAL,
    "off_roster": RosterSlotType.OFF_ROSTER,
    "off-roster": RosterSlotType.OFF_ROSTER,
    "off roster": RosterSlotType.OFF_ROSTER,
    "loan": RosterSlotType.OFF_ROSTER,
    "season_ending_injury": RosterSlotType.OFF_ROSTER,
}


def normalize_player_name(name: str) -> str:
    """Normalize a player name for reliable cross-source joining.

    Strips diacritics/accents, punctuation, and extra whitespace, and lowercases.
    Example: 'Chucky Lozano' -> 'chucky lozano', 'Martín Ojeda' -> 'martin ojeda'.
    """
    decomposed = unicodedata.normalize("NFKD", name or "")
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = _PUNCT_RE.sub(" ", ascii_text)
    return _WHITESPACE_RE.sub(" ", cleaned).strip().lower()


def _parse_currency(value: Any) -> float:
    """Parse currency strings like '$1,250,000.00' or numeric values into float."""
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = str(value).strip().replace("$", "").replace(",", "")
    if not cleaned or cleaned.lower() in {"nan", "none", "n/a", "-"}:
        return 0.0
    return float(cleaned)


def _parse_designation(value: str | None) -> RosterDesignation:
    key = (value or "").strip().lower()
    if key in _DESIGNATION_ALIASES:
        return _DESIGNATION_ALIASES[key]
    return RosterDesignation.STANDARD


def _parse_slot_type(value: str | None) -> RosterSlotType:
    key = (value or "").strip().lower()
    if key in _SLOT_TYPE_ALIASES:
        return _SLOT_TYPE_ALIASES[key]
    return RosterSlotType.SENIOR


def _parse_model(value: str | None) -> RosterConstructionModel:
    key = (value or "dp_model").strip().lower().replace("-", "_").replace(" ", "_")
    if key in {"u22", "u22_model", "u22_initiative", "u22_initiative_model"}:
        return RosterConstructionModel.U22_MODEL
    return RosterConstructionModel.DP_MODEL


def load_mlspa_csv(
    path: str | Path,
    club_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Load an MLSPA salary release CSV into normalized salary records.

    Handles common MLSPA header variations (e.g. `First Name`/`Last Name` or
    `Player`, `Base Salary`, `Guaranteed Compensation`, `Club`, `Position`).
    """
    csv_path = Path(path)
    records: list[dict[str, Any]] = []
    club_key = normalize_player_name(club_filter) if club_filter else None

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            lowered = {
                (k or "").strip().lower(): (v.strip() if isinstance(v, str) else v)
                for k, v in row.items()
            }

            first = lowered.get("first name") or lowered.get("first_name") or ""
            last = lowered.get("last name") or lowered.get("last_name") or ""
            full_name = (
                lowered.get("player")
                or lowered.get("player_name")
                or lowered.get("name")
                or f"{first} {last}".strip()
            )
            if not full_name:
                continue

            club = (
                lowered.get("club")
                or lowered.get("team")
                or lowered.get("team_name")
                or ""
            )
            if club_key and normalize_player_name(club) != club_key:
                continue

            base_salary = _parse_currency(
                lowered.get("base salary")
                or lowered.get("base_salary")
                or lowered.get("salary")
            )
            guaranteed = _parse_currency(
                lowered.get("guaranteed compensation")
                or lowered.get("guaranteed_compensation")
                or lowered.get("total_compensation")
                or base_salary
            )
            position = (
                lowered.get("position")
                or lowered.get("pos")
                or lowered.get("general_position")
                or "M"
            )

            records.append(
                {
                    "name": full_name,
                    "normalized_name": normalize_player_name(full_name),
                    "club": club,
                    "position": position,
                    "base_salary": base_salary,
                    "guaranteed_compensation": guaranteed,
                }
            )

    return records


def load_roster_profile_json(path: str | Path) -> TeamRoster:
    """Load a club roster JSON file compatible with `mls-roster-profiles` schema."""
    json_path = Path(path)
    with json_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    team_name = payload.get("team_name") or payload.get("club") or "Unknown Club"
    season = int(payload.get("season", DEFAULT_SEASON))
    model = _parse_model(
        payload.get("roster_construction_model") or payload.get("model")
    )
    international_slots = int(payload.get("international_slots", 8))
    gam_available = _parse_currency(payload.get("gam_available", 0.0))
    tam_available = _parse_currency(payload.get("tam_available", 0.0))
    team_id = payload.get("team_id")

    players: list[PlayerContract] = []
    for entry in payload.get("players", []):
        designation = _parse_designation(entry.get("designation"))
        slot_type = _parse_slot_type(entry.get("slot_type") or entry.get("roster_slot"))
        base_salary = _parse_currency(entry.get("base_salary", 0.0))
        guaranteed = _parse_currency(
            entry.get("guaranteed_compensation", base_salary)
        )
        players.append(
            PlayerContract(
                name=entry["name"],
                position=entry.get("position", "M"),
                age=int(entry.get("age", 25)),
                base_salary=base_salary,
                guaranteed_compensation=guaranteed,
                slot_type=slot_type,
                designation=designation,
                is_international=bool(entry.get("is_international", False)),
                tam_buydown=_parse_currency(entry.get("tam_buydown", 0.0)),
                gam_buydown=_parse_currency(entry.get("gam_buydown", 0.0)),
                player_id=entry.get("player_id"),
                club=entry.get("club", team_name),
            )
        )

    return TeamRoster(
        team_name=team_name,
        season=season,
        model=model,
        players=tuple(players),
        international_slots=international_slots,
        gam_available=gam_available,
        tam_available=tam_available,
        team_id=team_id,
    )


def load_itscalledsoccer_salaries(
    df_or_records: Any,
    team_id: str | None = None,
) -> list[dict[str, Any]]:
    """Normalize an `itscalledsoccer` `get_player_salaries()` DataFrame or record list.

    Works seamlessly with pandas DataFrames (without requiring pandas as a hard
    dependency) as well as plain iterables of dicts.
    """
    if hasattr(df_or_records, "to_dict"):
        rows: Iterable[Mapping[str, Any]] = df_or_records.to_dict(orient="records")
    else:
        rows = df_or_records

    results: list[dict[str, Any]] = []
    for row in rows:
        row_team_id = row.get("team_id")
        if team_id is not None and row_team_id != team_id:
            continue

        name = (
            row.get("player_name")
            or row.get("name")
            or f"{row.get('first_name', '')} {row.get('last_name', '')}".strip()
        )
        if not name:
            continue

        base_salary = _parse_currency(row.get("base_salary", 0.0))
        guaranteed = _parse_currency(
            row.get("guaranteed_compensation", base_salary)
        )
        results.append(
            {
                "name": str(name),
                "normalized_name": normalize_player_name(str(name)),
                "player_id": row.get("player_id"),
                "team_id": row_team_id,
                "position": row.get("position") or row.get("general_position") or "M",
                "base_salary": base_salary,
                "guaranteed_compensation": guaranteed,
            }
        )

    return results


def join_salaries_and_roster(
    roster: TeamRoster,
    salary_records: Iterable[Mapping[str, Any]],
) -> TeamRoster:
    """Join external MLSPA or ASA salary records onto a TeamRoster by normalized name.

    Matches first by `player_id` (if present on both) and falls back to
    `normalize_player_name`.
    """
    by_id: dict[str, Mapping[str, Any]] = {}
    by_name: dict[str, Mapping[str, Any]] = {}

    for rec in salary_records:
        pid = rec.get("player_id")
        if pid:
            by_id[str(pid)] = rec
        norm = rec.get("normalized_name") or normalize_player_name(
            str(rec.get("name") or rec.get("player_name") or "")
        )
        if norm:
            by_name[norm] = rec

    merged_players: list[PlayerContract] = []
    for player in roster.players:
        match = None
        if player.player_id and player.player_id in by_id:
            match = by_id[player.player_id]
        else:
            match = by_name.get(normalize_player_name(player.name))

        if match is None:
            merged_players.append(player)
            continue

        base_salary = _parse_currency(match.get("base_salary", player.base_salary))
        guaranteed = _parse_currency(
            match.get("guaranteed_compensation", player.guaranteed_compensation)
        )
        merged_players.append(
            PlayerContract(
                name=player.name,
                position=player.position,
                age=player.age,
                base_salary=base_salary or player.base_salary,
                guaranteed_compensation=guaranteed or player.guaranteed_compensation,
                slot_type=player.slot_type,
                designation=player.designation,
                is_international=player.is_international,
                tam_buydown=player.tam_buydown,
                gam_buydown=player.gam_buydown,
                player_id=player.player_id or match.get("player_id"),
                club=player.club or match.get("club"),
            )
        )

    return TeamRoster(
        team_name=roster.team_name,
        season=roster.season,
        model=roster.model,
        players=tuple(merged_players),
        international_slots=roster.international_slots,
        gam_available=roster.gam_available,
        tam_available=roster.tam_available,
        team_id=roster.team_id,
    )
