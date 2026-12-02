#!/usr/bin/env python3

"""Tests for PartitionMicrosegmentTest"""

from scout.ecm_prep import Measure
from scout.ecm_prep_vars import UsefulVars, UsefulInputFiles
import pytest
import numpy
import os
from tests.ecm_prep_test.common import NullOpts, dict_check
from tests.ecm_prep_test.test_data.partition_microsegment_test_data import (
    ok_out_fraction,
    ok_out_bass,
    ok_out_fraction_string,
    ok_out_bass_string,
    ok_out_bad_string,
    ok_out_bad_values,
    ok_out_wrong_name,
    ok_out,
)


@pytest.fixture(scope="module")
def test_data():
    """Fixture providing test data."""
    # Null user options/options dict
    opts, opts_dict = [NullOpts().opts, NullOpts().opts_dict]
    time_horizons = ["2009", "2010", "2011"]
    # Base directory
    base_dir = os.getcwd()
    handyfiles = UsefulInputFiles(opts)
    handyvars = UsefulVars(base_dir, handyfiles, opts)
    handyvars.aeo_years = ["2009", "2010", "2011"]
    handyvars.ccosts = numpy.array(
        (b"Test", 1, 4, 1),
        dtype=[("Category", "S11"), ("2009", "<f8"), ("2010", "<f8"), ("2011", "<f8")],
    )
    sample_measure_fraction = {
        "name": "sample measure 1 partition",
        "active": 1,
        "market_entry_year": None,
        "market_exit_year": None,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
        "measure_type": "full service",
        "structure_type": ["new", "existing"],
        "climate_zone": ["AIA_CZ1", "AIA_CZ2"],
        "bldg_type": ["single family home"],
        "fuel_type": {"primary": ["electricity"], "secondary": None},
        "fuel_switch_to": None,
        "end_use": {"primary": ["heating", "cooling"], "secondary": None},
        "technology": {
            "primary": ["resistance heat", "ASHP", "GSHP", "room AC"],
            "secondary": None,
        },
        "diffusion": {"fraction_2006": 0.3, "fraction_2050": 1},
        "retro_rate": 0.02,
    }
    sample_measure_bass = {
        "name": "sample measure 1 partition",
        "active": 1,
        "market_entry_year": None,
        "market_exit_year": None,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
        "measure_type": "full service",
        "structure_type": ["new", "existing"],
        "climate_zone": ["AIA_CZ1", "AIA_CZ2"],
        "bldg_type": ["single family home"],
        "fuel_type": {"primary": ["electricity"], "secondary": None},
        "fuel_switch_to": None,
        "end_use": {"primary": ["heating", "cooling"], "secondary": None},
        "technology": {
            "primary": ["resistance heat", "ASHP", "GSHP", "room AC"],
            "secondary": None,
        },
        "diffusion": {"bass_model_p": 0.001645368, "bass_model_q": 1.455182},
        "retro_rate": 0.02,
    }
    sample_measure_fraction_string = {
        "name": "sample measure 1 partition",
        "active": 1,
        "market_entry_year": None,
        "market_exit_year": None,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
        "measure_type": "full service",
        "structure_type": ["new", "existing"],
        "climate_zone": ["AIA_CZ1", "AIA_CZ2"],
        "bldg_type": ["single family home"],
        "fuel_type": {"primary": ["electricity"], "secondary": None},
        "fuel_switch_to": None,
        "end_use": {"primary": ["heating", "cooling"], "secondary": None},
        "technology": {
            "primary": ["resistance heat", "ASHP", "GSHP", "room AC"],
            "secondary": None,
        },
        "diffusion": {"fraction_2020": "0.3", "fraction_2040": "1"},
        "retro_rate": 0.02,
    }
    sample_measure_bass_string = {
        "name": "sample measure 1 partition",
        "active": 1,
        "market_entry_year": None,
        "market_exit_year": None,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
        "measure_type": "full service",
        "structure_type": ["new", "existing"],
        "climate_zone": ["AIA_CZ1", "AIA_CZ2"],
        "bldg_type": ["single family home"],
        "fuel_type": {"primary": ["electricity"], "secondary": None},
        "fuel_switch_to": None,
        "end_use": {"primary": ["heating", "cooling"], "secondary": None},
        "technology": {
            "primary": ["resistance heat", "ASHP", "GSHP", "room AC"],
            "secondary": None,
        },
        "diffusion": {"bass_model_p": "0.001645368", "bass_model_q": "1.455182"},
        "retro_rate": 0.02,
    }
    sample_measure_bad_string = {
        "name": "sample measure 1 partition",
        "active": 1,
        "market_entry_year": None,
        "market_exit_year": None,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
        "measure_type": "full service",
        "structure_type": ["new", "existing"],
        "climate_zone": ["AIA_CZ1", "AIA_CZ2"],
        "bldg_type": ["single family home"],
        "fuel_type": {"primary": ["electricity"], "secondary": None},
        "fuel_switch_to": None,
        "end_use": {"primary": ["heating", "cooling"], "secondary": None},
        "technology": {
            "primary": ["resistance heat", "ASHP", "GSHP", "room AC"],
            "secondary": None,
        },
        "diffusion": {"bass_model_p": "aaa", "bass_model_q": "bbb"},
        "retro_rate": 0.02,
    }
    sample_measure_bad_values = {
        "name": "sample measure 1 partition",
        "active": 1,
        "market_entry_year": None,
        "market_exit_year": None,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
        "measure_type": "full service",
        "structure_type": ["new", "existing"],
        "climate_zone": ["AIA_CZ1", "AIA_CZ2"],
        "bldg_type": ["single family home"],
        "fuel_type": {"primary": ["electricity"], "secondary": None},
        "fuel_switch_to": None,
        "end_use": {"primary": ["heating", "cooling"], "secondary": None},
        "technology": {
            "primary": ["resistance heat", "ASHP", "GSHP", "room AC"],
            "secondary": None,
        },
        "diffusion": {"fraction_2016": -1, "fraction_2050": 2},
        "retro_rate": 0.02,
    }
    sample_measure_wrong_name = {
        "name": "sample measure 1 partition",
        "active": 1,
        "market_entry_year": None,
        "market_exit_year": None,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
        "measure_type": "full service",
        "structure_type": ["new", "existing"],
        "climate_zone": ["AIA_CZ1", "AIA_CZ2"],
        "bldg_type": ["single family home"],
        "fuel_type": {"primary": ["electricity"], "secondary": None},
        "fuel_switch_to": None,
        "end_use": {"primary": ["heating", "cooling"], "secondary": None},
        "technology": {
            "primary": ["resistance heat", "ASHP", "GSHP", "room AC"],
            "secondary": None,
        },
        "diffusion_": {"fraction_2016": 0.3, "fraction_2050": 1},
        "retro_rate": 0.02,
    }
    measure_instance_fraction = Measure(
        base_dir, handyvars, handyfiles, opts_dict, **sample_measure_fraction
    )
    measure_instance_bass = Measure(
        base_dir, handyvars, handyfiles, opts_dict, **sample_measure_bass
    )
    measure_instance_fraction_string = Measure(
        base_dir, handyvars, handyfiles, opts_dict, **sample_measure_fraction_string
    )
    measure_instance_bass_string = Measure(
        base_dir, handyvars, handyfiles, opts_dict, **sample_measure_bass_string
    )
    measure_instance_bad_string = Measure(
        base_dir, handyvars, handyfiles, opts_dict, **sample_measure_bad_string
    )
    measure_instance_bad_values = Measure(
        base_dir, handyvars, handyfiles, opts_dict, **sample_measure_bad_values
    )
    measure_instance_wrong_name = Measure(
        base_dir, handyvars, handyfiles, opts_dict, **sample_measure_wrong_name
    )
    ok_diffuse_params_in = None
    ok_mskeys_in = [
        (
            "primary",
            "AIA_CZ1",
            "single family home",
            "electricity",
            "heating",
            "supply",
            "resistance heat",
            "new",
        ),
        (
            "primary",
            "AIA_CZ1",
            "single family home",
            "electricity",
            "heating",
            "supply",
            "resistance heat",
            "existing",
        ),
    ]
    ok_mskeys_swtch_in = ""
    ok_bldg_sect_in = ["residential", "residential"]
    ok_sqft_subst_in = [0, 0]
    ok_mkt_scale_frac_in = 1
    ok_new_bldg_constr = {
        "annual new": {"2009": 10, "2010": 0, "2011": 0},
        "total new": {"2009": 10, "2010": 10, "2011": 10},
    }
    ok_stock_in = {"2009": 100, "2010": 100, "2011": 100}
    ok_energy_scnd_in = {"2009": 10, "2010": 20, "2011": 30}
    ok_energy_in = {"2009": 10, "2010": 20, "2011": 30}
    ok_carb_in = {"2009": 30, "2010": 60, "2011": 90}
    ok_fcarb_in = None

    ok_f_refr_in = None
    ok_base_cost_in = {"2009": 10, "2010": 10, "2011": 10}
    ok_cost_meas_in = {"2009": 20, "2010": 20, "2011": 20}
    ok_cost_energy_base_in, ok_cost_energy_meas_in = (
        numpy.array(
            (b"Test", 1, 2, 2),
            dtype=[("Category", "S11"), ("2009", "<f8"), ("2010", "<f8"), ("2011", "<f8")],
        )
        for n in range(2)
    )
    ok_relperf_in = {"2009": 0.30, "2010": 0.30, "2011": 0.30}
    ok_life_base_in = {"2009": 10, "2010": 10, "2011": 10}
    ok_life_meas_in = 10
    ok_ssconv_base_in, ok_ssconv_meas_in = (
        numpy.array(
            (b"Test", 1, 1, 1),
            dtype=[("Category", "S11"), ("2009", "<f8"), ("2010", "<f8"), ("2011", "<f8")],
        )
        for n in range(2)
    )
    ok_carbint_base_in, ok_carbint_meas_in = (
        numpy.array(
            (b"Test", 1, 1, 1),
            dtype=[("Category", "S11"), ("2009", "<f8"), ("2010", "<f8"), ("2011", "<f8")],
        )
        for n in range(2)
    )
    ok_tsv_scale_fracs_in = {
        "energy": {"baseline": 1, "efficient": 1},
        "cost": {"baseline": 1, "efficient": 1},
        "carbon": {"baseline": 1, "efficient": 1},
    }
    ok_tsv_shapes_in = None
    return {
        "time_horizons": time_horizons,
        "handyfiles": handyfiles,
        "handyvars": handyvars,
        "opts": opts,
        "measure_instance_fraction": measure_instance_fraction,
        "measure_instance_bass": measure_instance_bass,
        "measure_instance_fraction_string": measure_instance_fraction_string,
        "measure_instance_bass_string": measure_instance_bass_string,
        "measure_instance_bad_string": measure_instance_bad_string,
        "measure_instance_bad_values": measure_instance_bad_values,
        "measure_instance_wrong_name": measure_instance_wrong_name,
        "ok_diffuse_params_in": ok_diffuse_params_in,
        "ok_mskeys_in": ok_mskeys_in,
        "ok_mskeys_swtch_in": ok_mskeys_swtch_in,
        "ok_bldg_sect_in": ok_bldg_sect_in,
        "ok_sqft_subst_in": ok_sqft_subst_in,
        "ok_mkt_scale_frac_in": ok_mkt_scale_frac_in,
        "ok_new_bldg_constr": ok_new_bldg_constr,
        "ok_stock_in": ok_stock_in,
        "ok_energy_scnd_in": ok_energy_scnd_in,
        "ok_energy_in": ok_energy_in,
        "ok_carb_in": ok_carb_in,
        "ok_fcarb_in": ok_fcarb_in,
        "ok_f_refr_in": ok_f_refr_in,
        "ok_base_cost_in": ok_base_cost_in,
        "ok_cost_meas_in": ok_cost_meas_in,
        "ok_cost_energy_base_in": ok_cost_energy_base_in,
        "ok_cost_energy_meas_in": ok_cost_energy_meas_in,
        "ok_relperf_in": ok_relperf_in,
        "ok_life_base_in": ok_life_base_in,
        "ok_life_meas_in": ok_life_meas_in,
        "ok_ssconv_base_in": ok_ssconv_base_in,
        "ok_ssconv_meas_in": ok_ssconv_meas_in,
        "ok_carbint_base_in": ok_carbint_base_in,
        "ok_carbint_meas_in": ok_carbint_meas_in,
        "ok_tsv_scale_fracs_in": ok_tsv_scale_fracs_in,
        "ok_tsv_shapes_in": ok_tsv_shapes_in,
        "ok_out_fraction": ok_out_fraction,
        "ok_out_bass": ok_out_bass,
        "ok_out_fraction_string": ok_out_fraction_string,
        "ok_out_bass_string": ok_out_bass_string,
        "ok_out_bad_string": ok_out_bad_string,
        "ok_out_bad_values": ok_out_bad_values,
        "ok_out_wrong_name": ok_out_wrong_name,
        "ok_out": ok_out,
    }


