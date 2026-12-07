"""Tests for the BTB pipeline in scout/supporting_data/btb.

Covers the unit conversions, the cost and source-note helpers in
populate_meas_in_from_btb.py, the crosswalk builder's matching helpers, a
consistency check on the committed tech_crosswalk.csv, and a small end-to-end
run of the populate step on synthetic data.
"""

import sys
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pytest

BTB_DIR = Path(__file__).parent.parent / "scout" / "supporting_data" / "btb"
# The BTB scripts import each other as top-level modules, and meas_pkg_gen.py
# is used to check that source citations are in the form it reads
sys.path.append(str(BTB_DIR))
sys.path.append(str(Path(__file__).parent.parent))

import build_tech_crosswalk as bt  # noqa: E402
import populate_meas_in_from_btb as pop  # noqa: E402
import unit_conversions as uc  # noqa: E402
from meas_pkg_gen import parse_source_details  # noqa: E402


# ==========================================================================
# unit_conversions
# ==========================================================================


@pytest.mark.parametrize("metric", [
    "SEER1", "SEER2", "EER", "CEER", "IEER", "HSPF"])
def test_btu_per_wh_metrics_divide_by_3412(metric):
    assert uc.convert(metric, "COP", 15) == pytest.approx(15 / 3.412)


def test_afue_is_percent_or_fraction():
    # Most BTB rows give AFUE as 0-100, some (oil boilers) as a 0-1 fraction
    assert uc.convert("AFUE", "AFUE", 90) == pytest.approx(0.9)
    assert uc.convert("AFUE", "COP", 0.86) == pytest.approx(0.86)


def test_ratio_and_passthrough_metrics():
    assert uc.convert("COP", "BTU out/BTU in", 3.9) == 3.9
    assert uc.convert("Heating COP", "COP", 3.6) == 3.6
    assert uc.convert("UEF", "UEF", 3.33) == 3.33
    assert uc.convert("Combined Energy Factor", "CEF", 11) == 11


@pytest.mark.parametrize("metric, unit, value", [
    ("Annual Energy Use", "COP", 5),   # no rule for the metric
    ("UEF", "COP", 5),                 # passthrough only to its own unit
    (None, "COP", 5),
    ("SEER1", None, 5),
    ("SEER1", "COP", "not a number"),
])
def test_convert_returns_none_without_a_rule(metric, unit, value):
    assert uc.convert(metric, unit, value) is None


def test_to_btb_metric_is_the_inverse_of_convert():
    for metric in ("SEER1", "IEER", "EER"):
        back = uc.to_btb_metric(metric, "COP", uc.convert(metric, "COP", 14.25))
        assert back == pytest.approx(14.25)
    assert uc.to_btb_metric("UEF", "UEF", 3.3) == 3.3


def test_to_btb_metric_afue_scale_follows_the_btb_row():
    # percent-scale row (typical 90) versus fraction-scale row (typical 0.86)
    assert uc.to_btb_metric("AFUE", "AFUE", 0.9, btb_scale_ref=90) == \
        pytest.approx(90)
    assert uc.to_btb_metric("AFUE", "AFUE", 0.86, btb_scale_ref=0.86) == \
        pytest.approx(0.86)
    assert uc.to_btb_metric("Annual Energy Use", "COP", 5) is None


# ==========================================================================
# populate_meas_in_from_btb: name, unit and cell helpers
# ==========================================================================


@pytest.mark.parametrize("name, tier", [
    ("(R) Ref. Case ASHP", "Ref. Case"),
    ("(R) Min. Efficiency ASHP FS (NG Furnace)", "Min. Efficiency"),
    ("(R) ESTAR HP FS (NG Furnace)", "ESTAR"),
    ("(R) ENERGY STAR Dishwasher", "ESTAR"),
    ("(R) Best Gas WH", "Best"),
    ("(R) Induction Range FS", "Best"),
    ("(R) Brk. HP FS (NG Furnace)", None),
    (np.nan, None),
])
def test_tier_for_name(name, tier):
    assert pop.tier_for_name(name) == tier


def test_keeps_eia_values_only_for_residential_electric_boilers():
    assert pop.keeps_eia_values("(R) Ref. Case Elec. Boiler FS (NG Boiler)")
    assert pop.keeps_eia_values(
        "(R) Ref. Case Elec. Boiler FS (Other Fossil Boiler)")
    # BTB has commercial electric boilers, so these still get proposals.
    assert not pop.keeps_eia_values(
        "(C) Ref. Case Elec. Boiler FS (NG Boiler)")
    assert not pop.keeps_eia_values("(R) Ref. Case Resist. Heat")
    assert not pop.keeps_eia_values(None)


def test_sector_for_name():
    assert pop.sector_for_name("(R) Ref. Case ASHP") == "residential"
    assert pop.sector_for_name("(C) Ref. Case GSHP") == "commercial"
    assert pop.sector_for_name("Ref. Case ASHP") is None


@pytest.mark.parametrize("units, info", [
    ("2023$/unit", (2023, False)),
    ("2022$/unit", (2022, False)),
    ("2023$/kBtu/h heating", (2023, True)),
    ("2022$/kBtu/h water heating", (2022, True)),
    ("2023$/kBtu/h cooking", (2023, True)),
    ("2022$/kBtu/h refrigeration", None),   # not a BTB cost unit
    ("2022$/ft^2 floor", None),
    (np.nan, None),
])
def test_cost_units_info(units, info):
    assert pop.cost_units_info(units) == info


def test_relabel_cost_units():
    assert pop.relabel_cost_units("2022$/unit") == "2023$/unit"
    assert pop.relabel_cost_units("2022$/kBtu/h water heating") == \
        "2023$/kBtu/h water heating"


@pytest.mark.parametrize("cell, unkeyed", [
    (np.nan, True),
    (2.3, True),
    ("2.3", True),
    ("new: 100; existing: 120", True),
    ("ASHP: new: 100; ASHP: existing: 120", False),
    ("heating: 2.58; cooling: 4.4", False),
])
def test_is_unkeyed(cell, unkeyed):
    assert pop.is_unkeyed(cell) is unkeyed


def test_find_and_replace_value_for_key():
    cell = "furnace (NG): 0.9; central AC: 4.28; room AC: 3.52"
    assert pop.find_value_for_key(cell, "central AC") == "4.28"
    assert pop.find_value_for_key(cell, "boiler") is None
    assert pop.find_value_for_key("2.3", "anything") == "2.3"
    assert pop.find_value_for_key(np.nan, "anything") is None
    assert pop.replace_value_for_key(cell, "central AC", "4.4") == \
        "furnace (NG): 0.9; central AC: 4.4; room AC: 3.52"
    assert pop.replace_value_for_key("2.3", "anything", "4") == "4"
    assert pop.replace_value_for_key(np.nan, "anything", "4") == "4"


