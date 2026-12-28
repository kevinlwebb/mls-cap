"""Unit tests for roster compliance evaluation, Armchair GM simulation, and value efficiency."""

from pathlib import Path
import unittest

from mls_cap import (
    RULES_2026,
    PlayerContract,
    RosterConstructionModel,
    RosterDesignation,
    RosterSlotType,
    TeamRoster,
    evaluate_roster,
    load_roster_profile_json,
    simulate_move,
    value_efficiency,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


class TestRosterComplianceAndSimulator(unittest.TestCase):
    def setUp(self) -> None:
        self.sdfc_roster = load_roster_profile_json(DATA_DIR / "sample_sdfc_roster.json")

    def test_sample_sdfc_roster_is_compliant(self) -> None:
        report = evaluate_roster(self.sdfc_roster, RULES_2026)
        self.assertTrue(report.is_compliant, msg=f"Unexpected violations: {report.violations}")
        self.assertEqual(report.summary.dp_slots_used, 2)
        self.assertEqual(report.summary.u22_slots_used, 3)
        self.assertEqual(report.summary.senior_slots_used, 15)
        self.assertEqual(report.summary.supplemental_slots_used, 3)
        self.assertEqual(report.summary.international_slots_used, 8)
        self.assertGreater(report.summary.remaining_cap_space, 0.0)

    def test_dp_model_vs_u22_model_limits(self) -> None:
        # In DP Model, adding a 4th U22 violates TOO_MANY_U22
        fourth_u22 = PlayerContract(
            name="Fourth U22",
            age=20,
            guaranteed_compensation=300_000,
            designation=RosterDesignation.U22,
        )
        _, dp_model_report = simulate_move(
            self.sdfc_roster,
            add_players=[fourth_u22],
            remove_players=["Emmanuel Boateng"],
        )
        self.assertIn("TOO_MANY_U22", dp_model_report.violation_codes)

        # Switching to U22 Model allows 4 U22s and grants $2M extra GAM
        _, u22_model_report = simulate_move(
            self.sdfc_roster,
            add_players=[fourth_u22],
            remove_players=["Emmanuel Boateng"],
            new_model=RosterConstructionModel.U22_MODEL,
        )
        self.assertTrue(u22_model_report.is_compliant)
        self.assertEqual(u22_model_report.summary.u22_slots_used, 4)
        self.assertEqual(u22_model_report.summary.model_bonus_gam, 2_000_000.0)
        self.assertEqual(
            u22_model_report.summary.total_gam_available,
            self.sdfc_roster.gam_available + 2_000_000.0,
        )

        # In U22 Model, adding a 3rd DP violates TOO_MANY_DPS
        third_dp = PlayerContract(
            name="Third DP",
            age=28,
            guaranteed_compensation=4_000_000,
            designation=RosterDesignation.DP,
        )
        _, too_many_dp_report = simulate_move(
            self.sdfc_roster,
            add_players=[third_dp],
            new_model=RosterConstructionModel.U22_MODEL,
        )
        self.assertIn("TOO_MANY_DPS", too_many_dp_report.violation_codes)

    def test_violation_detection_comprehensive(self) -> None:
        bad_players = [
            # Over TAM threshold ($1,803,125 in 2026)
            PlayerContract(
                name="Overpaid TAM",
                age=29,
                guaranteed_compensation=2_100_000,
                designation=RosterDesignation.TAM,
                tam_buydown=1_300_000,
            ),
            # Standard player above max budget charge without DP or buy-down
            PlayerContract(
                name="Unbought Star",
                age=27,
                guaranteed_compensation=950_000,
                designation=RosterDesignation.STANDARD,
            ),
            # Age-ineligible U22 and Young DP
            PlayerContract(
                name="Old U22",
                age=27,
                guaranteed_compensation=300_000,
                designation=RosterDesignation.U22,
            ),
            PlayerContract(
                name="Old Young DP",
                age=25,
                guaranteed_compensation=2_500_000,
                designation=RosterDesignation.YOUNG_DP,
            ),
        ]
        # Push over senior slots (21 total), over international slots, over budget
        for i in range(18):
            bad_players.append(
                PlayerContract(
                    name=f"Senior Filler {i}",
                    age=26,
                    guaranteed_compensation=400_000,
                    is_international=(i < 9),
                )
            )
        # Push over supplemental slots (11 total)
        for i in range(11):
            bad_players.append(
                PlayerContract(
                    name=f"Supp Filler {i}",
                    age=19,
                    guaranteed_compensation=90_000,
                    slot_type=RosterSlotType.SUPPLEMENTAL,
                    designation=RosterDesignation.HOMEGROWN,
                )
            )

        roster = TeamRoster(
            team_name="Non-Compliant FC",
            season=2026,
            model=RosterConstructionModel.DP_MODEL,
            players=tuple(bad_players),
            international_slots=8,
        )
        report = evaluate_roster(roster, RULES_2026)
        self.assertFalse(report.is_compliant)
        codes = set(report.violation_codes)
        expected = {
            "TAM_INELIGIBLE_EXCEEDS_THRESHOLD",
            "EXCEEDS_MAX_BUDGET_CHARGE",
            "U22_AGE_INELIGIBLE",
            "YOUNG_DP_AGE_INELIGIBLE",
            "OVER_SALARY_BUDGET",
            "TOO_MANY_SENIOR_SLOTS",
            "TOO_MANY_SUPPLEMENTAL_SLOTS",
            "TOO_MANY_INTERNATIONAL_SLOTS",
        }
        self.assertTrue(expected.issubset(codes), msg=f"Missing codes: {expected - codes}")

    def test_simulate_move_trade_with_accent_removal_and_deltas(self) -> None:
        incoming = PlayerContract(
            name="New International Winger",
            age=24,
            guaranteed_compensation=400_000,
            is_international=True,
        )
        # Remove "Anibal Godoy" (without accent) & "Onni Valakari", acquire +1 intl slot and +250k GAM
        updated, report = simulate_move(
            self.sdfc_roster,
            add_players=[incoming],
            remove_players=["Anibal Godoy", "Onni Valakari"],
            allocation_money_delta=250_000,
            international_slots_delta=1,
        )
        self.assertTrue(report.is_compliant)
        names = {p.name for p in updated.players}
        self.assertNotIn("Aníbal Godoy", names)
        self.assertNotIn("Onni Valakari", names)
        self.assertIn("New International Winger", names)
        self.assertEqual(updated.international_slots, 9)
        self.assertEqual(updated.gam_available, self.sdfc_roster.gam_available + 250_000)

    def test_value_efficiency_goals_added(self) -> None:
        metrics = {
            "Hirving Lozano": 3.9,
            "Anders Dreyer": 4.8,
            "Luca Bombino": 1.6,
            "Manu Duah": 0.9,  # Supplemental ($0 cap hit)
        }
        ranked = value_efficiency(self.sdfc_roster, metrics, metric_name="g+", rules=RULES_2026)
        self.assertEqual(len(ranked), 4)
        # Luca Bombino: 1.6 / $150k * 100k = 1.0667 g+ per $100k cap hit (top ranked)
        self.assertEqual(ranked[0].player_name, "Luca Bombino")
        self.assertAlmostEqual(ranked[0].value_per_100k_cap or 0.0, 1.0667, places=3)
        # Supplemental player has None for cap hit efficiency, valid for raw salary efficiency
        duah = next(item for item in ranked if item.player_name == "Manu Duah")
        self.assertIsNone(duah.value_per_100k_cap)
        self.assertIsNotNone(duah.value_per_100k_salary)


if __name__ == "__main__":
    unittest.main()