def test_ok(test_data):
    """Test the 'partition_microsegment' function given valid inputs.

    Raises:
        AssertionError: If function yields unexpected results.
    """
    # Loop through 'ok_out' elements
    # Reset AEO time horizon and market entry/exit years
    test_data["measure_instance_fraction"].handyvars.aeo_years = test_data["time_horizons"]
    test_data["measure_instance_fraction"].market_entry_year = int(test_data["time_horizons"][0])
    test_data["measure_instance_fraction"].market_exit_year = (
        int(test_data["time_horizons"][-1]) + 1
    )
    # Reset AEO time horizon and market entry/exit years
    test_data["measure_instance_bass"].handyvars.aeo_years = test_data["time_horizons"]
    test_data["measure_instance_bass"].market_entry_year = int(test_data["time_horizons"][0])
    test_data["measure_instance_bass"].market_exit_year = int(test_data["time_horizons"][-1]) + 1
    # Reset AEO time horizon and market entry/exit years
    test_data["measure_instance_fraction_string"].handyvars.aeo_years = test_data["time_horizons"]
    test_data["measure_instance_fraction_string"].market_entry_year = int(
        test_data["time_horizons"][0]
    )
    test_data["measure_instance_fraction_string"].market_exit_year = (
        int(test_data["time_horizons"][-1]) + 1
    )
    # Reset AEO time horizon and market entry/exit years
    test_data["measure_instance_bass_string"].handyvars.aeo_years = test_data["time_horizons"]
    test_data["measure_instance_bass_string"].market_entry_year = int(test_data["time_horizons"][0])
    test_data["measure_instance_bass_string"].market_exit_year = (
        int(test_data["time_horizons"][-1]) + 1
    )

    # Set measure-specific retrofit rate to test
    meas_retro_rate_fraction = test_data["measure_instance_fraction"].retro_rate
    meas_retro_rate_bass = test_data["measure_instance_bass"].retro_rate
    meas_retro_rate_fraction_string = test_data["measure_instance_fraction_string"].retro_rate
    meas_retro_rate_bass_string = test_data["measure_instance_bass_string"].retro_rate

    warnings_check = [
        [
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last "
            "years of the considered simulation period.\n\tThe simulation "
            "will continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
        ],
        [
            "WARNING: Not enough data were provided for first and last "
            "years of the considered simulation period.\n\tThe simulation"
            " will continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last "
            "years of the considered simulation period.\n\tThe simulation"
            " will continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
        ],
        [
            "WARNING: Not enough data were provided for first and last"
            " years of the considered simulation period.\n\tThe simulation"
            " will continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last "
            "years of the considered simulation period.\n\tThe simulation"
            " will continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last"
            " years of the considered simulation period.\n\tThe simulation"
            " will continue assuming plausible diffusion fraction values.",
        ],
        [
            "WARNING: Not enough data were provided for first and last"
            " years of the considered simulation period.\n\tThe simulation"
            " will continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
            "WARNING: Not enough data were provided for first and last years"
            " of the considered simulation period.\n\tThe simulation will "
            "continue assuming plausible diffusion fraction values.",
        ],
    ]

    warn_list = []
    warnings_fraction_measure = []
    warnings_bass_measure = []
    warnings_fraction_string_measure = []
    warnings_bass_string_measure = []

    # Loop through two test schemes (Technical potential and Max
    # adoption potential)
    for scn in range(0, len(test_data["handyvars"].adopt_schemes_prep)):
        # Loop through two microsegment key chains (one applying
        # to new structure type, another to existing structure type)
        for k in range(0, len(test_data["ok_mskeys_in"])):
            # List of output dicts generated by the function
            lists_fraction = test_data["measure_instance_fraction"].partition_microsegment(
                test_data["handyvars"].adopt_schemes_prep[scn],
                test_data["ok_diffuse_params_in"],
                test_data["ok_mskeys_in"][k],
                test_data["ok_mskeys_swtch_in"],
                test_data["ok_bldg_sect_in"][k],
                test_data["ok_sqft_subst_in"][k],
                test_data["ok_mkt_scale_frac_in"],
                test_data["ok_new_bldg_constr"],
                test_data["ok_stock_in"],
                test_data["ok_energy_in"],
                test_data["ok_carb_in"],
                test_data["ok_fcarb_in"],
                test_data["ok_f_refr_in"],
                test_data["ok_base_cost_in"],
                test_data["ok_cost_meas_in"],
                test_data["ok_cost_energy_base_in"],
                test_data["ok_cost_energy_meas_in"],
                test_data["ok_relperf_in"],
                test_data["ok_life_base_in"],
                test_data["ok_life_meas_in"],
                test_data["ok_ssconv_base_in"],
                test_data["ok_ssconv_meas_in"],
                test_data["ok_carbint_base_in"],
                test_data["ok_carbint_meas_in"],
                test_data["ok_energy_scnd_in"],
                test_data["ok_tsv_scale_fracs_in"],
                test_data["ok_tsv_shapes_in"],
                test_data["opts"],
                contrib_mseg_key="",
                ctrb_ms_pkg_prep=[],
                hp_rate=None,
                retro_rate_mseg=meas_retro_rate_fraction,
                calc_sect_shapes="",
                lkg_fmeth_base=None,
                lkg_fmeth_meas=None,
                warn_list=warn_list,
            )
            warnings_fraction_measure.append(lists_fraction[-1])

            lists_bass = test_data["measure_instance_bass"].partition_microsegment(
                test_data["handyvars"].adopt_schemes_prep[scn],
                test_data["ok_diffuse_params_in"],
                test_data["ok_mskeys_in"][k],
                test_data["ok_mskeys_swtch_in"],
                test_data["ok_bldg_sect_in"][k],
                test_data["ok_sqft_subst_in"][k],
                test_data["ok_mkt_scale_frac_in"],
                test_data["ok_new_bldg_constr"],
                test_data["ok_stock_in"],
                test_data["ok_energy_in"],
                test_data["ok_carb_in"],
                test_data["ok_fcarb_in"],
                test_data["ok_f_refr_in"],
                test_data["ok_base_cost_in"],
                test_data["ok_cost_meas_in"],
                test_data["ok_cost_energy_base_in"],
                test_data["ok_cost_energy_meas_in"],
                test_data["ok_relperf_in"],
                test_data["ok_life_base_in"],
                test_data["ok_life_meas_in"],
                test_data["ok_ssconv_base_in"],
                test_data["ok_ssconv_meas_in"],
                test_data["ok_carbint_base_in"],
                test_data["ok_carbint_meas_in"],
                test_data["ok_energy_scnd_in"],
                test_data["ok_tsv_scale_fracs_in"],
                test_data["ok_tsv_shapes_in"],
                test_data["opts"],
                contrib_mseg_key="",
                ctrb_ms_pkg_prep=[],
                hp_rate=None,
                retro_rate_mseg=meas_retro_rate_bass,
                calc_sect_shapes="",
                lkg_fmeth_base=None,
                lkg_fmeth_meas=None,
                warn_list=warn_list,
            )
            warnings_bass_measure.append(lists_bass[-1])

            lists_fraction_string = test_data[
                "measure_instance_fraction_string"
            ].partition_microsegment(
                test_data["handyvars"].adopt_schemes_prep[scn],
                test_data["ok_diffuse_params_in"],
                test_data["ok_mskeys_in"][k],
                test_data["ok_mskeys_swtch_in"],
                test_data["ok_bldg_sect_in"][k],
                test_data["ok_sqft_subst_in"][k],
                test_data["ok_mkt_scale_frac_in"],
                test_data["ok_new_bldg_constr"],
                test_data["ok_stock_in"],
                test_data["ok_energy_in"],
                test_data["ok_carb_in"],
                test_data["ok_fcarb_in"],
                test_data["ok_f_refr_in"],
                test_data["ok_base_cost_in"],
                test_data["ok_cost_meas_in"],
                test_data["ok_cost_energy_base_in"],
                test_data["ok_cost_energy_meas_in"],
                test_data["ok_relperf_in"],
                test_data["ok_life_base_in"],
                test_data["ok_life_meas_in"],
                test_data["ok_ssconv_base_in"],
                test_data["ok_ssconv_meas_in"],
                test_data["ok_carbint_base_in"],
                test_data["ok_carbint_meas_in"],
                test_data["ok_energy_scnd_in"],
                test_data["ok_tsv_scale_fracs_in"],
                test_data["ok_tsv_shapes_in"],
                test_data["opts"],
                contrib_mseg_key="",
                ctrb_ms_pkg_prep=[],
                hp_rate=None,
                retro_rate_mseg=meas_retro_rate_fraction_string,
                calc_sect_shapes="",
                lkg_fmeth_base=None,
                lkg_fmeth_meas=None,
                warn_list=warn_list,
            )
            warnings_fraction_string_measure.append(lists_fraction_string[-1])

            lists_bass_string = test_data["measure_instance_bass_string"].partition_microsegment(
                test_data["handyvars"].adopt_schemes_prep[scn],
                test_data["ok_diffuse_params_in"],
                test_data["ok_mskeys_in"][k],
                test_data["ok_mskeys_swtch_in"],
                test_data["ok_bldg_sect_in"][k],
                test_data["ok_sqft_subst_in"][k],
                test_data["ok_mkt_scale_frac_in"],
                test_data["ok_new_bldg_constr"],
                test_data["ok_stock_in"],
                test_data["ok_energy_in"],
                test_data["ok_carb_in"],
                test_data["ok_fcarb_in"],
                test_data["ok_f_refr_in"],
                test_data["ok_base_cost_in"],
                test_data["ok_cost_meas_in"],
                test_data["ok_cost_energy_base_in"],
                test_data["ok_cost_energy_meas_in"],
                test_data["ok_relperf_in"],
                test_data["ok_life_base_in"],
                test_data["ok_life_meas_in"],
                test_data["ok_ssconv_base_in"],
                test_data["ok_ssconv_meas_in"],
                test_data["ok_carbint_base_in"],
                test_data["ok_carbint_meas_in"],
                test_data["ok_energy_scnd_in"],
                test_data["ok_tsv_scale_fracs_in"],
                test_data["ok_tsv_shapes_in"],
                test_data["opts"],
                contrib_mseg_key="",
                ctrb_ms_pkg_prep=[],
                hp_rate=None,
                retro_rate_mseg=meas_retro_rate_bass_string,
                calc_sect_shapes="",
                lkg_fmeth_base=None,
                lkg_fmeth_meas=None,
                warn_list=warn_list,
            )
            warnings_bass_string_measure.append(lists_fraction_string[-1])

            # Correct list of output dicts
            lists_check_fraction = test_data["ok_out_fraction"][scn][k]
            # Compare each element of the lists of output dicts,
            # except for the warning messages
            for elem2 in range(0, len(lists_check_fraction)):
                # Handle possible NoneTypes or integers in the function output
                if lists_check_fraction[elem2] is not None and not isinstance(
                    lists_check_fraction[elem2], int
                ):
                    dict_check(lists_check_fraction[elem2], lists_fraction[elem2])
                else:
                    assert lists_check_fraction[elem2] == lists_fraction[elem2]

            # Correct list of output dicts
            lists_check_bass = test_data["ok_out_bass"][scn][k]
            # Compare each element of the lists of output dicts
            for elem2 in range(0, len(lists_check_bass)):
                # Handle possible NoneTypes in the function output
                if lists_check_bass[elem2] is not None and not isinstance(
                    lists_check_bass[elem2], int
                ):
                    dict_check(lists_check_bass[elem2], lists_bass[elem2])
                else:
                    assert lists_check_bass[elem2] == lists_bass[elem2]

            # Correct list of output dicts
            lists_check_fraction_string = test_data["ok_out_fraction_string"][scn][k]
            # Compare each element of the lists of output dicts
            for elem2 in range(0, len(lists_check_fraction_string)):
                # Handle possible NoneTypes in the function output
                if lists_check_fraction_string[elem2] is not None and not isinstance(
                    lists_check_fraction_string[elem2], int
                ):
                    dict_check(lists_check_fraction_string[elem2], lists_fraction_string[elem2])
                else:
                    assert lists_check_fraction_string[elem2] == lists_fraction_string[elem2]

            # Correct list of output dicts
            lists_check_bass_string = test_data["ok_out_bass_string"][scn][k]
            # Compare each element of the lists of output dicts
            for elem2 in range(0, len(lists_check_bass_string)):
                # Handle possible NoneTypes in the function output
                if lists_check_bass_string[elem2] is not None and not isinstance(
                    lists_check_bass_string[elem2], int
                ):
                    dict_check(lists_check_bass_string[elem2], lists_bass_string[elem2])
                else:
                    assert lists_check_bass_string[elem2] == lists_bass_string[elem2]

    for elem2 in range(0, len(warnings_check)):
        assert warnings_fraction_measure[elem2] == warnings_check[elem2]

    for elem2 in range(0, len(warnings_check)):
        assert warnings_bass_measure[elem2] == warnings_check[elem2]

    for elem2 in range(0, len(warnings_check)):
        assert warnings_fraction_string_measure[elem2] == warnings_check[elem2]

    for elem2 in range(0, len(warnings_check)):
        assert warnings_bass_string_measure[elem2] == warnings_check[elem2]