def test_replace_cost_for_key():
    cell = "ASHP: new: 100; ASHP: existing: 120; central AC: new: 5; " \
        "central AC: existing: 6"
    out = pop.replace_cost_for_key(cell, "ASHP", {"new": 111, "existing": 222})
    assert out == "ASHP: new: 111; ASHP: existing: 222; " \
        "central AC: new: 5; central AC: existing: 6"
    # a bare cost cell is rewritten whole
    assert pop.replace_cost_for_key(
        "new: 1; existing: 2", "ASHP", {"new": 7, "existing": 8}) == \
        "new: 7; existing: 8"


def test_owner_tech():
    assert pop.owner_tech({"Switched to Technology": "ASHP",
                           "Baseline Technology": "furnace (NG); central AC"}
                          ) == "ASHP"
    # switching to "same" leaves the baseline technology as the owner
    assert pop.owner_tech({"Switched to Technology": "same",
                           "Baseline Technology": "all"}) == "all"
    assert pop.owner_tech({"Baseline Technology": "furnace (NG); AC"}) is None
    assert pop.owner_tech({}) is None


def test_perf_key_for_tech():
    keyed = "furnace (NG): 0.9; central AC: 4.28"
    end_use = "heating: 2.58; cooling: 4.4"
    assert pop.perf_key_for_tech(keyed, "central AC", "SEER1", None) == \
        "central AC"
    # a cell keyed by end use is resolved from the BTB metric
    assert pop.perf_key_for_tech(end_use, "ASHP", "SEER1", None) == "cooling"
    assert pop.perf_key_for_tech(end_use, "ASHP", "HSPF", None) == "heating"
    assert pop.perf_key_for_tech(end_use, "ASHP", "Energy Use", None) is None
    # a bare value belongs to the owner only
    assert pop.perf_key_for_tech("2.3", "HPWH", "UEF", "HPWH") == "HPWH"
    assert pop.perf_key_for_tech("2.3", "other", "UEF", "HPWH") is None
    # a technology being replaced can't fill the end-use keys, which hold
    # the switched-to technology's performance, but keeps its own key
    assert pop.perf_key_for_tech(
        end_use, "furnace (NG)", "AFUE", "ASHP", end_use_ok=False) is None
    assert pop.perf_key_for_tech(
        keyed, "central AC", "SEER1", "ASHP", end_use_ok=False) == \
        "central AC"


def test_switched_techs():
    assert pop.switched_techs({"Switched to Technology": "ASHP"}) == ["ASHP"]
    assert pop.switched_techs(
        {"Switched to Technology": "ASHP; HPWH"}) == ["ASHP", "HPWH"]
    assert pop.switched_techs({"Switched to Technology": "same"}) == []
    assert pop.switched_techs({"Switched to Technology": np.nan}) == []
    assert pop.switched_techs({}) == []


def test_metric_conflicts_with_token():
    assert pop.metric_conflicts_with_token("comm_GSHP-cool", "Heating COP")
    assert pop.metric_conflicts_with_token("rooftop_ASHP-heat", "IEER")
    assert not pop.metric_conflicts_with_token("rooftop_ASHP-cool", "IEER")
    assert not pop.metric_conflicts_with_token("ASHP", "SEER1")


def test_parse_currency_and_zero_placeholder():
    assert pop.parse_currency("$5,158") == 5158
    assert pop.parse_currency(12.5) == 12.5
    assert pop.parse_currency(np.nan) is None
    assert pop.parse_currency("n/a") is None
    assert pop.is_zero_cost_placeholder("0")
    assert pop.is_zero_cost_placeholder(0)
    assert pop.is_zero_cost_placeholder("new: 0; existing: 0")
    assert not pop.is_zero_cost_placeholder("new: 5; existing: 6")
    assert not pop.is_zero_cost_placeholder(np.nan)


# ==========================================================================
# populate_meas_in_from_btb: BTB rows, capacity and cost
# ==========================================================================


def btb_row(**kwargs):
    """A BTB row with the columns the cost functions read."""

    values = {
        "Regression metric 1 - Metric": "Cooling Capacity",
        "Regression metric 1 - Unit": "Tons",
        "Regression metric 1 - Typical": 3.0,
        "Regression metric 2 - Metric": "SEER1",
        "Regression metric 2 - Typical": 15.0,
        "Regression metric 2 - Coefficient-Mid": 600.0,
        "Typical unit multiplier": np.nan,
        "Installation Multiplier - New Construction": 1.2,
        "Installation Multiplier - Retrofit": 1.5,
        "Typical New Construction Installed Cost ($2023) - Mid": "$10,000",
        "Typical Retrofit Installed Cost ($2023) - Mid": "$11,000",
    }
    values.update(kwargs)
    return pd.Series(values)


@pytest.mark.parametrize("metric, unit, typical, kbtuh", [
    ("Cooling Capacity", "Tons", 3.0, 36.0),
    ("Heating Capacity", "kBtu/h", 80.0, 80.0),
    ("Heating Capacity", "MBH", 250.0, 250.0),
    ("Heating Capacity", "Btu/hr", 100000.0, 100.0),
    ("Heating Capacity", "kW", 7.5, 7.5 * 3.412),
    ("Heat Output", "kBtu/h", 157.0, 157.0),
])
def test_capacity_kbtuh(metric, unit, typical, kbtuh):
    row = btb_row(**{"Regression metric 1 - Metric": metric,
                     "Regression metric 1 - Unit": unit,
                     "Regression metric 1 - Typical": typical})
    assert pop.capacity_kbtuh(row) == pytest.approx(kbtuh)


def test_capacity_kbtuh_unknown_or_override():
    volume = btb_row(**{"Regression metric 1 - Metric": "Nominal Volume",
                        "Regression metric 1 - Unit": "Gallons",
                        "Regression metric 1 - Typical": 100.0})
    assert pop.capacity_kbtuh(volume) is None
    # the commercial gas storage water heater uses the sheet's 199 kBtu/h
    volume["btb_sector"], volume["tech_id"] = "commercial", 65
    assert pop.capacity_kbtuh(volume) == 199.0
    airflow = btb_row(**{"Regression metric 1 - Metric": "Airflow",
                         "Regression metric 1 - Unit": "CFM"})
    assert pop.capacity_kbtuh(airflow) is None


def test_capacity_kbtuh_commercial_ranges_share_a_capacity():
    # The idle rate is a standby rate, about twice as high for gas as for
    # electric, so it is not a capacity...
    gas = btb_row(**{"Regression metric 1 - Metric": "Combined Idle Energy Rate",
                     "Regression metric 1 - Unit": "BTU/h",
                     "Regression metric 1 - Typical": 10350.0})
    electric = btb_row(**{"Regression metric 1 - Metric": "Combined Idle Energy Rate",
                          "Regression metric 1 - Unit": "kW",
                          "Regression metric 1 - Typical": 1.4})
    assert pop.capacity_kbtuh(gas) is None
    assert pop.capacity_kbtuh(electric) is None
    # ...and both ranges use one capacity, which keeps BTB's per-unit ratio
    gas["btb_sector"], gas["tech_id"] = "commercial", 89
    electric["btb_sector"], electric["tech_id"] = "commercial", 90
    assert pop.capacity_kbtuh(gas) == pop.capacity_kbtuh(electric) == 2.6


