#!/usr/bin/env python3

"""Tests of envelope cost additions to HVAC/envelope package data ('add_env_costs_to_pkg').

The full incremental envelope cost (efficient less baseline) per unit of envelope stock is added to
each unit of HVAC equipment in a package: per home for residential, and per unit of service demand
(after converting from per ft^2 floor) for commercial. Aggregate package stock costs equal the unit
cost multiplied by the HVAC equipment stock.
"""

import copy
import types
import pytest
from scout.ecm_prep import MeasurePackage

YEARS = ["2009", "2010"]
ADOPT = "Technical potential"
MAP = "Max adoption potential"
RES_KEY = "['CA', 'single family home', 'existing', 'natural gas', 'heating']"
RES_KEY_LIST = ("primary", "CA", "single family home", "natural gas", "heating", "supply",
                "furnace (NG)", "existing")
COM_KEY = "['CA', 'assembly', 'existing', 'natural gas', 'heating']"
COM_KEY_LIST = ("primary", "CA", "assembly", "natural gas", "heating", "supply",
                "gas_furnace", "existing")
CM_KEY = "sample contributing mseg"


def yrs(v09, v10=None):
    """Make a dict of values by year."""
    return {"2009": v09, "2010": v09 if v10 is None else v10}


def env_measure(stk, cost_eff, cost_base, comp_stk=None, comp_cost_eff=None, comp_cost_base=None,
                stk_all=None):
    """Envelope measure data for one contributing mseg (stock and stock costs, by year).

    Args:
        stk (dict): Total measure-captured envelope stock.
        cost_eff (dict): Total efficient stock cost of the captured stock.
        cost_base (dict): Total baseline stock cost of the captured stock.
        comp_stk, comp_cost_eff, comp_cost_base (dict): Competed counterparts (default to total).
        stk_all (dict): Total baseline stock of all envelope stock in the segment (default to the
            captured stock; for max adoption cases, this is much larger than the captured stock).

    Returns:
        Stock and stock cost data in the structure used for package envelope overlaps.
    """
    comp_stk = stk if comp_stk is None else comp_stk
    stk_all = stk if stk_all is None else stk_all
    stock = {"total": {"measure": copy.deepcopy(stk), "all": copy.deepcopy(stk_all)},
             "competed": {"measure": copy.deepcopy(comp_stk), "all": copy.deepcopy(comp_stk)}}
    cost = {"total": {"efficient": copy.deepcopy(cost_eff), "baseline": copy.deepcopy(cost_base)},
            "competed": {
                "efficient": copy.deepcopy(cost_eff if comp_cost_eff is None else comp_cost_eff),
                "baseline": copy.deepcopy(cost_base if comp_cost_base is None else comp_cost_base)}}
    return stock, cost


def make_package(env_meas, key, convert_factor=None, cap_fact=None, adopt=ADOPT,
                 env_meas_tp=None, hvac_per_sqft=None):
    """Set up a package with the given overlapping envelope measures.

    Args:
        env_meas (list): Envelope measure data (see 'env_measure'), one per envelope measure; a
            measure with multiple components (e.g., wall and infiltration) is a list of the data
            for each component.
        key (str): Matching heating/cooling segment key for the envelope overlaps.
        convert_factor (float): Commercial factor to convert from ft^2 floor to kBtu/h of
            heating service (None for residential).
        cap_fact (float): Commercial capacity factor.
        hvac_per_sqft (float): Data-derived commercial HVAC stock per ft^2 floor (None to
            exercise the typical-intensity fallback).
        adopt (str): Adoption scenario the envelope overlap data apply to.
        env_meas_tp (list): Envelope measure data in the technical potential case, in the same
            structure as 'env_meas' (defaults to 'env_meas'); the reference for the percent of
            potential envelope adoption reached in other adoption scenarios.
    """
    def overlaps(meas):
        comps = [x if isinstance(x, list) else [x] for x in meas]
        return {"stock": [[c[0] for c in x] for x in comps],
                "stock costs": [[c[1] for c in x] for x in comps]}
    pkg = object.__new__(MeasurePackage)
    pkg.handyvars = types.SimpleNamespace(
        aeo_years=YEARS, cap_facts={"data": {"assembly": {"heating": cap_fact}}},
        com_hvac_stk_per_sqft={} if hvac_per_sqft is None else {
            "CA": {"assembly": {"heating": yrs(hvac_per_sqft)}}})
    pkg.pkg_env_cost_convert_data = {"cost unit conversions": {"heating and cooling": {"supply": {
        "heating equipment": {"conversion factor": {"value": convert_factor}}}}}}
    pkg.htcl_overlaps = {adopt: {"data": {key: overlaps(env_meas)}}}
    if adopt != ADOPT:
        pkg.htcl_overlaps[ADOPT] = {"data": {key: overlaps(
            env_meas if env_meas_tp is None else env_meas_tp)}}
    return pkg