def test_overrides(test_data):
    """Test the 'partition_microsegment' function given valid inputs.

    Raises:
       AssertionError: If function yields unexpected results.
    """
    # Loop through 'ok_out' elements

    # Reset AEO time horizon and market entry/exit years
    test_data["measure_instance_bad_string"].handyvars.aeo_years = test_data["time_horizons"]
    test_data["measure_instance_bad_string"].market_entry_year = int(test_data["time_horizons"][0])
    test_data["measure_instance_bad_string"].market_exit_year = (
        int(test_data["time_horizons"][-1]) + 1
    )
    # Reset AEO time horizon and market entry/exit years
    test_data["measure_instance_bad_values"].handyvars.aeo_years = test_data["time_horizons"]
    test_data["measure_instance_bad_values"].market_entry_year = int(test_data["time_horizons"][0])
    test_data["measure_instance_bad_values"].market_exit_year = (
        int(test_data["time_horizons"][-1]) + 1
    )
    # Reset AEO time horizon and market entry/exit years
    test_data["measure_instance_wrong_name"].handyvars.aeo_years = test_data["time_horizons"]
    test_data["measure_instance_wrong_name"].market_entry_year = int(test_data["time_horizons"][0])
    test_data["measure_instance_wrong_name"].market_exit_year = (
        int(test_data["time_horizons"][-1]) + 1
    )

    # Set measure-specific retrofit rate to test
    meas_retro_rate_bad_string = test_data["measure_instance_bad_string"].retro_rate
    meas_retro_rate_bad_values = test_data["measure_instance_bad_values"].retro_rate
    meas_retro_rate_instance_wrong_name = test_data["measure_instance_wrong_name"].retro_rate

    warnings_check = [
        "WARNING: Diffusion parameters are not properly "
        "defined in the measure\n==>diffusion parameters set"
        " to 1 for every year.",
        "WARNING: Some declared "
        "diffusion fractions are greater than 1. Their value "
        "has been changed to 1.",
        "WARNING: Some declared "
        "diffusion fractions are smaller than 0. Their value"
        " has been changed to 0.",
        "WARNING: Not enough data were"
        " provided for first and last years of the considered "
        "simulation period.\n\tThe simulation will continue assuming"
        " plausible diffusion fraction values.",
        "WARNING: Diffusion parameters are not properly "
        "defined in the measure\n==>diffusion parameters set"
        " to 1 for every year.",
        "WARNING: Some declared "
        "diffusion fractions are greater than 1. Their value "
        "has been changed to 1.",
        "WARNING: Some declared "
        "diffusion fractions are smaller than 0. Their value"
        " has been changed to 0.",
        "WARNING: Not enough data were"
        " provided for first and last years of the considered "
        "simulation period.\n\tThe simulation will continue assuming"
        " plausible diffusion fraction values.",
        "WARNING: Diffusion parameters are not properly "
        "defined in the measure\n==>diffusion parameters set"
        " to 1 for every year.",
        "WARNING: Some declared "
        "diffusion fractions are greater than 1. Their value "
        "has been changed to 1.",
        "WARNING: Some declared "
        "diffusion fractions are smaller than 0. Their value"
        " has been changed to 0.",
        "WARNING: Not enough data were"
        " provided for first and last years of the considered "
        "simulation period.\n\tThe simulation will continue assuming"
        " plausible diffusion fraction values.",
        "WARNING: Diffusion parameters are not properly "
        "defined in the measure\n==>diffusion parameters set"
        " to 1 for every year.",
        "WARNING: Some declared "
        "diffusion fractions are greater than 1. Their value "
        "has been changed to 1.",
        "WARNING: Some declared "
        "diffusion fractions are smaller than 0. Their value"
        " has been changed to 0.",
        "WARNING: Not enough data were"
        " provided for first and last years of the considered "
        "simulation period.\n\tThe simulation will continue assuming"
        " plausible diffusion fraction values.",
    ]

    warn_list = []
    warnings_bad_string_measure = []
    warnings_bad_values_measure = []
    warnings_wrong_name_measure = []

    # Loop through two test schemes (Technical potential and Max
    # adoption potential)
    for scn in range(0, len(test_data["handyvars"].adopt_schemes_prep)):
        # Loop through two microsegment key chains (one applying
        # to new structure type, another to existing structure type)
        for k in range(0, len(test_data["ok_mskeys_in"])):
            # List of output dicts generated by the function
            lists_bad_string = test_data["measure_instance_bad_string"].partition_microsegment(
                test_data["handyvars"].adopt_schemes_prep[scn],
                test_data["ok_diffuse_params_in"],
                test_data["ok_mskeys_in"][k],
                test_data["ok_mskeys_swtch_in"],
                test_data["ok_bldg_sect_in"][k],
                test_data["ok_sqft_subst_in"][k],
                test_data["ok_mkt_scale_frac_in"],
                test_data["ok_new_bldg_constr"],
                test_data["ok_stock_in"],
                test_data["ok_energy_in"],
                test_data["ok_carb_in"],
                test_data["ok_fcarb_in"],
                test_data["ok_f_refr_in"],
                test_data["ok_base_cost_in"],
                test_data["ok_cost_meas_in"],
                test_data["ok_cost_energy_base_in"],
                test_data["ok_cost_energy_meas_in"],
                test_data["ok_relperf_in"],
                test_data["ok_life_base_in"],
                test_data["ok_life_meas_in"],
                test_data["ok_ssconv_base_in"],
                test_data["ok_ssconv_meas_in"],
                test_data["ok_carbint_base_in"],
                test_data["ok_carbint_meas_in"],
                test_data["ok_energy_scnd_in"],
                test_data["ok_tsv_scale_fracs_in"],
                test_data["ok_tsv_shapes_in"],
                test_data["opts"],
                contrib_mseg_key="",
                ctrb_ms_pkg_prep=[],
                hp_rate=None,
                retro_rate_mseg=meas_retro_rate_bad_string,
                calc_sect_shapes="",
                lkg_fmeth_base=None,
                lkg_fmeth_meas=None,
                warn_list=warn_list,
            )
            warnings_bad_string_measure.append(lists_bad_string[-1])

            lists_bad_values = test_data["measure_instance_bad_values"].partition_microsegment(
                test_data["handyvars"].adopt_schemes_prep[scn],
                test_data["ok_diffuse_params_in"],
                test_data["ok_mskeys_in"][k],
                test_data["ok_mskeys_swtch_in"],
                test_data["ok_bldg_sect_in"][k],
                test_data["ok_sqft_subst_in"][k],
                test_data["ok_mkt_scale_frac_in"],
                test_data["ok_new_bldg_constr"],
                test_data["ok_stock_in"],
                test_data["ok_energy_in"],
                test_data["ok_carb_in"],
                test_data["ok_fcarb_in"],
                test_data["ok_f_refr_in"],
                test_data["ok_base_cost_in"],
                test_data["ok_cost_meas_in"],
                test_data["ok_cost_energy_base_in"],
                test_data["ok_cost_energy_meas_in"],
                test_data["ok_relperf_in"],
                test_data["ok_life_base_in"],
                test_data["ok_life_meas_in"],
                test_data["ok_ssconv_base_in"],
                test_data["ok_ssconv_meas_in"],
                test_data["ok_carbint_base_in"],
                test_data["ok_carbint_meas_in"],
                test_data["ok_energy_scnd_in"],
                test_data["ok_tsv_scale_fracs_in"],
                test_data["ok_tsv_shapes_in"],
                test_data["opts"],
                contrib_mseg_key="",
                ctrb_ms_pkg_prep=[],
                hp_rate=None,
                retro_rate_mseg=meas_retro_rate_bad_values,
                calc_sect_shapes="",
                lkg_fmeth_base=None,
                lkg_fmeth_meas=None,
                warn_list=warn_list,
            )
            warnings_bad_values_measure.append(lists_bad_values[-1])

            lists_wrong_name = test_data["measure_instance_wrong_name"].partition_microsegment(
                test_data["handyvars"].adopt_schemes_prep[scn],
                test_data["ok_diffuse_params_in"],
                test_data["ok_mskeys_in"][k],
                test_data["ok_mskeys_swtch_in"],
                test_data["ok_bldg_sect_in"][k],
                test_data["ok_sqft_subst_in"][k],
                test_data["ok_mkt_scale_frac_in"],
                test_data["ok_new_bldg_constr"],
                test_data["ok_stock_in"],
                test_data["ok_energy_in"],
                test_data["ok_carb_in"],
                test_data["ok_fcarb_in"],
                test_data["ok_f_refr_in"],
                test_data["ok_base_cost_in"],
                test_data["ok_cost_meas_in"],
                test_data["ok_cost_energy_base_in"],
                test_data["ok_cost_energy_meas_in"],
                test_data["ok_relperf_in"],
                test_data["ok_life_base_in"],
                test_data["ok_life_meas_in"],
                test_data["ok_ssconv_base_in"],
                test_data["ok_ssconv_meas_in"],
                test_data["ok_carbint_base_in"],
                test_data["ok_carbint_meas_in"],
                test_data["ok_energy_scnd_in"],
                test_data["ok_tsv_scale_fracs_in"],
                test_data["ok_tsv_shapes_in"],
                test_data["opts"],
                contrib_mseg_key="",
                ctrb_ms_pkg_prep=[],
                hp_rate=None,
                retro_rate_mseg=meas_retro_rate_instance_wrong_name,
                calc_sect_shapes="",
                lkg_fmeth_base=None,
                lkg_fmeth_meas=None,
                warn_list=warn_list,
            )
            warnings_wrong_name_measure.append(lists_wrong_name[-1])

            # Correct list of output dicts
            lists_check_bad_string = test_data["ok_out_bad_string"][scn][k]
            # Compare each element of the lists of output dicts
            for elem2 in range(0, len(lists_check_bad_string)):
                # Handle possible NoneTypes in the function output
                if lists_check_bad_string[elem2] is not None and not isinstance(
                    lists_check_bad_string[elem2], int
                ):
                    dict_check(lists_check_bad_string[elem2], lists_bad_string[elem2])
                else:
                    assert lists_check_bad_string[elem2] == lists_bad_string[elem2]

            # Correct list of output dicts
            lists_check_bad_values = test_data["ok_out_bad_values"][scn][k]
            # Compare each element of the lists of output dicts
            for elem2 in range(0, len(lists_check_bad_values)):
                # Handle possible NoneTypes in the function output
                if lists_check_bad_values[elem2] is not None and not isinstance(
                    lists_check_bad_values[elem2], int
                ):
                    dict_check(lists_check_bad_values[elem2], lists_bad_values[elem2])
                else:
                    assert lists_check_bad_values[elem2] == lists_bad_values[elem2]

            # Correct list of output dicts
            lists_check_wrong_name = test_data["ok_out_wrong_name"][scn][k]
            # Compare each element of the lists of output dicts
            for elem2 in range(0, len(lists_check_wrong_name)):
                # Handle possible NoneTypes in the function output
                if lists_check_wrong_name[elem2] is not None and not isinstance(
                    lists_check_wrong_name[elem2], int
                ):
                    dict_check(lists_check_wrong_name[elem2], lists_wrong_name[elem2])
                else:
                    assert lists_check_wrong_name[elem2] == lists_wrong_name[elem2]

    for elem2 in range(0, len(warnings_bad_string_measure)):
        assert warnings_bad_string_measure[elem2] == warnings_check

    for elem2 in range(0, len(warnings_bad_values_measure)):
        assert warnings_bad_values_measure[elem2] == warnings_check

    for elem2 in range(0, len(warnings_wrong_name_measure)):
        assert warnings_wrong_name_measure[elem2] == warnings_check