def test_installation_multiplier_direct():
    row = btb_row()
    assert pop.installation_multiplier(row, "new") == 1.2
    assert pop.installation_multiplier(row, "retrofit") == 1.5


def pricing_row(retail, installed_new, installed_ret):
    """A commercial-style row: no multiplier columns, three price points."""

    row = {}
    for q, r, n, t in zip(("Low", "Mid", "High"), retail, installed_new,
                          installed_ret):
        row[f"Typical Retail Price ($2023) - {q}"] = r
        row[f"Typical New Construction Installed Cost ($2023) - {q}"] = n
        row[f"Typical Retrofit Installed Cost ($2023) - {q}"] = t
    return pd.Series(row)


def test_installation_multiplier_recovered_from_prices():
    # installed = retail + 50: an adder, so a multiplier of 1
    adder = pricing_row([100, 200, 300], [150, 250, 350], [160, 260, 360])
    assert pop.installation_multiplier(adder, "new") == 1.0
    # installed = retail * 1.2
    mult = pricing_row([100, 200, 300], [120, 240, 360], [150, 300, 450])
    assert pop.installation_multiplier(mult, "new") == pytest.approx(1.2)
    assert pop.installation_multiplier(mult, "retrofit") == pytest.approx(1.5)
    # no retail price: cannot be recovered
    missing = pricing_row([np.nan] * 3, [1, 2, 3], [1, 2, 3])
    assert pop.installation_multiplier(missing, "new") is None


def test_compute_cost_at_typical_without_a_performance():
    cost, used = pop.compute_cost(btb_row())
    assert cost == {"new": 10000, "existing": 11000}
    assert used is False


def test_compute_cost_moves_with_performance():
    # retail change = 600 * (16 - 15) = 600; installed moves by 1.2x and 1.5x
    cost, used = pop.compute_cost(btb_row(), metric_idx=2, perf_value=16.0)
    assert cost == {"new": 10720, "existing": 11900}
    assert used is True
    # at the typical performance the cost is BTB's own
    same, used = pop.compute_cost(btb_row(), metric_idx=2, perf_value=15.0)
    assert same == {"new": 10000, "existing": 11000} and used is True
    # a unit multiplier scales the retail change (e.g. per-ton regressions)
    scaled, _ = pop.compute_cost(
        btb_row(**{"Typical unit multiplier": 2.0}), 2, 16.0)
    assert scaled["new"] == 10000 + round(1.2 * 600 * 2)


def test_compute_cost_falls_back_when_the_regression_is_unusable():
    # metric 1 is a size, not a performance metric
    cost, used = pop.compute_cost(btb_row(), metric_idx=1, perf_value=16.0)
    assert cost == {"new": 10000, "existing": 11000} and used is False
    # no installed cost at all
    empty = btb_row(**{
        "Typical New Construction Installed Cost ($2023) - Mid": np.nan})
    assert pop.compute_cost(empty) == (None, False)


# ==========================================================================
# populate_meas_in_from_btb: composite costs
# ==========================================================================


def furnace_data(cost_new="$3,668", cost_ret="$3,861"):
    """BTB data and crosswalk with a residential gas and oil furnace."""

    rows, crosswalk = [], {}
    for token, tech_id, new, ret in (
            ("furnace (NG)", 91, cost_new, cost_ret),
            ("furnace (distillate)", 92, "$5,158", "$5,350")):
        rows.append({
            "tech_id": tech_id, "Projection Year": 2023,
            "Projection Scenario": "Reference",
            "Typical New Construction Installed Cost ($2023) - Mid": new,
            "Typical Retrofit Installed Cost ($2023) - Mid": ret})
        crosswalk[(token, "residential", "Ref. Case")] = pd.Series({
            "sector": "residential", "btb_technology_id": tech_id,
            "projection_year": 2023, "projection_scenario": "Reference"})
    return {"residential": pd.DataFrame(rows)}, crosswalk


def test_dual_fuel_from_name():
    assert pop.dual_fuel_from_name("(C) ESTAR HP Pt. FS (NG Furnace)") == "gas"
    assert pop.dual_fuel_from_name(
        "(C) ESTAR HP Pt. FS (Other Fossil Furnace)") == "oil"
    assert pop.dual_fuel_from_name("(C) ESTAR HP FS (NG Furnace)") is None
    assert pop.dual_fuel_from_name(np.nan) is None


def test_composite_adjustment_dual_fuel_adds_the_furnace_for_new_only():
    data, crosswalk = furnace_data()
    notes = "For new buildings, also add retail cost of typical gas furnace."
    extra, note = pop.composite_adjustment(
        notes, "residential", crosswalk, data)
    assert extra == {"new": 3668, "existing": 0}
    assert "gas furnace" in note
    # the oil furnace comes from the same wording
    oil, _ = pop.composite_adjustment(
        notes.replace("gas", "oil"), "residential", crosswalk, data)
    assert oil == {"new": 5158, "existing": 0}


def test_composite_adjustment_recognizes_dual_fuel_by_name():
    data, crosswalk = furnace_data()
    notes = "Uses residential system costs; existing buildings: tank removal"
    extra, _ = pop.composite_adjustment(
        notes, "residential", crosswalk, data,
        "(C) ESTAR HP Pt. FS (Other Fossil Furnace)")
    # the backup furnace is kept, so no tank removal for dual-fuel rows
    assert extra == {"new": 5158, "existing": 0}


def test_composite_adjustment_tank_removal_and_unhandled_notes():
    data, crosswalk = furnace_data()
    extra, _ = pop.composite_adjustment(
        "additional tank removal costs of 800 2014$", "residential",
        crosswalk, data, "(R) ESTAR HP FS (Other Fossil Furnace)")
    # residential rows take EIA's oil furnace/boiler demolition, in 2023$
    assert extra == {"new": 0, "existing": 1744}
    # commercial rows costed from residential systems take the same cost
    extra, _ = pop.composite_adjustment(
        "residential system cost", "residential",
        crosswalk, data, "(C) Best HP FS (Other Fossil Furnace & AC)")
    assert extra == {"new": 0, "existing": 1744}
    # other commercial rows keep 800 2014$, updated to 2023$ in the notes
    extra, _ = pop.composite_adjustment(
        "additional tank removal costs of 800 2014$", "residential",
        crosswalk, data, "(C) ESTAR HP FS (Other Fossil Furnace)")
    assert extra == {"new": 0, "existing": 1030}
    assert pop.composite_adjustment(
        "assume a breakthrough HP costs half the cost of the best", "r",
        crosswalk, data) is None
    assert pop.composite_adjustment(
        "plain note", "residential", crosswalk, data) == (
            {"new": 0, "existing": 0}, "")
    assert pop.composite_adjustment(
        np.nan, "residential", crosswalk, data) == (
            {"new": 0, "existing": 0}, "")
    # a dual-fuel row whose furnace is not in the crosswalk cannot be rebuilt
    assert pop.composite_adjustment(
        "also add retail cost of typical gas furnace", "residential",
        {}, data) is None


