# mls-cap

[![PyPI version](https://img.shields.io/pypi/v/mls-cap.svg)](https://pypi.org/project/mls-cap/)
[![Python versions](https://img.shields.io/pypi/pyversions/mls-cap.svg)](https://pypi.org/project/mls-cap/)
[![CI](https://github.com/kevinlwebb/mls-cap/actions/workflows/ci.yml/badge.svg)](https://github.com/kevinlwebb/mls-cap/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/kevinlwebb/mls-cap/blob/main/notebooks/quickstart.ipynb)

**MLS salary, roster designation, and salary cap compliance Python package and auto-updated dataset framework.**

![2026 MLS Roster Rules: Raw Salary vs. Actual Salary Cap Hit](https://raw.githubusercontent.com/kevinlwebb/mls-cap/main/assets/sdfc_2026_cap_overview.svg)

`mls-cap` models the real Major League Soccer (MLS) Salary Budget and Roster Construction Rules (2025 & 2026) in clean, zero-dependency Python — designed to replace stale MLS salary dumps (like `data-is-plural/mls-salaries`) and pair directly with [American Soccer Analysis's `mls-roster-profiles`](https://github.com/American-Soccer-Analysis/mls-roster-profiles) and [`itscalledsoccer`](https://github.com/American-Soccer-Analysis/itscalledsoccer).

## Why `mls-cap`?

Raw MLSPA guaranteed compensation does **not** equal a club's MLS salary cap hit. Under MLS Roster Rules:

| Mechanism | 2025 Rules | 2026 Rules |
| --- | ---: | ---: |
| **Salary Budget** | \$5,950,000 | \$6,425,000 |
| **Max Budget Charge** | \$743,750 | \$803,125 |
| **Full Designated Player (DP)** | \$743,750 | \$803,125 |
| **Mid-Season DP** | \$371,875 | \$401,563 |
| **Young DP (≤20 / 21–23)** | \$150,000 / \$200,000 | \$150,000 / \$200,000 |
| **U22 Initiative (≤20 / 21–25)** | \$150,000 / \$200,000 | \$150,000 / \$200,000 |
| **TAM Buy-Down Max Threshold** | \$1,743,750 | \$1,803,125 |
| **Supplemental / GA / Homegrown (Slots 21–30)** | \$0 | \$0 |
| **DP Construction Model** | 3 DPs + 3 U22 + \$0 GAM | 3 DPs + 3 U22 + \$0 GAM |
| **U22 Initiative Model** | 2 DPs + 4 U22 + \$2,000,000 GAM | 2 DPs + 4 U22 + \$2,000,000 GAM |

## Installation

```bash
pip install mls-cap
```

Optional extras for working directly with pandas DataFrames and ASA's `itscalledsoccer`:

```bash
pip install "mls-cap[pandas]"
pip install "mls-cap[asa]"
```

## Quickstart

```python
from mls_cap import (
    evaluate_roster,
    load_roster_profile_json,
    value_efficiency,
)

roster = load_roster_profile_json("data/sample_sdfc_roster.json")
report = evaluate_roster(roster)

print(f"{roster.team_name} ({report.summary.season} - {report.summary.model.value})")
print(f"Compliant: {report.is_compliant}")
print(f"Raw Payroll: ${report.summary.total_raw_payroll:,.0f}")
print(f"Cap Charge:  ${report.summary.total_budget_charge:,.0f} / ${report.summary.salary_budget:,.0f}")
print(f"Cap Space:   ${report.summary.remaining_cap_space:,.0f}")
```

## Armchair GM Roster & Trade Simulator

Test trades, DP signings, buyouts, or switching between the **DP Model** and **U22 Initiative Model**:

```python
from mls_cap import (
    PlayerContract,
    RosterConstructionModel,
    RosterDesignation,
    RosterSlotType,
    load_roster_profile_json,
    simulate_move,
)

roster = load_roster_profile_json("data/sample_sdfc_roster.json")

new_u22_midfielder = PlayerContract(
    name="Mateo Silva",
    position="CM",
    age=20,
    base_salary=350_000,
    guaranteed_compensation=375_000,
    slot_type=RosterSlotType.SENIOR,
    designation=RosterDesignation.U22,
    is_international=False,
)

# Switch from DP Model (3 DP / 3 U22) to U22 Model (2 DP / 4 U22 + $2M GAM)
# and trade away an outgoing contract to stay cap-compliant:
updated_roster, report = simulate_move(
    roster,
    add_players=[new_u22_midfielder],
    remove_players=["Emmanuel Boateng"],
    new_model=RosterConstructionModel.U22_MODEL,
)

print("Compliant after move:", report.is_compliant)
print("Total GAM (incl. $2M U22 model bonus):", f"${report.summary.total_gam_available:,.0f}")
print("U22 slots:", f"{report.summary.u22_slots_used}/{report.summary.u22_slots_max}")
```

## Value Efficiency (Goals Added per \$100k)

Pair MLS salary budget charges with American Soccer Analysis Goals Added (`g+`) or any custom metric:

```python
g_plus = {
    "Anders Dreyer": 4.8,
    "Hirving Lozano": 3.9,
    "Jeppe Tverskov": 3.2,
    "Luca Bombino": 1.6,
}

for row in value_efficiency(roster, g_plus, metric_name="g+"):
    print(f"{row.player_name}: {row.value_per_100k_cap:.2f} g+ per $100k cap hit")
```

## Running Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Credits & Data Sources

- **American Soccer Analysis (ASA)**: [`mls-roster-profiles`](https://github.com/American-Soccer-Analysis/mls-roster-profiles) and [`itscalledsoccer`](https://github.com/American-Soccer-Analysis/itscalledsoccer) for open MLS roster profiles and Goals Added (`g+`) data.
- **MLS Players Association (MLSPA)**: Biannual public salary guide releases.
- **Major League Soccer**: Published MLS Roster Rules and Regulations.

## License

MIT © Kevin Webb
