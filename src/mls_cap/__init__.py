"""mls-cap: MLS salary, roster designation, and salary cap compliance package."""

from mls_cap.calculator import (
    calculate_budget_charge,
    evaluate_roster,
    simulate_move,
    value_efficiency,
)
from mls_cap.loaders import (
    join_salaries_and_roster,
    load_itscalledsoccer_salaries,
    load_mlspa_csv,
    load_roster_profile_json,
    normalize_player_name,
)
from mls_cap.models import (
    CapSummary,
    ComplianceReport,
    ComplianceViolation,
    PlayerContract,
    PlayerValueEfficiency,
    RosterDesignation,
    RosterSlotType,
    TeamRoster,
)
from mls_cap.rules import (
    DEFAULT_SEASON,
    RULES_2025,
    RULES_2026,
    RULES_2027,
    RULES_BY_SEASON,
    MLSRuleset,
    RosterConstructionModel,
    RosterModelLimits,
    get_ruleset,
    register_ruleset,
)

__version__ = "0.1.2"

__all__ = [
    "__version__",
    # Rules
    "DEFAULT_SEASON",
    "MLSRuleset",
    "RULES_2025",
    "RULES_2026",
    "RULES_2027",
    "RULES_BY_SEASON",
    "RosterConstructionModel",
    "RosterModelLimits",
    "get_ruleset",
    "register_ruleset",
    # Models
    "CapSummary",
    "ComplianceReport",
    "ComplianceViolation",
    "PlayerContract",
    "PlayerValueEfficiency",
    "RosterDesignation",
    "RosterSlotType",
    "TeamRoster",
    # Calculator
    "calculate_budget_charge",
    "evaluate_roster",
    "simulate_move",
    "value_efficiency",
    # Loaders
    "join_salaries_and_roster",
    "load_itscalledsoccer_salaries",
    "load_mlspa_csv",
    "load_roster_profile_json",
    "normalize_player_name",
]