# ==========================================================================
# populate_meas_in_from_btb: sources and measure edits
# ==========================================================================


def sheet_for(columns):
    sheet = openpyxl.Workbook().active
    return sheet, {name: i + 1 for i, name in enumerate(columns)}


def test_btb_source_details_are_in_the_form_the_generator_reads():
    parsed = parse_source_details(pop.BTB_SOURCE_DETAILS)
    assert parsed["year"] == 2024
    assert parsed["pages"] is None
    assert parsed["url"] == "https://data.openei.org/submissions/8342"
    assert "Buildings Technology Baseline" in parsed["title"]


def test_update_sources_replaces_when_every_entry_came_from_btb():
    row = pd.Series({
        "Name": "(R) Best HPWH FS", "Baseline Technology": "all",
        "Switched to Technology": "HPWH",
        "Cost Source Notes": "EIA cost", "Cost Source Details": "EIA; x"})
    sheet, cols = sheet_for(["Cost Source Notes", "Cost Source Details"])
    diff = []
    pop.update_sources(
        row, "Cost", {"HPWH": "BTB installed cost"}, "new: 1; existing: 2",
        sheet, 2, cols, diff)
    assert sheet.cell(2, 1).value == "BTB installed cost"
    assert sheet.cell(2, 2).value == pop.BTB_SOURCE_DETAILS
    assert [d["column"] for d in diff] == [
        "Cost Source Notes", "Cost Source Details"]


def test_update_sources_adds_to_the_source_when_only_some_entries_changed():
    cell = ("furnace (NG): new: 1; furnace (NG): existing: 2; "
            "central AC: new: 3; central AC: existing: 4")
    row = pd.Series({
        "Name": "(R) Ref. Case NG Furnace & AC",
        "Baseline Technology": "furnace (NG); central AC",
        "Switched to Technology": np.nan,
        "Cost Source Notes": "EIA cost", "Cost Source Details": "EIA; x"})
    sheet, cols = sheet_for(["Cost Source Notes", "Cost Source Details"])
    diff = []
    pop.update_sources(
        row, "Cost", {"furnace (NG)": "BTB installed cost"}, cell,
        sheet, 2, cols, diff)
    notes, details = sheet.cell(2, 1).value, sheet.cell(2, 2).value
    assert notes.startswith("EIA cost; BTB installed cost")
    assert "(furnace (NG))" in notes
    assert details == "EIA; x\n" + pop.BTB_SOURCE_DETAILS
    # the added citation is not repeated if BTB is already cited
    row["Cost Source Details"] = details
    sheet2, cols2 = sheet_for(["Cost Source Notes", "Cost Source Details"])
    diff2 = []
    pop.update_sources(
        row, "Cost", {"furnace (NG)": "BTB installed cost"}, cell,
        sheet2, 2, cols2, diff2)
    assert sheet2.cell(2, 2).value is None
    assert [d["column"] for d in diff2] == ["Cost Source Notes"]
    # nor is the added note, once the notes hold it
    row["Cost Source Notes"] = notes
    sheet3, cols3 = sheet_for(["Cost Source Notes", "Cost Source Details"])
    diff3 = []
    pop.update_sources(
        row, "Cost", {"furnace (NG)": "BTB installed cost"}, cell,
        sheet3, 2, cols3, diff3)
    assert diff3 == []


def test_update_sources_replaces_the_forthcoming_btb_citation():
    cell = ("furnace (NG): new: 1; furnace (NG): existing: 2; "
            "central AC: new: 3; central AC: existing: 4")
    row = pd.Series({
        "Name": "(R) Ref. Case NG Furnace & AC",
        "Baseline Technology": "furnace (NG); central AC",
        "Switched to Technology": np.nan,
        "Cost Source Notes": "BTB cost",
        "Cost Source Details":
            "Buildings Annual Technology Baseline. NREL, forthcoming"})
    sheet, cols = sheet_for(["Cost Source Notes", "Cost Source Details"])
    pop.update_sources(
        row, "Cost", {"furnace (NG)": "BTB installed cost"}, cell,
        sheet, 2, cols, [])
    # only some entries changed, but the old citation is BTB's own
    assert sheet.cell(2, 2).value == pop.BTB_SOURCE_DETAILS
    # other sources are kept, and the result parses to structured sources
    row["Cost Source Details"] = (
        "EIA; EIA; 2023; 5; https://eia.gov\n"
        "Buildings Annual Technology Baseline. NREL, forthcoming")
    sheet2, cols2 = sheet_for(["Cost Source Notes", "Cost Source Details"])
    pop.update_sources(
        row, "Cost", {"furnace (NG)": "BTB installed cost"}, cell,
        sheet2, 2, cols2, [])
    details = sheet2.cell(2, 2).value
    assert details == ("EIA; EIA; 2023; 5; https://eia.gov\n" +
                       pop.BTB_SOURCE_DETAILS)
    assert all(isinstance(s, dict) for s in parse_source_details(details))


def test_update_sources_does_nothing_without_updates():
    row = pd.Series({"Name": "x"})
    sheet, cols = sheet_for(["Cost Source Notes", "Cost Source Details"])
    diff = []
    pop.update_sources(row, "Cost", {}, "0", sheet, 2, cols, diff)
    assert diff == [] and sheet.cell(2, 1).value is None


def test_apply_measure_edits_renames_and_logs():
    name = "(R) Best 120V HP Dryer FS"
    row = pd.Series({
        "Name": name, "Description": "Fuel switch from gas to 120VHP dryer",
        "Electrical Upgrade Costs": "panel: false; 240V circuit: false"})
    sheet, cols = sheet_for(["Name", "Description", "Electrical Upgrade Costs"])
    diff = []
    out = pop.apply_measure_edits(
        row, pop.MEASURE_EDITS[name], sheet, 2, cols, diff)
    assert out["Name"] == "(R) Best HP Dryer FS"
    assert out["Description"] == "Fuel switch from gas to HP dryer"
    assert out["Electrical Upgrade Costs"] == "panel: false; 240V circuit: true"
    assert {d["column"] for d in diff} == {
        "Name", "Description", "Electrical Upgrade Costs"}
    assert sheet.cell(2, 1).value == "(R) Best HP Dryer FS"
    # the original row is not modified
    assert row["Name"] == name


def test_apply_measure_edits_accepts_functions_of_the_old_value():
    row = pd.Series({
        "Name": "(C) Ref. Case GSHP",
        "Energy Performance": "comm_GSHP-heat: 3.2; comm_GSHP-cool: 4.13",
        "Performance Source Notes": "Typical efficiency level in 2023."})
    sheet, cols = sheet_for(["Name", "Energy Performance",
                             "Performance Source Notes"])
    out = pop.apply_measure_edits(
        row, pop.MEASURE_EDITS["(C) Ref. Case GSHP"], sheet, 2, cols, [])
    assert out["Energy Performance"] == \
        "comm_GSHP-heat: 3.2; comm_GSHP-cool: 6.33"
    assert out["Performance Source Notes"].startswith(
        "Typical efficiency level in 2023; cooling COP")
    # applying the edits again (a rerun on the edited workbook) changes
    # nothing
    diff = []
    again = pop.apply_measure_edits(
        out, pop.MEASURE_EDITS["(C) Ref. Case GSHP"], sheet, 2, cols, diff)
    assert diff == []
    assert again["Performance Source Notes"] == \
        out["Performance Source Notes"]


