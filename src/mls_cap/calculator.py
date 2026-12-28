"""MLS salary budget calculator, compliance evaluator, and Armchair GM simulator."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from mls_cap.loaders import normalize_player_name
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
from mls_cap.rules import MLSRuleset, RosterConstructionModel, get_ruleset


def _effective_tam_buydown(player: PlayerContract, rules: MLSRuleset) -> float:
    """Determine TAM buy-down applied to a player's budget charge."""
    if player.slot_type != RosterSlotType.SENIOR:
        return 0.0
    if player.tam_buydown > 0:
        return player.tam_buydown
    if (
        player.designation == RosterDesignation.TAM
        and player.raw_compensation > rules.max_budget_charge
    ):
        return player.raw_compensation - rules.max_budget_charge
    return 0.0


def calculate_budget_charge(
    player: PlayerContract, rules: MLSRuleset | None = None
) -> float:
    """Compute a player's actual MLS salary budget hit under the given ruleset.

    Rules handled:
    - Supplemental / Off-Roster / Generation Adidas players: $0 budget charge.
    - Designated Players: capped at Max Budget Charge (or Mid-Season / Young DP charge).
    - U22 Initiative players: $150k (age <= 20) or $200k (age 21-25).
    - Standard / TAM / Senior Homegrown players: raw compensation minus TAM & GAM buy-downs.
    """
    active_rules = rules or get_ruleset()

    if player.slot_type in {RosterSlotType.SUPPLEMENTAL, RosterSlotType.OFF_ROSTER}:
        return 0.0

    if player.designation == RosterDesignation.GENERATION_ADIDAS:
        return 0.0

    if player.designation == RosterDesignation.DP:
        return active_rules.dp_budget_charge

    if player.designation == RosterDesignation.MIDSEASON_DP:
        return active_rules.midseason_dp_budget_charge

    if player.designation == RosterDesignation.YOUNG_DP:
        if player.age <= 20:
            return active_rules.young_dp_charge_u20
        if player.age <= 23:
            return active_rules.young_dp_charge_21_23
        return active_rules.dp_budget_charge

    if player.designation == RosterDesignation.U22:
        if player.age <= 20:
            return active_rules.u22_charge_u20
        if player.age <= 25:
            return active_rules.u22_charge_21_25
        return player.raw_compensation

    tam_buydown = _effective_tam_buydown(player, active_rules)
    charge = player.raw_compensation - tam_buydown - player.gam_buydown
    return max(0.0, round(charge, 2))


