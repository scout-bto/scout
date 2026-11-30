#!/usr/bin/env python3

"""Tests for incentives, costs, and electrical infrastructure upgrades."""

import os
import copy
import pytest
from scout.ecm_prep import Measure
from scout.ecm_prep_vars import UsefulVars, UsefulInputFiles
from tests.ecm_prep_test.common import dict_check, NullOpts


def incentive_setup(market_test_data, incentives):
    """Set up handyvars/options for running a measure through 'fill_mkts' with state incentives.

    Args:
        market_test_data (dict): Sample market test data.
        incentives (list): Exploded state incentive rows (see UsefulVars.import_state_data).

    Returns:
        Handyvars (with incentives, prices, and conversions seeded), options, and the sample
        measure whose user options should be used.
    """
    # Initialize dummy measure with state-level inputs to draw from
    base_state_meas = market_test_data["ok_tpmeas_partchk_state_in"][0]
    # Pull handyvars from first sample measure and set year range
    hv = copy.deepcopy(base_state_meas.handyvars)
    # Set user-defined incentives information
    hv.incentives = incentives
    years = [str(y) for y in hv.aeo_years]

    # Seed BY-YEAR carbon price
    carb_prices = hv.ccosts
    carb_prices.update({y: 1 for y in years})

    # Seed BY-YEAR electricity price & carbon intensities
    el_prices = hv.ecosts.setdefault("residential", {}).setdefault("electricity", {})
    el_prices.update({y: 60.0 for y in years})
    ng_prices = hv.ecosts["residential"].setdefault("natural gas", {})
    ng_prices.update({y: 11.0 for y in years})

    el_carb = hv.carb_int.setdefault("residential", {}).setdefault("electricity", {})
    el_carb.update({y: 5.0e-08 for y in years})
    ng_carb = hv.carb_int["residential"].setdefault("natural gas", {})
    ng_carb.update({y: 5.0e-08 for y in years})

    hv.ss_conv.setdefault("electricity", {})
    hv.ss_conv.setdefault("natural gas", {})
    for y in years:
        hv.ss_conv["electricity"][y] = 1.0
        hv.ss_conv["natural gas"][y] = 1.0

    # Options: split fuel reporting + pick Max adoption potential
    opts = copy.deepcopy(market_test_data["opts_state"])
    opts.adopt_scn_usr = ["Max adoption potential"]
    return hv, opts, base_state_meas