def test_exog_hp_rate_non_switching_uses_submarket_turnover(test_data):
    """Non-switching exog_hp_rates measures use normal submarket turnover, not 100% Year-1."""
    base_dir = os.getcwd()
    opts_dict = NullOpts().opts_dict
    hv = test_data["handyvars"]
    hf = test_data["handyfiles"]
    opts = test_data["opts"]
    hv.aeo_years = ["2009", "2010", "2011"]

    hp_rate = {
        "total": {"2009": 0.2, "2010": 0.3, "2011": 0.4},
        "competed": {"2009": 0.2, "2010": 0.3, "2011": 0.4},
    }
    mskeys_exist = (
        "primary", "AIA_CZ1", "single family home", "natural gas",
        "heating", "supply", "furnace (NG)", "existing",
    )

    def _run_meas(fuel_switch_to):
        spec = {
            "name": f"exog test {fuel_switch_to}",
            "active": 1,
            "market_entry_year": 2009,
            "market_exit_year": 2012,
            "market_scaling_fractions": None,
            "market_scaling_fractions_source": None,
            "measure_type": "full service",
            "structure_type": ["existing"],
            "climate_zone": ["AIA_CZ1"],
            "bldg_type": ["single family home"],
            "fuel_type": {"primary": ["natural gas"], "secondary": None},
            "fuel_switch_to": fuel_switch_to,
            "end_use": {"primary": ["heating"], "secondary": None},
            "technology": {"primary": ["furnace (NG)"], "secondary": None},
            "retro_rate": 0.0,
        }
        m = Measure(base_dir, hv, hf, opts_dict, **spec)
        m.market_entry_year = 2009
        m.market_exit_year = 2012
        return m.partition_microsegment(
            "Max adoption potential",
            None,
            mskeys_exist,
            "",
            "residential",
            0,
            1,
            {"annual new": {"2009": 0, "2010": 0, "2011": 0},
             "total new": {"2009": 0, "2010": 0, "2011": 0}},
            {"2009": 100.0, "2010": 100.0, "2011": 100.0},
            test_data["ok_energy_in"],
            test_data["ok_carb_in"],
            None,
            None,
            test_data["ok_base_cost_in"],
            test_data["ok_cost_meas_in"],
            test_data["ok_cost_energy_base_in"],
            test_data["ok_cost_energy_meas_in"],
            test_data["ok_relperf_in"],
            {"2009": 10, "2010": 10, "2011": 10},
            10,
            test_data["ok_ssconv_base_in"],
            test_data["ok_ssconv_meas_in"],
            test_data["ok_carbint_base_in"],
            test_data["ok_carbint_meas_in"],
            False,
            test_data["ok_tsv_scale_fracs_in"],
            None,
            opts,
            contrib_mseg_key="",
            ctrb_ms_pkg_prep=[],
            hp_rate=hp_rate,
            retro_rate_mseg={"2009": 0.0, "2010": 0.0, "2011": 0.0},
            calc_sect_shapes="",
            lkg_fmeth_base=None,
            lkg_fmeth_meas=None,
            warn_list=[],
        )

    out_stay = _run_meas(None)
    out_sw = _run_meas("electricity")
    stock_total_stay, stock_compete_stay = out_stay[0], out_stay[11]
    stock_total_sw, stock_compete_sw = out_sw[0], out_sw[11]

    # Switching measure gets 20% of 100 = 20 units in 2009 (100% of Year-1 converted stock),
    # and incremental +10 units in 2010
    assert round(stock_total_sw["2009"], 6) == 20.0
    assert round(stock_compete_sw["2009"], 6) == 20.0
    assert round(stock_total_sw["2010"], 6) == 30.0
    assert round(stock_compete_sw["2010"], 6) == 10.0

    # Non-switching measure gets remaining (1 - 0.2) * 100 = 80 total units in 2009, with ONLY
    # 1/lifetime (1/10 = 10%) competed in 2009 (8.0 units, NOT all 80.0 units!)
    assert round(stock_total_stay["2009"], 6) == 80.0
    assert round(stock_compete_stay["2009"], 6) == 8.0
    assert round(stock_total_stay["2010"], 6) == 70.0
    assert round(stock_compete_stay["2010"], 6) == 7.0