def test_rtu_cooling_edits_use_tier_ieer():
    cases = {
        "(C) Min. Efficiency HP FS (RTU, NG Heat)": (
            "heating: 3.4; cooling: 3.4; ventilation: 0",
            "heating: 3.4; cooling: 4.18; ventilation: 0"),
        "(C) ESTAR HP FS (RTU, NG Heat)": (
            "heating: 3.5; cooling: 3.5; ventilation: 0.4",
            "heating: 3.5; cooling: 4.48; ventilation: 0.4"),
        "(C) Best HP FS (NG Boiler)": (
            "cooling:3.8; heating:3.7; ventilation:0",
            "cooling:5.95; heating:3.7; ventilation:0")}
    sheet, cols = sheet_for(["Name", "Energy Performance",
                             "Performance Source Notes"])
    for name, (old, new) in cases.items():
        row = pd.Series({"Name": name, "Energy Performance": old,
                         "Performance Source Notes": "EIA value."})
        out = pop.apply_measure_edits(
            row, pop.MEASURE_EDITS[name], sheet, 2, cols, [])
        assert out["Energy Performance"] == new
        assert out["Performance Source Notes"].startswith(
            "EIA value; cooling COP is the tier's IEER")
        diff = []
        pop.apply_measure_edits(
            out, pop.MEASURE_EDITS[name], sheet, 2, cols, diff)
        assert diff == []


def test_residential_best_ashp_edits_cite_eia_for_heating():
    names = [n for n in pop.MEASURE_EDITS if n.startswith("(R) Best HP ")]
    assert len(names) == 14
    row = pd.Series({"Name": names[0], "Performance Source Notes":
                     "EIA; BTB high performance value (ASHP)"})
    sheet, cols = sheet_for(["Name", "Performance Source Notes"])
    out = pop.apply_measure_edits(
        row, pop.MEASURE_EDITS[names[0]], sheet, 2, cols, [])
    assert out["Performance Source Notes"].endswith(
        "heating COP is EIA's HSPF of 12.4 divided by 3.412 (see EIA source)")
    diff = []
    pop.apply_measure_edits(
        out, pop.MEASURE_EDITS[names[0]], sheet, 2, cols, diff)
    assert diff == []


def test_append_note():
    assert pop.append_note("EIA", "BTB (ASHP)") == "EIA; BTB (ASHP)"
    assert pop.append_note("EIA; BTB (ASHP)", "BTB (ASHP)") == \
        "EIA; BTB (ASHP)"


def test_refrigeration_edit_covers_all_eight_technologies():
    edit = pop.MEASURE_EDITS["(C) Ref. Case Refrigeration"]
    techs = set(pop.EIA_REFRIGERATION_COST)
    assert techs == set(pop.EIA_REFRIGERATION_LIFETIME)
    assert len(techs) == 8
    assert edit["Measure Type"] == "full service"
    for tech in techs:
        assert f"{tech}: new:" in edit["Installed Cost"]
        assert f"{tech}: existing:" in edit["Installed Cost"]
    # new (retail) is never above existing (installed)
    assert all(new <= existing
               for new, existing in pop.EIA_REFRIGERATION_COST.values())


def test_residential_ashp_cooling_by_tier():
    meas = pd.DataFrame({
        "Name": ["(R) Min. Efficiency ASHP FS (NG Furnace)",
                 "(R) ESTAR HP FS (NG Furnace)",
                 "(R) Best HP FS (NG Furnace)",
                 "(C) Best HP FS (NG Furnace & AC)",
                 "(R) Ref. Case GSHP"],
        "Switched to Technology": ["ASHP", "ASHP", "ASHP", "ASHP", "GSHP"],
        "Energy Performance": [
            "heating: 2.58; cooling: 4.4",
            "cold climates:heating:2.79; cold climates:cooling:4.69",
            "cooling:6.6; heating:3.6",
            "heating: 1; cooling: 9",
            "heating: 3.5; cooling: 5.07"]})
    assert pop.residential_ashp_cooling(meas) == {
        "Min. Efficiency": 4.4, "ESTAR": 4.69, "Best": 6.6}


# ==========================================================================
# build_tech_crosswalk
# ==========================================================================


def test_find_candidates_applies_include_and_exclude_keywords():
    df = pd.DataFrame({
        "tech_id": [1, 2, 3, 4, 4, np.nan],
        "search_text": [
            "air source heat pump | heating",
            "air source heat pump with new circuit",
            "ground source heat pump",
            "furnace gas-fired",
            "furnace gas-fired",
            "air source heat pump"]})
    found = bt.find_candidates(df, ["air source heat pump"], ["new circuit"])
    assert list(found["tech_id"]) == [1]
    # candidates are de-duplicated by technology and need an id
    assert list(bt.find_candidates(df, ["furnace"], [])["tech_id"]) == [4]


def test_build_tier_for_name_matches_populate():
    for name in ("(R) Ref. Case ASHP", "(R) ESTAR HP", "(R) Best Gas WH",
                 "(R) Min. Efficiency ASHP", "(R) Induction Range"):
        expected = pop.tier_for_name(name)
        assert bt.tier_for_name(name) in (expected, None)
    assert bt.tier_for_name("(R) Ref. Case Gas WH") == "Ref. Case"


def test_match_rules_are_well_formed():
    for token, rules in bt.MATCH_RULES.items():
        assert rules, token
        for sector, include, exclude in rules:
            assert sector in ("residential", "commercial"), token
            assert include and all(k == k.lower() for k in include + exclude)
    # refrigeration uses EIA entirely, so has no BTB rules
    assert not any("Commercial" in token and "Refriger" in token
                   or "Reach-In" in token or "Walk-In" in token
                   for token in bt.MATCH_RULES)


def test_cross_sector_tokens_have_a_rule_in_the_other_sector():
    for token in pop.CROSS_SECTOR_TECHS:
        sectors = {rule[0] for rule in bt.MATCH_RULES[token]}
        assert sectors == {"residential"}, token


# ==========================================================================
# the committed tech_crosswalk.csv
# ==========================================================================


@pytest.fixture(scope="module")
def crosswalk():
    return pd.read_csv(BTB_DIR / "tech_crosswalk.csv")


def test_crosswalk_columns_and_values(crosswalk):
    assert list(crosswalk.columns) == bt.CROSSWALK_COLUMNS
    assert not crosswalk.duplicated(
        ["scout_technology", "sector", "tier"]).any()
    assert set(crosswalk["sector"]) <= {"residential", "commercial"}
    assert set(crosswalk["tier"]) <= set(bt.TIER_DEFAULTS)
    assert set(crosswalk["bound"]) <= {"Typical", "High", "Existing"}
    assert not crosswalk["needs_review"].astype(bool).any()
    assert crosswalk["btb_technology_id"].notna().all()