def run_incentive_case(market_test_data, incentives, aeo_ashp=None):
    """Run a measure through 'fill_mkts' with the given state incentive rows.

    Args:
        market_test_data (dict): Sample market test data.
        incentives (list): Exploded state incentive rows (see UsefulVars.import_state_data).
        aeo_ashp (dict): Optional existing (AEO-based) heating ASHP incentive by year, which
            incentive modifications of type 'extend' build on, e.g., {"2009": 1000, "2010": 0}.

    Returns:
        Master microsegment stock costs (after incentives) for 'Max adoption potential'.
    """

    hv, opts, base_state_meas = incentive_setup(market_test_data, incentives)
    years = [str(y) for y in hv.aeo_years]

    # Baseline microsegments (STATE: CA, SFH)
    mseg_in = {
        "CA": {
            "single family home": {
                "total square footage": {y: 100 for y in years},
                "total homes": {y: 1000 for y in years},
                "new homes": {y: 50 for y in years},
                "natural gas": {
                    "heating": {
                        "supply": {
                            "furnace (NG)": {
                                "stock": {y: 10 for y in years},
                                "energy": {y: 100.0 for y in years},
                            }
                        }
                    }
                },
                "electricity": {
                    "cooling": {
                        "supply": {
                            "central AC": {
                                "stock": {y: 1 for y in years},
                                "energy": {y: 100 for y in years},
                            },
                            "ASHP": {
                                "stock": {y: 1 for y in years},
                                "energy": {y: 100 for y in years},
                            }
                        }
                    },
                    "heating": {
                        "supply": {
                            "ASHP": {
                                "stock": {y: 1 for y in years},
                                "energy": {y: 100 for y in years},
                            }
                        }
                    }
                },
            }
        }
    }

    # Function to produce year range
    def yrs(val): return {y: val for y in years}

    # C/P/L for baseline NG furnace, baseline central AC,
    # and switched-to ASHP (heating + cooling provided by measure)
    cpl_in = {
        "pacific": {
            "single family home": {
                "natural gas": {
                    "heating": {
                        "supply": {
                            "furnace (NG)": {
                                "performance": {
                                    "typical": yrs(0.8), "best": yrs(0.8),
                                    "units": "AFUE", "source": "stub"},
                                "installed cost": {
                                    "typical": {
                                        "new": yrs(2000),
                                        "existing": yrs(2000)},
                                    "best":    {
                                        "new": yrs(2000),
                                        "existing": yrs(2000)},
                                    "units":
                                        "2014$/unit", "source": "stub"},
                                "lifetime": {
                                    "average": yrs(15), "range": yrs(5),
                                    "units": "years", "source": "stub"},
                                "consumer choice": {
                                    "competed market share": {
                                        "source": "stub",
                                        "model type": "logistic regression",
                                        "parameters": {
                                            "b1": yrs("NA"), "b2": yrs("NA")}},
                                    "competed market": {
                                        "source": "stub",
                                        "model type": "bass diffusion",
                                        "parameters": {
                                            "p": "NA", "q": "NA"}},
                                },
                            }
                        }
                    }
                },
                "electricity": {
                    "cooling": {
                        "supply": {
                            "central AC": {
                                "performance": {
                                    "typical": yrs(3.5), "best": yrs(3.5),
                                    "units": "COP", "source": "stub"},
                                "installed cost": {
                                    "typical": {
                                        "new": yrs(3000), "existing": yrs(3000)},
                                    "best":    {
                                        "new": yrs(3000), "existing": yrs(3000)},
                                    "units": "2014$/unit", "source": "stub"},
                                "lifetime": {
                                    "average": yrs(12), "range": yrs(3),
                                    "units": "years", "source": "stub"},
                                "consumer choice": {
                                    "competed market share": {
                                        "source": "stub",
                                        "model type": "logistic regression",
                                        "parameters": {
                                            "b1": yrs("NA"), "b2": yrs("NA")}},
                                    "competed market": {
                                        "source": "stub",
                                        "model type": "bass diffusion",
                                        "parameters": {
                                            "p": "NA", "q": "NA"}},
                                },
                            },
                            "ASHP": {
                                "performance": {
                                    "typical": yrs(4.69), "best": yrs(4.69),
                                    "units": "COP", "source": "addedcooling.json"},
                                "installed cost": {
                                    "typical": {
                                        "new": yrs(6000), "existing": yrs(6000)},
                                    "best":    {
                                        "new": yrs(6000), "existing": yrs(6000)},
                                    "units": "2014$/unit", "source": "stub"},
                                "lifetime": {
                                    "average": yrs(15), "range": yrs(5),
                                    "units": "years", "source": "stub"},
                                "consumer choice": {
                                    "competed market share": {
                                        "source": "stub",
                                        "model type": "logistic regression",
                                        "parameters": {
                                            "b1": yrs("NA"), "b2": yrs("NA")}},
                                    "competed market": {
                                        "source": "stub",
                                        "model type": "bass diffusion",
                                        "parameters": {"p": "NA", "q": "NA"}},
                                },
                            }
                        }
                    },
                    "heating": {
                        "supply": {
                            "ASHP": {
                                "performance": {
                                    "typical": yrs(2.69), "best": yrs(2.69),
                                    "units": "COP", "source": "addedcooling.json"},
                                "installed cost": {
                                    "typical": {
                                        "new": yrs(6000), "existing": yrs(6000)},
                                    "best":    {
                                        "new": yrs(6000), "existing": yrs(6000)},
                                    "units": "2014$/unit", "source": "stub"},
                                "lifetime": {
                                    "average": yrs(15), "range": yrs(5),
                                    "units": "years", "source": "stub"},
                                "consumer choice": {
                                    "competed market share": {
                                        "source": "stub",
                                        "model type": "logistic regression",
                                        "parameters": {
                                            "b1": yrs("NA"), "b2": yrs("NA")}},
                                    "competed market": {
                                        "source": "stub",
                                        "model type": "bass diffusion",
                                        "parameters": {"p": "NA", "q": "NA"}},
                                },
                            }
                        }
                    }
                },
            }
        }
    }

    # Measure definition for switching measure that is the target of user-defined incentives
    meas_def = {
        "name": "sample measure with user-defined incentives",
        "measure_type": "full service",
        "market_entry_year": None, "market_exit_year": None,
        "climate_zone": ["CA"],
        "bldg_type": "single family home",
        "structure_type": ["new", "existing"],
        "end_use": ["heating", "cooling"],
        "fuel_type": ["natural gas", "electricity"],
        "fuel_switch_to": "electricity",
        "technology": ["furnace (NG)", "central AC"],
        "tech_switch_to": "ASHP",
        "energy_efficiency": {"heating": 2.69, "cooling": 4.69},
        "energy_efficiency_units": "COP",
        "installed_cost": 14000,
        "cost_units": "2014$/unit",
        "product_lifetime": 15,
        # 100% of heating energy in the microsegment is associated with homes with zero cooling
        # (for convenience, in reality this would be a small percentage)
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None
    }

    # Add existing incentives to the baseline furnace (none) and heating ASHP data, if requested;
    # both must carry incentives data for the switched-to technology's incentives to be pulled
    if aeo_ashp:
        sfh = cpl_in["pacific"]["single family home"]
        for tech, vals in [(sfh["natural gas"]["heating"]["supply"]["furnace (NG)"], {
                y: 0 for y in years}), (
                sfh["electricity"]["heating"]["supply"]["ASHP"], aeo_ashp)]:
            tiers = {bldg: {y: [[0, vals[y]]] for y in years} for bldg in ("new", "existing")}
            tech["installed cost"] = {
                "before incentives": tech["installed cost"],
                "incentives": {"by performance tier": tiers, "performance units": "COP"}}
        # Existing incentives are only used when the restrictions option is not "all"
        opts.incentive_restrictions = "no ira"

    # Prepare sample measure data
    measure = Measure(os.getcwd(), hv, None, base_state_meas.usr_opts, **meas_def)
    measure.fill_mkts(
        mseg_in, cpl_in, market_test_data["convert_data"], market_test_data["tsv_data"], opts,
        ctrb_ms_pkg_prep=[], tsv_data_nonfs=None)
    return measure.markets["Max adoption potential"]["master_mseg"]["cost"]["stock"]


