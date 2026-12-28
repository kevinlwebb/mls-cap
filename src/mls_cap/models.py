"""Core data models for MLS contracts, rosters, cap summaries, and compliance."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from mls_cap.rules import RosterConstructionModel


class RosterSlotType(str, Enum):
    """MLS roster tier (Senior slots 1-20 vs Supplemental slots 21-30)."""

    SENIOR = "senior"
    SUPPLEMENTAL = "supplemental"
    OFF_ROSTER = "off_roster"


class RosterDesignation(str, Enum):
    """Special MLS roster designation affecting salary budget calculation."""

    STANDARD = "standard"
    DP = "dp"
    YOUNG_DP = "young_dp"
    MIDSEASON_DP = "midseason_dp"
    U22 = "u22"
    TAM = "tam"
    HOMEGROWN = "homegrown"
    GENERATION_ADIDAS = "generation_adidas"


@dataclass(frozen=True)
class PlayerContract:
    """Represents a single MLS player's contract and roster designation."""

    name: str
    position: str = "M"
    age: int = 25
    base_salary: float = 0.0
    guaranteed_compensation: float = 0.0
    slot_type: RosterSlotType = RosterSlotType.SENIOR
    designation: RosterDesignation = RosterDesignation.STANDARD
    is_international: bool = False
    tam_buydown: float = 0.0
    gam_buydown: float = 0.0
    player_id: str | None = None
    club: str | None = None

    @property
    def raw_compensation(self) -> float:
        """Return guaranteed compensation if provided, else base salary."""
        if self.guaranteed_compensation > 0:
            return self.guaranteed_compensation
        return self.base_salary

    def is_dp(self) -> bool:
        return self.designation in {
            RosterDesignation.DP,
            RosterDesignation.YOUNG_DP,
            RosterDesignation.MIDSEASON_DP,
        }

    def is_u22(self) -> bool:
        return self.designation == RosterDesignation.U22


@dataclass(frozen=True)
class TeamRoster:
    """Represents an MLS club's roster, construction model, and allocation funds."""

    team_name: str
    season: int = 2026
    model: RosterConstructionModel = RosterConstructionModel.DP_MODEL
    players: tuple[PlayerContract, ...] = field(default_factory=tuple)
    international_slots: int = 8
    gam_available: float = 0.0
    tam_available: float = 0.0
    team_id: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.players, list):
            object.__setattr__(self, "players", tuple(self.players))
        if isinstance(self.model, str):
            object.__setattr__(self, "model", RosterConstructionModel(self.model))


@dataclass(frozen=True)
class ComplianceViolation:
    """A single MLS roster or salary cap compliance violation."""

    code: str
    message: str
    player_name: str | None = None
    severity: str = "error"


@dataclass(frozen=True)
class CapSummary:
    """Computed MLS salary cap, allocation money, and roster slot summary."""

    team_name: str
    season: int
    model: RosterConstructionModel
    salary_budget: float
    total_raw_payroll: float
    total_budget_charge: float
    remaining_cap_space: float
    allocation_needed_for_compliance: float
    gam_available: float
    tam_available: float
    model_bonus_gam: float
    total_gam_available: float
    gam_used_on_buydowns: float
    tam_used_on_buydowns: float
    senior_slots_used: int
    senior_slots_max: int
    supplemental_slots_used: int
    supplemental_slots_max: int
    dp_slots_used: int
    dp_slots_max: int
    u22_slots_used: int
    u22_slots_max: int
    international_slots_used: int
    international_slots_max: int
    player_charges: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class ComplianceReport:
    """Full compliance evaluation pairing CapSummary with any violations."""

    summary: CapSummary
    violations: tuple[ComplianceViolation, ...] = field(default_factory=tuple)

    @property
    def is_compliant(self) -> bool:
        return not any(v.severity == "error" for v in self.violations)

    @property
    def violation_codes(self) -> list[str]:
        return [v.code for v in self.violations]


@dataclass(frozen=True)
class PlayerValueEfficiency:
    """Performance efficiency relative to MLS salary budget hit and raw pay."""

    player_name: str
    position: str
    designation: RosterDesignation
    budget_charge: float
    guaranteed_compensation: float
    metric_name: str
    metric_value: float
    value_per_100k_cap: float | None
    value_per_100k_salary: float | None