def evaluate_roster(
    roster: TeamRoster, rules: MLSRuleset | None = None
) -> ComplianceReport:
    """Evaluate a club's roster for salary budget hit, slot usage, and compliance."""
    active_rules = rules or get_ruleset(roster.season)
    model_limits = active_rules.limits_for_model(roster.model)

    player_charges: dict[str, float] = {}
    violations: list[ComplianceViolation] = []

    total_raw_payroll = 0.0
    total_budget_charge = 0.0
    tam_used_on_buydowns = 0.0
    gam_used_on_buydowns = 0.0

    senior_slots_used = 0
    supplemental_slots_used = 0
    dp_slots_used = 0
    u22_slots_used = 0
    international_slots_used = 0

    for player in roster.players:
        total_raw_payroll += player.raw_compensation
        charge = calculate_budget_charge(player, active_rules)
        player_charges[player.name] = charge
        total_budget_charge += charge

        eff_tam = _effective_tam_buydown(player, active_rules)
        tam_used_on_buydowns += eff_tam
        gam_used_on_buydowns += max(0.0, player.gam_buydown)

        if player.slot_type == RosterSlotType.SENIOR:
            senior_slots_used += 1
        elif player.slot_type == RosterSlotType.SUPPLEMENTAL:
            supplemental_slots_used += 1

        if player.is_dp():
            dp_slots_used += 1
        if player.is_u22():
            u22_slots_used += 1
        if player.is_international and player.slot_type != RosterSlotType.OFF_ROSTER:
            international_slots_used += 1

        # Player-level eligibility checks
        if (
            player.designation == RosterDesignation.TAM or player.tam_buydown > 0
        ) and player.raw_compensation > active_rules.tam_buydown_max_threshold:
            violations.append(
                ComplianceViolation(
                    code="TAM_INELIGIBLE_EXCEEDS_THRESHOLD",
                    player_name=player.name,
                    message=(
                        f"{player.name} (${player.raw_compensation:,.0f}) exceeds the "
                        f"${active_rules.tam_buydown_max_threshold:,.0f} TAM buy-down "
                        "threshold and must occupy a Designated Player slot."
                    ),
                )
            )

        if (
            player.slot_type == RosterSlotType.SENIOR
            and not player.is_dp()
            and charge > active_rules.max_budget_charge
        ):
            violations.append(
                ComplianceViolation(
                    code="EXCEEDS_MAX_BUDGET_CHARGE",
                    player_name=player.name,
                    message=(
                        f"{player.name} has a budget charge of ${charge:,.0f}, "
                        f"exceeding the ${active_rules.max_budget_charge:,.0f} max "
                        "budget charge without a DP designation or sufficient buy-down."
                    ),
                )
            )

        if player.designation == RosterDesignation.U22 and player.age > 25:
            violations.append(
                ComplianceViolation(
                    code="U22_AGE_INELIGIBLE",
                    player_name=player.name,
                    message=(
                        f"{player.name} (age {player.age}) exceeds the U22 Initiative "
                        "maximum age limit (25)."
                    ),
                )
            )

        if player.designation == RosterDesignation.YOUNG_DP and player.age > 23:
            violations.append(
                ComplianceViolation(
                    code="YOUNG_DP_AGE_INELIGIBLE",
                    player_name=player.name,
                    message=(
                        f"{player.name} (age {player.age}) exceeds the Young DP "
                        "maximum age limit (23)."
                    ),
                )
            )

    total_budget_charge = round(total_budget_charge, 2)
    total_raw_payroll = round(total_raw_payroll, 2)
    remaining_cap_space = round(active_rules.salary_budget - total_budget_charge, 2)
    allocation_needed = round(max(0.0, total_budget_charge - active_rules.salary_budget), 2)

    model_bonus_gam = model_limits.extra_gam
    total_gam_available = round(roster.gam_available + model_bonus_gam, 2)

    # Team-level compliance checks
    if total_budget_charge > active_rules.salary_budget:
        violations.append(
            ComplianceViolation(
                code="OVER_SALARY_BUDGET",
                message=(
                    f"{roster.team_name} total budget charge (${total_budget_charge:,.0f}) "
                    f"exceeds the {active_rules.season} salary budget "
                    f"(${active_rules.salary_budget:,.0f}) by ${allocation_needed:,.0f}."
                ),
            )
        )

    if dp_slots_used > model_limits.max_dp:
        violations.append(
            ComplianceViolation(
                code="TOO_MANY_DPS",
                message=(
                    f"{roster.team_name} has {dp_slots_used} DPs, exceeding the "
                    f"{model_limits.max_dp} DP limit for {roster.model.value}."
                ),
            )
        )

    if u22_slots_used > model_limits.max_u22:
        violations.append(
            ComplianceViolation(
                code="TOO_MANY_U22",
                message=(
                    f"{roster.team_name} has {u22_slots_used} U22 players, exceeding the "
                    f"{model_limits.max_u22} U22 limit for {roster.model.value}."
                ),
            )
        )

    if senior_slots_used > active_rules.max_senior_slots:
        violations.append(
            ComplianceViolation(
                code="TOO_MANY_SENIOR_SLOTS",
                message=(
                    f"{roster.team_name} uses {senior_slots_used} senior slots "
                    f"(max {active_rules.max_senior_slots})."
                ),
            )
        )

    if supplemental_slots_used > active_rules.max_supplemental_slots:
        violations.append(
            ComplianceViolation(
                code="TOO_MANY_SUPPLEMENTAL_SLOTS",
                message=(
                    f"{roster.team_name} uses {supplemental_slots_used} supplemental slots "
                    f"(max {active_rules.max_supplemental_slots})."
                ),
            )
        )

    if international_slots_used > roster.international_slots:
        violations.append(
            ComplianceViolation(
                code="TOO_MANY_INTERNATIONAL_SLOTS",
                message=(
                    f"{roster.team_name} uses {international_slots_used} international "
                    f"slots but holds only {roster.international_slots}."
                ),
            )
        )

    if tam_used_on_buydowns > roster.tam_available and roster.tam_available > 0:
        violations.append(
            ComplianceViolation(
                code="TAM_ALLOCATION_SHORTFALL",
                severity="warning",
                message=(
                    f"TAM buy-downs (${tam_used_on_buydowns:,.0f}) exceed reported "
                    f"TAM available (${roster.tam_available:,.0f})."
                ),
            )
        )

    if gam_used_on_buydowns > total_gam_available and total_gam_available > 0:
        violations.append(
            ComplianceViolation(
                code="GAM_ALLOCATION_SHORTFALL",
                severity="warning",
                message=(
                    f"GAM buy-downs (${gam_used_on_buydowns:,.0f}) exceed total "
                    f"GAM available (${total_gam_available:,.0f})."
                ),
            )
        )

    summary = CapSummary(
        team_name=roster.team_name,
        season=active_rules.season,
        model=roster.model,
        salary_budget=active_rules.salary_budget,
        total_raw_payroll=total_raw_payroll,
        total_budget_charge=total_budget_charge,
        remaining_cap_space=remaining_cap_space,
        allocation_needed_for_compliance=allocation_needed,
        gam_available=roster.gam_available,
        tam_available=roster.tam_available,
        model_bonus_gam=model_bonus_gam,
        total_gam_available=total_gam_available,
        gam_used_on_buydowns=round(gam_used_on_buydowns, 2),
        tam_used_on_buydowns=round(tam_used_on_buydowns, 2),
        senior_slots_used=senior_slots_used,
        senior_slots_max=active_rules.max_senior_slots,
        supplemental_slots_used=supplemental_slots_used,
        supplemental_slots_max=active_rules.max_supplemental_slots,
        dp_slots_used=dp_slots_used,
        dp_slots_max=model_limits.max_dp,
        u22_slots_used=u22_slots_used,
        u22_slots_max=model_limits.max_u22,
        international_slots_used=international_slots_used,
        international_slots_max=roster.international_slots,
        player_charges=player_charges,
    )

    return ComplianceReport(summary=summary, violations=tuple(violations))


