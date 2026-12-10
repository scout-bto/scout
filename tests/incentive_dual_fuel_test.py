#!/usr/bin/env python3

"""Tests for extending incentives that prohibit fuel backup to dual-fuel measures.

The user option incentive_dual_fuel_extension ('none', 'fallback', or 'all') sets whether dual-fuel
measures (fuel switching that retains the original fuel as backup) are eligible for incentives that
are only available to full electrification (backup prohibited).
"""

from pathlib import Path
import pytest
import yaml
import jsonschema
from scout.ecm_prep import (
    backup_flags_for_switching, drop_no_backup_tiers_with_dual_alternative)
from scout.ecm_prep_args import ecm_args

TEST_ECMS = Path(__file__).parent / "test_files" / "ecm_definitions"
BATCH = Path(__file__).parent.parent / "batch" / "bss-v2"


def row(pid, backup, frac=1, rebate=1000, start=2030, end=2040, mod="replace"):
    """Exploded incentives row (21 fields): backup flag is the 8th, program id the 11th."""
    return ["MA", "single family home", "existing", "heating", "ASHP", "electricity",
            "natural gas", backup, mod, "non-federal", pid, False, 0, 3.0, "COP", False, rebate,
            "$/unit", start, end, frac]


def test_backup_flags_by_measure_type_and_extension():
    # Full electrification measures are unaffected by the option
    for ext in ["none", "fallback", "all"]:
        assert backup_flags_for_switching(False, ext) == ["no", "yes"]
    # Dual-fuel measures get only 'yes' and 'required' rows, unless the option extends 'no' rows
    assert backup_flags_for_switching(True, "none") == ["yes", "required"]
    assert backup_flags_for_switching(True) == ["yes", "required"]
    assert set(backup_flags_for_switching(True, "fallback")) == {"yes", "required", "no"}
    assert set(backup_flags_for_switching(True, "all")) == {"yes", "required", "no"}


def test_fallback_keeps_own_dual_fuel_tier_and_extends_programs_without_one():
    full_a = row("prog_a", "no", rebate=7950)
    dual_a = row("prog_a", "yes", rebate=3375)
    req_a = row("prog_a", "required", rebate=2000)
    only_b = row("prog_b", "no", rebate=5000)
    # Same program with a dual-fuel tier for a different customer group (fraction) is distinct
    full_c = row("prog_c", "no", frac=1, rebate=900)
    dual_c = row("prog_c", "yes", frac=0.3, rebate=400)
    rows = [full_a, dual_a, req_a, only_b, full_c, dual_c]
    out = drop_no_backup_tiers_with_dual_alternative(rows)
    # Program A's own tiers are kept and its full electrification row is dropped; program B has
    # no dual-fuel tier so its row is kept; program C's rows are kept as the groups differ
    assert out == [dual_a, req_a, only_b, full_c, dual_c]
    # Rows that are already dual-fuel eligible, or empty input, are unchanged
    assert drop_no_backup_tiers_with_dual_alternative([dual_a, req_a]) == [dual_a, req_a]
    assert drop_no_backup_tiers_with_dual_alternative([]) == []


def test_fallback_is_assessed_among_rows_active_in_a_given_year():
    # A program's dual-fuel tier in the reference years (through 2031) does not block extension of
    # its full electrification rows in later years: the function sees only year-active rows
    dual_ref = row("prog_a", "yes", start=2026, end=2031, rebate=3375)
    full_ext = row("prog_a", "no", start=2032, end=2050, rebate=7050)
    active = {yr: [r for r in [dual_ref, full_ext] if r[-3] <= yr <= r[-2]]
              for yr in (2030, 2040)}
    assert drop_no_backup_tiers_with_dual_alternative(active[2030]) == [dual_ref]
    assert drop_no_backup_tiers_with_dual_alternative(active[2040]) == [full_ext]


def test_option_parsing_default_and_validation():
    base = ["--ecm_directory", str(TEST_ECMS)]
    assert ecm_args(base).incentive_dual_fuel_extension == "none"
    for val in ["none", "fallback", "all"]:
        assert ecm_args(base + ["--incentive_dual_fuel_extension", val]
                        ).incentive_dual_fuel_extension == val
    with pytest.raises((SystemExit, ValueError, jsonschema.ValidationError)):
        ecm_args(base + ["--incentive_dual_fuel_extension", "bogus"])


def test_batch_scenarios_set_the_option_only_for_dual_fuel():
    def opt(name):
        cfg = yaml.safe_load((BATCH / name).read_text())
        return cfg["ecm_prep"]["incentives"].get("incentive_dual_fuel_extension", "none")
    assert opt("agg_elec_dual.yml") == "fallback"
    for other in ["agg_elec.yml", "agg.yml", "ref.yml", "fossil.yml", "agg_neutral.yml"]:
        assert opt(other) == "none"