def hvac_data(stk, comp_stk, cost_eff, comp_cost_eff):
    """HVAC equipment package segment data to add envelope costs to."""
    return {"stock": {"total": {"measure": copy.deepcopy(stk)},
                      "competed": {"measure": copy.deepcopy(comp_stk)}},
            "cost": {"stock": {"total": {"efficient": copy.deepcopy(cost_eff)},
                               "competed": {"efficient": copy.deepcopy(comp_cost_eff)}}}}


def add_costs(pkg, hvac, key, key_list, adopt=ADOPT):
    """Add envelope costs to HVAC segment data (modifies and returns the data)."""
    return pkg.add_env_costs_to_pkg(hvac, adopt, key, key_list, CM_KEY)


def test_residential_full_increment_per_unit_and_aggregate():
    """Each HVAC unit gets the full per home increment regardless of relative stock sizes."""
    # Envelope: 40 homes, costing $300/home efficient vs. $200/home baseline ($100/home increment)
    env = env_measure(yrs(40.0), yrs(12000.0), yrs(8000.0))
    pkg = make_package([env], RES_KEY)

    # Case 1: 100 HVAC units (more than the 40 envelope homes; previously scaled by 0.4).
    # Total and competed stock costs: HVAC equipment only.
    hvac = hvac_data(yrs(100.0), yrs(100.0), yrs(50000.0), yrs(50000.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST)
    # Aggregate cost = HVAC cost + $100/unit * 100 units
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(60000.0))
    assert out["cost"]["stock"]["competed"]["efficient"] == pytest.approx(yrs(60000.0))
    # Per unit cost increase is the full per home increment
    for var in ["total", "competed"]:
        for yr in YEARS:
            assert (out["cost"]["stock"][var]["efficient"][yr] - 50000.0) / 100.0 == \
                pytest.approx(100.0)

    # Case 2: 10 HVAC units (fewer than envelope homes); same per unit cost, aggregate scales
    hvac = hvac_data(yrs(10.0), yrs(10.0), yrs(5000.0), yrs(5000.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(6000.0))
    assert out["cost"]["stock"]["competed"]["efficient"] == pytest.approx(yrs(6000.0))

    # Case 3: HVAC stock that varies by year and differs between total and competed stock;
    # aggregate cost tracks the units in each year/basis
    hvac = hvac_data(yrs(100.0, 200.0), yrs(20.0, 50.0), yrs(0.0), yrs(0.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(10000.0, 20000.0))
    assert out["cost"]["stock"]["competed"]["efficient"] == pytest.approx(yrs(2000.0, 5000.0))


def test_residential_normalizes_by_measure_captured_stock():
    """Baseline and efficient costs are normalized by the same measure-captured stock.

    Notes:
        In max adoption cases the measure captures a small part of all stock in the segment, and
        the baseline stock cost reflects only the captured stock. Normalizing baseline costs by
        all stock would understate the baseline unit cost and overstate the increment.
    """
    # 40 captured homes ($300/home efficient, $200/home baseline) among 4000 homes in the segment
    env = env_measure(yrs(40.0), yrs(12000.0), yrs(8000.0), stk_all=yrs(4000.0))
    pkg = make_package([env], RES_KEY)
    hvac = hvac_data(yrs(100.0), yrs(100.0), yrs(0.0), yrs(0.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST)
    # Increment of $100/home (not $300 - $2 = $298/home)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(10000.0))


def test_residential_total_and_competed_increments_differ():
    """Total and competed increments are calculated from their own stock and costs."""
    env = env_measure(
        yrs(40.0), yrs(12000.0), yrs(8000.0),
        comp_stk=yrs(10.0), comp_cost_eff=yrs(4000.0), comp_cost_base=yrs(2500.0))
    pkg = make_package([env], RES_KEY)
    hvac = hvac_data(yrs(100.0), yrs(100.0), yrs(0.0), yrs(0.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST)
    # Total increment $100/home; competed increment $150/home
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(10000.0))
    assert out["cost"]["stock"]["competed"]["efficient"] == pytest.approx(yrs(15000.0))


def test_residential_multiple_envelope_measures_and_edge_cases():
    """Increments add across envelope measures; negative increments and no stock add nothing."""
    # Measure 1: $100/home increment; measure 2: $50/home; measure 3: efficient cheaper than
    # baseline (increment floored at zero); measure 4: no stock in 2009, $20/home in 2010
    env1 = env_measure(yrs(40.0), yrs(12000.0), yrs(8000.0))
    env2 = env_measure(yrs(10.0), yrs(3000.0), yrs(2500.0))
    env3 = env_measure(yrs(30.0), yrs(3000.0), yrs(6000.0))
    env4 = env_measure(yrs(0.0, 20.0), yrs(0.0, 6000.0), yrs(0.0, 5600.0))
    pkg = make_package([env1, env2, env3, env4], RES_KEY)
    hvac = hvac_data(yrs(100.0), yrs(100.0), yrs(1000.0), yrs(1000.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(
        {"2009": 1000.0 + 150.0 * 100.0, "2010": 1000.0 + 170.0 * 100.0})


def test_commercial_full_increment_per_unit_and_aggregate():
    """Commercial per ft^2 floor increments are converted to HVAC service demand units."""
    # Conversion from ft^2 floor to units of HVAC service demand:
    # (kBtu/h per ft^2) * (1 / 1e9) * 8760 h * capacity factor
    factor, cap_fact = 1e5, 0.5
    convert = factor * (1 / 1e9) * 8760 * cap_fact
    # Envelope: 1000 ft^2 floor costing $3/ft^2 efficient vs. $2/ft^2 baseline ($1/ft^2 increment)
    env = env_measure(yrs(1000.0), yrs(3000.0), yrs(2000.0))
    pkg = make_package([env], COM_KEY, convert_factor=factor, cap_fact=cap_fact)
    # HVAC stock in units of service demand; (more than the converted envelope stock of 438)
    hvac = hvac_data(yrs(1000.0), yrs(1000.0), yrs(5000.0), yrs(5000.0))
    out = add_costs(pkg, hvac, COM_KEY, COM_KEY_LIST)
    # Increment per unit of HVAC stock is the full per ft^2 increment, converted to HVAC units;
    # the baseline cost is converted with the same factor (not subtracted unconverted)
    unit_inc = 1.0 / convert
    assert unit_inc == pytest.approx(2.2831, rel=1e-4)
    for var in ["total", "competed"]:
        for yr in YEARS:
            assert (out["cost"]["stock"][var]["efficient"][yr] - 5000.0) / 1000.0 == \
                pytest.approx(unit_inc)
        # Aggregate = HVAC cost + unit increment * HVAC stock
        assert out["cost"]["stock"][var]["efficient"] == pytest.approx(
            yrs(5000.0 + unit_inc * 1000.0))

    # Fewer HVAC units than converted envelope stock: same unit increment, smaller aggregate
    hvac = hvac_data(yrs(100.0), yrs(50.0), yrs(0.0), yrs(0.0))
    out = add_costs(pkg, hvac, COM_KEY, COM_KEY_LIST)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(unit_inc * 100.0))
    assert out["cost"]["stock"]["competed"]["efficient"] == pytest.approx(yrs(unit_inc * 50.0))


def test_commercial_baseline_normalized_and_multiple_measures():
    """Commercial baseline costs use measure-captured stock and the same unit conversion."""
    factor, cap_fact = 1e5, 0.5
    convert = factor * (1 / 1e9) * 8760 * cap_fact
    # Measure 1: captured 1000 ft^2 of 100000 ft^2 total; $1/ft^2 increment.
    # Measure 2: 500 ft^2, $0.50/ft^2 increment
    env1 = env_measure(yrs(1000.0), yrs(3000.0), yrs(2000.0), stk_all=yrs(100000.0))
    env2 = env_measure(yrs(500.0), yrs(1500.0), yrs(1250.0))
    pkg = make_package([env1, env2], COM_KEY, convert_factor=factor, cap_fact=cap_fact)
    hvac = hvac_data(yrs(200.0), yrs(200.0), yrs(0.0), yrs(0.0))
    out = add_costs(pkg, hvac, COM_KEY, COM_KEY_LIST)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(
        yrs(((1.0 + 0.5) / convert) * 200.0))


def test_multiple_components_increments_are_summed():
    """Incremental costs of an envelope measure's components add (they are not averaged)."""
    # Wall: same cost as baseline ($0 increment); infiltration: $25/home increment, both
    # installed in the same 100 homes (e.g., wall insulation plus air sealing)
    wall = env_measure(yrs(100.0), yrs(600000.0), yrs(600000.0))
    infiltration = env_measure(yrs(100.0), yrs(250000.0), yrs(0.0))
    pkg = make_package([[wall, infiltration]], RES_KEY)
    hvac = hvac_data(yrs(200.0), yrs(200.0), yrs(0.0), yrs(0.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST)
    # Increment is $2500/home (not the $1250 average of the components)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(2500.0 * 200))
    assert out["cost"]["stock"]["competed"]["efficient"] == pytest.approx(yrs(2500.0 * 200))


def test_max_adoption_scaled_by_percent_of_potential_envelope_adoption():
    """Aggregate envelope costs scale with the percent of potential envelope adoption reached.

    Notes:
        Outside technical potential cases, a fraction of HVAC units come with the envelope
        measure (the rest are HVAC-only). The fraction is the envelope's captured stock relative
        to its technical potential stock, cumulative for total costs and by year for competed
        costs. The incremental cost per envelope home is unchanged.
    """
    # Technical potential: 100 envelope homes; max adoption: 40 captured in total (10 competed)
    # and, at a $100/home increment, costs scale accordingly
    env_tp = env_measure(yrs(100.0), yrs(30000.0), yrs(20000.0))
    env_map = env_measure(
        yrs(40.0), yrs(12000.0), yrs(8000.0),
        comp_stk=yrs(10.0), comp_cost_eff=yrs(3000.0), comp_cost_base=yrs(2000.0))
    pkg = make_package([env_map], RES_KEY, adopt=MAP, env_meas_tp=[env_tp])
    # 100 total and 50 competed HVAC units
    hvac = hvac_data(yrs(100.0), yrs(50.0), yrs(50000.0), yrs(20000.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST, adopt=MAP)
    # 40% cumulative and 10% competed penetration: costs for 40 and 5 envelope homes' worth of
    # HVAC units (60 and 45 units are HVAC-only)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(
        yrs(50000.0 + 100.0 * 100 * 0.4))
    assert out["cost"]["stock"]["competed"]["efficient"] == pytest.approx(
        yrs(20000.0 + 100.0 * 50 * 0.1))
    # The same envelope data in the technical potential case are assigned to every HVAC unit
    pkg_tp = make_package([env_tp], RES_KEY)
    out_tp = add_costs(pkg_tp, hvac_data(yrs(100.0), yrs(50.0), yrs(50000.0), yrs(20000.0)),
                       RES_KEY, RES_KEY_LIST)
    assert out_tp["cost"]["stock"]["total"]["efficient"] == pytest.approx(
        yrs(50000.0 + 100.0 * 100))
    assert out_tp["cost"]["stock"]["competed"]["efficient"] == pytest.approx(
        yrs(20000.0 + 100.0 * 50))


def test_max_adoption_independent_of_hvac_to_envelope_stock_counts():
    """The penetration compares envelope stock to its own potential, not to HVAC stock."""
    env_tp = env_measure(yrs(100.0), yrs(30000.0), yrs(20000.0))
    env_map = env_measure(yrs(40.0), yrs(12000.0), yrs(8000.0))
    # HVAC stock is 10x and 0.1x the envelope stock: penetration is 40% in both cases
    for hvac_units in [1000.0, 10.0]:
        pkg = make_package([env_map], RES_KEY, adopt=MAP, env_meas_tp=[env_tp])
        hvac = hvac_data(yrs(hvac_units), yrs(hvac_units), yrs(0.0), yrs(0.0))
        out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST, adopt=MAP)
        assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(
            yrs(100.0 * hvac_units * 0.4))


def test_max_adoption_penetration_by_component_year_and_edge_cases():
    """Each component is scaled by its own penetration; zero potential stock adds nothing."""
    # Two components (wall: $100/home increment, infiltration: $50/home) whose adoption differs:
    # wall reaches 40% of potential and infiltration 80% in 2009, wall 100% in 2010 (capped)
    wall_tp = env_measure(yrs(100.0), yrs(30000.0), yrs(20000.0))
    infil_tp = env_measure(yrs(100.0), yrs(15000.0), yrs(10000.0))
    wall_map = env_measure(yrs(40.0, 150.0), yrs(12000.0, 45000.0), yrs(8000.0, 30000.0))
    infil_map = env_measure(yrs(80.0, 0.0), yrs(12000.0, 0.0), yrs(8000.0, 0.0))
    pkg = make_package([[wall_map, infil_map]], RES_KEY, adopt=MAP,
                       env_meas_tp=[[wall_tp, infil_tp]])
    hvac = hvac_data(yrs(100.0), yrs(100.0), yrs(0.0), yrs(0.0))
    out = add_costs(pkg, hvac, RES_KEY, RES_KEY_LIST, adopt=MAP)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(
        {"2009": 100.0 * 0.4 * 100 + 50.0 * 0.8 * 100, "2010": 100.0 * 1.0 * 100 + 0.0})
    # No technical potential stock (e.g., component not yet available): no envelope cost
    env_tp0 = env_measure(yrs(0.0), yrs(0.0), yrs(0.0))
    pkg = make_package([wall_map], RES_KEY, adopt=MAP, env_meas_tp=[env_tp0])
    out = add_costs(pkg, hvac_data(yrs(100.0), yrs(100.0), yrs(0.0), yrs(0.0)),
                    RES_KEY, RES_KEY_LIST, adopt=MAP)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(0.0))


def test_commercial_multiple_components_and_max_adoption():
    """Commercial: components are summed and penetration uses floor area stock directly."""
    factor, cap_fact = 1e5, 0.5
    convert = factor * (1 / 1e9) * 8760 * cap_fact
    # Two components, each on 1000 ft^2 at technical potential: $1/ft^2 and $0.50/ft^2 increments;
    # at max adoption 250 ft^2 (25%) has been reached
    comp1_tp = env_measure(yrs(1000.0), yrs(3000.0), yrs(2000.0))
    comp2_tp = env_measure(yrs(1000.0), yrs(1500.0), yrs(1000.0))
    comp1_map = env_measure(yrs(250.0), yrs(750.0), yrs(500.0))
    comp2_map = env_measure(yrs(250.0), yrs(375.0), yrs(250.0))
    hvac = hvac_data(yrs(100.0), yrs(100.0), yrs(0.0), yrs(0.0))
    # Technical potential: unit increment is the sum of components converted to HVAC units
    pkg = make_package([[comp1_tp, comp2_tp]], COM_KEY, convert_factor=factor, cap_fact=cap_fact)
    out = add_costs(pkg, hvac_data(yrs(100.0), yrs(100.0), yrs(0.0), yrs(0.0)),
                    COM_KEY, COM_KEY_LIST)
    unit_inc = (1.0 + 0.5) / convert
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(unit_inc * 100.0))
    # Max adoption: 25% of potential for both components, regardless of HVAC unit counts
    pkg = make_package([[comp1_map, comp2_map]], COM_KEY, convert_factor=factor,
                       cap_fact=cap_fact, adopt=MAP, env_meas_tp=[[comp1_tp, comp2_tp]])
    out = add_costs(pkg, hvac, COM_KEY, COM_KEY_LIST, adopt=MAP)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(
        yrs(unit_inc * 100.0 * 0.25))


def test_commercial_data_derived_conversion():
    """Data-derived HVAC stock per ft^2 floor overrides typical intensity, with year fallback."""
    factor, cap_fact = 1e5, 0.5
    typical = factor * (1 / 1e9) * 8760 * cap_fact
    env = env_measure(yrs(1000.0), yrs(3000.0), yrs(2000.0))
    hvac = hvac_data(yrs(1000.0), yrs(1000.0), yrs(5000.0), yrs(5000.0))
    # Data-derived factor of 0.25 HVAC units per ft^2: increment per HVAC unit is $1/0.25
    pkg = make_package([env], COM_KEY, convert_factor=factor, cap_fact=cap_fact,
                       hvac_per_sqft=0.25)
    out = add_costs(pkg, hvac, COM_KEY, COM_KEY_LIST)
    assert out["cost"]["stock"]["total"]["efficient"] == pytest.approx(yrs(5000.0 + 4.0 * 1000.0))
    # Zero factor in one year falls back to the typical intensity for that year only
    pkg.handyvars.com_hvac_stk_per_sqft["CA"]["assembly"]["heating"][YEARS[0]] = 0
    conv = pkg.env_to_hvac_stk_convert(COM_KEY, COM_KEY_LIST)
    assert conv[YEARS[0]] == pytest.approx(typical)
    assert conv[YEARS[1]] == pytest.approx(0.25)


def test_set_com_hvac_stk_per_sqft():
    """Factors are summed HVAC stock across fuels/techs divided by floor area (Msf -> ft^2)."""
    from scout.ecm_prep_vars import UsefulVars
    hv = object.__new__(UsefulVars)
    hv.aeo_years = YEARS
    hv.com_hvac_stk_per_sqft = {}

    def stk(v):
        return {"stock": yrs(v)}

    msegs = {"CA": {
        "assembly": {
            "total square footage": yrs(2.0),
            "natural gas": {"heating": {"supply": {"boiler": stk(300000.0)}}},
            "electricity": {"heating": {"supply": {"rooftop_HP": stk(100000.0),
                                                   "boiler": stk(100000.0)}},
                            "cooling": {"supply": {"rooftop_AC": stk(1000000.0)}}}},
        "single family home": {"total square footage": yrs(5.0)}}}
    hv.set_com_hvac_stk_per_sqft(msegs)
    assert hv.com_hvac_stk_per_sqft["CA"]["assembly"]["heating"] == pytest.approx(yrs(0.25))
    assert hv.com_hvac_stk_per_sqft["CA"]["assembly"]["cooling"] == pytest.approx(yrs(0.5))
    assert "single family home" not in hv.com_hvac_stk_per_sqft["CA"]


@pytest.mark.parametrize("fuel_mode", ["fuel_switch", "fuel_split", "unsplit"])
def test_merge_htcl_overlaps_updates_capital_cost_breakouts(fuel_mode):
    """Incremental envelope costs added to package stock costs also update capital cost breakouts.

    Notes:
        Ensures 'mseg_out_break' ('Markets and Savings (by Category)') stays consistent with
        'master_mseg' ('Markets and Savings (Overall)') across fuel-switching, fuel-split
        non-switching, and unsplit configurations.
    """
    env_tp = env_measure(yrs(50.0), yrs(15000.0), yrs(10000.0))  # $100/home increment
    env_map = env_measure(yrs(25.0, 40.0), yrs(7500.0, 12000.0), yrs(5000.0, 8000.0))
    pkg = make_package([env_map], RES_KEY, adopt=MAP, env_meas_tp=[env_tp])
    pkg.usr_opts = {"fugitive_emissions": False, "cap_invest": True, "no_eff_capt": False}
    pkg.htcl_overlaps[MAP]["data"][RES_KEY].update({
        "affected savings": yrs(10.0),
        "total affected": yrs(100.0),
        "efficient-captured": yrs(20.0),
        "total efficient": yrs(90.0),
    })

    msegs_meas = {
        "stock": {"total": {"all": yrs(40.0), "measure": yrs(10.0, 20.0)},
                  "competed": {"all": yrs(4.0), "measure": yrs(1.0, 2.0)}},
        "energy": {"total": {"baseline": yrs(80.0), "efficient": yrs(50.0),
                             "efficient-captured": yrs(20.0)},
                   "competed": {"baseline": yrs(8.0), "efficient": yrs(5.0)}},
        "carbon": {"total": {"baseline": yrs(5.0), "efficient": yrs(3.0)},
                   "competed": {"baseline": yrs(0.5), "efficient": yrs(0.3)}},
        "cost": {
            "stock": {"total": {"baseline": yrs(2000.0), "efficient": yrs(5000.0, 8000.0)},
                      "competed": {"baseline": yrs(200.0), "efficient": yrs(500.0, 800.0)}},
            "energy": {"total": {"baseline": yrs(800.0), "efficient": yrs(600.0)},
                       "competed": {"baseline": yrs(80.0), "efficient": yrs(60.0)}},
            "carbon": {"total": {"baseline": yrs(50.0), "efficient": yrs(30.0)},
                       "competed": {"baseline": yrs(5.0), "efficient": yrs(3.0)}},
        },
    }

    cz, bldg, eu = "CA", "Single Family Homes (Existing)", "Heating (Equip.)"
    key_list = ["primary", "CA", "single family home", "natural gas", "heating", "furnace",
                "existing"]
    opts = types.SimpleNamespace(pkg_env_costs="include HVAC")

    if fuel_mode == "fuel_switch":
        out_fuel_save, out_fuel_gain, fuel_switch_to = "Natural Gas", "Electric", "electricity"
        fs_eff_splt = {
            "energy": [yrs(30.0), yrs(0.0), yrs(50.0), yrs(20.0), False],
            "energy cost": [yrs(300.0), yrs(0.0), yrs(600.0)],
            "carbon": [yrs(1.5), yrs(0.0), yrs(3.0)],
        }

        def mk_brk(b_ng, e_ng, e_el, capt=False):
            d = {
                "baseline": {cz: {bldg: {eu: {"Natural Gas": copy.deepcopy(b_ng),
                                              "Electric": {}}}}},
                "efficient": {cz: {bldg: {eu: {"Natural Gas": copy.deepcopy(e_ng),
                                               "Electric": copy.deepcopy(e_el)}}}},
                "savings": {cz: {bldg: {eu: {
                    "Natural Gas": {y: b_ng[y] - e_ng[y] for y in YEARS},
                    "Electric": {y: -e_el[y] for y in YEARS}}}}},
            }
            if capt:
                d["efficient-captured"] = {cz: {bldg: {eu: {"Natural Gas": yrs(0.0),
                                                            "Electric": yrs(20.0)}}}}
                d["efficient-captured-envelope"] = {cz: {bldg: {eu: {"Natural Gas": yrs(0.0),
                                                                     "Electric": yrs(0.0)}}}}
            return d

        mseg_out_break = {
            "energy": mk_brk(yrs(80.0), yrs(30.0), yrs(20.0), capt=True),
            "carbon": mk_brk(yrs(5.0), yrs(1.5), yrs(1.5)),
            "energy cost": mk_brk(yrs(800.0), yrs(300.0), yrs(300.0)),
            "capital cost": mk_brk(yrs(2000.0), yrs(0.0), yrs(5000.0, 8000.0)),
        }
    elif fuel_mode == "fuel_split":
        out_fuel_save, out_fuel_gain, fuel_switch_to, fs_eff_splt = "Natural Gas", None, None, None

        def mk_brk(b_v, e_v, capt=False):
            d = {
                "baseline": {cz: {bldg: {eu: {"Natural Gas": copy.deepcopy(b_v)}}}},
                "efficient": {cz: {bldg: {eu: {"Natural Gas": copy.deepcopy(e_v)}}}},
                "savings": {cz: {bldg: {eu: {
                    "Natural Gas": {y: b_v[y] - e_v[y] for y in YEARS}}}}},
            }
            if capt:
                d["efficient-captured"] = {cz: {bldg: {eu: {"Natural Gas": yrs(20.0)}}}}
                d["efficient-captured-envelope"] = {cz: {bldg: {eu: {"Natural Gas": yrs(0.0)}}}}
            return d

        mseg_out_break = {
            "energy": mk_brk(yrs(80.0), yrs(50.0), capt=True),
            "carbon": mk_brk(yrs(5.0), yrs(3.0)),
            "energy cost": mk_brk(yrs(800.0), yrs(600.0)),
            "capital cost": mk_brk(yrs(2000.0), yrs(5000.0, 8000.0)),
        }
    else:
        out_fuel_save, out_fuel_gain, fuel_switch_to, fs_eff_splt = None, None, None, None

        def mk_brk(b_v, e_v, capt=False):
            d = {
                "baseline": {cz: {bldg: {eu: copy.deepcopy(b_v)}}},
                "efficient": {cz: {bldg: {eu: copy.deepcopy(e_v)}}},
                "savings": {cz: {bldg: {eu: {y: b_v[y] - e_v[y] for y in YEARS}}}},
            }
            if capt:
                d["efficient-captured"] = {cz: {bldg: {eu: yrs(20.0)}}}
                d["efficient-captured-envelope"] = {cz: {bldg: {eu: yrs(0.0)}}}
            return d

        mseg_out_break = {
            "energy": mk_brk(yrs(80.0), yrs(50.0), capt=True),
            "carbon": mk_brk(yrs(5.0), yrs(3.0)),
            "energy cost": mk_brk(yrs(800.0), yrs(600.0)),
            "capital cost": mk_brk(yrs(2000.0), yrs(5000.0, 8000.0)),
        }

    msegs_out, brk_out = pkg.merge_htcl_overlaps(
        msegs_meas, CM_KEY, MAP, mseg_out_break, "Test Meas", fuel_switch_to, fs_eff_splt,
        key_list, opts, cz, bldg, eu, out_fuel_save, out_fuel_gain)

    # Expected envelope addition:
    # 2009: $100/home * (25/50 penetration) * 10 HVAC units = $500 -> total efficient = $5500
    # 2010: $100/home * (40/50 penetration) * 20 HVAC units = $1600 -> total efficient = $9600
    expected_eff = {"2009": 5500.0, "2010": 9600.0}
    assert msegs_out["cost"]["stock"]["total"]["efficient"] == pytest.approx(expected_eff)

    def sum_leaves(node, yr):
        if yr in node and not isinstance(node[yr], dict):
            return node[yr]
        return sum(sum_leaves(v, yr) for v in node.values() if isinstance(v, dict) and v)

    for yr in YEARS:
        assert sum_leaves(brk_out["capital cost"]["baseline"], yr) == pytest.approx(2000.0)
        assert sum_leaves(brk_out["capital cost"]["efficient"], yr) == pytest.approx(
            expected_eff[yr])
        assert sum_leaves(brk_out["capital cost"]["savings"], yr) == pytest.approx(
            2000.0 - expected_eff[yr])
    if fuel_mode == "fuel_switch":
        assert brk_out["capital cost"]["efficient"][cz][bldg][eu]["Natural Gas"] == \
            pytest.approx(yrs(0.0))
        assert brk_out["capital cost"]["efficient"][cz][bldg][eu]["Electric"] == \
            pytest.approx(expected_eff)
        assert brk_out["capital cost"]["savings"][cz][bldg][eu]["Electric"] == \
            pytest.approx({y: -expected_eff[y] for y in YEARS})



def _leaf_pkg():
    pkg = make_package([env_measure(yrs(25.0, 40.0), yrs(7500.0, 12000.0), yrs(5000.0, 8000.0))],
                       RES_KEY, adopt=MAP)
    return pkg


def test_cap_cost_leaf_resolution():
    """'_cap_cost_leaf' handles unsplit, fuel-split, fuel-switch, and unresolvable nodes."""
    pkg = _leaf_pkg()
    cz, bldg, eu = "CA", "Single Family Homes (Existing)", "Heating (Equip.)"

    # Unsplit end use: node itself is year-keyed
    unsplit = {cz: {bldg: {eu: yrs(1.0)}}}
    assert pkg._cap_cost_leaf(unsplit, cz, bldg, eu, [None, None]) is unsplit[cz][bldg][eu]

    # Empty end-use node with no fuel hint is treated as an unsplit leaf
    empty = {cz: {bldg: {eu: {}}}}
    assert pkg._cap_cost_leaf(empty, cz, bldg, eu, [None, None]) is empty[cz][bldg][eu]

    # Fuel-split end use: baseline fuel only
    split = {cz: {bldg: {eu: {"Natural Gas": yrs(1.0), "Electric": yrs(2.0)}}}}
    assert pkg._cap_cost_leaf(split, cz, bldg, eu, [None, "Natural Gas"]) is \
        split[cz][bldg][eu]["Natural Gas"]

    # Fuel switching: switched-to fuel takes priority over the baseline fuel
    assert pkg._cap_cost_leaf(split, cz, bldg, eu, ["Electric", "Natural Gas"]) is \
        split[cz][bldg][eu]["Electric"]

    # Fuel-split node but no (or non-matching) fuel hint: unresolvable
    assert pkg._cap_cost_leaf(split, cz, bldg, eu, [None, None]) is None
    assert pkg._cap_cost_leaf(split, cz, bldg, eu, ["Propane", None]) is None

    # An empty fuel-split node with a fuel hint is not mistaken for an unsplit leaf
    assert pkg._cap_cost_leaf(empty, cz, bldg, eu, [None, "Natural Gas"]) is None