def test_incentives(market_test_data):
    """Test 'apply_incentives' in 'fill_mkts' function given user-defined incentive inputs."""
    # Stacked federal and non-federal incentives (different programs, so both count)
    incentives = [
        [
            "CA",
            "single family home",
            "existing",
            "heating",
            "ASHP",
            "electricity",
            "natural gas",
            "no",
            "replace",
            "federal",
            "federal-prog",
            False,
            0,
            "warm climates: 2.6; cold climates: 2.8",
            "COP",
            30,
            2000,
            "$/unit",
            2010,
            2050,
            1,
        ],
        [
            "CA",
            "single family home",
            "existing",
            "heating",
            "ASHP",
            "electricity",
            "natural gas",
            "no",
            "replace",
            "non-federal",
            "state-prog",
            False,
            0,
            2.6,
            "COP",
            50,
            float("nan"),
            "$/unit",
            2010,
            2050,
            1,
        ],
    ]

    # Stock costs output (after applying incentives) that the test should produce
    expected = {
        "competed": {
            "baseline": {
              "2009": 2456.6666666666665,
              "2010": 2380.0
            },
            "efficient": {
              "2009": 17196.66667,
              "2010": 10450}
        },
        "total": {
            "baseline": {
              "2009": 2456.6666666666665,
              "2010": 4836.666666666666
            },
            "efficient": {
              "2009": 17196.66667,
              "2010": 21091.66667
            }
        }
    }

    dict_check(run_incentive_case(market_test_data, incentives), expected)


def incentive_row(pid, scope, rebate, credit, mod="replace", increase=0, start=2010, frac=1):
    """Exploded incentive row for CA SFH existing heating ASHP (21 fields, program id at [10])."""
    return ["CA", "single family home", "existing", "heating", "ASHP", "electricity",
            "natural gas", "no", mod, scope, pid, False, increase, 2.6, "COP", credit, rebate,
            "$/unit", start, 2050, frac]


def efficient_cost_2010(market_test_data, incentives, **kwargs):
    """Competed stock cost of the efficient case in 2010 after applying incentives."""
    res = run_incentive_case(market_test_data, incentives, **kwargs)
    return res["competed"]["efficient"]["2010"]


def test_incentive_program_ids(market_test_data):
    """Test that incentive rows are grouped by program id and applicable fraction in 2010."""
    nan = float("nan")

    def fed(pid, frac=1):
        # Federal incentive with a $2000 rebate and a 30% credit
        return incentive_row(pid, "federal", 2000, 30, frac=frac)

    def state(pid, frac=1):
        # Non-federal incentive with a 50% credit and no rebate
        return incentive_row(pid, "non-federal", nan, 50, frac=frac)

    def cost(rows):
        return efficient_cost_2010(market_test_data, rows)

    # Cost without incentives and with each incentive alone (savings of 1380 and 4830)
    assert cost([]) == 16660
    assert cost([fed("a")]) == 15280
    assert cost([state("b")]) == 11830
    # Different programs stack
    assert cost([fed("a"), state("b")]) == 16660 - 1380 - 4830
    # Tiers of one program with the same fraction compete: only the larger incentive counts
    assert cost([fed("a"), state("a")]) == 11830
    # Rows of one program with different fractions are different customer groups, so both count
    # (the half-share federal row saves half as much per unit as the full-share row)
    assert cost([fed("a", 0.5), state("a")]) == 16660 - 690 - 4830
    assert cost([fed("a", 0.5), state("b")]) == 16660 - 690 - 4830


def test_incentive_extension_increase(market_test_data):
    """Test that an extension builds on the latest existing incentive by its percent increase."""
    # An existing heating ASHP incentive of $1000 in 2009 that lapses in 2010
    existing = {"2009": 1000, "2010": 0}
    # Extension from 2010 gives back 0% / 50% / 100% above that level (savings of 1380 per 100%)
    for increase, expected in [(0, 15280), (50, 14590), (100, 13900)]:
        row = incentive_row("a", "non-federal", False, False, mod="extend", increase=increase)
        assert efficient_cost_2010(market_test_data, [row], aeo_ashp=existing) == expected