def test_crosswalk_tiers_follow_the_defaults(crosswalk):
    tokens = crosswalk[~crosswalk["scout_technology"].str.startswith("(")]
    for (token, sector), group in tokens.groupby(
            ["scout_technology", "sector"]):
        assert set(group["tier"]) == set(bt.TIER_DEFAULTS), (token, sector)
        for _, row in group.iterrows():
            assert row["bound"] == bt.TIER_DEFAULTS[row["tier"]]["bound"]


def test_measure_level_rows_name_their_own_tier(crosswalk):
    measures = crosswalk[crosswalk["scout_technology"].str.startswith("(")]
    assert len(measures) == len(bt.MEASURE_RULES)
    for _, row in measures.iterrows():
        assert row["tier"] == bt.tier_for_name(row["scout_technology"])
        assert row["scout_technology"] in bt.MEASURE_RULES


def test_overrides_in_the_crosswalk_match_the_build_tables(crosswalk):
    for token, value in bt.COST_AT.items():
        assert set(crosswalk[crosswalk["scout_technology"] == token][
            "cost_at"]) == {value}
    for token, value in bt.KEEP_LIFETIME.items():
        assert set(crosswalk[crosswalk["scout_technology"] == token][
            "keep_lifetime"]) == {value}
    for token, value in bt.LIFETIME_VALUE.items():
        assert set(crosswalk[crosswalk["scout_technology"] == token][
            "lifetime_value"]) == {value}


# ==========================================================================
# end to end on synthetic data
# ==========================================================================


MEAS_COLUMNS = [
    "Name", "Description", "Measure Type", "Baseline Technology",
    "Switched to Technology", "Energy Performance", "Performance Units",
    "Performance Source Notes", "Performance Source Details",
    "Installed Cost", "Cost Units", "Cost Source Notes",
    "Cost Source Details", "Lifetime", "Lifetime Source Notes",
    "Lifetime Source Details"]


def make_btb_files(raw_dir):
    """Minimal BTB residential/commercial CSVs with one heat pump water
    heater (residential ID 169)."""

    raw_dir.mkdir()
    hpwh = {
        "Technology ID": 169, "Display Name": "Water Heater HP Tank",
        "Projection Year": 2023, "Projection Scenario": "Reference",
        "Regression metric 1 - Metric": "Nominal Volume",
        "Regression metric 1 - Unit": "Gallons",
        "Regression metric 1 - Typical": 60.0,
        "Regression metric 2 - Metric": "UEF",
        "Regression metric 2 - Unit": "Unitless",
        "Regression metric 2 - Typical": 3.33,
        "Regression metric 2 - High": 3.73,
        "Regression metric 2 - Coefficient-Mid": 500.0,
        "Installation Multiplier - New Construction": 1.0,
        "Installation Multiplier - Retrofit": 1.0,
        "Typical New Construction Installed Cost ($2023) - Mid": "$2,670",
        "Typical Retrofit Installed Cost ($2023) - Mid": "$3,170",
        "Lifetime (Years)": 15.1}
    pd.DataFrame([hpwh]).to_csv(raw_dir / "btb_residential.csv", index=False)
    commercial = {
        "Technology/Measure ID": 1, "Display Name": "unused",
        "Year": 2023, "Scenario": "Reference"}
    pd.DataFrame([commercial]).to_csv(
        raw_dir / "btb_commercial.csv", index=False)


def make_crosswalk_file(path):
    rows = []
    for tier, bound in (("Ref. Case", "Typical"), ("Best", "High")):
        rows.append({
            "scout_technology": "HPWH", "sector": "residential",
            "tier": tier, "btb_technology_id": 169,
            "btb_display_name": "Water Heater HP Tank",
            "btb_metric_name": "UEF", "projection_scenario": "Reference",
            "projection_year": 2023, "bound": bound, "needs_review": False,
            "notes": "", "cost_at": "", "measure_type": "",
            "keep_lifetime": "", "lifetime_value": ""})
    pd.DataFrame(rows).to_csv(path, index=False)


def make_meas_in_file(path):
    base = {c: None for c in MEAS_COLUMNS}
    best = {**base, "Name": "(R) Best HPWH FS", "Measure Type": "full service",
            "Baseline Technology": "all", "Switched to Technology": "HPWH",
            "Energy Performance": "3.0", "Performance Units": "UEF",
            "Performance Source Notes": "EIA value",
            "Performance Source Details": "EIA; U.S. EIA; 2023; 65; url",
            "Installed Cost": "new: 2000; existing: 2500",
            "Cost Units": "2022$/unit", "Cost Source Notes": "EIA cost",
            "Cost Source Details": "EIA; U.S. EIA; 2023; 65; url",
            "Lifetime": "12", "Lifetime Source Notes": "EIA life",
            "Lifetime Source Details": "EIA; U.S. EIA; 2023; 65; url"}
    breakthrough = {**best, "Name": "(R) Brk. HPWH FS",
                    "Cost Units": "2023$/unit"}
    no_tier = {**best, "Name": "(R) Some HPWH FS"}
    sheet = openpyxl.Workbook()
    ws = sheet.active
    ws.title = "meas_in"
    ws.append(MEAS_COLUMNS)
    for row in (best, breakthrough, no_tier):
        ws.append([row[c] for c in MEAS_COLUMNS])
    sheet.save(path)


