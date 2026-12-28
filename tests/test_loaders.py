"""Unit tests for MLSPA CSV, mls-roster-profiles JSON, and itscalledsoccer loaders."""

from pathlib import Path
import tempfile
import unittest

from mls_cap import (
    PlayerContract,
    RosterDesignation,
    TeamRoster,
    join_salaries_and_roster,
    load_itscalledsoccer_salaries,
    load_mlspa_csv,
    load_roster_profile_json,
    normalize_player_name,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


class _FakeDataFrame:
    """Minimal pandas.DataFrame stand-in to test loader without requiring pandas."""

    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows

    def to_dict(self, orient: str = "records") -> list[dict]:
        assert orient == "records"
        return list(self._rows)


class TestLoaders(unittest.TestCase):
    def test_normalize_player_name(self) -> None:
        self.assertEqual(normalize_player_name("Martín Ojeda"), "martin ojeda")
        self.assertEqual(normalize_player_name("Aníbal  Godoy"), "anibal godoy")
        self.assertEqual(
            normalize_player_name("Alejandro Alvarado Jr."),
            "alejandro alvarado jr",
        )
        self.assertEqual(normalize_player_name("Tomás Ángel"), "tomas angel")

    def test_load_mlspa_csv_and_club_filter(self) -> None:
        csv_content = (
            "Club,Last Name,First Name,Position,Base Salary,Guaranteed Compensation\n"
            "San Diego FC,Lozano,Hirving,F,\"$6,000,000.00\",\"$7,633,333.00\"\n"
            "San Diego FC,Godoy,Aníbal,M,\"$420,000.00\",\"$450,000.00\"\n"
            "LAFC,Bouanga,Denis,F,\"$3,000,000.00\",\"$3,609,500.00\"\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "mlspa.csv"
            csv_path.write_text(csv_content, encoding="utf-8")

            all_rows = load_mlspa_csv(csv_path)
            self.assertEqual(len(all_rows), 3)

            sdfc_rows = load_mlspa_csv(csv_path, club_filter="San Diego FC")
            self.assertEqual(len(sdfc_rows), 2)
            self.assertEqual(sdfc_rows[0]["name"], "Hirving Lozano")
            self.assertEqual(sdfc_rows[0]["guaranteed_compensation"], 7_633_333.0)
            self.assertEqual(sdfc_rows[1]["normalized_name"], "anibal godoy")

    def test_load_itscalledsoccer_salaries_dataframe_and_list(self) -> None:
        fake_df = _FakeDataFrame(
            [
                {
                    "player_id": "p1",
                    "player_name": "Hirving Lozano",
                    "team_id": "sdfc",
                    "position": "W",
                    "base_salary": 6_000_000,
                    "guaranteed_compensation": 7_633_333,
                },
                {
                    "player_id": "p2",
                    "player_name": "Denis Bouanga",
                    "team_id": "lafc",
                    "position": "W",
                    "base_salary": 3_000_000,
                    "guaranteed_compensation": 3_609_500,
                },
            ]
        )
        sdfc = load_itscalledsoccer_salaries(fake_df, team_id="sdfc")
        self.assertEqual(len(sdfc), 1)
        self.assertEqual(sdfc[0]["player_id"], "p1")
        self.assertEqual(sdfc[0]["guaranteed_compensation"], 7_633_333.0)

        all_list = load_itscalledsoccer_salaries(fake_df.to_dict("records"))
        self.assertEqual(len(all_list), 2)

    def test_join_salaries_and_roster(self) -> None:
        roster = TeamRoster(
            team_name="San Diego FC",
            season=2026,
            players=(
                PlayerContract(
                    name="Aníbal Godoy",
                    designation=RosterDesignation.STANDARD,
                    base_salary=0,
                    guaranteed_compensation=0,
                ),
                PlayerContract(
                    name="Hirving Lozano",
                    player_id="p_lozano",
                    designation=RosterDesignation.DP,
                    base_salary=0,
                    guaranteed_compensation=0,
                ),
            ),
        )
        salaries = [
            {
                "name": "Anibal Godoy",
                "base_salary": 420_000,
                "guaranteed_compensation": 450_000,
            },
            {
                "player_id": "p_lozano",
                "name": "Chucky Lozano",
                "base_salary": 6_000_000,
                "guaranteed_compensation": 7_633_333,
            },
        ]
        joined = join_salaries_and_roster(roster, salaries)
        by_name = {p.name: p for p in joined.players}
        self.assertEqual(by_name["Aníbal Godoy"].guaranteed_compensation, 450_000.0)
        self.assertEqual(by_name["Hirving Lozano"].guaranteed_compensation, 7_633_333.0)

    def test_load_roster_profile_json(self) -> None:
        roster = load_roster_profile_json(DATA_DIR / "sample_sdfc_roster.json")
        self.assertEqual(roster.team_name, "San Diego FC")
        self.assertEqual(roster.season, 2026)
        self.assertEqual(len(roster.players), 18)


if __name__ == "__main__":
    unittest.main()