def test_elec_upgrade_costs(market_test_data):
    """Test 'fill_mkts' function given various user assumptions about panel upgrade costs.

    Notes:
        Panel upgrade costs can be assessed for realistic shares of homes that require them,
        for all homes, or for no homes. This assumption is limited to single family existing
        homes.

        The test verifies that the added electrical infrastructure upgrade costs (see variable
        'elec_infr_costs') are correctly added to the original cost of the measure (see measure
        'meas_def' cost attribute 'installed_cost'). Tests a case when the user indicates
        that only a share of homes (see 'panel_shares') should receive a panel upgrade cost
        (see 'opts_shares'), a case where a user has suppressed electrical upgrade costs
        entirely (see 'opts_ign'), and a case where the user assumes these costs should be
        added to all homes (see 'opts_all').
    """
    # Set base directory
    base_dir = os.getcwd()
    # Set user options
    opts_all, opts_shares, opts_ign = [
        copy.deepcopy(market_test_data['opts_state']) for n in range(3)
    ]
    # Test three scenarios of electric upgrade cost settings
    opts_all.elec_upgrade_costs, opts_shares.elec_upgrade_costs, opts_ign.elec_upgrade_costs = [
        'all', 'shares', 'ignore'
    ]
    # Max adoption potential scenario for all three
    opts_all.adopt_scn_usr, opts_shares.adopt_scn_usr, opts_ign.adopt_scn_usr = [
        'Max adoption potential' for n in range(3)
    ]
    # Set handyfiles, using the first set of options to set file names
    hf = UsefulInputFiles(opts_all)
    # Set handyvars for three test cases
    hv_all, hv_shares, hv_ign = [
        UsefulVars(base_dir, hf, opts) for opts in [opts_all, opts_shares, opts_ign]
    ]
    # Hard code electrical upgrade costs to remove dependency in handyvars
    elec_infr_costs = {
        "panel replacement": 1500,
        "panel management": 500,
        "240V circuit": 1400,
    }
    hv_all.elec_infr_costs, hv_shares.elec_infr_costs, hv_ign.elec_infr_costs = [
        elec_infr_costs for x in range(3)
    ]
    # Verify that correct settings are yielded for panel upgrades handyvar, then hardcode
    # shares data for that case. Note: no shares data should have been pulled in for the
    # cases where all or no homes are assigned panel share calculations
    if all([x.panel_shares is None for x in [hv_all, hv_ign]]) and \
            isinstance(hv_shares.panel_shares, dict):
        hv_shares.panel_shares = {
            "CA": {
                "stock": {
                    "natural gas": {
                        "BAU w/ HPWH": {"no panel": 0.1, "panel": 0.8, "management": 0.1},
                        "BAU": {"no panel": 0.1, "panel": 0.8, "management": 0.1}},
                    "electricity": {
                        "BAU w/ HPWH": {"no panel": 0.9, "panel": 0, "management": 0.05},
                        "BAU": {"no panel": 0.9, "panel": 0, "management": 0.05}}},
                "energy": {
                    "natural gas": {
                        "BAU w/ HPWH": {"no panel": 0.2, "panel": 0.7, "management": 0.1},
                        "BAU": {"no panel": 0.2, "panel": 0.7, "management": 0.1}},
                    "electricity": {
                        "BAU w/ HPWH": {"no panel": 0.4, "panel": 0.5, "management": 0.1},
                        "BAU": {"no panel": 0.4, "panel": 0.5, "management": 0.1}}}}}
    else:
        raise ValueError("Variable 'panel_shares' is set incorrectly within UsefulVars object.")
    # Hard code years
    years = ["2009", "2010"]
    hv_all.aeo_years, hv_shares.aeo_years, hv_ign.aeo_years = (years for n in range(3))
    # Hard code retrofit rate
    hv_all.retro_rate, hv_shares.retro_rate, hv_ign.retro_rate = ({
        yr: 0.01 for yr in years} for n in range(3))
    # Ensure no regional cost adjustment is assessed (this otherwise happens by default)
    hv_all.reg_cost_adj, hv_shares.reg_cost_adj, hv_ign.reg_cost_adj = (None for n in range(3))
    # Hard code cost/conversion variables needed to get the prep routine to run through
    hv_all.ccosts, hv_shares.ccosts, hv_ign.ccosts = (
        {y: 1 for y in years} for n in range(3))
    hv_all.ecosts, hv_shares.ecosts, hv_ign.ecosts = (
        {"residential": {"electricity": {y: 60.0 for y in years},
                         "natural gas": {y: 11.0 for y in years}}} for n in range(3))
    hv_all.carb_int, hv_shares.carb_int, hv_ign.carb_int = (
        {"residential": {"electricity": {y: 5.0e-08 for y in years},
                         "natural gas": {y: 5.0e-08 for y in years}}} for n in range(3))
    hv_all.ss_conv, hv_shares.ss_conv, hv_ign.ss_conv = (
        {"electricity": {y: 1 for y in years},
         "natural gas": {y: 1 for y in years}} for n in range(3))

    # Function to produce year range dict
    def yrs(val): return {y: val for y in years}

    # Set example baseline microsegments (STATE: CA, SFH)
    mseg_in = {
        "CA": {
            "single family home": {
                "total square footage": {y: 100 for y in years},
                "total homes": {y: 1000 for y in years},
                "new homes": {y: 50 for y in years},
                "natural gas": {
                    "heating": {
                        "supply": {
                            "furnace (NG)": {
                                "stock": {y: 10 for y in years},
                                "energy": {y: 100.0 for y in years},
                            }
                        }
                    }
                },
                "electricity": {
                    "cooling": {
                        "supply": {
                            "central AC": {
                                "stock": {y: 1 for y in years},
                                "energy": {y: 100 for y in years},
                            },
                            "ASHP": {
                                "stock": {y: 1 for y in years},
                                "energy": {y: 100 for y in years},
                            }
                        }
                    },
                    "heating": {
                        "supply": {
                            "ASHP": {
                                "stock": {y: 1 for y in years},
                                "energy": {y: 100 for y in years},
                            }
                        }
                    }
                },
            }
        }
    }

    # C/P/L for baseline NG furnace, baseline central AC,
    # and switched-to ASHP (heating + cooling provided by measure)
    cpl_in = {
        "pacific": {
            "single family home": {
                "natural gas": {
                    "heating": {
                        "supply": {
                            "furnace (NG)": {
                                "performance": {
                                    "typical": yrs(0.8), "best": yrs(0.8),
                                    "units": "AFUE", "source": "stub"},
                                "installed cost": {
                                    "typical": {
                                        "new": yrs(2000),
                                        "existing": yrs(2000)},
                                    "best": {
                                        "new": yrs(2000),
                                        "existing": yrs(2000)},
                                    "units": "2014$/unit", "source": "stub"},
                                "lifetime": {
                                    "average": yrs(15), "range": yrs(5),
                                    "units": "years", "source": "stub"},
                                "consumer choice": {
                                    "competed market share": {
                                        "source": "stub",
                                        "model type": "logistic regression",
                                        "parameters": {
                                            "b1": yrs("NA"), "b2": yrs("NA")}},
                                    "competed market": {
                                        "source": "stub",
                                        "model type": "bass diffusion",
                                        "parameters": {
                                            "p": "NA", "q": "NA"}},
                                },
                            }
                        }
                    }
                },
                "electricity": {
                    "cooling": {
                        "supply": {
                            "central AC": {
                                "performance": {
                                    "typical": yrs(3.5), "best": yrs(3.5),
                                    "units": "COP", "source": "stub"},
                                "installed cost": {
                                    "typical": {
                                        "new": yrs(3000), "existing": yrs(3000)},
                                    "best": {
                                        "new": yrs(3000), "existing": yrs(3000)},
                                    "units": "2014$/unit", "source": "stub"},
                                "lifetime": {
                                    "average": yrs(12), "range": yrs(3),
                                    "units": "years", "source": "stub"},
                                "consumer choice": {
                                    "competed market share": {
                                        "source": "stub",
                                        "model type": "logistic regression",
                                        "parameters": {
                                            "b1": yrs("NA"), "b2": yrs("NA")}},
                                    "competed market": {
                                        "source": "stub",
                                        "model type": "bass diffusion",
                                        "parameters": {
                                            "p": "NA", "q": "NA"}},
                                },
                            },
                            "ASHP": {
                                "performance": {
                                    "typical": yrs(4.69), "best": yrs(4.69),
                                    "units": "COP", "source": "addedcooling.json"},
                                "installed cost": {
                                    "typical": {
                                        "new": yrs(6000), "existing": yrs(6000)},
                                    "best": {
                                        "new": yrs(6000), "existing": yrs(6000)},
                                    "units": "2014$/unit", "source": "stub"},
                                "lifetime": {
                                    "average": yrs(15), "range": yrs(5),
                                    "units": "years", "source": "stub"},
                                "consumer choice": {
                                    "competed market share": {
                                        "source": "stub",
                                        "model type": "logistic regression",
                                        "parameters": {
                                            "b1": yrs("NA"), "b2": yrs("NA")}},
                                    "competed market": {
                                        "source": "stub",
                                        "model type": "bass diffusion",
                                        "parameters": {"p": "NA", "q": "NA"}},
                                },
                            }
                        }
                    },
                    "heating": {
                        "supply": {
                            "ASHP": {
                                "performance": {
                                    "typical": yrs(2.69), "best": yrs(2.69),
                                    "units": "COP", "source": "addedcooling.json"},
                                "installed cost": {
                                    "typical": {
                                        "new": yrs(6000), "existing": yrs(6000)},
                                    "best": {
                                        "new": yrs(6000), "existing": yrs(6000)},
                                    "units": "2014$/unit", "source": "stub"},
                                "lifetime": {
                                    "average": yrs(15), "range": yrs(5),
                                    "units": "years", "source": "stub"},
                                "consumer choice": {
                                    "competed market share": {
                                        "source": "stub",
                                        "model type": "logistic regression",
                                        "parameters": {
                                            "b1": yrs("NA"), "b2": yrs("NA")}},
                                    "competed market": {
                                        "source": "stub",
                                        "model type": "bass diffusion",
                                        "parameters": {"p": "NA", "q": "NA"}},
                                },
                            }
                        }
                    }
                },
            }
        }
    }

    # Measure definition for switching measure subject to panel share calculations
    meas_def = {
        "name": "sample measure with shares",
        "measure_type": "full service",
        "market_entry_year": None, "market_exit_year": None,
        "climate_zone": ["CA"],
        "bldg_type": "single family home",
        "structure_type": ["new", "existing"],
        "end_use": ["heating", "cooling"],
        "fuel_type": ["natural gas", "electricity"],
        "fuel_switch_to": "electricity",
        "technology": ["furnace (NG)", "central AC"],
        "tech_switch_to": "ASHP",
        "energy_efficiency": {"heating": 2.69, "cooling": 4.69},
        "energy_efficiency_units": "COP",
        "installed_cost": 14000,
        "cost_units": "2014$/unit",
        "product_lifetime": 15,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
    }

    # Stock cost outputs (after applying panel share settings) for 3 test cases
    # (ignore costs, assign all costs, assign costs based on shares of homes needing panels)
    user_master_mseg_stock_cost = [{
        "competed": {
            "baseline": {"2009": 2456.6666666666665, "2010": 2380.0},
            "efficient": {"2009": 17196.66667, "2010": 16660},
        },
        "total": {
            "baseline": {"2009": 2456.6666666666665, "2010": 4836.666666666666},
            "efficient": {"2009": 17196.66667, "2010": 33856.66667},
        },
    }, {
        "competed": {
            "baseline": {"2009": 2456.6666666666665, "2010": 2380.0},
            "efficient": {"2009": 19308.83333, "2010": 18661},
        },
        "total": {
            "baseline": {"2009": 2456.6666666666665, "2010": 4836.666666666666},
            "efficient": {"2009": 19308.83333, "2010": 37969.83333},
        },
    }, {
        "competed": {
            "baseline": {"2009": 2456.6666666666665, "2010": 2380.0},
            "efficient": {"2009": 19126.75, "2010": 18488.5},
        },
        "total": {
            "baseline": {"2009": 2456.6666666666665, "2010": 4836.666666666666},
            "efficient": {"2009": 19126.75, "2010": 37615.25},
        },
    }]

    # Stock output that should be consistent across all three panel share settings
    user_master_mseg_stock = {
        "competed": {
            "all": {"2009": 1.228333333, "2010": 1.19},
            "measure": {"2009": 1.228333333, "2010": 1.19},
        },
        "total": {
            "all": {"2009": 10, "2010": 10},
            "measure": {"2009": 1.228333333, "2010": 2.418333333},
        },
    }

    # Loop through the three sets of panel share settings and test whether output is correct
    # (ignore costs, assign all costs, assign costs based on shares of homes needing panels)
    for ind_p, (hv, opts) in enumerate(
            zip([hv_ign, hv_all, hv_shares], [opts_ign, opts_all, opts_shares])):
        measure = Measure(base_dir, hv, None, vars(opts), **meas_def)
        measure.fill_mkts(
            mseg_in, cpl_in,
            market_test_data["convert_data"],
            market_test_data["tsv_data"],
            opts,
            ctrb_ms_pkg_prep=[],
            tsv_data_nonfs=None,
        )
        dict_check(
            measure.markets["Max adoption potential"]["master_mseg"]["cost"]["stock"],
            user_master_mseg_stock_cost[ind_p],
        )
        dict_check(
            measure.markets["Max adoption potential"]["master_mseg"]["stock"],
            user_master_mseg_stock,
        )