def simulate_move(
    roster: TeamRoster,
    add_players: Iterable[PlayerContract] | None = None,
    remove_players: Iterable[str | PlayerContract] | None = None,
    allocation_money_delta: float = 0.0,
    tam_delta: float = 0.0,
    international_slots_delta: int = 0,
    new_model: RosterConstructionModel | str | None = None,
    rules: MLSRuleset | None = None,
) -> tuple[TeamRoster, ComplianceReport]:
    """Simulate a trade, signing, buyout, or model switch ("Armchair GM").

    Returns the updated immutable TeamRoster and its ComplianceReport.
    """
    remove_keys: set[str] = set()
    if remove_players:
        for item in remove_players:
            name = item.name if isinstance(item, PlayerContract) else item
            remove_keys.add(normalize_player_name(name))

    updated_players = [
        player
        for player in roster.players
        if normalize_player_name(player.name) not in remove_keys
    ]

    if add_players:
        updated_players.extend(add_players)

    resolved_model = roster.model
    if new_model is not None:
        resolved_model = (
            RosterConstructionModel(new_model)
            if isinstance(new_model, str)
            else new_model
        )

    updated_roster = TeamRoster(
        team_name=roster.team_name,
        season=roster.season,
        model=resolved_model,
        players=tuple(updated_players),
        international_slots=max(0, roster.international_slots + international_slots_delta),
        gam_available=round(roster.gam_available + allocation_money_delta, 2),
        tam_available=round(roster.tam_available + tam_delta, 2),
        team_id=roster.team_id,
    )
    report = evaluate_roster(updated_roster, rules=rules)
    return updated_roster, report


def value_efficiency(
    roster: TeamRoster,
    performance_metrics: Mapping[str, float],
    metric_name: str = "g+",
    rules: MLSRuleset | None = None,
) -> list[PlayerValueEfficiency]:
    """Join roster salary/cap hit with ASA-style metrics (e.g., Goals Added `g+`).

    Computes metric output per $100,000 of salary budget charge and per $100,000
    of guaranteed compensation.
    """
    active_rules = rules or get_ruleset(roster.season)
    normalized_metrics = {
        normalize_player_name(name): float(value)
        for name, value in performance_metrics.items()
    }

    results: list[PlayerValueEfficiency] = []
    for player in roster.players:
        key = normalize_player_name(player.name)
        if key not in normalized_metrics:
            continue

        metric_value = normalized_metrics[key]
        charge = calculate_budget_charge(player, active_rules)
        comp = player.raw_compensation

        per_100k_cap = round((metric_value / charge) * 100_000.0, 4) if charge > 0 else None
        per_100k_salary = round((metric_value / comp) * 100_000.0, 4) if comp > 0 else None

        results.append(
            PlayerValueEfficiency(
                player_name=player.name,
                position=player.position,
                designation=player.designation,
                budget_charge=charge,
                guaranteed_compensation=comp,
                metric_name=metric_name,
                metric_value=metric_value,
                value_per_100k_cap=per_100k_cap,
                value_per_100k_salary=per_100k_salary,
            )
        )

    results.sort(
        key=lambda item: (
            item.value_per_100k_cap is not None,
            item.value_per_100k_cap if item.value_per_100k_cap is not None else float("-inf"),
            item.metric_value,
        ),
        reverse=True,
    )
    return results