@pytest.fixture
def pipeline_output(tmp_path, monkeypatch):
    make_btb_files(tmp_path / "raw")
    make_crosswalk_file(tmp_path / "crosswalk.csv")
    make_meas_in_file(tmp_path / "meas.xlsx")
    monkeypatch.setattr(pop, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(pop, "CROSSWALK_PATH", tmp_path / "crosswalk.csv")
    monkeypatch.setattr(pop, "XLSX_PATH", tmp_path / "meas.xlsx")
    monkeypatch.setattr(pop, "OUT_PATH", tmp_path / "out.xlsx")
    pop.main()
    return openpyxl.load_workbook(tmp_path / "out.xlsx")


def cells(ws, name):
    header = [c.value for c in ws[1]]
    for row in ws.iter_rows(min_row=2):
        if row[0].value == name:
            return dict(zip(header, [c.value for c in row]))
    return None


def test_pipeline_updates_the_best_tier_from_btb(pipeline_output):
    row = cells(pipeline_output["meas_in"], "(R) Best HPWH FS")
    # Best takes BTB's High UEF; cost moves by 500 * (3.73 - 3.33) = 200
    assert float(row["Energy Performance"]) == pytest.approx(3.73)
    assert row["Installed Cost"] == "new: 2870; existing: 3370"
    assert float(row["Lifetime"]) == pytest.approx(15.1)
    # the single-cost 2022$ row is relabeled to BTB's dollar year
    assert row["Cost Units"] == "2023$/unit"


def test_pipeline_cites_btb_for_what_it_changed(pipeline_output):
    row = cells(pipeline_output["meas_in"], "(R) Best HPWH FS")
    for category in ("Performance", "Cost", "Lifetime"):
        assert row[f"{category} Source Details"] == pop.BTB_SOURCE_DETAILS
        assert "BTB" in row[f"{category} Source Notes"]
    assert "high performance" in row["Cost Source Notes"]


def test_pipeline_leaves_untiered_measures_alone(pipeline_output):
    row = cells(pipeline_output["meas_in"], "(R) Some HPWH FS")
    assert row["Energy Performance"] == "3.0"
    assert row["Installed Cost"] == "new: 2000; existing: 2500"
    assert row["Lifetime"] == "12"
    assert row["Cost Source Notes"] == "EIA cost"


def test_pipeline_takes_only_breakthrough_cost_from_best(pipeline_output):
    row = cells(pipeline_output["meas_in"], "(R) Brk. HPWH FS")
    # half of the Best measure's BTB cost of new: 2870; existing: 3370
    assert row["Installed Cost"] == "new: 1435; existing: 1685"
    assert "half the BTB-based installed cost of (R) Best HPWH FS" in \
        row["Cost Source Notes"]
    assert row["Cost Source Details"] == pop.BTB_SOURCE_DETAILS
    # its performance and lifetime are assumptions, not from BTB
    assert row["Energy Performance"] == "3.0"
    assert row["Lifetime"] == "12"
    assert row["Performance Source Notes"] == "EIA value"


def test_pipeline_logs_every_change_in_the_diff_sheet(pipeline_output):
    diff = pd.DataFrame(pipeline_output["BTB Diff"].values)
    diff.columns = diff.iloc[0]
    diff = diff.iloc[1:]
    assert set(diff["Name"]) == {"(R) Best HPWH FS", "(R) Brk. HPWH FS"}
    assert {"Energy Performance", "Installed Cost", "Lifetime", "Cost Units",
            "Cost Source Notes", "Cost Source Details"} <= set(diff["column"])
    costs = diff[diff["column"] == "Installed Cost"].set_index("Name")
    best = costs.loc["(R) Best HPWH FS"]
    assert best["old_value"] == "new: 2000; existing: 2500"
    assert best["new_value"] == "new: 2870; existing: 3370"
    brk = costs.loc["(R) Brk. HPWH FS"]
    assert brk["old_value"] == "new: 2000; existing: 2500"
    assert brk["new_value"] == "new: 1435; existing: 1685"


# ==========================================================================
# populate_meas_in_from_btb: oil equipment removal, citations, breakthroughs
# ==========================================================================


@pytest.mark.parametrize("name, notes, cost", [
    # residential Other Fossil full fuel switches, whatever the notes say
    ("(R) Best HP FS (Other Fossil Boiler)", "BTB cost", 1744),
    ("(R) Ref. Case Elec. Boiler FS (Other Fossil Boiler)", "BTB cost", 1744),
    # residential rows whose notes mention it, named FS or not
    ("(R) ESTAR GSHP (Other Fossil Furnace)", "plus tank removal", 1744),
    # dual-fuel rows keep the furnace; other fuels are in BTB's retrofit cost
    ("(R) Best HP Pt. FS (Other Fossil Furnace)", "BTB cost", None),
    ("(R) Best HP FS (NG Furnace)", "BTB cost", None),
    ("(R) Ref. Case Other Fossil Furnace & AC", "BTB cost", None),
    # commercial full fuel switches costed from residential systems, every
    # tier, whatever the notes say about tanks
    ("(C) Min. Efficiency HP FS (Other Fossil Furnace)",
     "BTB installed cost of the residential system", 1744),
    ("(C) Best HP FS (Other Fossil Furnace & AC)",
     "BTB installed cost of the residential system", 1744),
    # their dual-fuel and gas counterparts have no oil equipment to remove
    ("(C) ESTAR HP Pt. FS (Other Fossil Furnace)",
     "BTB installed cost of the residential system", None),
    ("(C) Best HP FS (NG Furnace & AC)",
     "BTB installed cost of the residential system", None),
    # other commercial rows, not costed from residential systems
    ("(C) ESTAR HP FS (Other Fossil Furnace)", "plus tank removal", 1030),
    ("(C) Best HP FS (RTU, Other Fossil Heat)", "BTB cost", None),
    (None, "plus tank removal", 1030),
    (None, np.nan, None),
])
def test_removal_cost(name, notes, cost):
    removal = pop.removal_cost(name, notes)
    assert (removal[0] if removal else None) == cost


def test_res_oil_demolition_cost_is_eia_value_in_2023_dollars():
    cpi = pd.read_csv(BTB_DIR.parent / "convert_data" / "cpi.csv")
    means = cpi.groupby(cpi["DATE"].str[:4])["VALUE"].mean()
    assert pop.RES_OIL_DEMOLITION_COST == round(
        1675 * means["2023"] / means["2022"])


def test_eia_fuel_switching_source_is_in_the_form_the_generator_reads():
    parsed = parse_source_details(pop.EIA_FUEL_SWITCHING_SOURCE)
    assert parsed["year"] == 2026
    assert parsed["author"] == "U.S. Energy Information Administration"


@pytest.mark.parametrize("details, notes, expected", [
    ("Buildings Annual Technology Baseline. NREL, forthcoming", "any", True),
    ("", "Buildings Technology Baseline using Typical performance", True),
    (np.nan, "Buildings Annual Technology Baseline", True),
    ("", "EIA cost", False),
    (pop.BTB_SOURCE_DETAILS, "BTB cost", False),
    ("EIA; U.S. EIA; 2023; 65; url", "Buildings Technology Baseline", False),
])
def test_cites_prerelease_btb(details, notes, expected):
    row = {"Cost Source Details": details, "Cost Source Notes": notes}
    assert pop.cites_prerelease_btb(row, "Cost") is expected


def test_cost_for_key_returns_both_halves():
    cell = "gas: new: 10; gas: existing: 20; AC: new: 30; AC: existing: 40"
    assert pop.cost_for_key(cell, "AC") == "new: 30; existing: 40"
    # a key whose cost is not nested by new/existing
    assert pop.cost_for_key("gas: 10; AC: 30", "AC") == "30"


def breakthrough_sheet(rows):
    """A worksheet of (Name, cost, units, notes, details) rows, and its
    column index and {Name: row}."""

    sheet, col_index = sheet_for([
        "Name", "Installed Cost", "Cost Units", "Cost Source Notes",
        "Cost Source Details"])
    for row in rows:
        sheet.append(row)
    return sheet, col_index, {row[0]: i for i, row in enumerate(rows, start=1)}


def test_derive_breakthrough_costs_does_not_halve_oil_removal():
    best, brk = "(R) Best HP FS (Other Fossil Boiler)", \
        "(R) Brk. HP FS (Other Fossil Boiler)"
    sheet, col_index, rows = breakthrough_sheet([
        (best, "new: 19943; existing: 21879", "2023$/unit",
         "BTB cost; existing includes $1744 with tank removal",
         pop.BTB_SOURCE_DETAILS),
        (brk, "new: 1; existing: 2", "2023$/unit", "half the cost", "old")])
    diff = []
    pop.derive_breakthrough_costs(sheet, col_index, rows, diff)
    assert sheet.cell(row=2, column=2).value == \
        "new: 9972; existing: 11812"
    assert sheet.cell(row=2, column=5).value == (
        pop.BTB_SOURCE_DETAILS + "\n" + pop.EIA_FUEL_SWITCHING_SOURCE)
    assert {d["column"] for d in diff} == {
        "Installed Cost", "Cost Source Notes", "Cost Source Details"}


def test_derive_breakthrough_costs_does_not_halve_per_capacity_oil_removal():
    best, brk = "(C) Best HP FS (Other Fossil Furnace & AC)", \
        "(C) Brk. HP FS (Other Fossil Furnace & AC)"
    units = "2023$/kBtu/h heating"
    sheet, col_index, rows = breakthrough_sheet([
        (best, "new: 553.97; existing: 607.75", units,
         "residential system; existing includes $1744 with tank removal",
         pop.BTB_SOURCE_DETAILS),
        (brk, "new: 1; existing: 2", units, "half the cost", "old")])
    pop.derive_breakthrough_costs(sheet, col_index, rows, [])
    # half of the 559.31 heat pump, plus all of the 1744 / 36 = 48.44 removal
    assert sheet.cell(row=2, column=2).value == \
        "new: 276.99; existing: 328.1"
    assert sheet.cell(row=2, column=5).value == (
        pop.BTB_SOURCE_DETAILS + "\n" + pop.EIA_FUEL_SWITCHING_SOURCE)


def test_derive_commercial_induction_costs_scales_btb_by_eia_premium():
    fs, ts, basis = "(C) Induction Range FS", "(C) Induction Range TS", \
        pop.COMMERCIAL_INDUCTION_BASIS
    eia = "EIA report; EIA; 2023; 168; https://www.eia.gov"
    old = ("new:4353; existing:4423", "2022$/kBtu/h cooking", "EIA High", eia)
    sheet, col_index, rows = breakthrough_sheet([
        (basis, "new: 4627.69; existing: 4627.69", "2023$/kBtu/h cooking",
         "BTB", pop.BTB_SOURCE_DETAILS),
        (fs, *old), (ts, *old)])
    diff = []
    pop.derive_commercial_induction_costs(sheet, col_index, rows, diff)
    for row in (rows[fs], rows[ts]):
        assert sheet.cell(row=row, column=2).value == \
            "new: 4664.12; existing: 4664.6"
        assert sheet.cell(row=row, column=3).value == "2023$/kBtu/h cooking"
        assert sheet.cell(row=row, column=5).value == (
            pop.BTB_SOURCE_DETAILS + "\n" + eia)
    assert {d["Name"] for d in diff} == {fs, ts}


def test_derive_commercial_induction_costs_needs_a_single_basis_cost():
    fs, basis = "(C) Induction Range FS", pop.COMMERCIAL_INDUCTION_BASIS
    sheet, col_index, rows = breakthrough_sheet([
        (basis, "0", "2023$/kBtu/h cooking", "BTB", pop.BTB_SOURCE_DETAILS),
        (fs, "new:4353; existing:4423", "2022$/kBtu/h cooking", "EIA", "EIA")])
    diff = []
    pop.derive_commercial_induction_costs(sheet, col_index, rows, diff)
    assert sheet.cell(row=rows[fs], column=2).value == "new:4353; existing:4423"
    assert [d["new_value"] for d in diff] == ["(skipped)"]


def test_derive_breakthrough_costs_per_capacity_keeps_cents():
    best, brk = "(C) Best HP FS (NG Furnace & AC)", \
        "(C) Brk. HP FS (NG Furnace & AC)"
    units = "2023$/kBtu/h heating"
    sheet, col_index, rows = breakthrough_sheet([
        (best, "new: 553.97; existing: 559.31", units, "BTB cost",
         pop.BTB_SOURCE_DETAILS),
        (brk, "new: 1; existing: 2", units, "half the cost", "old")])
    pop.derive_breakthrough_costs(sheet, col_index, rows, [])
    assert sheet.cell(row=2, column=2).value == \
        "new: 276.99; existing: 279.66"


def test_derive_breakthrough_costs_uses_the_basis_for_lfl():
    assert pop.BREAKTHROUGH_BASIS["(R) Brk. HP LFL"] == \
        "(R) Best HP TS (Resist.)"
    sheet, col_index, rows = breakthrough_sheet([
        ("(R) Best HP TS (Resist.)", "new: 100; existing: 200", "2023$/unit",
         "BTB cost", pop.BTB_SOURCE_DETAILS),
        ("(R) Brk. HP LFL", "new: 1; existing: 2", "2023$/unit", "half", "")])
    pop.derive_breakthrough_costs(sheet, col_index, rows, [])
    assert sheet.cell(row=2, column=2).value == "new: 50; existing: 100"


@pytest.mark.parametrize("best_row, reason", [
    # no Best counterpart
    (("(R) Best Other", "new: 100; existing: 200", "2023$/unit", "BTB",
      pop.BTB_SOURCE_DETAILS), "no Best counterpart"),
    # the Best cost does not come from BTB
    (("(R) Best HPWH FS", "new: 100; existing: 200", "2023$/unit", "EIA",
      "EIA; U.S. EIA; 2023; 65; url"), "not from BTB"),
    (("(R) Best HPWH FS", "new: 100; existing: 200", "2023$/unit", "old",
      "Buildings Annual Technology Baseline. NREL, forthcoming"),
     "not from BTB"),
    # a different dollar year
    (("(R) Best HPWH FS", "new: 100; existing: 200", "2022$/unit", "BTB",
      pop.BTB_SOURCE_DETAILS), "Cost Units differ"),
    # a cost cell by technology
    (("(R) Best HPWH FS", "a: new: 100; a: existing: 200", "2023$/unit",
      "BTB", pop.BTB_SOURCE_DETAILS), "single new/existing pair"),
])
def test_derive_breakthrough_costs_skips_and_logs(best_row, reason):
    old = "new: 1; existing: 2"
    sheet, col_index, rows = breakthrough_sheet([
        best_row, ("(R) Brk. HPWH FS", old, "2023$/unit", "half", "old")])
    diff = []
    pop.derive_breakthrough_costs(sheet, col_index, rows, diff)
    assert sheet.cell(row=2, column=2).value == old
    assert len(diff) == 1
    assert diff[0]["new_value"] == "(skipped)"
    assert reason in diff[0]["notes"]


def test_add_source_details_adds_a_citation_once():
    sheet, col_index = sheet_for(["Cost Source Details"])
    sheet.cell(row=1, column=1).value = pop.BTB_SOURCE_DETAILS
    diff = []
    for _ in range(2):
        pop.add_source_details(sheet, 1, col_index, "m", "new source", diff)
    assert sheet.cell(row=1, column=1).value == (
        pop.BTB_SOURCE_DETAILS + "\nnew source")
    assert len(diff) == 1