def run_envelope_incentive_case(market_test_data, incentives, end_use="heating",
                                structure_type="existing"):
    """Run an envelope (wall) measure through 'fill_mkts' with the given state incentive rows.

    Args:
        market_test_data (dict): Sample market test data.
        incentives (list): Exploded state incentive rows (see UsefulVars.import_state_data).
        end_use (str): End use segment the measure applies to ('heating' or 'cooling').
        structure_type (str): Building vintage the measure applies to.

    Returns:
        Competed per unit (per home) stock costs of the efficient and baseline cases in 2010, and
        the competed measure stock in that year.
    """
    hv, opts, base_state_meas = incentive_setup(market_test_data, incentives)
    years = [str(y) for y in hv.aeo_years]

    def yrs(val):
        return {y: val for y in years}

    # Baseline microsegments (STATE: CA, SFH) and envelope demand segments
    mseg_in = {"CA": {"single family home": {
        "total square footage": yrs(2), "total homes": yrs(1000), "new homes": yrs(50),
        "electricity": {eu: {"demand": {"wall": {"stock": "NA", "energy": yrs(100.0)}}}
                        for eu in ("heating", "cooling")}}}}
    # C/P/L for the baseline wall (R-10, costing $2/ft^2 floor), identical for all end uses
    wall_cpl = {
        "performance": {"typical": yrs(10), "best": yrs(10), "units": "R value", "source": "stub"},
        "installed cost": {"typical": yrs(2), "best": yrs(2), "units": "2014$/ft^2 floor",
                           "source": "stub"},
        "lifetime": {"average": yrs(30), "range": yrs(5), "units": "years", "source": "stub"},
        "consumer choice": {
            "competed market share": {
                "source": "stub", "model type": "logistic regression",
                "parameters": {"b1": yrs("NA"), "b2": yrs("NA")}},
            "competed market": {
                "source": "stub", "model type": "bass diffusion",
                "parameters": {"p": "NA", "q": "NA"}}}}
    cpl_in = {"pacific": {"single family home": {"electricity": {
        eu: {"demand": {"wall": copy.deepcopy(wall_cpl)}} for eu in ("heating", "cooling")}}}}
    # Measure: R-20 wall costing $3/ft^2 floor
    meas_def = {
        "name": "sample envelope measure with user-defined incentives",
        "measure_type": "full service",
        "market_entry_year": None, "market_exit_year": None,
        "climate_zone": ["CA"], "bldg_type": "single family home",
        "structure_type": [structure_type], "end_use": [end_use], "fuel_type": ["electricity"],
        "fuel_switch_to": None, "technology": ["wall"],
        "energy_efficiency": 20, "energy_efficiency_units": "R value",
        "installed_cost": 3, "cost_units": "2014$/ft^2 floor", "product_lifetime": 30,
        "market_scaling_fractions": None, "market_scaling_fractions_source": None}
    measure = Measure(os.getcwd(), hv, None, base_state_meas.usr_opts, **meas_def)
    measure.fill_mkts(
        mseg_in, cpl_in, market_test_data["convert_data"], market_test_data["tsv_data"], opts,
        ctrb_ms_pkg_prep=[], tsv_data_nonfs=None)
    mk = measure.markets["Max adoption potential"]["master_mseg"]
    stk = mk["stock"]["competed"]["measure"]["2010"]
    cost_eff, cost_base = [
        mk["cost"]["stock"]["competed"][x]["2010"] for x in ["efficient", "baseline"]]
    return cost_eff / stk, cost_base / mk["stock"]["competed"]["all"]["2010"], stk


