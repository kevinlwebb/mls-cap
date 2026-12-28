"""Versioned MLS Salary Budget and Roster Construction Rules (2025 & 2026).

Figures are derived from the MLS Roster Rules and Regulations and the
MLS/MLSPA Collective Bargaining Agreement.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class RosterConstructionModel(str, Enum):
    """MLS Roster Construction Model selected by a club for the season."""

    DP_MODEL = "dp_model"
    U22_MODEL = "u22_model"


@dataclass(frozen=True)
class RosterModelLimits:
    """Slot limits and bonus GAM for a specific Roster Construction Model."""

    model: RosterConstructionModel
    max_dp: int
    max_u22: int
    extra_gam: float


@dataclass(frozen=True)
class MLSRuleset:
    """Season-specific MLS salary budget and roster construction parameters."""

    season: int
    salary_budget: float
    max_budget_charge: float
    dp_budget_charge: float
    midseason_dp_budget_charge: float
    young_dp_charge_u20: float
    young_dp_charge_21_23: float
    u22_charge_u20: float
    u22_charge_21_25: float
    tam_buydown_max_threshold: float
    tam_min_buydown_charge: float
    annual_gam: float
    annual_tam: float
    senior_min_salary: float
    reserve_min_salary: float
    max_senior_slots: int = 20
    min_senior_slots: int = 18
    max_supplemental_slots: int = 10
    base_international_slots: int = 8
    dp_model: RosterModelLimits = RosterModelLimits(
        model=RosterConstructionModel.DP_MODEL,
        max_dp=3,
        max_u22=3,
        extra_gam=0.0,
    )
    u22_model: RosterModelLimits = RosterModelLimits(
        model=RosterConstructionModel.U22_MODEL,
        max_dp=2,
        max_u22=4,
        extra_gam=2_000_000.0,
    )

    @property
    def max_total_roster_slots(self) -> int:
        return self.max_senior_slots + self.max_supplemental_slots

    def limits_for_model(
        self, model: RosterConstructionModel | str
    ) -> RosterModelLimits:
        """Return slot limits and bonus GAM for the given construction model."""
        if isinstance(model, str):
            model = RosterConstructionModel(model)
        if model == RosterConstructionModel.DP_MODEL:
            return self.dp_model
        if model == RosterConstructionModel.U22_MODEL:
            return self.u22_model
        raise ValueError(f"Unsupported roster construction model: {model}")


RULES_2025 = MLSRuleset(
    season=2025,
    salary_budget=5_950_000.0,
    max_budget_charge=743_750.0,
    dp_budget_charge=743_750.0,
    midseason_dp_budget_charge=371_875.0,
    young_dp_charge_u20=150_000.0,
    young_dp_charge_21_23=200_000.0,
    u22_charge_u20=150_000.0,
    u22_charge_21_25=200_000.0,
    tam_buydown_max_threshold=1_743_750.0,
    tam_min_buydown_charge=150_000.0,
    annual_gam=2_930_000.0,
    annual_tam=2_225_000.0,
    senior_min_salary=104_000.0,
    reserve_min_salary=80_622.0,
)

RULES_2026 = MLSRuleset(
    season=2026,
    salary_budget=6_425_000.0,
    max_budget_charge=803_125.0,
    dp_budget_charge=803_125.0,
    midseason_dp_budget_charge=401_563.0,
    young_dp_charge_u20=150_000.0,
    young_dp_charge_21_23=200_000.0,
    u22_charge_u20=150_000.0,
    u22_charge_21_25=200_000.0,
    tam_buydown_max_threshold=1_803_125.0,
    tam_min_buydown_charge=150_000.0,
    annual_gam=3_280_000.0,
    annual_tam=2_125_000.0,
    senior_min_salary=113_400.0,
    reserve_min_salary=88_025.0,
)

RULES_BY_SEASON: dict[int, MLSRuleset] = {
    2025: RULES_2025,
    2026: RULES_2026,
}

DEFAULT_SEASON = 2026


def get_ruleset(season: int = DEFAULT_SEASON) -> MLSRuleset:
    """Look up the MLS ruleset for a given season year."""
    if season not in RULES_BY_SEASON:
        supported = ", ".join(str(y) for y in sorted(RULES_BY_SEASON))
        raise ValueError(
            f"Unsupported MLS season {season}. Supported seasons: {supported}."
        )
    return RULES_BY_SEASON[season]
