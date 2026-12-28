"""Unit tests for MLS rulesets and individual player budget charge calculations."""

import unittest

from mls_cap import (
    RULES_2025,
    RULES_2026,
    PlayerContract,
    RosterConstructionModel,
    RosterDesignation,
    RosterSlotType,
    calculate_budget_charge,
    get_ruleset,
)


class TestRulesets(unittest.TestCase):
    def test_get_ruleset_supported_seasons(self) -> None:
        self.assertEqual(get_ruleset(2025), RULES_2025)
        self.assertEqual(get_ruleset(2026), RULES_2026)

    def test_get_ruleset_invalid_season_raises(self) -> None:
        with self.assertRaises(ValueError):
            get_ruleset(2019)

    def test_roster_construction_models(self) -> None:
        dp_limits = RULES_2026.limits_for_model(RosterConstructionModel.DP_MODEL)
        self.assertEqual(dp_limits.max_dp, 3)
        self.assertEqual(dp_limits.max_u22, 3)
        self.assertEqual(dp_limits.extra_gam, 0.0)

        u22_limits = RULES_2026.limits_for_model("u22_model")
        self.assertEqual(u22_limits.max_dp, 2)
        self.assertEqual(u22_limits.max_u22, 4)
        self.assertEqual(u22_limits.extra_gam, 2_000_000.0)


class TestBudgetCharges(unittest.TestCase):
    def test_full_dp_and_midseason_dp_charges(self) -> None:
        dp = PlayerContract(
            name="Star Striker",
            age=29,
            guaranteed_compensation=5_500_000,
            designation=RosterDesignation.DP,
        )
        self.assertEqual(calculate_budget_charge(dp, RULES_2025), 743_750.0)
        self.assertEqual(calculate_budget_charge(dp, RULES_2026), 803_125.0)

        mid_dp = PlayerContract(
            name="Summer DP",
            age=27,
            guaranteed_compensation=3_000_000,
            designation=RosterDesignation.MIDSEASON_DP,
        )
        self.assertEqual(calculate_budget_charge(mid_dp, RULES_2025), 371_875.0)
        self.assertEqual(calculate_budget_charge(mid_dp, RULES_2026), 401_563.0)

    def test_young_dp_charges_by_age(self) -> None:
        ydp_u20 = PlayerContract(
            name="Teen Star",
            age=20,
            guaranteed_compensation=2_000_000,
            designation=RosterDesignation.YOUNG_DP,
        )
        ydp_22 = PlayerContract(
            name="Young Star",
            age=22,
            guaranteed_compensation=2_000_000,
            designation=RosterDesignation.YOUNG_DP,
        )
        self.assertEqual(calculate_budget_charge(ydp_u20, RULES_2026), 150_000.0)
        self.assertEqual(calculate_budget_charge(ydp_22, RULES_2026), 200_000.0)

    def test_u22_initiative_charges_by_age(self) -> None:
        u22_19 = PlayerContract(
            name="Teen Prospect",
            age=19,
            guaranteed_compensation=550_000,
            designation=RosterDesignation.U22,
        )
        u22_24 = PlayerContract(
            name="Young Midfielder",
            age=24,
            guaranteed_compensation=600_000,
            designation=RosterDesignation.U22,
        )
        self.assertEqual(calculate_budget_charge(u22_19, RULES_2026), 150_000.0)
        self.assertEqual(calculate_budget_charge(u22_24, RULES_2026), 200_000.0)

    def test_supplemental_homegrown_and_generation_adidas_zero_charge(self) -> None:
        hg = PlayerContract(
            name="Academy Kid",
            age=19,
            guaranteed_compensation=95_000,
            slot_type=RosterSlotType.SUPPLEMENTAL,
            designation=RosterDesignation.HOMEGROWN,
        )
        ga = PlayerContract(
            name="Draft Pick",
            age=20,
            guaranteed_compensation=135_000,
            slot_type=RosterSlotType.SENIOR,
            designation=RosterDesignation.GENERATION_ADIDAS,
        )
        off_roster = PlayerContract(
            name="Loaned Out",
            age=21,
            guaranteed_compensation=250_000,
            slot_type=RosterSlotType.OFF_ROSTER,
        )
        self.assertEqual(calculate_budget_charge(hg, RULES_2026), 0.0)
        self.assertEqual(calculate_budget_charge(ga, RULES_2026), 0.0)
        self.assertEqual(calculate_budget_charge(off_roster, RULES_2026), 0.0)

    def test_tam_and_gam_buydowns(self) -> None:
        explicit_tam = PlayerContract(
            name="Veteran CB",
            age=30,
            guaranteed_compensation=1_200_000,
            designation=RosterDesignation.TAM,
            tam_buydown=500_000,
        )
        self.assertEqual(calculate_budget_charge(explicit_tam, RULES_2026), 700_000.0)

        auto_tam = PlayerContract(
            name="Auto TAM Player",
            age=28,
            guaranteed_compensation=1_300_000,
            designation=RosterDesignation.TAM,
        )
        # Automatically buys down to 2026 Max Budget Charge ($803,125)
        self.assertEqual(calculate_budget_charge(auto_tam, RULES_2026), 803_125.0)

        gam_player = PlayerContract(
            name="GAM Midfielder",
            age=26,
            guaranteed_compensation=500_000,
            gam_buydown=150_000,
        )
        self.assertEqual(calculate_budget_charge(gam_player, RULES_2026), 350_000.0)

    def test_rules_2027_and_custom_registration(self) -> None:
        import json
        import tempfile
        from pathlib import Path
        from mls_cap import MLSRuleset, RULES_2027, RULES_BY_SEASON, get_ruleset, register_ruleset

        r27 = get_ruleset(2027)
        self.assertEqual(r27, RULES_2027)
        self.assertEqual(r27.salary_budget, 7_068_000.0)
        self.assertEqual(r27.max_budget_charge, 883_438.0)

        sample_2028 = {
            "season": 2028,
            "salary_budget": 7_600_000.0,
            "max_budget_charge": 950_000.0,
            "dp_budget_charge": 950_000.0,
            "midseason_dp_budget_charge": 475_000.0,
            "young_dp_charge_u20": 150_000.0,
            "young_dp_charge_21_23": 200_000.0,
            "u22_charge_u20": 150_000.0,
            "u22_charge_21_25": 200_000.0,
            "tam_buydown_max_threshold": 1_950_000.0,
            "tam_min_buydown_charge": 150_000.0,
            "annual_gam": 4_200_000.0,
            "annual_tam": 2_000_000.0,
            "senior_min_salary": 135_000.0,
            "reserve_min_salary": 105_000.0,
        }
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "rules_2028.json"
            p.write_text(json.dumps(sample_2028), encoding="utf-8")
            loaded = MLSRuleset.from_json(p)
        register_ruleset(loaded)
        try:
            self.assertEqual(get_ruleset(2028).salary_budget, 7_600_000.0)
        finally:
            RULES_BY_SEASON.pop(2028, None)


if __name__ == "__main__":
    unittest.main()