def envelope_incentive_row(rebate, credit, frac, program="env-prog", perf=20, eu="heating",
                           vint="existing", start=2010):
    """Exploded incentive row for CA SFH wall insulation (21 fields, program id at [10])."""
    return ["CA", "single family home", vint, eu, "wall", "electricity", "electricity", "no",
            "replace", "non-federal", program, False, 0, perf, "R value", credit, rebate,
            "$/home", start, 2050, frac]


def test_envelope_incentives(market_test_data):
    """Test that state incentives for envelope (wall) measures are applied to measure costs.

    Notes:
        The sample measure (R-20 wall) costs $6000 per home against $4000 for the baseline wall
        (R-10). Incentives reduce only the measure's cost; they apply to the end use (heating) and
        vintage (existing) they are specified for, and the program/tier rules for other
        technologies (stacked tiers, credit caps) hold for envelope technologies as well.
    """
    meas_base, meas_cost = 4000, 6000

    def costs(incentives, **kwargs):
        meas, base, stock = run_envelope_incentive_case(market_test_data, incentives, **kwargs)
        # Baseline cost is never changed by an incentive for the measure's technology
        assert base == pytest.approx(meas_base)
        return meas

    # Control: no incentives
    assert costs([]) == pytest.approx(meas_cost)
    # Rebate-limited: 100% credit capped by a $1600 rebate, applicable to half of homes
    assert costs([envelope_incentive_row(1600, 100, 0.5)]) == pytest.approx(
        meas_cost - 0.5 * 1600)
    # Credit-limited: 10% credit on $6000 ($600) is below the $1600 rebate cap
    assert costs([envelope_incentive_row(1600, 10, 1)]) == pytest.approx(meas_cost - 600)
    # Tiers of one program with different applicable fractions (e.g., income-based tiers) stack:
    # 31.86% of homes receive the full 100% credit up to $1600; 32.01% receive a 50% credit up to
    # $1600 (50% of $6000 is $3000)
    assert costs([envelope_incentive_row(1600, 100, 0.3186),
                  envelope_incentive_row(1600, 50, 0.3201)]) == pytest.approx(
        meas_cost - (0.3186 * 1600 + 0.3201 * 1600))
    # Incentive that exceeds the incremental cost can push the measure cost below the baseline's
    assert costs([envelope_incentive_row(5000, 100, 1)]) == pytest.approx(meas_cost - 5000)
    # Incentives specified for heating do not apply to a measure in the cooling end use or to one
    # that only applies to new homes
    heating_incentive = [envelope_incentive_row(1600, 100, 0.5)]
    assert costs(heating_incentive, end_use="cooling") == pytest.approx(meas_cost)
    assert costs(heating_incentive, structure_type="new") == pytest.approx(meas_cost)
    # Performance threshold: an R-30 requirement is not met by the R-20 measure
    assert costs([envelope_incentive_row(1600, 100, 1, perf=30)]) == pytest.approx(meas_cost)