def test_multi_fuel_heating_anchor_pools_oil_and_propane_onto_cooling(test_data):
    """Multi-fuel (distillate + LPG) measures apply separate hp_rates and pool onto cooling."""
    base_dir = os.getcwd()
    opts_dict = NullOpts().opts_dict
    hv = test_data["handyvars"]
    hf = test_data["handyfiles"]
    opts = test_data["opts"]
    hv.aeo_years = ["2009", "2010", "2011"]

    spec = {
        "name": "(R) ESTAR HP Pt. FS (Oth. Fs. Frn.)",
        "active": 1,
        "market_entry_year": 2009,
        "market_exit_year": 2012,
        "market_scaling_fractions": None,
        "market_scaling_fractions_source": None,
        "measure_type": "full service",
        "structure_type": ["existing"],
        "climate_zone": ["AIA_CZ1"],
        "bldg_type": ["single family home"],
        "fuel_type": {"primary": ["electricity", "distillate", "other fuel"], "secondary": None},
        "fuel_switch_to": "electricity",
        "htcl_tech_link": "furnace (distillate)",
        "end_use": {"primary": ["heating", "cooling"], "secondary": None},
        "technology": {
            "primary": ["furnace (distillate)", "furnace (LPG)", "central AC"],
            "secondary": None,
        },
        "retro_rate": 0.0,
    }
    m = Measure(base_dir, hv, hf, opts_dict, **spec)
    m.market_entry_year = 2009
    m.market_exit_year = 2012
    m.linked_htcl_tover = True
    m.linked_htcl_tover_anchor_eu = "heating"
    m.linked_htcl_tover_anchor_tech = "furnace (distillate)"
    m.linked_htcl_tover_anchor_techs = ["furnace (distillate)", "furnace (LPG)"]
    m.linked_htcl_tover_linked_tech = "central AC"

    sch = "Max adoption potential"
    m.markets[sch]["mseg_adjust"]["paired heat/cool mseg adjustments"] = {
        "original total stock": {},
        "adjusted total stock": {},
        "original competed stock": {},
        "adjusted competed stock": {},
        "cumulative captured stock": {},
        "cumulative competed stock": {},
        "heat pump conversions": {},
        "linked cost adjustments": {},
    }

    def _part(mskeys, stock_val, hp_r):
        stk_in = {yr: stock_val for yr in hv.aeo_years}
        return m.partition_microsegment(
            sch,
            None,
            mskeys,
            "",
            "residential",
            0,
            1,
            {"annual new": {"2009": 0, "2010": 0, "2011": 0},
             "total new": {"2009": 0, "2010": 0, "2011": 0}},
            stk_in,
            test_data["ok_energy_in"],
            test_data["ok_carb_in"],
            None,
            None,
            test_data["ok_base_cost_in"],
            test_data["ok_cost_meas_in"],
            test_data["ok_cost_energy_base_in"],
            test_data["ok_cost_energy_meas_in"],
            test_data["ok_relperf_in"],
            {"2009": 10, "2010": 10, "2011": 10},
            10,
            test_data["ok_ssconv_base_in"],
            test_data["ok_ssconv_meas_in"],
            test_data["ok_carbint_base_in"],
            test_data["ok_carbint_meas_in"],
            False,
            test_data["ok_tsv_scale_fracs_in"],
            None,
            opts,
            contrib_mseg_key="",
            ctrb_ms_pkg_prep=[],
            hp_rate=hp_r,
            retro_rate_mseg={"2009": 0.0, "2010": 0.0, "2011": 0.0},
            calc_sect_shapes="",
            lkg_fmeth_base=None,
            lkg_fmeth_meas=None,
            warn_list=[],
        )

    hp_oil = {
        "total": {"2009": 0.1, "2010": 0.1, "2011": 0.1},
        "competed": {"2009": 0.1, "2010": 0.1, "2011": 0.1},
    }
    hp_lpg = {
        "total": {"2009": 0.5, "2010": 0.5, "2011": 0.5},
        "competed": {"2009": 0.5, "2010": 0.5, "2011": 0.5},
    }

    # Case A: 10 oil furnaces (10% converted = 1) + 40 LPG furnaces (50% converted = 20)
    out_oil = _part(
        ("primary", "AIA_CZ1", "single family home", "distillate",
         "heating", "supply", "furnace (distillate)", "existing"),
        10.0, hp_oil,
    )
    out_lpg = _part(
        ("primary", "AIA_CZ1", "single family home", "other fuel",
         "heating", "supply", "furnace (LPG)", "existing"),
        40.0, hp_lpg,
    )
    out_cac = _part(
        ("primary", "AIA_CZ1", "single family home", "electricity",
         "cooling", "supply", "central AC", "existing"),
        50.0, "linked",
    )

    assert round(out_oil[0]["2009"], 6) == 1.0
    # LPG uses its own 0.5 rate (20.0 units), NOT oil's 0.1 rate (4.0 units)
    assert round(out_lpg[0]["2009"], 6) == 20.0
    # Paired CAC gets pooled share (1 + 20) / (10 + 40) = 21/50 * 50 = 21.0 units
    assert round(out_cac[0]["2009"], 6) == 21.0

    # Case B: Zero oil furnaces (like AZ) + 40 LPG furnaces -> paired CAC gets 0.5 * 40 = 20.0
    m.markets[sch]["mseg_adjust"]["paired heat/cool mseg adjustments"] = {
        "original total stock": {},
        "adjusted total stock": {},
        "original competed stock": {},
        "adjusted competed stock": {},
        "cumulative captured stock": {},
        "cumulative competed stock": {},
        "heat pump conversions": {},
        "linked cost adjustments": {},
    }
    _part(
        ("primary", "AIA_CZ1", "single family home", "distillate",
         "heating", "supply", "furnace (distillate)", "existing"),
        0.0, {k: {yr: 0.0 for yr in hv.aeo_years} for k in ["total", "competed"]},
    )
    _part(
        ("primary", "AIA_CZ1", "single family home", "other fuel",
         "heating", "supply", "furnace (LPG)", "existing"),
        40.0, hp_lpg,
    )
    out_cac_zero_oil = _part(
        ("primary", "AIA_CZ1", "single family home", "electricity",
         "cooling", "supply", "central AC", "existing"),
        40.0, None,
    )
    assert round(out_cac_zero_oil[0]["2009"], 6) == 20.0