def test_reference_envelope_incentive_rows(tmp_path):
    """Test that reference envelope incentives are imported for every envelope segment fuel.

    Notes:
        Envelope (demand) segments exist for each heating fuel, and 'all' fuel entries in a
        reference incentives CSV must expand such that incentives match each of them (matching
        requires the switched-to and base fuel of an incentive row to equal the segment fuel).
        Uses a synthetic CSV in 'tmp_path' so future data updates to 'incentives.csv' cannot
        invalidate row-count assertions.
    """
    import csv

    opts = copy.deepcopy(NullOpts().opts)
    opts.incentive_levels = "reference"
    handyfiles = UsefulInputFiles(opts)
    with open(handyfiles.incentives, newline="", encoding="utf-8-sig") as f:
        hdr = next(csv.reader(f))

    cz_wall = ("IECC_CZ1:13; IECC_CZ2:13; IECC_CZ3:20; IECC_CZ4:30; "
               "IECC_CZ5:30; IECC_CZ6:30; IECC_CZ7:30; IECC_CZ8:30")
    cz_roof = ("IECC_CZ1:30; IECC_CZ2:49; IECC_CZ3:49; IECC_CZ4:60; "
               "IECC_CZ5:60; IECC_CZ6:60; IECC_CZ7:60; IECC_CZ8:60")
    cz_win = ("IECC_CZ1:5.0; IECC_CZ2:5.0; IECC_CZ3:5.0; IECC_CZ4:5.0; "
              "IECC_CZ5:5.0; IECC_CZ6:5.0; IECC_CZ7:5.0; IECC_CZ8:5.0")

    def make_row(**over):
        r = {c: "" for c in hdr}
        r.update({
            "scenario": "reference", "building type(s)": "single family home",
            "building vintage(s)": "existing", "end use(s)": "heating",
            "fuel type(s)": "all", "base fuel": "all", "modification": "replace",
            "scope": "non-federal", "performance units": "R value",
            "rebate units": "$/home", "start year": "2025", "end year": "2031",
        })
        r.update(over)
        return r

    csv_path = tmp_path / "incentives.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=hdr)
        w.writeheader()
        w.writerows([
            make_row(**{"state(s)": "AZ", "building type(s)": "all residential", "tech(s)": "wall",
                        "performance level": cz_wall, "credit pct": "100", "rebate amount": "1600",
                        "applicable fraction": "0.3186", "program id": "AZ-hear"}),
            make_row(**{"state(s)": "AZ", "building type(s)": "all residential", "tech(s)": "wall",
                        "performance level": cz_wall, "credit pct": "50", "rebate amount": "1600",
                        "applicable fraction": "0.3201", "program id": "AZ-hear"}),
            make_row(**{"state(s)": "CO", "tech(s)": "roof", "performance level": cz_roof,
                        "credit pct": "30", "rebate amount": "500",
                        "applicable fraction": "0.4749", "program id": "CO-roof"}),
            make_row(**{"state(s)": "MA", "tech(s)": "windows conduction",
                        "performance level": cz_win, "rebate amount": "900",
                        "applicable fraction": "0.8061", "program id": "MA-win"}),
        ])
    handyfiles.incentives = csv_path

    hvobj = UsefulVars(os.getcwd(), handyfiles, opts)
    valid_regions = ["AZ", "CO", "NC", "MA"]
    hvobj.import_state_data(handyfiles, ["incentives"], valid_regions, opts)
    envelope_fuels = ["electricity", "natural gas", "distillate", "other fuel"]

    def rows(state, bldg, tech, fuel):
        """Heating incentive rows for a state/building type, existing homes, tech, and fuel."""
        return [x for x in hvobj.incentives_by_key.get((state, bldg, "existing"), []) if (
            x[3] == "heating" and x[4] == tech and x[5] == fuel and x[6] == fuel)]

    for fuel in envelope_fuels:
        # AZ wall insulation: two income tiers, 100% and 50% credits capped at $1600
        az_wall = rows("AZ", "single family home", "wall", fuel)
        assert sorted(x[15] for x in az_wall) == [50.0, 100.0]
        assert all(x[16] == 1600.0 and x[17] == "$/home" and x[18] <= 2026 for x in az_wall)
        assert all(0 < x[20] < 1 for x in az_wall)
        # CO roof and MA window rebates
        assert len(rows("CO", "single family home", "roof", fuel)) == 1
        assert len(rows("MA", "single family home", "windows conduction", fuel)) == 1
        # Unlisted state has no rows
        assert rows("NC", "single family home", "wall", fuel) == []
    # All envelope incentive rows carry the performance units of the envelope measures
    for st in valid_regions:
        for x in hvobj.incentives_by_key.get((st, "single family home", "existing"), []):
            if x[4] in ("wall", "roof", "windows conduction"):
                assert x[14] == "R value"
