#!/usr/bin/env python3
from __future__ import annotations
import numpy
from numpy.linalg import LinAlgError
from collections import OrderedDict, defaultdict
import gzip
import pickle
from ast import literal_eval
from functools import lru_cache
import math
from argparse import ArgumentParser, ArgumentDefaultsHelpFormatter
import numpy_financial as npf
from scout.plots import run_plot
from scout.config import Config, FilePaths as fp
from scout.utils import JsonIO, PrintFormat as fmt, check_fraction_sums
import warnings
import itertools
import pandas as pd
import os

# Initialize a global tracking set for warning about exogenous heat pump rate calculations
_SHOWN_WARNINGS = set()


class UsefulInputFiles(object):
    """Class of input files to be opened by this routine.

    Attributes:
        glob_vars (str) = Global run settings from ecm_prep.
        msegs_in (JSON): Database of baseline microsegment stock/energy.
        meas_summary_data (tuple): High-level measure summary data.
        meas_compete_data (tuple): Contributing microsegment data needed
            for measure competition.
        meas_eff_fs_splt_data (tuple): Folder with data needed to determine the
            fuel splits of efficient case results for fuel switching measures.
        active_measures (str): Measures that are active for the analysis.
        meas_engine_out_ecms (tuple): Individual measure output summaries.
        meas_engine_out_agg (tuple): Portfolio output summaries.
        comp_fracs_out (tuple): Competition adjustment fractions (if required)
        cpi_data (tuple). Consumer Price Index (CPI) data.
        htcl_totals (tuple): Heating/cooling energy totals by climate zone,
            building type, and structure type.
        state_appl_regs (tuple): State/sub-state appliance restrictions inputs.
        codes (tuple): State/sub-state codes inputs.
        codes_lag (tuple): State-level deltas between latest vs. current enacted code.
        bps (tuple): State/sub-state BPS inputs.
        elec_conv_fracs (tuple): Exogenous rates of electrification, covering heating, water
            heating, cooking, drying, and other end uses.
    """

    def __init__(self, energy_out, regions, grid_decarb, high_data_ctr=False):
        self.glob_vars = fp.GENERATED / "glob_run_vars.json"
        self.meas_summary_data = fp.GENERATED / "ecm_prep.json"
        self.meas_compete_data = fp.ECM_COMP
        self.meas_eff_fs_splt_data = fp.EFF_FS_SPLIT
        self.active_measures = fp.GENERATED / "run_setup.json"
        self.meas_engine_out_ecms = fp.RESULTS / "ecm_results.json"
        self.meas_engine_out_agg = fp.RESULTS / "agg_results.json"
        self.comp_fracs_out = fp.RESULTS / "comp_fracs.json"
        self.cpi_data = fp.CONVERT_DATA / "cpi.csv"
        self.state_appl_regs = fp.SUB_FED / "appl_regs.csv"
        self.codes = fp.SUB_FED / "codes.csv"
        self.codes_lag = fp.SUB_FED / "codes_lag.csv"
        self.bps = fp.SUB_FED / "bps.csv"
        # Use the stock/energy files built from the High Electricity Demand (data center
        # growth) side case (file names appended with '_hdc') when requested
        hdc = "_hdc" if high_data_ctr else ""
        # Set heating/cooling energy totals file conditional on: 1) regional
        # breakout used, and 2) whether site energy data, source energy data
        # (fossil equivalent site-source conversion), or source energy data
        # (captured energy site-source conversion) are needed
        if regions == "AIA":
            self.msegs_in = fp.STOCK_ENERGY / f"mseg_res_com_cz{hdc}.json"
            if energy_out[0] == "site":
                self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals-site{hdc}.json"
            elif energy_out[0] == "fossil_equivalent":
                # Further condition the file based on whether a high grid
                # decarb case has been selected by the user
                if grid_decarb is True:
                    self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals_decarb{hdc}.json"
                else:
                    self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals{hdc}.json"
            elif energy_out[0] == "captured":
                self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals-ce{hdc}.json"
            else:
                raise ValueError(
                    "Unsupported user option type (site, source "
                    "(fossil fuel equivalent), and source (captured "
                    "energy) are currently supported)")
        elif regions == "EMM":
            self.msegs_in = fp.STOCK_ENERGY / f"mseg_res_com_emm{hdc}.gz"
            if energy_out[0] == "site":
                self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals-site_emm{hdc}.json"
            elif energy_out[0] == "fossil_equivalent":
                # Further condition the file based on whether a high grid
                # decarb case has been selected by the user
                if grid_decarb is True:
                    self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals_emm_decarb{hdc}.json"
                else:
                    self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals_emm{hdc}.json"
            elif energy_out[0] == "captured":
                self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals-ce_emm{hdc}.json"
            else:
                raise ValueError(
                    "Unsupported user option type (site, source "
                    "(fossil fuel equivalent), and source (captured "
                    "energy) are currently supported)")
        elif regions == "State":
            self.msegs_in = fp.STOCK_ENERGY / f"mseg_res_com_state{hdc}.gz"
            if energy_out[0] == "site":
                self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals-site_state{hdc}.json"
            elif energy_out[0] == "fossil_equivalent":
                self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals_state{hdc}.json"
            elif energy_out[0] == "captured":
                self.htcl_totals = fp.STOCK_ENERGY / f"htcl_totals-ce_state{hdc}.json"
            else:
                raise ValueError(
                    "Unsupported user option type (site, source "
                    "(fossil fuel equivalent), and source (captured "
                    "energy) are currently supported)")
        else:
            raise ValueError("Unsupported regional breakout (" + regions + ")")
        # Use the user-specified grid_decarb flag and energy
        # calculation method to determine which site-source
        # conversions to select
        if grid_decarb is not False:
            self.ss_data = fp.CONVERT_DATA / "site_source_co2_conversions-100by2035.json"
        elif energy_out[0] == "captured":
            self.ss_data = fp.CONVERT_DATA / "site_source_co2_conversions-ce.json"
        else:
            self.ss_data = fp.CONVERT_DATA / f"site_source_co2_conversions{hdc}.json"
        # Use the user-specified grid_decarb flag and region selection
        # to select the correct electricity price and CO2 intensity data
        if regions == 'EMM':
            if grid_decarb is not False:
                self.elec_price_co2 = fp.CONVERT_DATA / "emm_region_emissions_prices-100by2035.json"
            else:
                self.elec_price_co2 = fp.CONVERT_DATA / f"emm_region_emissions_prices{hdc}.json"
        elif regions == 'State':
            self.elec_price_co2 = fp.CONVERT_DATA / f"state_emissions_prices{hdc}.json"
        else:
            if grid_decarb is not False:
                self.elec_price_co2 = fp.CONVERT_DATA / "site_source_co2_conversions-100by2035.json"
            else:
                if energy_out[0] == 'captured':
                    self.elec_price_co2 = fp.CONVERT_DATA / "site_source_co2_conversions-ce.json"
                else:
                    self.elec_price_co2 = fp.CONVERT_DATA / f"site_source_co2_conversions{hdc}.json"
        self.elec_conv_fracs = fp.CONVERT_DATA / "hp_convert_rates.json"


class UsefulVars(object):
    """Class of variables that are used globally across functions.

    Attributes:
        adopt_schemes (list): Possible consumer adoption scenarios.
        retro_rate (float): Rate at which existing stock is retrofitted.
        aeo_years (list) = Modeling time horizon.
        discount_rate (float): General rate to use in discounting cash flows.
        com_timeprefs (dict): Time preference premiums for commercial adopters.
        adj_vars (list): Variables for which unique competition adjustments are needed.
        mast_vars (list): Variables to provide high-level outputs for.
        brk_vars (list): Variables to provide output breakouts for (depends on user input).
        brk_mast_map (dict): Mapping between variable names in breakouts and high-level outputs.
        out_break_czones (OrderedDict): Maps measure climate zone names to
            the climate zone categories used in summarizing measure outputs.
        out_break_bldgtypes (OrderedDict): Maps measure building type names to
            the building sector categories used in summarizing measure outputs.
        out_break_enduses (OrderedDict): Maps measure end use names to
            the end use categories used in summarizing measure outputs.
        out_break_fuels (OrderedDict): Maps measure fuel types to fuel type
            categories used in summarizing measure outputs.
        out_break_eus_w_fsplits (List): List of end use categories that
            would potentially apply across multiple fuels.
        resist_ht_tech (list): Flag for resistance-based heating technology.
        res_bldg_types (list): Residential microsegment building type names.
        com_bldg_types (list): Commercial microsegment building type names.
        regions (str): Regions to use in geographically breaking out the data.
        region_inout_namepairs (dict): Input/output region name pairs.
        common_cost_yr (str) = Common year for all cost calculations.
        cost_convert (dict) = Conversions between cost year for various cost
            metrics (stock, energy, carbon) and common cost year.
    """

    def __init__(self, handyfiles, opts, brk_vars, brkout, regions, state_appl_regs, codes, bps,
                 exog_rates):
        # Pull in global variable settings from ecm_prep
        gvars = JsonIO.load_json(handyfiles.glob_vars)
        self.adopt_schemes = gvars["adopt_schemes"]
        self.retro_rate = gvars["retro_rate"]
        self.aeo_years = gvars["aeo_years"]
        self.discount_rate = gvars["discount_rate"]
        self.adj_vars = ["stock", "energy", "carbon", "energy cost", "capital cost"]
        # Pre-compute the subset of adj_vars used in delay_entry_adj dicts
        # (avoid rebuilding on every compete_adj call where delay_entry_adj is True)
        self.delay_adj_vars = ["energy", "carbon", "energy cost"]
        self.mast_vars = ["stock", "energy", "carbon", "cost"]
        self.brk_vars = brk_vars
        # Pre-compute filtered subsets used in hot inner loops to avoid
        # repeated list comprehensions on every compete_adj call
        self.cost_brk_vars = [x for x in brk_vars if "cost" in x]
        self.brk_mast_map = {"stock": "stock", "energy": "energy", "carbon": "carbon",
                             "energy cost": ["cost", "energy"], "capital cost": ["cost", "stock"]}
        self.out_break_czones = gvars["out_break_czones"]
        self.out_break_bldgtypes = gvars["out_break_bldg_types"]
        self.out_break_enduses = gvars["out_break_enduses"]
        self.out_break_fuels = gvars["out_break_fuels"]
        self.out_break_eus_w_fsplits = gvars["out_break_eus_w_fsplits"]
        self.resist_ht_tech = [
            "elec_boiler", "electric_res-heat", "resistance heat"]
        self.res_bldg_types = [
            "single family home", "multi family home", "mobile home"]
        self.com_bldg_types = [
            "assembly", "education", "food sales", "food service",
            "health care", "lodging", "large office", "small office",
            "mercantile/service", "warehouse", "other", "unspecified"]
        # is added to the commercial time preferences below to determine consumer choice
        risk_free_rate = 0.047
        # Set commercial time prefs and region in/out name pairs as unique
        # attributes for the UsefulVars class in run.py
        self.com_timeprefs = {
            "rates": [x + risk_free_rate for x in [10.0, 1.0, 0.45, 0.25, 0.15, 0.065, 0.0]],
            "distributions": {
                "heating": {
                    key: [0.263, 0.236, 0.198, 0.187, 0.097, 0.017, 0.002]
                    for key in self.aeo_years},
                "cooling": {
                    key: [0.233, 0.225, 0.174, 0.178, 0.105, 0.075, 0.01]
                    for key in self.aeo_years},
                "ventilation": {
                    key: [0.264, 0.236, 0.197, 0.187, 0.097, 0.017, 0.002]
                    for key in self.aeo_years},
                "lighting": {
                    key: [0.256, 0.24, 0.20, 0.189, 0.075, 0.019, 0.021]
                    for key in self.aeo_years},
                "water heating": {
                    key: [0.262, 0.262, 0.213, 0.164, 0.087, 0.01, 0.002]
                    for key in self.aeo_years},
                "cooking": {
                    key: [0.259, 0.263, 0.215, 0.165, 0.084, 0.011, 0.003]
                    for key in self.aeo_years},
                "refrigeration": {
                    key: [0.258, 0.263, 0.215, 0.164, 0.085, 0.012, 0.003]
                    for key in self.aeo_years}}}

        self.region_inout_namepairs = {
            "AIA": [
                ('AIA CZ1', 'AIA_CZ1'), ('AIA CZ2', 'AIA_CZ2'),
                ('AIA CZ3', 'AIA_CZ3'), ('AIA CZ4', 'AIA_CZ4'),
                ('AIA CZ5', 'AIA_CZ5')],
            "EMM": [(x, x) for x in [
                'TRE', 'FRCC', 'MISW', 'MISC', 'MISE', 'MISS',
                'ISNE', 'NYCW', 'NYUP', 'PJME', 'PJMW', 'PJMC',
                'PJMD', 'SRCA', 'SRSE', 'SRCE', 'SPPS', 'SPPC',
                'SPPN', 'SRSG', 'CANO', 'CASO', 'NWPP', 'RMRG', 'BASN']],
            "State": [(x, x) for x in [
                'AL', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'DC', 'FL',
                'GA', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME',
                'MD', 'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH',
                'NJ', 'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI',
                'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI',
                'WY']]}
        # Import CPI data to use in cost conversions
        try:
            cpi = numpy.genfromtxt(
                handyfiles.cpi_data,
                names=True, delimiter=',',
                dtype=[('DATE', 'U10'), ('VALUE', '<f8')])
            # Ensure that consumer price date is in expected format
            if len(cpi['DATE'][0]) != 10:
                raise ValueError("CPI date format should be YYYY-MM-DD")
        except ValueError as e:
            raise ValueError(
                "Error reading in '" +
                handyfiles.cpi_data + "': " + str(e)) from None
        # Set present year for cost conversions (based on AEO data vintage)
        yr_before_current = str(int(self.aeo_years[0]) - 1)
        # Years of the baseline stock cost, energy cost, and carbon cost data
        # Note that energy cost data are already adjusted to the year before current in ecm_prep.
        # *** Note: stock/carbon cost units could eventually be pulled from baseline data files
        # rather than hardcoded ***
        cost_yrs = {"stock": "2022", "energy": yr_before_current, "carbon": yr_before_current}
        # Desired common cost year; use year previous to current one to
        # ensure that full year of CPI data is available for averaging
        self.common_cost_yr = yr_before_current
        # Initialize dict of conversions to reach common cost basis
        self.cost_convert = {key: None for key in cost_yrs.keys()}
        # Find array of rows in CPI dataset associated with current year
        cpi_row_cmn = [
            x[1] for x in cpi if self.common_cost_yr in x['DATE']]
        # If year is not found in CPI data, default to last available
        # CPI index value in the dataset; otherwise, average across all
        # values for that year
        if len(cpi_row_cmn) == 0:
            cpi_row_cmn = cpi[-1][1]
        else:
            cpi_row_cmn = numpy.mean(cpi_row_cmn)
        # Loop through each metric and develop conversions of costs between
        # year of costs for given metric and common cost year developed above
        for metr in cost_yrs.keys():
            # Find array of rows in CPI dataset associated with the metric
            # cost year
            cpi_row_metr = [x[1] for x in cpi if cost_yrs[metr] in x['DATE']]
            # If year is not found in CPI data, default to last
            # available CPI index value in the dataset; otherwise, average
            # across all values for that year
            if len(cpi_row_metr) == 0:
                cpi_row_metr = cpi[-1][1]
            else:
                cpi_row_metr = numpy.mean(cpi_row_metr)
            # Calculate ratio of metric year CPI index to common year CPI index
            self.cost_convert[metr] = cpi_row_cmn / cpi_row_metr

        # Import/finalize input data on sub-federal appliance regulations, codes, and BPS
        # if state regions are used
        state_vars, state_vars_vals = [
            ["state_appl_regs", "codes", "bps"], [state_appl_regs, codes, bps]]
        if regions == "State":
            self.import_state_data(handyfiles, state_vars, state_vars_vals)
        else:
            for k in state_vars:
                setattr(self, k, None)
        # Record whether exogenous HP conversion rates are active for downstream Code/BPS checks
        self.exog_rates = exog_rates
        # Initialize conversion fraction output; only calculate and write out conversion fractions
        # for scenarios run with endogenous electrification calculations
        if opts.write_elec_conv_fracs and not exog_rates:
            # Shorthand for warning for tracking purposes
            warning_key = "exogenous_switching_rates"
            # Warn user if technical potential outputs are desired; rates will only be produced
            # for max adoption potential; do not show warning if it has already been shown
            if "Technical potential" in self.adopt_schemes and warning_key not in _SHOWN_WARNINGS:
                warnings.warn(
                    "WARNING: Exogenous rates of electric switching are desired by user for "
                    "a run with both Technical potential and Max adoption potential cases. Rates "
                    "will be generated based on Max adoption potential results only.")
                # Add to warning tracking
                _SHOWN_WARNINGS.add(warning_key)
            # Set list of possible regions based on output breakout information
            conversion_regions = self.out_break_czones.keys()
            # Set list of possible building types based on output breakout information
            conversion_bldg_types = ["residential", "commercial"]
            # Set list of possible fuels to include in conversion dict; base this on fuel
            # breakout categories in Scout, to ensure that later when those breakout categories
            # are used to assessed the affects of codes/BPS, those effects can be mapped into
            # this conversion dict; report in lower case to match other reporting for this dict
            conversion_fuels = [x.lower() for x in self.out_break_fuels.keys()]
            # Set list of possible building/equipment vintages
            conversion_vintages = ["new", "existing"]
            # Set list of possible end uses to include in conversion dict. Note inclusion of
            # 'other' fossil technologies (includes, e.g., generators, grills, manufacturing)
            self.conversion_eus = ["heating", "water heating", "drying", "cooking", "other"]
            # Develop the base structure of the dict containing the conversion information
            conversion_struct = {
                reg: {bldg: {fuel: {eu: {vint: {
                    yr: {"all": 0, "converted": 0} for yr in self.aeo_years}
                    for vint in conversion_vintages} for eu in self.conversion_eus}
                    for fuel in conversion_fuels} for bldg in conversion_bldg_types}
                for reg in conversion_regions}
            # Separate conversion data as portion of the total and competed stock (e.g., total
            # conversion percentage vs. converted sales percentage)
            self.conversion_fracs = {
                x: _fast_copy_nested_dict(conversion_struct) for x in ["total", "competed"]}
        else:
            self.conversion_fracs, self.conversion_fuels, self.conversion_eus = (
                None for n in range(3))

        # Pre-build the all_fuel / no_fuel year dicts that compete_adj_dicts
        # reconstructs on every call (they are the same for every call once the
        # AEO year list is known).
        self.all_fuel_tpl = {yr: 1 for yr in self.aeo_years}
        self.no_fuel_tpl = {yr: 0 for yr in self.aeo_years}
        # Pre-build the blank results_brk_vars template used in compete_adj_dicts;
        # all values are None so no deepcopy is needed – dict.copy() is sufficient.
        self.results_brk_vars_tpl = {
            var: ({"baseline": None, "efficient": None} if var == "stock" else
                  {"baseline": None, "efficient": None, "savings": None})
            for var in self.brk_vars}

    @staticmethod
    def validate_state_fractions(k, scn_name, rows, origins):
        """Raise an error if fractions below 1 overlap in a segment/year and sum above 1.

        Rows are checked for the reference case alone and then for the full scenario. Appliance
        regulations are segmented by state/building/vintage/fuel/end use/tech (tech of 'all'
        overlaps any tech); codes and BPS by state, building type, and policy type (state vs.
        local). All are in effect from their start year onward. Appliance regulation rows that
        share a jurisdiction are cumulative stages of one policy, of which only the latest counts,
        and 'state' rows are statewide targets that include (rather than add to) the local rows.

        Args:
            k (str): Input type, e.g., 'appl_regs', 'codes' or 'bps'.
            scn_name (str): Scenario name.
            rows (list): Exploded input rows.
            origins (list): Scenario each row came from (aligned with rows).
        """
        # Segment keys differ by input type; for appl_regs, a tech of 'all' (segment index 5)
        # overlaps any tech
        if "appl_regs" in k:
            seg_keys, wild = ["reg", "bldg", "vint", "fuel", "eu", "tech"], (5,)
        else:
            seg_keys, wild = ["reg", "bldg", "regu_type"], ()
        # Entry format: (segment, start year, end year, fraction, origin[, jurisdiction, type]),
        # where origin is the scenario the row came from ('reference' or the scenario name); it is
        # used only to check the reference alone first and to label rows in the error message.
        # Codes/BPS: the policy type (state or local) is the last element of the segment key, so
        # state-type and local-type rows are checked separately (the former complement the latter).
        # Appl. regs: jurisdiction and type are the optional trailing elements after origin; they
        # are not part of the segment key and are read by check_fraction_sums to decide which rows
        # count toward the sum.
        entries = [(tuple(r[x] for x in seg_keys), r["start_yr"], r.get("end_yr"),
                    r["apply_frac"], o) + (
                   (r["jurisdiction"], r["regu_type"]) if "appl_regs" in k else ())
                   for r, o in zip(rows, origins)]
        # Check the reference rows alone first so that their problems are not blamed on a scenario
        check_fraction_sums([e for e in entries if e[4] == "reference"], k + ".csv", "reference",
                            wild=wild)
        # Then check reference plus scenario rows together
        if scn_name != "reference":
            check_fraction_sums(entries, k + ".csv", scn_name, wild=wild)

    def import_state_data(self, handyfiles, state_vars, state_vars_vals):
        """Import and further prepare sub-federal adoption driver data.

        Args:
            handyfiles (object): File paths.
            state_vars (list): State-level adoption drivers to read in data for.
            state_vars_vals (list): User settings for the state-level adoption drivers.
        """

        # State-level adoption inputs: additional appliance regulations, codes, and BPS
        for k_ind, k in enumerate(state_vars):
            # Pull the scenario name to use for the current variable
            scn_name = state_vars_vals[k_ind]
            # Scenario for variable is set to None; move to next input
            if not scn_name:
                setattr(self, k, None)
                continue
            # Try importing state-level adoption input data; if not available, set to empty list
            try:
                # Read in variable-specific data
                state_regs_dat = pd.read_csv(getattr(handyfiles, k))
                # Drop rows where all elements are NaN
                state_regs_dat = state_regs_dat.dropna(how="all")
                # Drop trailing unnamed columns that may have been created by spreadsheet exports
                state_regs_dat = state_regs_dat[
                    [c for c in state_regs_dat.columns if not c.startswith("Unnamed")]]
                # Filter by scenario: anchor on ref. case and add incremental rows for other scns.,
                # except standalone scenarios ('reference', 'aeo', 'fossil')
                if scn_name in ["reference", "aeo", "fossil"]:
                    state_regs_dat = state_regs_dat[state_regs_dat["scenario"] == scn_name]
                else:
                    state_regs_dat = pd.concat([
                        state_regs_dat[state_regs_dat["scenario"] == "reference"],
                        state_regs_dat[state_regs_dat["scenario"] == scn_name]],
                        ignore_index=True)
                # Drop duplicate rows across scenarios if any identical rows exist (reference rows
                # are listed first and are kept), tracking which scenario each remaining row is from
                state_regs_dat = state_regs_dat.drop_duplicates(
                    subset=[c for c in state_regs_dat.columns if c != "scenario"]).reset_index(
                    drop=True)
                row_origins = state_regs_dat["scenario"].tolist()
                # Remove scenario column from df after filtering
                state_regs_dat = state_regs_dat.drop("scenario", axis=1)
                # Initialize segment-specific list of state-level inputs
                state_dat_init, state_dat_origins = [], []
                for index, row in state_regs_dat.iterrows():
                    # Set applicable state(s), building type(s)
                    state, bldg = [
                        [x.strip()] if "," not in x else [y.strip() for y in x.split(",")]
                        for x in [row["state(s)"], row["building type(s)"]]]
                    # Set start year and applicability fraction
                    if "appl_regs" in k:
                        start_yr, apply_frac = [
                            [row["start year"]], [row["applicable fraction"]]]
                        # Jurisdiction (or program) that the row is a stage of; rows that share
                        # one are cumulative stages of the same policy (blank if not specified)
                        jurisdiction = row.get("jurisdiction")
                        jurisdiction = [
                            None if not isinstance(jurisdiction, str) or not jurisdiction.strip()
                            else jurisdiction.strip()]
                        # Policy type: a 'state' row is a statewide target that already includes
                        # any local programs in the same segment (the engine nets them out), while
                        # a 'local' row is an additive program; blank rows are treated as 'local'
                        regu_type = row.get("type")
                        regu_type = (
                            None if not isinstance(regu_type, str) or not regu_type.strip()
                            else regu_type.strip().lower())
                        if regu_type not in [None, "state", "local"]:
                            raise ValueError(
                                "Invalid type '{}' in appl_regs.csv: use 'state' or "
                                "'local'".format(regu_type))
                        regu_type = [regu_type]
                    else:
                        start_yr = [row["start year"]]
                        end_yr_val = row["end year"] if "end year" in row else None
                        end_yr = [None if pd.isna(end_yr_val) else int(end_yr_val)]
                        apply_frac = [row["applicable fraction"]]
                        regu_type = [row["type"]]
                        jurisdiction_val = row["jurisdiction"] if "jurisdiction" in row else None
                        if pd.isna(jurisdiction_val):
                            jurisdiction_val = None
                        jurisdiction = [jurisdiction_val]
                        # Set local or state policy based on apply fraction if not otherwise spec'd
                        if not regu_type or not isinstance(regu_type[0], str):
                            if isinstance(apply_frac, list) and apply_frac[0] > 0.5:
                                regu_type = ["state"]
                            else:
                                regu_type = ["local"]
                    # Handle blank applicability factor input
                    if pd.isna(apply_frac[0]):
                        apply_frac = [1]
                    # If start year is None, set to first year in modeling horizon
                    if pd.isna(start_yr[0]):
                        start_yr = [int(self.aeo_years[0])]
                    # If start year is before data in year range, set to earliest year in range
                    elif str(int(start_yr[0])) not in self.aeo_years:
                        start_yr = [int(self.aeo_years[0])]
                    # Otherwise ensure that start year is an integer
                    else:
                        start_yr = [int(start_yr[0])]
                    # Check for all states (e.g., a federal policy) or a bundle of U.S. Climate
                    # Alliance (UCSA) states (note that HI is included in the USCA but not currently
                    # run in Scout simulations, add in subsequently; AK also currently excluded)
                    if len(state) == 1 and state[0] == "all":
                        state = [
                            'AL', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'DC', 'FL',
                            'GA', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME',
                            'MD', 'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH',
                            'NJ', 'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI',
                            'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY']
                    elif len(state) == 1 and state[0].lower() == "usca":
                        state = ["AZ", "CA", "CO", "CT", "DE", "IL", "ME", "MD", "MA", "MI",
                                 "MN", "NJ", "NM", "NY", "NC", "OR", "PA", "RI", "VT", "WA", "WI"]
                    # Remove 'unspecified' from building types if present (not supported)
                    bldg = [x for x in bldg if x != "unspecified"]
                    # Set flags for the presence of 'all' building entry to fill out
                    all_bldg_entries = ["all", "all residential", "all commercial"]
                    # Set lists of all residential and commercial building types (note: this could
                    # eventually be set as a UsefulVars() attribute in ecm_prep and pulled
                    # from that module to ensure consistency)
                    all_res = ["single family home", "multi family home", "mobile home"]
                    # Note: exclude 'unspecified' from being affected by state-level drivers
                    all_com = ["assembly", "education", "food sales", "food service",
                               "health care", "lodging", "large office", "small office",
                               "mercantile/service", "warehouse", "other"]
                    # Initialize flags as false for whether or not all res. or com. building types
                    # need to be filled out
                    all_res_flag, all_com_flag = (False for n in range(2))
                    # Loop through all entries in building type input; when encountering an 'all'
                    # entry for res./com., flag it for further processing
                    for b_ind, b in enumerate(bldg):
                        # Flag 'all' building type entries for res./com. separately
                        if b in ["all", "all residential"]:
                            all_res_flag = True
                        elif b in ["all", "all commercial"]:
                            all_com_flag = True
                    # Fill out the building types while removing original "all" entries
                    for ind_flg, flg in enumerate([all_res_flag, all_com_flag]):
                        if flg and ind_flg == 0:
                            bldg = [b for b in bldg if b not in all_bldg_entries] + all_res
                        elif flg:
                            bldg = [b for b in bldg if b not in all_bldg_entries] + all_com

                    # Set variable-specific parameters

                    # Appliance regulations: unique vintage, fuel, end use, and tech columns
                    if "appl_regs" in k:
                        vint, fuel, eu, tech = [
                            [x.strip()] if "," not in x else [y.strip() for y in x.split(",")]
                            for x in [row["building vintage(s)"], row["fuel type(s)"],
                                      row["end use(s)"], row["tech(s)"]]]
                        # Fill out 'all' entries for building vintage
                        if len(vint) == 1 and vint[0] == "all":
                            vint = ["new", "existing"]
                        # Fill out 'all' entries for fuel type
                        if len(fuel) == 1 and fuel[0] in ["all fossil", "all"]:
                            fuel = ["natural gas", "distillate", "other fuel"]
                        # Fill out 'all' entries for end use
                        if len(eu) == 1 and eu[0] in ["all fossil", "all"]:
                            eu = ["heating", "water heating", "cooking", "drying"]
                        params = [x for x in [
                            state, bldg, vint, fuel, eu, tech, start_yr, apply_frac,
                            jurisdiction, regu_type]]
                        fields = [
                            "reg", "bldg", "vint", "fuel", "eu", "tech", "start_yr", "apply_frac",
                            "jurisdiction", "regu_type"]
                    # Codes and BPS: unique onsite restrictions and energy reduction columns
                    else:
                        # Ensure that all states are present in output breakout categories
                        state = [x for x in state if x in self.out_break_czones.keys()]
                        vint, fuel, eu, tech = [None for n in range(4)]
                        # Translate Scout input building types (which the user specifies in the
                        # CSV for code/BPS settings) to the output breakouts types that will be
                        # used in assessing and reporting code/BPS measures
                        bldg_fin = []
                        # Loop through all input building types and map to output breakout types
                        for b in bldg:
                            # Flag vintage to associate with building type based on whether a code
                            # or a BPS
                            if "codes" in k:
                                bldg_vint = "new"
                            else:
                                bldg_vint = "existing"
                            # Find the output breakout building type/vintage that maps to the input
                            # building type/vintage
                            bldg_fin.extend([
                                x[0] for x in self.out_break_bldgtypes.items() if
                                b in x[1] and bldg_vint in x[1]])
                        # Ensure that there are no duplicate building types in result
                        bldg_fin = numpy.unique(bldg_fin)
                        # Onsite restrictions apply to both codes and BPS
                        onsite_reduce = [row["onsite pct fossil reduction"]]
                        # Finalize onsite reduction
                        if pd.isna(onsite_reduce[0]):
                            onsite_reduce = [0]
                        if "codes" in k:
                            # Find flags for energy gains from updating code to latest, as
                            # well as energy gains from stretch code adoption (if applicable)
                            lag_pct_reduce = [row["energy index improvement"]]
                            strtch_pct_reduce = [row["stretch pct improvement"]]
                            # Finalize stretch reduction if blank
                            if pd.isna(strtch_pct_reduce[0]):
                                strtch_pct_reduce = [0]
                            params = [
                                state, bldg_fin, onsite_reduce, lag_pct_reduce, strtch_pct_reduce,
                                start_yr, end_yr, apply_frac, regu_type, jurisdiction]
                            fields = [
                                "reg", "bldg", "onsite_reduce", "lag_reduce", "stretch_reduce",
                                "start_yr", "end_yr", "apply_frac", "regu_type", "jurisdiction"]
                        elif "bps" in k:
                            # Find EUI reduction targets and year to benchmark those targets
                            # against
                            eui_pct_reduce = [row["EUI pct reduction"]]
                            eui_bnch_yr = [row["EUI benchmark year"]]
                            # Finalize EUI reduction and benchmark
                            if pd.isna(eui_pct_reduce[0]):
                                eui_pct_reduce = [0]
                            if pd.isna(eui_bnch_yr[0]):
                                eui_bnch_yr = [None]
                            # BPS do not support end years (a BPS that is repealed is omitted from
                            # the input file instead)
                            if "end year" in row and not pd.isna(row["end year"]):
                                raise ValueError(
                                    "End years are not supported in bps.csv: omit the row instead")
                            params = [
                                state, bldg_fin, onsite_reduce, eui_pct_reduce, eui_bnch_yr,
                                start_yr, apply_frac, regu_type, jurisdiction]
                            fields = [
                                "reg", "bldg", "onsite_reduce", "eui_pct_reduce", "eui_bench_yr",
                                "start_yr", "apply_frac", "regu_type", "jurisdiction"]
                    # Iterate all expanded parameter info. into a list with every possible
                    # combination of each parameter; rows are dicts keyed by field name such that
                    # downstream code does not depend on column positions
                    iterable = [dict(zip(fields, x)) for x in itertools.product(*params)]

                    # In the codes case, further iterate through each row in the iterable
                    # and pull in additional data concerning specific energy gains by updating to
                    # the latest code edition in each state
                    if "codes" in k:
                        # Read in potential energy gains from reductions in lag in code adoption
                        # by state/building type
                        lag_potentials = pd.read_csv(handyfiles.codes_lag)
                        # Loop through the iterable rows and update the information
                        for ind_r, row_it in enumerate(iterable):
                            # Determine applicable state and building type of the row to use
                            # in pulling potential energy gain data (potential energy gains are
                            # broken out in the data by state and residential vs. commercial)
                            state_row, bldg_row = row_it["reg"], row_it["bldg"]
                            if bldg_row in ["single family home", "mobile home",
                                            "multi family home"]:
                                bldg_row = "residential"
                            else:
                                bldg_row = "commercial"
                            # Find flag for whether or not a code update to latest
                            # edition is assumed (original inputs can be 'none', 'stretch', or
                            # 'adopt current'), where latter two flag an update. Handle case where
                            # cell was left blank
                            flag_code_update = any(
                                [isinstance(row_it["lag_reduce"], str) and
                                 x in row_it["lag_reduce"] for x in ["current", "stretch"]])
                            # If there is a code update flag, find the potential energy gain
                            # value from updating the code, for the current state and building type
                            if flag_code_update:
                                flag_code_update = lag_potentials[
                                    (lag_potentials["State"] == state_row) &
                                    (lag_potentials["Bldg Type"] == bldg_row)][
                                    "Lag Potential"].iloc[0]
                            # Otherwise, set value to zero
                            else:
                                flag_code_update = 0
                            # Reset to value in original iterable row
                            iterable[ind_r]["lag_reduce"] = flag_code_update
                    # Update segment-specific list of state-level inputs and reset attribute
                    state_dat_init.extend(iterable)
                    state_dat_origins.extend([row_origins[index]] * len(iterable))
                # Ensure that partial applicable fractions never sum above 1 for a segment/year
                self.validate_state_fractions(k, scn_name, state_dat_init, state_dat_origins)
                # Finalize data if not empty list
                setattr(self, k, state_dat_init if state_dat_init else None)

            except FileNotFoundError:
                # Set segment-specific list of state-level inputs to empty list
                setattr(self, k, None)


class Codes_BPS_Measure(object):
    """Class representing code/BPS measures.

    Attributes:
        reg_brk (list): Applicable region breakouts for the measure.
        bldg_vnt_brk (list): Applicable building type/vintage breakouts for the measure.
        end_use_brk (list): Applicable end use breakouts for the measure.
        markets (dict): Data grouped by adoption scheme on:
            a) 'master_mseg': a measure's master market microsegments (stock,
               energy, carbon, cost),
            b) 'mseg_out_break': master microsegment breakdowns by key
               variables (climate zone, building class, end use, fuel),
        savings (dict): Energy, carbon, and stock, energy, and carbon cost
            savings for measure over baseline technology case.
        gap_wts (dict): Data used to calculate portions of Scout/AEO msegs that
            ComStock load shapes do not cover.
    """

    def __init__(self, handyvars, name, report_stk_units, report_stk_costs):
        self.name = name
        self.reg_brk, self.bldg_vnt_brk, self.end_use_brk = ([] for n in range(3))
        self.markets, self.savings = ({} for n in range(2))
        # Loop through adoption schemes and initialize measure markets and savings
        for adopt_scheme in handyvars.adopt_schemes:
            self.markets[adopt_scheme] = OrderedDict([(
                "master_mseg", OrderedDict([(
                    "stock", {
                        "total": {
                            "all": {}, "measure": {}}}),
                    (
                    "energy", {
                        "total": {
                            "baseline": {}, "efficient": {}}}),
                    (
                    "carbon", {
                        "total": {
                            "baseline": {}, "efficient": {}}}),
                    (
                    "cost", {
                        "stock": {
                            "total": {
                                "baseline": {}, "efficient": {}}},
                        "energy": {
                            "total": {
                                "baseline": {}, "efficient": {}}},
                        "carbon": {
                            "total": {
                                "baseline": {}, "efficient": {}}}})]))])
            self.savings[adopt_scheme] = {
                "stock": {"cost savings": {}},
                "energy": {"savings": {}, "cost savings": {}},
                "carbon": {"savings": {}}}

        # Establish a dictionary nested by output breakout categories (region, building type/
        # vintage, end use) with blank values at terminal leaf nodes; this dict will
        # eventually store broken out results data for the codes/BPS measure
        # Determine all possible outcome category combinations
        out_levels = [
            handyvars.out_break_czones.keys(), handyvars.out_break_bldgtypes.keys(),
            handyvars.out_break_enduses.keys()]
        out_levels_keys = list(itertools.product(*out_levels))
        # Create dictionary using outcome category combinations as key chains
        out_break_in = OrderedDict()
        for kc in out_levels_keys:
            current_level = out_break_in
            for ind, elem in enumerate(kc):
                # If fuel splits are desired and applicable for the current
                # end use breakout, add the fuel splits to the dict vals
                if len(handyvars.out_break_fuels.keys()) != 0 and (
                        elem in handyvars.out_break_eus_w_fsplits) and \
                        elem not in current_level:
                    current_level[elem] = OrderedDict(
                        [(x, OrderedDict()) for x in
                         handyvars.out_break_fuels.keys()])
                # Otherwise, set dict vals to another empty dict
                elif elem not in current_level:
                    current_level[elem] = OrderedDict()
                current_level = current_level[elem]

        # Loop through adoption schemes and initialize measure breakouts
        for adopt_scheme in handyvars.adopt_schemes:
            # Add energy, carbon, energy cost and possibly stock/stock cost breakouts
            # Use _fast_copy_nested_dict: out_break_in has only empty-dict leaf nodes
            # so no numpy arrays are present and this is safe and fast.
            self.markets[adopt_scheme]["mseg_out_break"] = {key: {
                "baseline": _fast_copy_nested_dict(out_break_in),
                "efficient": _fast_copy_nested_dict(out_break_in),
                "savings": _fast_copy_nested_dict(out_break_in)}
                for key in handyvars.brk_vars}
        # Initialize gap weights (may or may not be needed, depending on user settings)
        self.gap_wts = {}


class Measure(object):
    """Class representing individual efficiency measures.

    Attributes:
        **kwargs: Arbitrary keyword arguments used to fill measure attributes
            from an input dictionary.
        update_results (dict): Flags markets, savings, and financial metric
            outputs that have yet to be finalized by the analysis engine.
        eff_fs_splt (tuple): Data needed to determine the fuel splits of
            efficient case results for fuel switching measures.
        markets (dict): Data grouped by adoption scheme on:
            a) 'master_mseg': a measure's master market microsegments (stock,
               energy, carbon, cost),
            b) 'mseg_adjust': all microsegments that contribute to each master
               microsegment (required later for measure competition).
            c) 'mseg_out_break': master microsegment breakdowns by key
               variables (e.g., climate zone, building type, end use, etc.)
        savings (dict): Energy, carbon, and stock, energy, and carbon cost
            savings for measure over baseline technology case.
        financial_metrics (dict): Measure financial metrics.
    """

    def __init__(self, handyvars, **kwargs):
        # Read Measure object attributes from measures input JSON
        for key, value in kwargs.items():
            setattr(self, key, value)
        self.savings = {}
        self.update_results = {"savings": {}, "financial metrics": True}
        self.eff_fs_splt = {}
        # Determine whether fugitive emissions should be assessed for the
        # measure based on usr_opts attribute; handle case where this
        # attribute is not present
        try:
            if self.usr_opts["fugitive_emissions"] is not False and isinstance(
                    self.usr_opts["fugitive_emissions"], list):
                # Methane only
                if self.usr_opts["fugitive_emissions"][0] == '1':
                    self.fug_e = ["methane"]
                # Refrigerants only
                elif self.usr_opts["fugitive_emissions"][0] == '2':
                    self.fug_e = ["refrigerants"]
                # Methane and refrigerants
                elif self.usr_opts["fugitive_emissions"][0] == '3':
                    self.fug_e = ["methane", "refrigerants"]
                # Raise error for unexpected setting
                else:
                    raise ValueError(
                        "Unexpected settings for 'fugitive_emissions' under 'usr_opts' "
                        "attribute for measure '" + self.name + "'")
            else:
                self.fug_e = ""
        except (AttributeError, KeyError):
            self.fug_e = ""
        # Convert any master market microsegment data formatted as lists to
        # numpy arrays
        self.convert_to_numpy(self.markets)
        # Pull high-level markets data for adoption schemes; high-level
        # technical potential (TP) market data will be available and should be
        # pulled in here even if a user has declined to simulate this scheme;
        # TP data are used to set unit-level metrics in the competition
        if "Technical potential" not in handyvars.adopt_schemes:
            adopt_schemes_highlvl_mkts = handyvars.adopt_schemes + \
                ["Technical potential"]
        else:
            adopt_schemes_highlvl_mkts = handyvars.adopt_schemes
        for adopt_scheme in adopt_schemes_highlvl_mkts:
            # Initialize 'uncompeted' and 'competed' versions of
            # Measure markets (initially, they are identical).
            # Use _fast_copy_markets instead of copy.deepcopy: it is
            # significantly faster because it handles only the three value
            # types that actually appear here (nested dicts, numpy arrays,
            # and immutable scalars/None) without the general copy dispatch.
            _orig = self.markets[adopt_scheme]
            self.markets[adopt_scheme] = {
                "uncompeted": _fast_copy_markets(_orig),
                "competed": _fast_copy_markets(_orig)}
            self.update_results["savings"][
                adopt_scheme] = {"uncompeted": True, "competed": True}
            self.savings[adopt_scheme] = {
                "uncompeted": {
                    "stock": {
                        "cost savings": None},
                    "energy": {
                        "savings": None,
                        "cost savings": None},
                    "carbon": {
                        "savings": None,
                        "cost savings": None}
                },
                "competed": {
                    "stock": {
                        "cost savings": None},
                    "energy": {
                        "savings": None,
                        "cost savings": None},
                    "carbon": {
                        "savings": None,
                        "cost savings": None}
                }}
            # Append a key to the savings dict for fugitive emissions data in
            # the case where those data are being assessed for the measure
            if self.fug_e:
                for met in ["uncompeted", "competed"]:
                    self.savings[adopt_scheme][met]["fugitive emissions"] = {
                        "methane": {"savings": None},
                        "refrigerants": {"savings": None}}
            self.financial_metrics = {
                "unit cost": {
                    "stock cost": {
                        "residential": None,
                        "commercial": None
                    },
                    "energy cost": {
                        "residential": None,
                        "commercial": None
                    },
                    "carbon cost": {
                        "residential": None,
                        "commercial": None
                    }},
                "irr (w/ energy costs)": None,
                "irr (w/ energy and carbon costs)": None,
                "payback (w/ energy costs)": None,
                "payback (w/ energy and carbon costs)": None,
                "cce": None,
                "cce (w/ carbon cost benefits)": None,
                "ccc": None,
                "ccc (w/ energy cost benefits)": None
            }

    def convert_to_numpy(self, markets):
        """Convert terminal/leaf node lists in a dict to numpy arrays.

        Args:
            markets (dict): Input dict with possible lists at terminal/leaf
                nodes.
        """
        for k, i in markets.items():
            if isinstance(i, dict):
                self.convert_to_numpy(i)
            else:
                if isinstance(markets[k], list):
                    markets[k] = numpy.array(markets[k])


@lru_cache(maxsize=16384)
def _literal_eval_cached(key_str):
    """Cached ast.literal_eval for microsegment key chain strings.

    These string-encoded tuples (e.g., mseg_key) are re-parsed many times
    across measure competition, often with the same string recurring across
    calls; caching avoids repeatedly re-parsing/re-compiling the same
    mini-AST. Callers must not mutate the returned object in place (wrap in
    list(...) first if a mutable copy is needed) since the same object is
    shared across all callers requesting the same key_str. Bounded (rather
    than unbounded) so repeated main() calls in the same process (e.g.,
    BatchRun in run_batch.py) can't grow this cache without limit; a full
    integration test run measures ~3,800 unique keys, well under this cap.
    """
    return literal_eval(key_str)


def _fast_copy_nested_dict(d):
    """Fast recursive copy of a nested dict with numeric (non-dict) leaf values.

    Significantly faster than copy.deepcopy for dicts whose leaf values are
    plain Python floats/ints or numpy scalars, as is the case for the
    output-breakout fraction dicts used in finalize_outputs.
    error for numpy arrays, which are not supported by this function;
    if numpy arrays are present, copy.deepcopy should be used instead.
    """
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out[k] = _fast_copy_nested_dict(v)
        elif isinstance(v, numpy.ndarray):
            raise TypeError(
                f"_fast_copy_nested_dict does not support numpy arrays at key '{k}'. "
                "Use copy.deepcopy instead."
            )
        else:
            out[k] = v
    return out


def _fast_copy_markets(d):
    """Iterative deep-copy of a nested markets dict.

    Handles the value types that appear in measure market dicts:
      - nested dicts  → recurse (via explicit stack — no Python call overhead)
      - numpy.ndarray → copy via .copy()
      - list          → shallow copy via .copy() (elements are scalars in practice)
      - scalars / None / str / bool → shared reference (immutable, safe)

    Uses an explicit stack instead of recursion to eliminate the ~91 M
    Python function-call frames that the recursive version incurs, which
    is the dominant cost at this call volume.
    """
    if not isinstance(d, dict):
        return d.copy() if isinstance(d, numpy.ndarray) else d
    result = d.__class__()
    # Stack entries: (source_dict, destination_dict)
    stack = [(d, result)]
    while stack:
        src, dst = stack.pop()
        for k, v in src.items():
            if isinstance(v, dict):
                child = v.__class__()
                dst[k] = child
                stack.append((v, child))
            elif isinstance(v, numpy.ndarray):
                dst[k] = v.copy()
            else:
                dst[k] = v
    return result


class Engine(object):
    """Class representing a collection of efficiency measures.

    Attributes:
        handyvars (object): Global variables useful across class methods.
        measures (list): List of active measure objects to be analyzed.
        output_ecms (OrderedDict): Summary results by active measure.
        output_all (OrderedDict): Summary results across all active measures;
            also stores data on energy output type (site, source (fossil
            equivalent site-source) or source (captured energy site-source).
    """

    def __init__(self, handyvars, opts, measure_objects, energy_out, brkout):
        self.handyvars = handyvars
        self.opts = opts
        self.measures = measure_objects
        self.output_ecms, self.output_all = (OrderedDict() for n in range(2))
        # Cache for mseg_key metadata (out_cz, out_bldg, out_eu, out_fuel_save,
        # out_fuel_gain) computed in compete_adj_dicts; the same key is parsed
        # once per microsegment but referenced for each competing measure.
        self._mseg_key_meta_cache = {}
        # Names of measures already warned about for market share weights that were limited at the
        # lower bound in residential competition (see warn_clamped_weight)
        self._clamped_weight_warned = set()
        self.output_all["All ECMs"] = OrderedDict([
            ("Markets and Savings (Overall)", OrderedDict())])
        self.output_all["Energy Output Type"] = energy_out
        self.output_all["Output Resolution"] = brkout
        # Initialize competition adjustment fraction dict, if required by user
        if self.opts.report_cfs is True:
            self.output_ecms_cfs = {}
        else:
            self.output_ecms_cfs = None
        for adopt_scheme in self.handyvars.adopt_schemes:
            self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme] = OrderedDict()
        for m in self.measures:
            # Fill dict with competition adjustment data if needed
            if self.output_ecms_cfs is not None:
                # Organize data by measure name and by variable type – energy,
                # carbon, energy costs, and stock. Energy, carbon, and energy
                # costs will be further resolved by result type (baseline,
                # efficient, and savings) as well as region.
                self.output_ecms_cfs[m.name] = {
                    key: {mt: {
                        reg: 0 for reg in self.handyvars.out_break_czones}
                        for mt in [
                        "baseline", "efficient", "savings"]} for key in [
                        x for x in self.handyvars.mast_vars if x != "stock"]}
                self.output_ecms_cfs[m.name]["stock"] = {"measure": None}
            # Set measure climate zone, building sector, and end use
            # output category names for use in filtering and/or breaking
            # out results
            czones, bldgtypes, end_uses = ([] for n in range(3))
            # Find measure climate zone output categories
            for cz in self.handyvars.out_break_czones.items():
                if any([x in cz[1] for x in m.climate_zone]) and \
                        cz[0] not in czones:
                    czones.append(cz[0])
            # Find measure building sector/vintage output categories
            for bldg in self.handyvars.out_break_bldgtypes.items():
                if (any([x in bldg[1] for x in m.structure_type]) and
                    any([x in bldg[1] for x in m.bldg_type])) and \
                        bldg[0] not in bldgtypes:
                    bldgtypes.append(bldg[0])
            # Find measure end use output categories
            for euse in self.handyvars.out_break_enduses.items():
                # Find primary end use categories
                if any([x in euse[1] for x in m.end_use["primary"]]) and \
                        euse[0] not in end_uses:
                    # * Note: classify special freezers ECM case as
                    # 'Refrigeration'; classify 'supply' side heating/cooling
                    # ECMs as 'Heating (Equip.)'/'Cooling (Equip.)' and
                    # 'demand' side heating/cooling ECMs as 'Envelope'
                    if (euse[0] == "Refrigeration" and
                        ("refrigeration" in m.end_use["primary"] or
                         "freezers" in m.technology)) or (
                        euse[0] != "Refrigeration" and ((
                            euse[0] in ["Heating (Equip.)",
                                        "Cooling (Equip.)"] and
                            "supply" in m.technology_type["primary"]) or (
                            euse[0] in ["Heating (Env.)", "Cooling (Env.)"] and
                            "demand" in m.technology_type["primary"]) or (
                            euse[0] not in [
                                "Heating (Equip.)", "Cooling (Equip.)",
                                "Heating (Env.)", "Cooling (Env.)"]))):
                        end_uses.append(euse[0])
                # Assign secondary heating/cooling microsegments that
                # represent waste heat from lights to the 'Lighting' end use
                # category
                if m.end_use["secondary"] is not None and any([
                    x in m.end_use["secondary"] for x in [
                        "heating", "cooling"]]) and "Lighting" not in end_uses:
                    end_uses.append("Lighting")

            # Set measure climate zone(s), building sector(s), and end use(s)
            # as filter variables
            self.output_ecms[m.name] = OrderedDict([
                ("Filter Variables", OrderedDict([
                    ("Applicable Regions", czones),
                    ("Applicable Building Classes", bldgtypes),
                    ("Applicable End Uses", end_uses)])),
                ("Markets and Savings (Overall)", OrderedDict()),
                ("Markets and Savings (by Category)", OrderedDict()),
                ("Financial Metrics", OrderedDict())])
            for adopt_scheme in self.handyvars.adopt_schemes:
                # Initialize measure overall markets and savings
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme] = OrderedDict()
                # Initialize measure markets and savings broken out by climate
                # zone, building sector, and end use categories
                self.output_ecms[m.name]["Markets and Savings (by Category)"][
                    adopt_scheme] = OrderedDict()
                # Initialize measure financial metrics
                self.output_ecms[m.name]["Financial Metrics"] = OrderedDict()
            # Report through ComStock gap weights if these are specified for measure
            if hasattr(m, 'gap_wts'):
                self.output_ecms[m.name]["ComStock Electric Gap Weights"] = m.gap_wts

    def trim_code_bps_yrs(self, orig_dict, focus_yrs):
        """Trims code/BPS measure results to reduced year set if specified.

        Args:
            orig_dict (dict): The final dict/dict structure to be produced.
            focus_yrs (list): Optional years of focus within overall yr. range

        Returns:
            Results reported by the reduced year set.
        """
        for (k, i) in sorted(orig_dict.items()):
            # Years will be terminal nodes (e.g., have floats in the values)
            if isinstance(i, dict):
                self.trim_code_bps_yrs(i, focus_yrs)
            # Once terminal node is reached, delete it if not in reduced year set
            elif k in self.handyvars.aeo_years and k not in focus_yrs:
                del orig_dict[k]
        return orig_dict

    def finalize_gap_wts(self, gap_wts_orig):
        """Finalize fractions of code/BPS measure msegs not covered by ComStock load shapes."""
        # Initialize final fraction dict
        gap_wts_fin = {}
        # Loop through all building types in the data
        for bd in gap_wts_orig.keys():
            # If values are all zero (indicating measure doesn't apply) move to next
            if all([x == 0 for x in gap_wts_orig[bd]["total"].values()]):
                continue
            # Divide gap portion of mseg by total mseg energy
            else:
                gap_wts_fin[bd] = {
                    yr: gap_wts_orig[bd]["gap"][yr] / gap_wts_orig[bd]["total"][yr]
                    if gap_wts_orig[bd]["total"][yr] != 0 else 0
                    for yr in self.handyvars.aeo_years}

        return gap_wts_fin

    def _map_conv_fuel(self, base_fuel, bldg_type, tech):
        """Map raw microsegment fuel to output fuel breakout used in conversion fractions."""
        if len(self.handyvars.out_break_fuels.keys()) > 2 and base_fuel == "other fuel":
            if tech is not None and any([x in tech for x in ["coal", "kerosene"]]):
                return "distillate/other"
            elif bldg_type == "commercial":
                return "distillate/other"
            elif tech is not None and "wood" in tech:
                return "biomass"
            else:
                return "propane"
        return [x[0] for x in self.handyvars.out_break_fuels.items()
                if base_fuel in x[1]][0].lower()

    def _conv_mseg_info(self, key_list):
        """Return (reg, bldg_type, fuel_conv, eu_conv, vint) if mseg is eligible for conv_fracs."""
        if key_list[0] != "primary" or "demand" in key_list or key_list[2] == "unspecified":
            return None
        tech = key_list[-2]
        if tech is not None and ("HP" in tech or "stove (wood)" in tech):
            return None
        eu = key_list[4]
        if eu == "other" and len(key_list) > 5 and key_list[5] == "freezers":
            return None
        if eu == "unspecified":
            eu_conv = "other"
        elif eu in self.handyvars.conversion_eus:
            eu_conv = eu
        else:
            return None
        bldg_type = ("residential" if key_list[2] in self.handyvars.res_bldg_types
                     else "commercial")
        fuel_conv = self._map_conv_fuel(key_list[3], bldg_type, tech)
        return key_list[1], bldg_type, fuel_conv, eu_conv, key_list[-1]

    def finalize_conv_denoms(self, adopt_scheme, conv_fracs):
        """Find totals of all energy that could be converted to new electric tech by segment.

        Args:
            adopt_scheme (string): Assumed consumer adoption scenario.
            conv_fracs (dict): Converted units information that excludes total potential number
                of units that could be converted.

        Returns:
            Converted units dict completed with information about total potential number of
            units that could be converted, in addition to the number that was converted, which
            was updated within the previous functions.
        """
        # Map between measure output breakouts and the breakouts used in conversions (fallback
        # when contributing microsegment adjustments are unavailable, e.g., no_comp mode)
        eu_out_break_conv_map = {x: x.lower() if x != "Heating (Equip.)" else "heating"
                                 for x in self.handyvars.out_break_enduses}
        res_bldg_types = ["Single Family", "Multi Family", "Manufactured", "Residential"]
        bldg_out_break_conv_map = {
            x: ("residential" if any([y in x for y in res_bldg_types]) else "commercial") for
            x in self.handyvars.out_break_bldgtypes}
        fuel_out_break_conv_map = {x: x.lower() for x in self.handyvars.out_break_fuels}

        # Loop across all measures and sum all possible stock that could be converted to another
        # technology, by region, building type, fuel type, end use and building vintage
        for m in self.measures:
            comp_mkts = m.markets[adopt_scheme]["competed"]
            if "mseg_adjust" in comp_mkts and (
                    "contributing mseg keys and values" in comp_mkts["mseg_adjust"]):
                for mseg_key, mseg_val in comp_mkts["mseg_adjust"][
                        "contributing mseg keys and values"].items():
                    info = self._conv_mseg_info(list(_literal_eval_cached(mseg_key)))
                    if info is None:
                        continue
                    reg, bldg_conv, fuel_conv, eu_conv, vint_conv = info
                    stk_all = mseg_val["stock"]["total"]["all"]
                    for yr in stk_all.keys():
                        conv_fracs["total"][reg][bldg_conv][fuel_conv][eu_conv][
                            vint_conv][yr]["all"] += stk_all[yr]
                continue

            # Fallback to mseg_out_break when mseg_adjust is unavailable; exclude baseline HP and
            # wood-stove measures and route drying measures to 'drying' rather than 'other'
            m_tech = getattr(m, "technology", None)
            m_tech_pri = m_tech["primary"] if isinstance(m_tech, dict) else m_tech
            if m_tech_pri is not None and (
                (isinstance(m_tech_pri, str) and (
                    "HP" in m_tech_pri or "stove (wood)" in m_tech_pri))
                or (isinstance(m_tech_pri, list) and (
                    "stove (wood)" in m_tech_pri or all(["HP" in str(t) for t in m_tech_pri])))):
                continue
            m_eu = getattr(m, "end_use", None)
            m_eu_pri = m_eu["primary"] if isinstance(m_eu, dict) else m_eu
            brkout = comp_mkts["mseg_out_break"]["stock"]["baseline"]
            for reg in brkout.keys():
                for bldg in brkout[reg].keys():
                    bldg_conv = bldg_out_break_conv_map[bldg]
                    vint_conv = ["new" if "New" in bldg else "existing"][0]
                    for eu in [x[0] for x in eu_out_break_conv_map.items() if
                               x[1] in self.handyvars.conversion_eus]:
                        eu_conv = eu_out_break_conv_map[eu]
                        if eu_conv == "other" and m_eu_pri is not None:
                            if "drying" in m_eu_pri:
                                eu_conv = "drying"
                            elif not any([x in m_eu_pri for x in ["other", "unspecified"]]):
                                continue
                        for fuel in [x for x in brkout[reg][bldg][eu].keys() if
                                     x in fuel_out_break_conv_map.keys()]:
                            fuel_conv = fuel_out_break_conv_map[fuel]
                            for yr in brkout[reg][bldg][eu][fuel].keys():
                                conv_fracs["total"][reg][bldg_conv][fuel_conv][eu_conv][
                                    vint_conv][yr]["all"] += brkout[reg][bldg][eu][fuel][yr]
        return conv_fracs

    def finalize_conv_fracs(self, conv_fracs):
        """Finalize fractions of all energy that was converted to new electric tech by segment.

        Args:
            conv_fracs: Unnormalized data on number of actual and potential conversions of base
                tech to new electric tech by segment.

        Returns:
            Fractions of base tech converted to new electric tech by segment.
        """
        for (k, i) in conv_fracs.items():
            # Check that terminal nodes (broken out by year) have been reached, if not go further
            if isinstance(i, dict) and k not in self.handyvars.aeo_years:
                self.finalize_conv_fracs(i)
            # Year node; divide converted by all stock to get percentages (clamp to <= 1.0)
            elif isinstance(i, dict) and k in self.handyvars.aeo_years:
                if conv_fracs[k]["all"] != 0:
                    conv_fracs[k] = min(1.0, conv_fracs[k]["converted"] / conv_fracs[k]["all"])
                elif isinstance(conv_fracs[k], dict):
                    conv_fracs[k] = 0
        return conv_fracs

    def calc_savings_metrics(self, adopt_scheme, comp_scheme, opts):
        """Calculate and update measure savings and financial metrics.

        Notes:
            Given information on measure master microsegments for
            each projection year, determine capital, energy, and carbon
            cost savings; energy and carbon savings; and the net present
            value, internal rate of return, simple payback, cost of
            conserved energy, and cost of conserved carbon for the measure.

        Args:
            adopt_scheme (string): Assumed consumer adoption scenario.
            comp_scheme (string): Assumed measure competition scenario.
            opts (object): Stores user-specified execution options.
        """
        # Find all active measures that require savings updates
        measures_update = [m for m in self.measures if m.update_results[
            "savings"][adopt_scheme][comp_scheme] is True]

        # Update measure savings and associated financial metrics
        for m in measures_update:
            # Initialize energy/energy cost savings, carbon/
            # carbon cost savings dicts
            scostsave_tot, esave_tot, ecostsave_tot, csave_tot, \
                ccostsave_tot = ({
                    yr: None for yr in self.handyvars.aeo_years} for
                    n in range(5))
            # Initialize methane savings dict if fugitive emissions from
            # methane leaks are being assessed for the measure
            if m.fug_e and "methane" in m.fug_e:
                meth_save_tot = {
                    yr: None for yr in self.handyvars.aeo_years}
            else:
                meth_save_tot = ""
            # Initialize refrigerants savings dict if fugitive emissions from
            # refrigerant leaks are being assessed for the measure
            if m.fug_e and "refrigerants" in m.fug_e:
                refr_save_tot = {
                    yr: None for yr in self.handyvars.aeo_years}
            else:
                refr_save_tot = ""
            # Shorthand for data used to determine uncompeted and competed
            # savings by adoption scheme
            markets_save = m.markets[adopt_scheme][comp_scheme]["master_mseg"]

            # Calculate measure energy/carbon savings, capital cost savings,
            # and energy/carbon cost savings for each projection year
            for yr in self.handyvars.aeo_years:
                # Calculate total annual energy/carbon and capital/energy/
                # carbon cost savings for the measure vs. baseline. Total
                # savings reflect the impact of all measure adoptions
                # simulated up until and including the current year
                esave_tot[yr] = \
                    markets_save["energy"]["total"]["baseline"][yr] - \
                    markets_save["energy"]["total"]["efficient"][yr]
                csave_tot[yr] = \
                    markets_save["carbon"]["total"]["baseline"][yr] - \
                    markets_save["carbon"]["total"]["efficient"][yr]
                # Note: convert stock, energy, and carbon costs to common
                # year dollars
                scostsave_tot[yr] = (
                    markets_save["cost"]["stock"]["total"]["baseline"][yr] -
                    markets_save["cost"]["stock"]["total"]["efficient"][yr]
                ) * self.handyvars.cost_convert["stock"]
                ecostsave_tot[yr] = (
                    markets_save["cost"]["energy"]["total"]["baseline"][yr] -
                    markets_save["cost"]["energy"]["total"]["efficient"][yr]
                ) * self.handyvars.cost_convert["energy"]
                ccostsave_tot[yr] = (
                    markets_save["cost"]["carbon"]["total"]["baseline"][yr] -
                    markets_save["cost"]["carbon"]["total"]["efficient"][yr]
                ) * self.handyvars.cost_convert["carbon"]
                # Calculate fugitive methane emissions savings if applicable
                if meth_save_tot:
                    meth_save_tot[yr] = \
                        markets_save["fugitive emissions"]["methane"][
                            "total"]["baseline"][yr] - \
                        markets_save["fugitive emissions"]["methane"][
                            "total"]["efficient"][yr]
                # Calculate fugitive refrigerant emissions savings if
                # applicable
                if refr_save_tot:
                    refr_save_tot[yr] = \
                        markets_save["fugitive emissions"][
                            "refrigerants"]["total"]["baseline"][yr] - \
                        markets_save["fugitive emissions"][
                            "refrigerants"]["total"]["efficient"][yr]

            # Record final measure savings figures (across all years)

            # Set measure savings dict to update
            save = m.savings[adopt_scheme][comp_scheme]
            # Update capital cost savings
            save["stock"]["cost savings"] = scostsave_tot
            # Update energy and energy cost savings
            save["energy"]["savings"] = esave_tot
            save["energy"]["cost savings"] = ecostsave_tot
            # Update carbon and carbon cost savings
            save["carbon"]["savings"] = csave_tot
            save["carbon"]["cost savings"] = ccostsave_tot
            # Update fugitive methane emissions savings if applicable
            if meth_save_tot:
                save["fugitive emissions"][
                    "methane"]["savings"] = meth_save_tot
            # Update fugitive refrigerant emissions savings if applicable
            if refr_save_tot:
                save["fugitive emissions"][
                    "refrigerants"]["savings"] = refr_save_tot

            # Set measure savings for the current adoption and competition
            # schemes to finalized status
            m.update_results["savings"][adopt_scheme][comp_scheme] = False

            # Update measure financial metrics if they have not already been
            # finalized (these metrics remain constant across
            # all consumer adoption and measure competition schemes)
            if m.update_results["financial metrics"] is True:
                # Shorthand for data used to determine financial metrics at the
                # unit-level (since metrics at this level do not vary based on
                # competition or adoption dynamics, use only uncompeted
                # technical potential data for the calculations)
                markets_uc = m.markets["Technical potential"]["uncompeted"][
                    "master_mseg"]

                # Initialize per unit measure stock, energy, and carbon costs;
                # per unit energy and carbon cost savings; per unit energy and
                # carbon savings; unit stock, energy, and carbon costs to use
                # in residential and commercial competition calculations; and
                # financial metrics (irr, payback, cce, ccc)
                scostbase_unit, scostmeas_delt_unit, scostmeas_unit, \
                    ecost_meas_unit, ccost_meas_unit, \
                    ecostsave_unit, ccostsave_unit, esave_unit, \
                    csave_unit, stock_unit_cost_res, stock_unit_cost_com, \
                    energy_unit_cost_res, energy_unit_cost_com, \
                    carb_unit_cost_res, carb_unit_cost_com, irr_e, irr_ec, \
                    payback_e, payback_ec, cce, cce_bens, ccc, ccc_bens = ({
                        yr: None for yr in self.handyvars.aeo_years} for
                        n in range(23))

                # Calculate per unit stock costs, energy and carbon savings,
                # and energy and carbon cost savings for each projection year;
                # base calculations on competed stock in each year
                for yr in self.handyvars.aeo_years:

                    # Baseline capital cost
                    stock_base_cost_cmp = \
                        markets_uc["cost"]["stock"]["competed"]["baseline"][yr]
                    # Measure capital cost
                    stock_meas_cost_cmp = markets_uc["cost"]["stock"][
                        "competed"]["efficient"][yr]
                    # Energy savings
                    esave_cmp = \
                        markets_uc["energy"]["competed"]["baseline"][yr] - \
                        markets_uc["energy"]["competed"]["efficient"][yr]
                    # Carbon savings
                    csave_cmp = \
                        markets_uc["carbon"]["competed"]["baseline"][yr] - \
                        markets_uc["carbon"]["competed"]["efficient"][yr]
                    # Baseline energy costs
                    ecost_base_cmp = markets_uc["cost"]["energy"]["competed"][
                        "baseline"][yr]
                    # Measure energy cost
                    ecost_meas_cmp = markets_uc["cost"]["energy"][
                        "competed"]["efficient"][yr]
                    # Baseline carbon costs
                    ccost_base_cmp = markets_uc["cost"]["carbon"]["competed"][
                        "baseline"][yr]
                    # Measure carbon cost
                    ccost_meas_cmp = markets_uc["cost"]["carbon"][
                        "competed"]["efficient"][yr]
                    # Energy cost savings
                    ecostsave_cmp = ecost_base_cmp - ecost_meas_cmp
                    # Carbon cost savings
                    ccostsave_cmp = ccost_base_cmp - ccost_meas_cmp
                    # Number of applicable baseline stock units
                    nunits_cmp = \
                        markets_uc["stock"]["competed"]["all"][yr]
                    # Number of applicable stock units capt. by measure
                    nunits_meas_cmp = \
                        markets_uc["stock"]["competed"]["measure"][yr]

                    # Calculate per unit baseline capital cost and incremental
                    # measure capital cost (used in financial metrics
                    # calculations below); set these values to zero for
                    # years in which total number of base/meas units is zero
                    if nunits_cmp != 0 and ((
                        not isinstance(nunits_meas_cmp, numpy.ndarray) and
                        nunits_meas_cmp != 0) or (
                            isinstance(nunits_meas_cmp, numpy.ndarray) and
                            all(nunits_meas_cmp))):
                        # Per unit baseline capital cost; note that these costs
                        # are aggregated as a baseline counterfactual for all
                        # units captured by the measure and therefore must be
                        # normalized by the number of measure-captured units
                        scostbase_unit[yr] = (
                            stock_base_cost_cmp / nunits_cmp) * \
                            self.handyvars.cost_convert["stock"]
                        # Per unit measure total capital cost
                        scostmeas_unit[yr] = (
                            stock_meas_cost_cmp / nunits_meas_cmp) * \
                            self.handyvars.cost_convert["stock"]
                        # Per unit measure incremental capital cost
                        scostmeas_delt_unit[yr] = (
                            scostbase_unit[yr] - scostmeas_unit[yr])
                        # Per unit measure energy savings
                        esave_unit[yr] = esave_cmp / nunits_meas_cmp
                        # Per unit measure carbon savings
                        csave_unit[yr] = csave_cmp / nunits_meas_cmp
                        # Per unit measure energy costs
                        ecost_meas_unit[yr] = (
                            ecost_meas_cmp / nunits_meas_cmp) * \
                            self.handyvars.cost_convert["energy"]
                        # Per unit measure carbon costs
                        ccost_meas_unit[yr] = (
                            ccost_meas_cmp / nunits_meas_cmp) * \
                            self.handyvars.cost_convert["carbon"]
                        # Per unit measure energy cost savings
                        ecostsave_unit[yr] = (
                            ecostsave_cmp / nunits_meas_cmp) * \
                            self.handyvars.cost_convert["energy"]
                        # Per unit measure carbon cost savings
                        ccostsave_unit[yr] = (
                            ccostsave_cmp / nunits_meas_cmp) * \
                            self.handyvars.cost_convert["carbon"]

                    # Set the lifetime of the baseline technology for
                    # comparison with measure lifetime
                    life_base = markets_uc["lifetime"]["baseline"][yr]
                    # Ensure that baseline lifetime is at least 1 year
                    if isinstance(life_base, numpy.ndarray) and \
                            any(life_base < 1):
                        life_base[life_base < 1] = 1
                    elif not isinstance(life_base, numpy.ndarray) and \
                            life_base < 1:
                        life_base = 1
                    # Set lifetime of the measure
                    life_meas = markets_uc["lifetime"]["measure"]
                    # Ensure that measure lifetime is at least 1 year
                    if isinstance(life_meas, numpy.ndarray) and \
                            any(life_meas < 1):
                        life_meas[life_meas < 1] = 1
                    elif not isinstance(life_meas, numpy.ndarray) and \
                            life_meas < 1:
                        life_meas = 1

                    # Calculate measure financial metrics

                    # If the total baseline stock is zero or no measure units
                    # have been captured for a given year, set finance metrics
                    # to 999
                    if nunits_cmp == 0 or ((
                        not isinstance(nunits_meas_cmp, numpy.ndarray) and
                        nunits_meas_cmp == 0) or (
                            isinstance(nunits_meas_cmp, numpy.ndarray) and
                            not all(nunits_meas_cmp))):
                        if yr == self.handyvars.aeo_years[0]:
                            stock_unit_cost_res[yr], \
                                energy_unit_cost_res[yr], \
                                carb_unit_cost_res[yr], \
                                stock_unit_cost_com[yr], \
                                energy_unit_cost_com[yr], \
                                carb_unit_cost_com[yr], \
                                irr_e[yr], irr_ec[yr], payback_e[yr], \
                                payback_ec[yr], cce[yr], cce_bens[yr], \
                                ccc[yr], ccc_bens[yr] = [
                                    None for n in range(6)] + [
                                    999 for n in range(8)]
                        else:
                            yr_prev = str(int(yr) - 1)
                            stock_unit_cost_res[yr], \
                                energy_unit_cost_res[yr], \
                                carb_unit_cost_res[yr], \
                                stock_unit_cost_com[yr], \
                                energy_unit_cost_com[yr], \
                                carb_unit_cost_com[yr], \
                                irr_e[yr], irr_ec[yr], \
                                payback_e[yr], payback_ec[yr], \
                                cce[yr], cce_bens[yr], \
                                ccc[yr], ccc_bens[yr] = [x[yr_prev] for x in [
                                    stock_unit_cost_res, energy_unit_cost_res,
                                    carb_unit_cost_res, stock_unit_cost_com,
                                    energy_unit_cost_com, carb_unit_cost_com,
                                    irr_e, irr_ec, payback_e, payback_ec, cce,
                                    cce_bens, ccc, ccc_bens]]
                    # Otherwise, check whether any financial metric calculation
                    # inputs that can be arrays are in fact arrays
                    elif any(isinstance(x, numpy.ndarray) for x in [
                            scostmeas_delt_unit[yr], esave_unit[yr],
                            life_meas]):
                        # Make copies of the above stock, energy/carbon/cost
                        # variables for possible further manipulation below
                        # before using as inputs to "metric update" function
                        scostmeas_delt_unit_tmp, esave_tmp_unit, \
                            ecostsave_tmp_unit, csave_tmp_unit, \
                            ccostsave_tmp_unit, life_meas_tmp, \
                            scost_meas_tmp, ecost_meas_tmp, ccost_meas_tmp = [
                                scostmeas_delt_unit[yr], esave_unit[yr],
                                ecostsave_unit[yr], csave_unit[yr],
                                ccostsave_unit[yr], life_meas,
                                scostmeas_unit[yr],
                                ecost_meas_unit[yr],
                                ccost_meas_unit[yr]]

                        # Ensure consistency in length of all "metric_update"
                        # inputs that can be arrays

                        # Determine the length that any array inputs to
                        # "metric_update" should consistently have
                        len_arr = next((len(item) for item in [
                            scostmeas_delt_unit[yr], esave_unit[yr],
                            life_meas] if isinstance(
                                item, numpy.ndarray)), None)

                        # Ensure all array inputs to "metric_update" are of the
                        # above length

                        # Check capital cost inputs
                        if not isinstance(
                                scostmeas_delt_unit_tmp, numpy.ndarray):
                            scostmeas_delt_unit_tmp = numpy.repeat(
                                scostmeas_delt_unit_tmp, len_arr)
                            scost_meas_tmp = numpy.repeat(
                                scost_meas_tmp, len_arr)
                        # Check energy/energy cost and carbon/cost savings
                        # inputs
                        if not isinstance(
                                esave_tmp_unit, numpy.ndarray):
                            esave_tmp_unit = numpy.repeat(
                                esave_tmp_unit, len_arr)
                            ecostsave_tmp_unit = \
                                numpy.repeat(ecostsave_tmp_unit, len_arr)
                            csave_tmp_unit = numpy.repeat(
                                csave_tmp_unit, len_arr)
                            ccostsave_tmp_unit = \
                                numpy.repeat(ccostsave_tmp_unit, len_arr)
                            ecost_meas_tmp = numpy.repeat(
                                ecost_meas_tmp, len_arr)
                            ccost_meas_tmp = numpy.repeat(
                                ccost_meas_tmp, len_arr)
                        # Check measure lifetime input
                        if not isinstance(life_meas_tmp, numpy.ndarray):
                            life_meas_tmp = numpy.repeat(
                                life_meas_tmp, len_arr)

                        # Initialize numpy arrays for financial metrics outputs
                        stock_unit_cost_res[yr], energy_unit_cost_res[yr], \
                            carb_unit_cost_res[yr], stock_unit_cost_com[yr], \
                            energy_unit_cost_com[yr], carb_unit_cost_com[yr], \
                            irr_e[yr], irr_ec[yr], payback_e[yr], \
                            payback_ec[yr], cce[yr], cce_bens[yr], ccc[yr], \
                            ccc_bens[yr] = (numpy.repeat(None, len(
                                scostmeas_delt_unit_tmp)) for v in range(14))

                        # Run measure energy/carbon/cost savings and lifetime
                        # inputs through "metric_update" function to yield
                        # financial metric outputs. To handle inputs that are
                        # arrays, use a for loop to generate an output for each
                        # input array element one-by-one and append it to the
                        # appropriate output list. Note that lifetime float
                        # values are translated to integers, and all
                        # energy, carbon, and energy/carbon cost savings values
                        # are normalized by total applicable stock units
                        for x in range(0, len(scostmeas_delt_unit_tmp)):
                            stock_unit_cost_res[yr][x], \
                                energy_unit_cost_res[yr][x], \
                                carb_unit_cost_res[yr][x], \
                                stock_unit_cost_com[yr][x], \
                                energy_unit_cost_com[yr][x], \
                                carb_unit_cost_com[yr][x], \
                                irr_e[yr][x], irr_ec[yr][x], \
                                payback_e[yr][x], payback_ec[yr][x], \
                                cce[yr][x], cce_bens[yr][x], ccc[yr][x], \
                                ccc_bens[yr][x] = self.metric_update(
                                    m, int(round(life_base)),
                                    int(round(life_meas_tmp[x])),
                                    scostbase_unit[yr],
                                    scostmeas_delt_unit_tmp[x],
                                    esave_tmp_unit[x], ecostsave_tmp_unit[x],
                                    csave_tmp_unit[x], ccostsave_tmp_unit[x],
                                    scost_meas_tmp[x], ecost_meas_tmp[x],
                                    ccost_meas_tmp[x], opts)
                    else:
                        # Run measure energy/carbon/cost savings and lifetime
                        # inputs through "metric_update" function to yield
                        # financial metric outputs. Note that lifetime float
                        # values are translated to integers, and all
                        # energy, carbon, and energy/carbon cost savings values
                        # are normalized by total applicable stock units
                        stock_unit_cost_res[yr], energy_unit_cost_res[yr], \
                            carb_unit_cost_res[yr], stock_unit_cost_com[yr], \
                            energy_unit_cost_com[yr], carb_unit_cost_com[yr], \
                            irr_e[yr], irr_ec[yr], payback_e[yr], \
                            payback_ec[yr], cce[yr], cce_bens[yr], ccc[yr], \
                            ccc_bens[yr] = \
                            self.metric_update(
                                m, int(round(life_base)),
                                int(round(life_meas)), scostbase_unit[yr],
                                scostmeas_delt_unit[yr], esave_unit[yr],
                                ecostsave_unit[yr], csave_unit[yr],
                                ccostsave_unit[yr],
                                scostmeas_unit[yr],
                                ecost_meas_unit[yr],
                                ccost_meas_unit[yr], opts)

                # Set measure financial metrics dict to update (across years)
                metrics_finance = m.financial_metrics
                # Update unit capital and operating costs
                metrics_finance["unit cost"]["stock cost"]["residential"], \
                    metrics_finance["unit cost"]["stock cost"][
                    "commercial"] = [stock_unit_cost_res, stock_unit_cost_com]
                metrics_finance["unit cost"]["energy cost"]["residential"], \
                    metrics_finance["unit cost"]["energy cost"][
                    "commercial"] = [energy_unit_cost_res,
                                     energy_unit_cost_com]
                metrics_finance["unit cost"]["carbon cost"]["residential"], \
                    metrics_finance["unit cost"]["carbon cost"][
                    "commercial"] = [carb_unit_cost_res, carb_unit_cost_com]
                # Update internal rate of return
                metrics_finance["irr (w/ energy costs)"] = irr_e
                metrics_finance["irr (w/ energy and carbon costs)"] = irr_ec
                # Update payback period
                metrics_finance["payback (w/ energy costs)"] = payback_e
                metrics_finance["payback (w/ energy and carbon costs)"] = \
                    payback_ec
                # Update cost of conserved energy
                metrics_finance["cce"] = cce
                metrics_finance["cce (w/ carbon cost benefits)"] = cce_bens
                # Update cost of conserved carbon
                metrics_finance["ccc"] = ccc
                metrics_finance["ccc (w/ energy cost benefits)"] = ccc_bens

                # Set measure consumer-level metrics to finalized status
                m.update_results["financial metrics"] = False

    def metric_update(self, m, life_base, life_meas, scost_base,
                      scost_meas_delt, esave, ecostsave, csave, ccostsave,
                      scost_meas, ecost_meas, ccost_meas, opts):
        """Calculate measure financial metrics for a given year.

        Notes:
            Calculate internal rate of return, simple payback, and cost of
            conserved energy/carbon from cash flows and energy/carbon
            savings across the measure lifetime. In the cash flows, represent
            the benefits of longer lifetimes for lighting equipment ECMs over
            comparable baseline technologies.

        Args:
            m (object): Measure object.
            nunits (int): Total competed baseline units in a given year.
            nunits_meas (int): Total competed units captured by measure in
                given year.
            life_base (float): Baseline technology lifetime.
            life_meas (float): Measure lifetime.
            scost_base (float): Per unit baseline capital cost in given year.
            scost_meas_delt (float): Per unit incremental capital
                cost for measure over baseline unit in given year.
            esave (float): Per unit annual energy savings over measure
                lifetime, starting in given year.
            ecostsave (float): Per unit annual energy cost savings over
                measure lifetime, starting in a given year.
            csave (float): Per unit annual avoided carbon emissions over
                measure lifetime, starting in given year.
            ccostsave (float): Per unit annual carbon cost savings over
                measure lifetime, starting in a given year.
            scost_meas (float): Per unit measure capital cost in given year.
            ecost_meas (float): Per unit measure energy cost in given year.
            ccost_meas (float): Per unit measure carbon cost in given year.
            opts (object): Stores user-specified execution options.

        Returns:
            Consumer and portfolio-level financial metrics for the given
            measure cost savings inputs.
        """
        # Develop four initial cash flow scenarios over the measure life:
        # 1) Cash flows considering capital costs only
        # 2) Cash flows considering capital costs and energy costs
        # 3) Cash flows considering capital costs and carbon costs
        # 4) Cash flows considering capital, energy, and carbon costs

        # For lighting equipment ECMs only: determine when over the course of
        # the ECM lifetime (if at all) a cost gain is realized from an avoided
        # purchase of the baseline lighting technology due to longer measure
        # lifetime; store this information in a list of year indicators for
        # subsequent use below.  Example: an LED bulb lasts 30 years compared
        # to a baseline bulb's 10 years, meaning 3 purchases of the baseline
        # bulb would have occurred by the time the LED bulb has reached the
        # end of its life.
        added_stockcost_gain_yrs = []
        if (life_meas > life_base) and ("lighting" in m.end_use[
            "primary"]) and (m.measure_type == "full service") and (
                m.technology_type["primary"] == "supply"):
            for i in range(1, life_meas):
                if i % life_base == 0:
                    added_stockcost_gain_yrs.append(i - 1)

        # If the measure lifetime is less than 1 year, set it to 1 year
        # (a minimum for measure lifetime to work in below calculations)
        if life_meas < 1:
            life_meas = 1

        # Construct capital cost cash flows across measure life

        # Initialize incremental and total capital cost cash flows with
        # upfront incremental and total capital cost
        cashflows_s_delt = numpy.array(scost_meas_delt)
        cashflows_s_tot = numpy.array(scost_meas)

        for life_yr in range(0, life_meas):
            # Check whether an avoided cost of the baseline technology should
            # be added for given year; if not, set this term to zero
            if life_yr in added_stockcost_gain_yrs:
                scost_life = scost_base
            else:
                scost_life = 0

            # Add avoided capital costs as appropriate (e.g., for an LED
            # lighting measure with a longer lifetime than the comparable
            # baseline lighting technology)
            cashflows_s_delt = numpy.append(cashflows_s_delt, scost_life)
            cashflows_s_tot = numpy.append(cashflows_s_tot, scost_life)

        # Construct complete incremental and total energy and carbon cash
        # flows across measure lifetime. First term (reserved for initial
        # investment) is zero
        cashflows_e_delt, cashflows_c_delt = [
            numpy.append(0, [x] * life_meas) for x in [ecostsave, ccostsave]]
        cashflows_e_tot, cashflows_c_tot = [
            numpy.append(0, [x] * life_meas) for x in [ecost_meas, ccost_meas]]

        # Calculate net present values (NPVs) using the above cashflows
        npv_s_delt, npv_e_delt, npv_c_delt = [
            npf.npv(self.handyvars.discount_rate, x) for x in [
                cashflows_s_delt, cashflows_e_delt, cashflows_c_delt]]

        # Develop arrays of energy and carbon savings across measure
        # lifetime (for use in cost of conserved energy and carbon calcs).
        # First term (reserved for initial investment figure) is zero, and
        # each array is normalized by number of captured stock units
        esave_array = numpy.append(0, [esave] * life_meas)
        csave_array = numpy.append(0, [csave] * life_meas)

        # Calculate Net Present Value and annuity equivalent Net Present Value
        # of the above energy and carbon savings
        npv_esave = npf.npv(self.handyvars.discount_rate, esave_array)
        npv_csave = npf.npv(self.handyvars.discount_rate, csave_array)

        # Calculate portfolio-level financial metrics

        # Calculate cost of conserved energy w/ and w/o carbon cost savings
        # benefits. Restrict denominator values less than or equal to zero
        if npv_esave > 0:
            cce = (-npv_s_delt / npv_esave)
            cce_bens = (-(npv_s_delt + npv_c_delt) / npv_esave)
        else:
            cce, cce_bens = [999 for n in range(2)]

        # Calculate cost of conserved carbon w/ and w/o energy cost savings
        # benefits. Restrict denominator values less than or equal to zero
        if npv_csave > 0:
            ccc = (-npv_s_delt / (npv_csave * 1000000))
            ccc_bens = (-(npv_s_delt + npv_e_delt) /
                        (npv_csave * 1000000))
        else:
            ccc, ccc_bens = [999 for n in range(2)]

        # Calculate internal rate of return and simple payback for capital
        # + energy and capital + energy + carbon cash flows.  Use try/
        # except to handle cases where IRR/payback cannot be calculated

        # IRR and payback given capital + energy cash flows
        try:
            irr_e = npf.irr(cashflows_s_delt + cashflows_e_delt)
            if not math.isfinite(irr_e):
                raise (ValueError)
        except (ValueError, LinAlgError):
            irr_e = 999
        try:
            payback_e = self.payback(cashflows_s_delt + cashflows_e_delt)
        except (ValueError, LinAlgError):
            payback_e = 999
        # IRR and payback given capital + energy + carbon cash flows
        try:
            irr_ec = npf.irr(
                cashflows_s_delt + cashflows_e_delt + cashflows_c_delt)
            if not math.isfinite(irr_ec):
                raise (ValueError)
        except (ValueError, LinAlgError):
            irr_ec = 999
        try:
            payback_ec = \
                self.payback(
                    cashflows_s_delt + cashflows_e_delt + cashflows_c_delt)
        except (ValueError, LinAlgError):
            payback_ec = 999

        # Set unit capital and operating costs using the above
        # cashflows for later use in measure competition calculations. For
        # residential sector measures, unit costs are simply the unit-level
        # capital and operating costs for the measure.  For commerical
        # sector measures, unit costs are translated to life cycle capital
        # and operating costs across the measure lifetime using multiple
        # discount rate levels that reflect various degrees of risk
        # tolerance observed amongst commercial adopters.  These discount
        # rate levels are imported from commercial AEO demand module data.

        # Populate unit costs for residential sector
        # Check whether measure applies to residential sector
        if any([x in ["single family home", "multi family home",
                      "mobile home"] for x in m.bldg_type]):
            unit_cost_s_res, unit_cost_e_res, unit_cost_c_res = [
                scost_meas, ecost_meas, ccost_meas]
        # If measure does not apply to residential sector, set residential
        # unit costs to 'None'
        else:
            unit_cost_s_res, unit_cost_e_res, unit_cost_c_res = (
                None for n in range(3))

        # Populate unit costs for commercial sector
        # Check whether measure applies to commercial sector
        if any([x not in ["single family home", "multi family home",
                          "mobile home"] for x in m.bldg_type]):
            if opts.high_res_comp is False:
                unit_cost_s_com, unit_cost_e_com, unit_cost_c_com = (
                    {} for n in range(3))
                # Set unit cost values under 7 discount rate categories
                try:
                    for ind, tps in enumerate(
                            self.handyvars.com_timeprefs["rates"]):
                        unit_cost_s_com["rate " + str(ind + 1)], \
                            unit_cost_e_com["rate " + str(ind + 1)], \
                            unit_cost_c_com["rate " + str(ind + 1)] = \
                            [npf.npv(tps, x) for x in [
                             cashflows_s_tot, cashflows_e_tot,
                             cashflows_c_tot]]
                        if any([not math.isfinite(x) for x in [
                                unit_cost_s_com["rate " + str(ind + 1)],
                                unit_cost_e_com["rate " + str(ind + 1)],
                                unit_cost_c_com["rate " + str(ind + 1)]]]):
                            raise (ValueError)
                except ValueError:
                    unit_cost_s_com, unit_cost_e_com, unit_cost_c_com = (
                        None for n in range(3))
            else:
                # Finalize annual energy and carbon costs
                unit_cost_e_com, unit_cost_c_com = [ecost_meas, ccost_meas]
                # Annualize unit stock costs under 7 hurdle rates, where hurdle rate is 7 distinct
                # time preference premiums over the risk-free interest rate plus the risk-free rate
                unit_cost_s_com = {}
                for ind, tps in enumerate(self.handyvars.com_timeprefs["rates"]):
                    try:
                        unit_cost_s_com["rate " + str(ind + 1)] = \
                            scost_meas * (tps / (1 - ((1 + tps) ** -life_meas)))
                    # If hurdle rate is zero, annualize stock costs by dividing by lifetime
                    except ZeroDivisionError:
                        unit_cost_s_com = scost_meas / life_meas

        # If measure does not apply to commercial sector, set commercial
        # unit costs to 'None'
        else:
            unit_cost_s_com, unit_cost_e_com, unit_cost_c_com = (
                None for n in range(3))

        # Return all updated economic metrics
        return unit_cost_s_res, unit_cost_e_res, unit_cost_c_res, \
            unit_cost_s_com, unit_cost_e_com, unit_cost_c_com, irr_e, \
            irr_ec, payback_e, payback_ec, cce, cce_bens, ccc, ccc_bens

    def payback(self, cashflows):
        """Calculate simple payback period.

        Notes:
            Calculate the simple payback period given an input list of
            cash flows, which may be uneven.

        Args:
            cashflows (list): Cash flows across measure lifetime.

        Returns:
            Simple payback period for the input cash flows.
        """
        # Separate initial investment and subsequent cash flows
        # from "cashflows" input; extend cashflows up until 100 years
        # out to ensure calculation of all paybacks under 100 years
        investment, cashflows = cashflows[0], list(
            cashflows[1:]) + [cashflows[-1]] * (100 - len(cashflows[1:]))
        # If initial investment is positive, payback = 0
        if investment >= 0:
            payback_val = 0
        else:
            # Find absolute value of initial investment to compare
            # subsequent cash flows against
            investment = abs(investment)
            # Initialize cumulative cashflow and # years tracking
            total, years, cumulative = 0, 0, []
            # Add to years and cumulative cashflow trackers while cumulative
            # cashflow < investment
            for cashflow in cashflows:
                total += cashflow
                if total < investment:
                    years += 1
                cumulative.append(total)
            # If investment pays back within the measure lifetime,
            # calculate this payback period in years
            if years < len(cashflows):
                a = years
                # Case where payback period < 1 year
                if (years - 1) < 0:
                    b = investment
                    c = cumulative[0]
                # Case where payback period >= 1 year
                else:
                    b = investment - cumulative[years - 1]
                    c = cumulative[years] - cumulative[years - 1]
                payback_val = a + (b / c)
            # If investment does not pay back within measure lifetime,
            # set payback period to artifically high number
            else:
                payback_val = 999

        # Return updated payback period value in years
        return payback_val

    def compete_measures(self, adopt_scheme, htcl_totals, opts):
        """Compete/apportion total stock/energy/carbon/cost across measures.

        Notes:
            Adjust each competing measure's 'baseline' and 'efficient'
            energy/carbon/cost to reflect either a) direct competition between
            measures, or b) the indirect effects of measure competition.

        Args:
            adopt_scheme (string): Assumed consumer adoption scenario.
            htcl_totals (tuple): Heating/cooling energy totals by climate zone,
                building type, and structure type.
            opts (object): Stores user-specified execution options.
        """
        # Establish list of key chains and supporting competition data for all
        # stock/energy/carbon/cost microsegments that contribute to a measure's
        # total stock/energy/carbon/cost microsegments, across active measures
        mseg_keys, mkts_adj = ([] for n in range(2))
        for x in self.measures:
            mseg_keys.extend(x.markets[adopt_scheme]["competed"][
                "mseg_adjust"]["contributing mseg keys and values"].keys())
            mkts_adj.append(x.markets[adopt_scheme]["competed"]["mseg_adjust"])

        # Establish list of unique key chains in mseg_keys list above,
        # ensuring that all 'primary' microsegments (e.g., relating to direct
        # equipment replacement) are ordered and updated before 'secondary'
        # microsegments (e.g., relating to indirect effects of equipment
        # replacement, such as reduced waste heat from changes in lighting)
        msegs = sorted(numpy.unique(mseg_keys))

        # Initialize a dict used to store data on overlaps between supply-side
        # heating/cooling ECMs (e.g., HVAC equipment) and demand-side
        # heating/cooling ECMs (e.g., envelope). If the current set of ECMs
        # does not affect both supply-side and demand-side heating/cooling
        # markets, this dict is set to None
        if any(["supply" in x for x in msegs]) and \
           any(["demand" in x for x in msegs]):
            htcl_adj_data = {"supply": {}, "demand": {}}
        else:
            htcl_adj_data = None

        # Run through all unique contributing microsegments in the above list,
        # determining how the initial measure stock/energy/carbon/cost data
        # associated with each should be adjusted to reflect the effects of
        # measure competition
        for msu in msegs:

            # Determine the subset of measures that pertain to the current
            # contributing microsegment
            measures_adj = [self.measures[x] for x in range(
                0, len(self.measures)) if msu in mkts_adj[x][
                "contributing mseg keys and values"].keys()]

            # Create short name for all ECM competition data pertaining to
            # current contributing microsegment
            msu_mkts = [m.markets[adopt_scheme]["competed"][
                "mseg_adjust"]["contributing mseg keys and values"][msu] for
                m in measures_adj]

            # If the current contributing microsegment is of the 'primary'
            # type, directly compete the microsegment across applicable
            # measures
            if "primary" in msu:
                # If multiple measures are competing for the primary
                # microsegment, determine the market shares of each competing
                # measure and adjust primary stock/energy/carbon/cost
                # totals for each measure accordingly, using separate market
                # share modeling routines for residential/commercial sectors.
                if len(measures_adj) > 1 and any(x in msu for x in (
                        'single family home', 'multi family home',
                        'mobile home')):
                    self.compete_res_primary(measures_adj, msu, adopt_scheme, opts)
                elif len(measures_adj) > 1 and all(x not in msu for x in (
                        'single family home', 'multi family home',
                        'mobile home')):
                    self.compete_com_primary(measures_adj, msu, adopt_scheme, opts)
            # If the current contributing microsegment is of the 'secondary'
            # type, adjust the microsegment across applicable measures as
            # needed to reflect competition of associated primary
            # contributing microsegment(s) for each measure
            elif "secondary" in msu:
                # Determine the climate zone, building type, and structure type
                # needed to link the secondary microsegment and associated3
                # primary microsegment(s)
                mseg_separate = _literal_eval_cached(msu)
                secnd_mseg_adjkey = str((
                    mseg_separate[1], mseg_separate[2], mseg_separate[-1]))
                # Determine the subset of measures pertaining to the given
                # secondary microsegment that require total energy/carbon/cost
                # adjustments due to changes in associated primary
                # microsegment(s) (note that secondary microsegments do not
                # affect stock totals, only energy/carbon and associated costs)
                measures_adj_scnd = [self.measures[x] for x in range(
                    0, len(self.measures)) if self.measures[x] in
                    measures_adj and any(
                    [(y[1] > 0) for y in mkts_adj[x][
                        "secondary mseg adjustments"]["market share"][
                        "original energy (total captured)"][
                        secnd_mseg_adjkey].items()])]
                # If at least one applicable measure requires adjustments to
                # total secondary energy/carbon/cost, proceed with the
                # adjustment calculation
                if len(measures_adj_scnd) > 0:
                    self.secondary_adj(measures_adj_scnd, msu,
                                       secnd_mseg_adjkey, adopt_scheme)

            # For any contributing microsegment that pertains to heating or
            # cooling, record data needed for additional adjustments to remove
            # overlaps between the supply-side and demand-side of heating
            # and cooling energy (note that supply-side and demand-side heating
            # and cooling ECMs are not directly competed). NOTE: EXCLUDE
            # SECONDARY HEATING/COOLING MICROSEGMENTS FOR NOW UNTIL
            # REASONABLE APPROACH FOR ADJUSTING THESE IS IMPLEMENTED

            # Ensure the current contributing microsegment pertains to
            # heating or cooling (marked by 'supply' or 'demand' keys) and
            # that both supply and demand-side ECMs are present in the analysis
            if ('primary' in msu and
                ('supply' in msu or 'demand' in msu)) and \
                    htcl_adj_data is not None:
                htcl_adj_data = self.htcl_adj_rec(
                    htcl_adj_data, msu, msu_mkts, htcl_totals)

        # Once all direct competition is finished, remove all recorded
        # overlapping energy use and associated carbon/costs between
        # supply-side and demand-side heating and cooling ECMs, provided both
        # are present in the analysis
        if htcl_adj_data is not None:
            # Find the subset of ECMs that applies to heating and cooling
            measures_htcl_adj = [m for m in self.measures if any([
                z[0] in ["heating", "cooling", "secondary heating"] for
                z in m.end_use.values() if z is not None])]

            # Remove energy, carbon, and cost overlaps between supply-side and
            # demand-side heating/cooling ECMs
            self.htcl_adj(measures_htcl_adj, adopt_scheme, htcl_adj_data)

    def compete_res_primary(self, measures_adj, mseg_key, adopt_scheme, opts):
        """Apportion stock/energy/carbon/cost across residential measures.

        Notes:
            Determine the shares of a given market microsegment that are
            captured by a series of residential efficiency measures that
            compete for this market microsegment.

        Args:
            measures_adj (list): Competing residential measure objects.
            mseg_key (string): Competed market microsegment information
                (mseg type->czone->bldg->fuel->end use->technology type
                 ->structure type).
            adopt_scheme (string): Assumed consumer adoption scenario.
            opts (object): Stores user-specified execution options.
        """
        # Initialize list of dicts that each store the annual market fractions
        # captured by competing measures; also initialize a dict that sums
        # market fractions by year across competing measures (used to normalize
        # the measure market fractions such that they all sum to 1)
        mkt_fracs = [{} for meas in range(0, len(measures_adj))]
        mkt_fracs_tot = dict.fromkeys(self.handyvars.aeo_years, 0)

        # Find mseg key to use in pulling stock, cost, and consumer choice weight data (in some
        # cases, like cooling msegs for heat pump tech,stock turnover and cost information
        # for current msegs should be linked to another mseg – heating msegs, in the HP case)
        stk_cost_dat_keys = [self.find_join_keys(m, mseg_key) for m in measures_adj]

        # Calculate the total annualized cost (capital + operating) needed to
        # determine market shares below. Handle calculation differently depending on whether
        # costs are determined on aggregate across all contributing microsegments for the measure
        # or are specific to the current contributing microsegment's cost data
        if opts.high_res_comp is False:
            # Set abbreviated names for the dictionaries containing measure
            # capital and operating cost values, accessed further below

            # Unit upfront capital cost dictionary (calculated across all measure segments)
            unit_cost_s_in = [m.financial_metrics["unit cost"]["stock cost"][
                "residential"] for m in measures_adj]
            # Unit annual operating cost dictionary (calculated across all measure segments)
            unit_cost_e_in = [m.financial_metrics["unit cost"]["energy cost"][
                "residential"] for m in measures_adj]
            # Shorthand for mseg information to use in pulling consumer choice weights later
            choice_mseg = [mseg_key] * len(measures_adj)
        else:
            # Shorthand for mseg-specific stock/cost data; use mseg info. pulled above
            try:
                markets_uc_stk = [
                    m.markets["Technical potential"]["uncompeted"]["mseg_adjust"][
                        "contributing mseg keys and values"][
                        stk_cost_dat_keys[m_ind][0]] for m_ind, m in enumerate(measures_adj)]
                # Shorthand for mseg information to use in pulling consumer choice weights later
                choice_mseg = [stk_cost_dat_keys[m_ind][0] for m_ind, m in enumerate(measures_adj)]
            except KeyError:
                try:
                    markets_uc_stk = [
                        m.markets["Technical potential"]["uncompeted"]["mseg_adjust"][
                            "contributing mseg keys and values"][
                            stk_cost_dat_keys[m_ind][1]] for m_ind, m in enumerate(measures_adj)]
                    # Shorthand for mseg information to use in pulling consumer choice weights later
                    choice_mseg = [stk_cost_dat_keys[m_ind][1] for
                                   m_ind, m in enumerate(measures_adj)]
                except KeyError:
                    # Handle case where expected microsegment stock data to be linked to the stock
                    # data for the current microsegment is not available; key in stock data with
                    # current microsegment info.
                    markets_uc_stk = [m.markets["Technical potential"]["uncompeted"][
                        "mseg_adjust"]["contributing mseg keys and values"][
                            mseg_key] for m_ind, m in enumerate(measures_adj)]
                    # Shorthand for mseg information to use in pulling consumer choice weights later
                    choice_mseg = [mseg_key] * len(measures_adj)

            # Shorthand for linked stock and energy costs, to be added to unit costs below
            lnk_costs_in = [m.markets["Technical potential"]["uncompeted"]["mseg_adjust"][
                            "linked mseg values"] for m in measures_adj]
            # Initialize linked stock and energy costs as zero
            lnk_costs_fin = [
                {v: {yr: 0 for yr in self.handyvars.aeo_years} for v in ["stock", "energy"]}
                for m in measures_adj]
            # Loop through linked stock and energy costs dicts for each measure and pull any
            # linked data into dictionary, to be added to anchor mseg stock and energy costs
            for m_ind, l in enumerate(lnk_costs_in):
                # If linked costs are available, dict will have keys; each key is anchor mseg
                if len(l) != 0:
                    # If current mseg information is not found in linked costs dict, continue
                    try:
                        lnk_costs_fin[m_ind] = {
                            v: l[choice_mseg[m_ind]][v] for v in ["stock", "energy"]}
                    except KeyError:
                        continue
            # For multi-fuel heating-anchored measures (e.g., distillate + LPG), pool stock and
            # costs across all matching anchor heating segments onto the paired cooling segment
            for m_ind, m in enumerate(measures_adj):
                ctb_dict_tp = m.markets["Technical potential"]["uncompeted"][
                    "mseg_adjust"]["contributing mseg keys and values"]
                multi_keys = self.find_multi_anchor_join_keys(m, mseg_key, ctb_dict_tp)
                if multi_keys is not None:
                    markets_uc_stk[m_ind] = {
                        "stock": {"competed": {"measure": {
                            yr: sum(ctb_dict_tp[k]["stock"]["competed"]["measure"][yr]
                                    for k in multi_keys)
                            for yr in self.handyvars.aeo_years}}},
                        "cost": {
                            "stock": {"competed": {"efficient": {
                                yr: sum(ctb_dict_tp[k]["cost"]["stock"]["competed"]["efficient"][yr]
                                        for k in multi_keys)
                                for yr in self.handyvars.aeo_years}}},
                            "energy": {"competed": {"efficient": {
                                yr: sum(
                                    ctb_dict_tp[k]["cost"]["energy"]["competed"]["efficient"][yr]
                                    for k in multi_keys)
                                for yr in self.handyvars.aeo_years}}}}}
                    non_zero_keys = [
                        k for k in multi_keys if any(
                            ctb_dict_tp[k]["stock"]["total"]["all"][yr] != 0
                            for yr in self.handyvars.aeo_years)]
                    choice_mseg[m_ind] = non_zero_keys[0] if non_zero_keys else multi_keys[0]
                    if len(lnk_costs_in[m_ind]) != 0:
                        lnk_costs_fin[m_ind] = {
                            v: {yr: sum(
                                lnk_costs_in[m_ind].get(k, {}).get(v, {}).get(yr, 0)
                                for k in multi_keys)
                                for yr in self.handyvars.aeo_years}
                            for v in ["stock", "energy"]}
            # Shorthand for number of units captured by measure
            n_units = [markets_uc_stk[m_ind]["stock"]["competed"]["measure"]
                       for m_ind, m in enumerate(measures_adj)]
            # Unit upfront capital cost dictionary (calculated for current mseg only); account for
            # any linked costs as well
            unit_cost_s_in = [{
                yr: ((markets_uc_stk[m_ind]["cost"]["stock"]["competed"]["efficient"][yr] +
                      lnk_costs_fin[m_ind]["stock"][yr]) /
                     n_units[m_ind][yr]) * self.handyvars.cost_convert["stock"]
                if n_units[m_ind][yr] != 0 else 0 for yr in self.handyvars.aeo_years}
                for m_ind, m in enumerate(measures_adj)]

            # Unit annual operating cost dictionary (calculated for current mseg only); account for
            # any linked costs as well
            unit_cost_e_in = [{
                yr: ((markets_uc_stk[m_ind]["cost"]["energy"]["competed"]["efficient"][yr] +
                      lnk_costs_fin[m_ind]["energy"][yr]) /
                     n_units[m_ind][yr]) *
                self.handyvars.cost_convert["energy"]
                if n_units[m_ind][yr] != 0 else 0 for yr in self.handyvars.aeo_years}
                for m_ind, m in enumerate(measures_adj)]

        # Find the year range in which at least one measure that applies
        # to the competed primary microsegment is on the market
        years_on_mkt_all = []
        [years_on_mkt_all.extend(x.yrs_on_mkt) for x in measures_adj]
        years_on_mkt_all = numpy.unique(years_on_mkt_all)

        # Set market entry years for all competing measures
        mkt_entry_yrs = [
            m.market_entry_year for m in measures_adj]

        # Determine whether any sub-federal appliance use restrictions (e.g., emissions standards
        # on fossil appliances) affect the current competed microsegment/measures in the competed
        # set. Reflect these effects on years measure is allowed on the market, and in cases where
        # the restriction is only partial, the fraction of market affected by it.
        yrs_on_mkt, noapply_sbmkt_fracs_regs = self.state_app_reg_screen(
            measures_adj, stk_cost_dat_keys)

        # If user requested that consumers always choose the lowest first cost technology from
        # among the competing options, set market shares directly from unit upfront costs
        fc_fracs = self.first_cost_mkt_fracs(
            unit_cost_s_in, yrs_on_mkt, n_units if opts.high_res_comp is True else None) if (
            opts.first_cost_choice) else None
        # Flag years in which first costs cannot determine shares (no eligible measure); the
        # standard market share calculation is used for those years below
        fc_undetermined = fc_fracs is not None and any(
            fc_fracs[0][yr] is None for yr in self.handyvars.aeo_years)

        # Lowest first cost market share: avoid expensive market share calculations and use
        # precomputed fraction
        if fc_fracs is not None and not fc_undetermined:
            for ind in range(len(measures_adj)):
                for yr in self.handyvars.aeo_years:
                    if yr in yrs_on_mkt[ind]:
                        mkt_fracs[ind][yr] = fc_fracs[ind][yr]
                    elif yr not in years_on_mkt_all:
                        mkt_fracs[ind][yr] = 1 / len(measures_adj) if len(measures_adj) > 1 else 0
                    else:
                        mkt_fracs[ind][yr] = 0
        else:
            # Loop through competing measures and calculate market shares for
            # each based on their annualized capital and operating costs
            for ind, m in enumerate(measures_adj):
                # Set measure markets and market adjustment information

                # Pre-compute the choice-parameter sub-dict for this measure once
                # (avoids re-traversing the full dict on every year iteration).
                try:
                    _choice_params = m.markets[adopt_scheme]["competed"][
                        "mseg_adjust"]["competed choice parameters"][str(choice_mseg[ind])]
                except KeyError:
                    _choice_params = None

                # Loop through all years in time horizon
                for yr in self.handyvars.aeo_years:
                    # Ensure measure is on the market in given year
                    if yr in yrs_on_mkt[ind]:
                        # Set measure capital and operating cost inputs. * Note:
                        # operating cost is set to just energy costs (for now), but
                        # could be expanded to include maintenance and carbon costs

                        # Set capital cost (handle as numpy array or point value)
                        if isinstance(unit_cost_s_in[ind][yr], numpy.ndarray):
                            cap_cost = numpy.zeros(len(unit_cost_s_in[ind][yr]))
                            for i in range(0, len(unit_cost_s_in[ind][yr])):
                                cap_cost[i] = unit_cost_s_in[ind][yr][i]
                        else:
                            cap_cost = unit_cost_s_in[ind][yr]
                        # Set operating cost (handle as numpy array or point value)
                        if isinstance(unit_cost_e_in[ind][yr], numpy.ndarray):
                            op_cost = numpy.zeros(len(unit_cost_e_in[ind][yr]))
                            for i in range(0, len(unit_cost_e_in[ind][yr])):
                                op_cost[i] = unit_cost_e_in[ind][yr][i]
                        else:
                            op_cost = unit_cost_e_in[ind][yr]

                        # Calculate measure market fraction using log-linear
                        # regression equation that takes capital/operating
                        # costs as inputs

                        # Handle case where cost is None
                        try:
                            # Calculate weighted sum of incremental capital and
                            # operating costs
                            sum_wt = cap_cost * \
                                _choice_params["b1"][yr] + op_cost * \
                                _choice_params["b2"][yr]

                            # Guard against cases with very low weighted sums of
                            # incremental capital and operating costs
                            if not isinstance(sum_wt, numpy.ndarray) and \
                                    sum_wt < -500:
                                self.warn_clamped_weight(
                                    m, mseg_key, yr, _choice_params, opts)
                                sum_wt = -500
                            elif isinstance(sum_wt, numpy.ndarray) and any([
                                    x < -500 for x in sum_wt]):
                                self.warn_clamped_weight(
                                    m, mseg_key, yr, _choice_params, opts)
                                sum_wt = [-500 if x < -500 else x for x in sum_wt]

                            # Calculate market fraction
                            mkt_fracs[ind][yr] = numpy.exp(sum_wt)
                        except TypeError:
                            mkt_fracs[ind][yr] = 0

                        # Add calculated market fraction to mkt fraction sum
                        mkt_fracs_tot[yr] = \
                            mkt_fracs_tot[yr] + mkt_fracs[ind][yr]

            # Loop through competing measures to normalize their calculated
            # market shares to the total market share sum; use normalized
            # market shares to make adjustments to each measure's master
            # microsegment values
            for ind, m in enumerate(measures_adj):
                # Calculate annual market share fraction for the measure and
                # adjust measure's master microsegment values accordingly
                for yr in self.handyvars.aeo_years:
                    # Ensure measure is on the market in given year; if not,
                    # the measure either splits the market with other
                    # competing measures if none of those measures is on
                    # the market either, or else has a market share of zero
                    if yr in yrs_on_mkt[ind]:
                        if ((not isinstance(mkt_fracs_tot[yr], numpy.ndarray) and
                             mkt_fracs_tot[yr] != 0) or (
                            isinstance(mkt_fracs_tot[yr], numpy.ndarray) and all(
                                mkt_fracs_tot[yr] != 0))):
                            mkt_fracs[ind][yr] = \
                                mkt_fracs[ind][yr] / mkt_fracs_tot[yr]
                        else:
                            # No usable cost information: split the market evenly across the
                            # measures on the market in this year, such that shares sum to 1
                            mkt_fracs[ind][yr] = 1 / sum(
                                1 for k in range(len(measures_adj)) if yr in yrs_on_mkt[k])
                    elif yr not in years_on_mkt_all:
                        mkt_fracs[ind][yr] = 1 / len(measures_adj)
                    else:
                        mkt_fracs[ind][yr] = 0

        # Where first costs determine market shares in some years but not others, the standard
        # market share calculation above sets the shares for the undetermined years and the first
        # cost shares are used for the remaining years
        if fc_fracs is not None and fc_undetermined:
            for ind in range(len(measures_adj)):
                for yr in self.handyvars.aeo_years:
                    if fc_fracs[ind][yr] is not None and yr in yrs_on_mkt[ind]:
                        mkt_fracs[ind][yr] = fc_fracs[ind][yr]

        # Calculate final adjustments to market shares to reflect sub-market scaling fractions
        # in the measure definition and/or sub-federal appliance restrictions that affect
        # the current competed market
        added_sbmkt_fracs, mkt_fracs = self.final_mktshare_adj(
            measures_adj, mseg_key, adopt_scheme, years_on_mkt_all, mkt_fracs,
            noapply_sbmkt_fracs_regs,
            fc_costs=unit_cost_s_in if opts.first_cost_choice else None,
            fc_n_units=n_units if (opts.first_cost_choice and opts.high_res_comp is True)
            else None)

        # Precompute min market entry year and per-year weighting_yrs prefix
        # lists once for each measure (avoids re-sorting inside compete_adj
        # on every year × measure call — a significant hot-spot).
        min_mkt_entry_yr = min(mkt_entry_yrs)
        all_adj_keys_sorted = sorted(mkt_fracs[0].keys(), key=int)

        # Loop through competing measures and apply competed market shares
        # and gains from sub-market fractions to each ECM's total energy,
        # carbon, and cost impacts
        for m_ind, m in enumerate(measures_adj):
            # Set measure markets and market adjustment information
            # Establish starting energy/carbon/cost totals, energy/carbon/cost
            # results breakout information, and current contributing primary
            # energy/carbon/cost information for measure
            mast, adj_out_break, adj, mast_list_base, mast_list_eff, \
                adj_list_eff, adj_list_base, adj_stk_trk = \
                self.compete_adj_dicts(m, mseg_key, adopt_scheme, stk_cost_dat_keys[m_ind])
            # Build a mapping yr -> weighting_yrs prefix once per measure so
            # compete_adj doesn't need to recompute it for every year call.
            weighting_yrs_map = {}
            prefix = []
            for _wy in all_adj_keys_sorted:
                if int(_wy) >= min_mkt_entry_yr:
                    prefix = prefix + [_wy]
                    weighting_yrs_map[_wy] = prefix[:]
            # Pre-compute vs_list_init once per measure/mseg (depends on all
            # years but is constant across year iterations).
            _energy_brk = adj_out_break["base fuel"]["energy"]
            # Include variant only if its energy breakout data is present.
            # The zero-value check was intended but was a no-op due to a bug
            # (bare generator expression is always truthy); simplified here since
            # it has not caused issues in practice.
            vs_list_init = [
                v if _energy_brk[v] is not None else ""
                for v in ["baseline", "efficient"]]
            for yr in self.handyvars.aeo_years:
                # Make the adjustment to the measure's stock/energy/carbon/
                # cost totals and breakouts based on its updated competed
                # market share and stock turnover rates
                self.compete_adj(
                        mkt_fracs[m_ind], added_sbmkt_fracs[m_ind], mast,
                        adj_out_break, adj, mast_list_base, mast_list_eff,
                        adj_list_eff, adj_list_base, yr, mseg_key, m, adopt_scheme,
                        min_mkt_entry_yr, adj_stk_trk, weighting_yrs_map, vs_list_init)

    def compete_com_primary(self, measures_adj, mseg_key, adopt_scheme, opts):
        """Apportion stock/energy/carbon/cost across commercial measures.

        Notes:
            Determines the shares of a given market microsegment that are
            captured by a series of commerical efficiency measures that
            compete for this market microsegment.

        Args:
            measures_adj (list): Competing commercial measure objects.
            mseg_key (string): Competed market microsegment information
                (mseg type->czone->bldg->fuel->end use->technology type
                 ->structure type).
            adopt_scheme (string): Assumed consumer adoption scenario.
            opts (object): Stores user-specified execution options.
        """
        # Initialize list of dicts that each store the annual market fractions
        # captured by competing measures; also initialize a dict that records
        # the total annualized capital + operating costs for each measure
        # and discount rate level (used to choose which measure is adopted
        # under each discount rate level)
        mkt_fracs = [{} for meas in range(0, len(measures_adj))]
        tot_cost = [{} for meas in range(0, len(measures_adj))]

        # Find mseg key to use in pulling stock, cost, and consumer choice weight data (in some
        # cases, like cooling msegs for heat pump tech,stock turnover and cost information
        # for current msegs should be linked to another mseg – heating msegs, in the HP case)
        stk_cost_dat_keys = [self.find_join_keys(m, mseg_key) for m in measures_adj]

        # Calculate the total annualized cost (capital + operating) needed to
        # determine market shares below. Handle calculation differently depending on whether
        # costs are determined on aggregate across all contributing microsegments for the measure
        # or are specific to the current contributing microsegment's cost data
        if opts.high_res_comp is False:
            # Set abbreviated names for the dictionaries containing measure
            # capital and operating cost values, accessed further below

            # Unit stock cost dictionary
            unit_cost_s_in = [m.financial_metrics["unit cost"]["stock cost"][
                "commercial"] for m in measures_adj]
            # Unit operating cost dictionary
            unit_cost_e_in = [m.financial_metrics["unit cost"]["energy cost"][
                "commercial"] for m in measures_adj]
            # Legacy commercial competition calculations (used when user does not specify
            # high-resolution competition option) summarize energy costs across all discount
            # rate bins; flag for handling below
            op_cost_rate_bins = True
            # Shorthand for mseg information to use in pulling consumer choice weights later
            choice_mseg = [mseg_key] * len(measures_adj)
        else:
            # Shorthand for mseg-specific stock/stock cost data; use mseg info. pulled above
            try:
                markets_uc_stk, markets_uc_capfact = [[
                    m.markets["Technical potential"]["uncompeted"]["mseg_adjust"][x][
                        stk_cost_dat_keys[m_ind][0]] for m_ind, m in enumerate(measures_adj)]
                    for x in ["contributing mseg keys and values", "capacity factor"]]
                # Shorthand for mseg information to use in pulling consumer choice weights later
                choice_mseg = [stk_cost_dat_keys[m_ind][0] for
                               m_ind, m in enumerate(measures_adj)]
            except KeyError:
                try:
                    markets_uc_stk, markets_uc_capfact = [[
                        m.markets["Technical potential"]["uncompeted"]["mseg_adjust"][x][
                            stk_cost_dat_keys[m_ind][1]] for m_ind, m in enumerate(measures_adj)]
                        for x in ["contributing mseg keys and values", "capacity factor"]]
                    # Shorthand for mseg information to use in pulling consumer choice weights later
                    choice_mseg = [stk_cost_dat_keys[m_ind][1] for
                                   m_ind, m in enumerate(measures_adj)]
                except KeyError:
                    # Handle case where expected microsegment stock data to be linked to the stock
                    # data for the current microsegment is not available; key in stock data with
                    # current microsegment stock info.
                    markets_uc_stk, markets_uc_capfact = [[m.markets[
                        "Technical potential"]["uncompeted"]["mseg_adjust"][x][
                            mseg_key] for m_ind, m in enumerate(measures_adj)] for x in [
                        "contributing mseg keys and values", "capacity factor"]]
                    # Shorthand for mseg information to use in pulling consumer choice weights later
                    choice_mseg = [mseg_key] * len(measures_adj)

            # Shorthand for number of units captured by measure
            n_units = [markets_uc_stk[m_ind]["stock"]["competed"]["measure"]
                       for m_ind, m in enumerate(measures_adj)]
            # Commercial stock denotes units of service demand, but unit stock costs are in terms
            # of units of service capacity; use reported capacity factor to convert between
            stk_cap_fact = [markets_uc_capfact[m_ind] for m_ind, m in enumerate(measures_adj)]
            # Measure lifetime (mseg-specific). If the measure lifetime is less than 1 year, set it
            # to 1 year (a minimum for measure lifetime to work in below calculations)
            life_meas = [markets_uc_stk[m_ind]["lifetime"]["measure"] if
                         markets_uc_stk[m_ind]["lifetime"]["measure"] >= 1 else 1 for
                         m_ind, m in enumerate(measures_adj)]

            # Shorthand for linked stock and energy costs, to be added to unit costs below
            lnk_costs_in = [m.markets["Technical potential"]["uncompeted"]["mseg_adjust"][
                            "linked mseg values"] for m in measures_adj]
            # Initialize linked stock and energy costs as zero
            lnk_costs_fin = [
                {v: {yr: 0 for yr in self.handyvars.aeo_years} for v in ["stock", "energy"]}
                for m in measures_adj]
            # Loop through linked stock and energy costs dicts for each measure and pull any
            # linked data into a dictionary, to be added to anchor mseg stock and energy costs
            for m_ind, l in enumerate(lnk_costs_in):
                # If linked costs are available, dict will have keys; each key is anchor mseg
                if len(l) != 0:
                    # If current mseg information is not found in linked costs dict, continue
                    try:
                        lnk_costs_fin[m_ind] = {
                            v: l[choice_mseg[m_ind]][v] for v in ["stock", "energy"]}
                    except KeyError:
                        continue

            # Unit upfront capital cost dictionary (calculated for current mseg only, not annual);
            # account for any linked costs as well
            unit_cost_s_in_unadj = [{
                yr: ((markets_uc_stk[m_ind]["cost"]["stock"]["competed"]["efficient"][yr] +
                      lnk_costs_fin[m_ind]["stock"][yr]) /
                     (n_units[m_ind][yr] * stk_cap_fact[m_ind])) *
                self.handyvars.cost_convert["stock"]
                if n_units[m_ind][yr] != 0 else 0 for yr in self.handyvars.aeo_years}
                for m_ind, m in enumerate(measures_adj)]
            # Annualize unit upfront costs
            unit_cost_s_in = [{yr: {} for yr in self.handyvars.aeo_years} for m in measures_adj]
            # Set unit cost values under 7 hurdle rates, where hurdle rate is 7 distinct time
            # preference premiums over the risk-free interest rate plus the risk-free rate
            for m_ind, m in enumerate(measures_adj):
                for yr in self.handyvars.aeo_years:
                    for ind, tps in enumerate(self.handyvars.com_timeprefs["rates"]):
                        try:
                            unit_cost_s_in[m_ind][yr]["rate " + str(ind + 1)] = \
                                unit_cost_s_in_unadj[m_ind][yr] * (
                                    tps / (1 - ((1 + tps) ** -life_meas[m_ind])))
                        # If hurdle rate is zero, annualize stock costs by dividing by lifetime
                        except ZeroDivisionError:
                            unit_cost_s_in[m_ind][yr]["rate " + str(ind + 1)] = \
                                (unit_cost_s_in_unadj[m_ind][yr] / life_meas[m_ind])
            # Unit annual operating cost dictionary (calculated for current mseg only); account for
            # any linked costs as well
            unit_cost_e_in = [{
                yr: ((markets_uc_stk[m_ind]["cost"]["energy"]["competed"]["efficient"][yr] +
                      lnk_costs_fin[m_ind]["energy"][yr]) /
                     (n_units[m_ind][yr] * stk_cap_fact[m_ind])) *
                self.handyvars.cost_convert["energy"]
                if n_units[m_ind][yr] != 0 else 0 for yr in self.handyvars.aeo_years}
                for m_ind, m in enumerate(measures_adj)]
            # Updated commercial competition calculations (used when user specifies
            # high-resolution competition option) summarize energy costs across all discount
            # rate bins; flag for handling below
            op_cost_rate_bins = False

        # Find the year range in which at least one measure that applies
        # to the competed primary microsegment is on the market
        years_on_mkt_all = []
        [years_on_mkt_all.extend(x.yrs_on_mkt) for x in measures_adj]
        years_on_mkt_all = numpy.unique(years_on_mkt_all)

        # Set market entry years for all competing measures
        mkt_entry_yrs = [
            m.market_entry_year for m in measures_adj]

        # Determine whether any sub-federal appliance use restrictions (e.g., emissions standards
        # on fossil appliances) affect the current competed microsegment/measures in the competed
        # set. Reflect these effects on years measure is allowed on the market, and in cases where
        # the restriction is only partial, the fraction of market affected by it.
        yrs_on_mkt, noapply_sbmkt_fracs_regs = self.state_app_reg_screen(
            measures_adj, stk_cost_dat_keys)

        # If user requested that consumers always choose the lowest first cost technology from
        # among the competing options, set market shares directly from unit upfront costs. Upfront
        # costs are available directly under high resolution competition; otherwise, use the
        # measure's stock cost under the highest hurdle rate (rate 1), where costs incurred later
        # in the measure lifetime are discounted most heavily and so approach the upfront cost
        if opts.first_cost_choice:
            if opts.high_res_comp is True:
                first_costs = unit_cost_s_in_unadj
            else:
                first_costs = [{
                    yr: c[yr]["rate 1"] if isinstance(c[yr], dict) else (
                        numpy.array([x["rate 1"] if isinstance(x, dict) else x for x in c[yr]])
                        if isinstance(c[yr], numpy.ndarray) else None)
                    for yr in self.handyvars.aeo_years} for c in unit_cost_s_in]
            fc_fracs = self.first_cost_mkt_fracs(
                first_costs, yrs_on_mkt, n_units if opts.high_res_comp is True else None)
        else:
            fc_fracs = None
        # Flag years in which first costs cannot determine shares (no eligible measure); the
        # standard market share calculation is used for those years below
        fc_undetermined = fc_fracs is not None and any(
            fc_fracs[0][yr] is None for yr in self.handyvars.aeo_years)

        # Lowest first cost market share: avoid expensive market share calculations and use
        # precomputed fraction
        if fc_fracs is not None and not fc_undetermined:
            for ind in range(len(measures_adj)):
                for yr in self.handyvars.aeo_years:
                    if yr in yrs_on_mkt[ind]:
                        mkt_fracs[ind][yr] = fc_fracs[ind][yr]
                    elif yr not in years_on_mkt_all:
                        mkt_fracs[ind][yr] = 1 / len(measures_adj) if len(measures_adj) > 1 else 0
                    else:
                        mkt_fracs[ind][yr] = 0
        else:
            # Initialize a flag that indicates whether any competing measures
            # have arrays of annualized capital and/or operating costs rather
            # than point values (resultant of distributions on measure inputs),
            # for each year in the range above
            length_array = numpy.repeat(0, len(self.handyvars.aeo_years))

            # Loop through all years in time horizon
            for ind_l, yr in enumerate(self.handyvars.aeo_years):
                # Determine whether any of the competing measures have
                # arrays of annualized capital and/or operating costs for
                # the given year; if so, find the array length. * Note: all
                # array lengths should be equal to the 'nsamples' variable
                # defined in 'ecm_prep.py'
                if any([isinstance(x[yr], numpy.ndarray) or
                        isinstance(y[yr], numpy.ndarray) for
                        x, y in zip(unit_cost_s_in, unit_cost_e_in)]) is True:
                    length_array[ind_l] = next(
                        (len(x[yr]) or len(y[yr]) for x, y in
                         zip(unit_cost_s_in, unit_cost_e_in) if isinstance(
                            x[yr], numpy.ndarray) or isinstance(
                                y[yr], numpy.ndarray)),
                        length_array[ind_l])

            # Loop through competing measures and calculate market shares for
            # each based on their annualized capital and operating costs
            for ind, m in enumerate(measures_adj):
                # Set measure markets and market adjustment information
                # Loop through all years in time horizon
                for ind_l, yr in enumerate(self.handyvars.aeo_years):
                    # Ensure measure is on the market in given year
                    if yr in yrs_on_mkt[ind]:
                        # Set measure capital and operating cost inputs. * Note:
                        # operating cost is set to just energy costs (for now), but
                        # could be expanded to include maintenance and carbon costs

                        # Handle cases where capital and/or operating cost inputs
                        # are specified as arrays for at least one of the competing
                        # measures. In this case, the capital and operating costs
                        # for all measures must be formatted consistently as arrays
                        # of the same length
                        if length_array[ind_l] > 0:
                            cap_cost, op_cost = ([
                                {} for n in range(length_array[ind_l])] for
                                n in range(2))
                            for i in range(length_array[ind_l]):
                                # Set capital cost input array
                                if isinstance(
                                        unit_cost_s_in[ind][yr], numpy.ndarray):
                                    cap_cost[i] = unit_cost_s_in[ind][yr][i]
                                else:
                                    cap_cost[i] = unit_cost_s_in[ind][yr]
                                # Set operating cost input array
                                if isinstance(
                                        unit_cost_e_in[ind][yr], numpy.ndarray):
                                    op_cost[i] = unit_cost_e_in[ind][yr][i]
                                else:
                                    op_cost[i] = unit_cost_e_in[ind][yr]
                            # Sum capital and operating cost arrays and add to the
                            # total cost dict entry for the given measure
                            tot_cost[ind][yr] = [
                                [] for n in range(length_array[ind_l])]
                            # Handle case where cost is None
                            try:
                                for c_l in range(0, len(tot_cost[ind][yr])):
                                    for dr in sorted(cap_cost[c_l].keys()):
                                        if op_cost_rate_bins:
                                            tot_cost[ind][yr][c_l].append(
                                                cap_cost[c_l][dr] + op_cost[c_l][dr])
                                        else:
                                            tot_cost[ind][yr][c_l].append(
                                                cap_cost[c_l][dr] + op_cost[c_l])
                            except AttributeError:
                                pass
                        # Handle cases where capital and/or operating cost inputs
                        # are specified as point values for all competing measures
                        else:
                            # Set capital cost point value
                            cap_cost = unit_cost_s_in[ind][yr]
                            # Set operating cost point value
                            op_cost = unit_cost_e_in[ind][yr]

                            # Sum capital and operating cost point values and add
                            # to the total cost dict entry for the given measure
                            tot_cost[ind][yr] = []
                            # Handle case where cost is None
                            try:
                                for dr in sorted(cap_cost.keys()):
                                    if op_cost_rate_bins:
                                        tot_cost[ind][yr].append(
                                            cap_cost[dr] + op_cost[dr])
                                    else:
                                        tot_cost[ind][yr].append(cap_cost[dr] + op_cost)
                            except AttributeError:
                                pass

            # Precompute, for each year, which measure indices have valid cost data.
            # This avoids repeating the same `yr in tot_cost[x].keys() and len(...)`
            # check inside the inner-most discount-rate loops (hot-spot lines ~2311/2319).
            n_measures = len(measures_adj)
            valid_inds_array = {  # yr -> list of valid measure indices (array case)
                yr: [x for x in range(n_measures) if (
                    yr in tot_cost[x] and isinstance(tot_cost[x][yr], list) and
                    len(tot_cost[x][yr]) != 0 and
                    isinstance(tot_cost[x][yr][0], list) and
                    len(tot_cost[x][yr][0]) != 0)]
                for yr in self.handyvars.aeo_years}
            valid_inds_point = {  # yr -> list of valid measure indices (point case)
                yr: [x for x in range(n_measures) if (
                    yr in tot_cost[x] and isinstance(tot_cost[x][yr], list) and
                    len(tot_cost[x][yr]) != 0)]
                for yr in self.handyvars.aeo_years}

            # ---------------------------------------------------------------------------
            # Precompute per-(yr, discount-bin) the minimum cost and the number of
            # measures sharing that minimum.  This turns the O(n_measures²) inner
            # loops that recompute min/sum for every (ind, yr, c_l, ind2) combination
            # into a single O(n_measures) pass, dramatically cutting the work done in
            # the hottest section of compete_com_primary.
            # ---------------------------------------------------------------------------
            # point case: precomp_pt[yr][ind2] = (min_val, n_min)
            precomp_pt = {}
            for yr, valid in valid_inds_point.items():
                if not valid:
                    precomp_pt[yr] = None
                    continue
                # Number of discount bins for this year/case
                n_bins = len(tot_cost[valid[0]][yr])
                mins = [None] * n_bins
                counts = [0] * n_bins
                for x in valid:
                    row = tot_cost[x][yr]
                    for ind2 in range(n_bins):
                        v = row[ind2]
                        if mins[ind2] is None or v < mins[ind2]:
                            mins[ind2] = v
                            counts[ind2] = 1
                        elif v == mins[ind2]:
                            counts[ind2] += 1
                precomp_pt[yr] = list(zip(mins, counts))

            # array case: precomp_arr[yr][c_l][ind2] = (min_val, n_min)
            precomp_arr = {}
            for yr, valid in valid_inds_array.items():
                if not valid:
                    precomp_arr[yr] = None
                    continue
                n_samples = len(tot_cost[valid[0]][yr])
                n_bins = len(tot_cost[valid[0]][yr][0])
                result = [[None] * n_bins for _ in range(n_samples)]
                counts_arr = [[0] * n_bins for _ in range(n_samples)]
                for x in valid:
                    samples = tot_cost[x][yr]
                    for c_l in range(n_samples):
                        row = samples[c_l]
                        for ind2 in range(n_bins):
                            v = row[ind2]
                            if result[c_l][ind2] is None or v < result[c_l][ind2]:
                                result[c_l][ind2] = v
                                counts_arr[c_l][ind2] = 1
                            elif v == result[c_l][ind2]:
                                counts_arr[c_l][ind2] += 1
                precomp_arr[yr] = [
                    list(zip(result[c_l], counts_arr[c_l]))
                    for c_l in range(n_samples)]

            # Loop through competing measures and use total annualized capital
            # + operating costs to determine the overall share of the market
            # that is captured by each measure; use market shares to make
            # adjustments to each measure's master microsegment values
            for ind, m in enumerate(measures_adj):
                # Calculate annual market share fraction for the measure and
                # adjust measure's master microsegment values accordingly

                # Pre-compute the rate-distribution dict for this measure once
                # (avoids repeated deep dict traversal on every year iteration).
                try:
                    _rate_dist_all = m.markets[adopt_scheme]["competed"][
                        "mseg_adjust"]["competed choice parameters"][
                            str(choice_mseg[ind])]["rate distribution"]
                except KeyError:
                    _rate_dist_all = None

                # Loop through all years in time horizon
                for ind_l, yr in enumerate(self.handyvars.aeo_years):
                    # Ensure measure is on the market in given year; if not,
                    # the measure either splits the market with other
                    # competing measures if none of those measures is on
                    # the market either, or else has a market share of zero
                    if yr in yrs_on_mkt[ind]:
                        # Set the fractions of commericial adopters who fall into
                        # each discount rate category for this particular
                        # microsegment
                        mkt_dists = _rate_dist_all[yr] if _rate_dist_all is not None else {}

                        # For each discount rate category, find which measure has
                        # the lowest annualized cost and assign that measure the
                        # share of commercial market adopters defined for that
                        # category above

                        # Handle cases where capital and/or operating cost inputs
                        # are specified as lists for at least one of the competing
                        # measures.
                        if length_array[ind_l] > 0 and len(
                                tot_cost[ind][yr][0]) != 0:
                            n_samples = length_array[ind_l]
                            mkt_fracs[ind][yr] = [0.0] * n_samples
                            _pc_arr = precomp_arr[yr]   # list[c_l] of list[(min_val, n_min)]
                            _tc_ind = tot_cost[ind][yr]
                            for c_l in range(n_samples):
                                _row = _tc_ind[c_l]
                                _pc_row = _pc_arr[c_l]
                                frac_sum = 0.0
                                for ind2 in range(len(_row)):
                                    min_val, n_min_val_ecms = _pc_row[ind2]
                                    if _row[ind2] == min_val:
                                        frac_sum += mkt_dists[ind2] / n_min_val_ecms
                                mkt_fracs[ind][yr][c_l] = frac_sum
                            # Convert market fractions list to numpy array for
                            # use in compete_adj function below
                            mkt_fracs[ind][yr] = numpy.array(
                                mkt_fracs[ind][yr])
                        # Handle cases where capital and/or operating cost inputs
                        # are specified as point values for all competing measures
                        elif length_array[ind_l] == 0:
                            if len(tot_cost[ind][yr]) != 0:
                                _pc_pt = precomp_pt[yr]   # list[(min_val, n_min)]
                                _tc_ind_yr = tot_cost[ind][yr]
                                frac_sum = 0.0
                                for ind2 in range(len(_tc_ind_yr)):
                                    min_val, n_min_val_ecms = _pc_pt[ind2]
                                    if _tc_ind_yr[ind2] == min_val:
                                        frac_sum += mkt_dists[ind2] / n_min_val_ecms
                                mkt_fracs[ind][yr] = frac_sum
                            else:
                                mkt_fracs[ind][yr] = 0
                        else:
                            mkt_fracs[ind][yr] = 0
                    elif yr not in years_on_mkt_all:
                        if len(measures_adj) > 1:
                            mkt_fracs[ind][yr] = 1 / len(measures_adj)
                        else:
                            mkt_fracs[ind][yr] = 0
                    else:
                        mkt_fracs[ind][yr] = 0

        # Where first costs determine market shares in some years but not others, the standard
        # market share calculation above sets the shares for the undetermined years and the first
        # cost shares are used for the remaining years
        if fc_fracs is not None and fc_undetermined:
            for ind in range(len(measures_adj)):
                for yr in self.handyvars.aeo_years:
                    if fc_fracs[ind][yr] is not None and yr in yrs_on_mkt[ind]:
                        mkt_fracs[ind][yr] = fc_fracs[ind][yr]

        # Calculate final adjustments to market shares to reflect sub-market scaling fractions
        # in the measure definition and/or sub-federal appliance restrictions that affect
        # the current competed market
        added_sbmkt_fracs, mkt_fracs = self.final_mktshare_adj(
            measures_adj, mseg_key, adopt_scheme, years_on_mkt_all, mkt_fracs,
            noapply_sbmkt_fracs_regs,
            fc_costs=first_costs if opts.first_cost_choice else None,
            fc_n_units=n_units if (opts.first_cost_choice and opts.high_res_comp is True)
            else None)

        # Precompute min market entry year and per-year weighting_yrs prefix
        # lists once for each measure (mirrors the same optimisation in
        # compete_res_primary — avoids repeated sorting in compete_adj).
        min_mkt_entry_yr = min(mkt_entry_yrs)
        all_adj_keys_sorted = sorted(mkt_fracs[0].keys(), key=int)

        # Loop through competing measures and apply competed market shares
        # and gains from sub-market fractions to each ECM's total energy,
        # carbon, and cost impacts
        for m_ind, m in enumerate(measures_adj):
            # Set measure markets and market adjustment information
            # Establish starting energy/carbon/cost totals, energy/carbon/cost
            # results breakout information, and current contributing primary
            # energy/carbon/cost information for measure
            mast, adj_out_break, adj, mast_list_base, mast_list_eff, \
                adj_list_eff, adj_list_base, adj_stk_trk = \
                self.compete_adj_dicts(m, mseg_key, adopt_scheme, stk_cost_dat_keys[m_ind])
            # Build a mapping yr -> weighting_yrs prefix once per measure so
            # compete_adj doesn't need to recompute it for every year call.
            weighting_yrs_map = {}
            prefix = []
            for _wy in all_adj_keys_sorted:
                if int(_wy) >= min_mkt_entry_yr:
                    prefix = prefix + [_wy]
                    weighting_yrs_map[_wy] = prefix[:]
            # Pre-compute vs_list_init once per measure/mseg (depends on all
            # years but is constant across year iterations).
            _energy_brk = adj_out_break["base fuel"]["energy"]
            vs_list_init = [
                v if (_energy_brk[v] is not None and (
                    (not isinstance(_energy_brk[v][_yr], numpy.ndarray) and
                     any([_energy_brk[v][_yr] != 0])) or (
                        isinstance(_energy_brk[v][_yr], numpy.ndarray) and
                        any([any([_energy_brk[v][_yr] != 0])]))
                    for _yr in _energy_brk[v].keys()))
                else "" for v in ["baseline", "efficient"]]
            for yr in self.handyvars.aeo_years:
                # Make the adjustment to the measure's stock/energy/carbon/
                # cost totals and breakouts based on its updated competed
                # market share and stock turnover rates
                self.compete_adj(
                    mkt_fracs[m_ind], added_sbmkt_fracs[m_ind], mast,
                    adj_out_break, adj, mast_list_base, mast_list_eff,
                    adj_list_eff, adj_list_base, yr, mseg_key, m, adopt_scheme,
                    min_mkt_entry_yr, adj_stk_trk, weighting_yrs_map, vs_list_init)

    def warn_clamped_weight(self, m, mseg_key, yr, choice_params, opts):
        """Warn when a measure's market share weight is limited at the lower bound.

        Notes:
            Residential market shares are proportional to exp(b1 * capital cost + b2 * operating
            cost), where the sum is limited to a lower bound of -500. All measures that reach the
            bound in a competed set get the same weight, such that shares among them no longer
            depend on cost, and they are effectively excluded when other measures in the set
            have weights above the bound. This typically points to consumer choice coefficients
            that are far more negative for some measures in a set than for others (e.g.,
            coefficients of -1 where the typical range is -0.01 to -0.1).

        Args:
            m (object): Measure whose weighted cost sum reached the bound.
            mseg_key (str): Competed microsegment key.
            yr (str): Year in which the bound was reached.
            choice_params (dict or NoneType): Consumer choice coefficients of the measure.
            opts (object): Stores user-specified execution options.
        """
        if m.name in self._clamped_weight_warned:
            return
        self._clamped_weight_warned.add(m.name)
        try:
            coefs = ", b1 = " + str(choice_params["b1"][yr]) + ", b2 = " + str(
                choice_params["b2"][yr])
        except (TypeError, KeyError):
            coefs = ""
        fmt.verboseprint(
            getattr(opts, "verbose", False),
            f"Market share weight of measure '{m.name}' reached the lower bound (-500) in "
            f"{yr} for microsegment {mseg_key}{coefs}; weights of such measures are the same "
            "and independent of cost. Check the consumer choice coefficients of measures that "
            "compete in this segment (further warnings for this measure are suppressed).",
            "warning")

    def first_cost_mkt_fracs(self, first_costs, yrs_on_mkt, n_units=None, yrs=None):
        """Assign full market share to the lowest first cost measure(s) in a competed set.

        Args:
            first_costs (list): Per-measure dicts of unit upfront (first) costs by year; values may
                be point values, numpy arrays (one value per sample), or None.
            yrs_on_mkt (list): Per-measure lists of years each measure is on the market.
            yrs (list or NoneType): Years to calculate shares for (defaults to all analysis years).
            n_units (list or NoneType): Per-measure dicts of the units of competed stock that each
                measure captures in the microsegment, by year (point values or numpy arrays). A
                measure with no competed stock in the microsegment has an undefined unit cost
                (set to zero in the calculation of first costs, which would make it the lowest
                cost option) and cannot capture the microsegment, so it is not eligible to
                receive market share in that year. None treats all measures as eligible.

        Returns:
            List of dicts (one per measure) of market shares by year. Measures not on the market
            in a year, without valid cost data, or without competed stock get no share; ties
            between eligible measures at the same cost split the share equally. Where costs are
            arrays, shares are arrays of the same length. In years where no measure is eligible
            (so that first costs cannot determine the shares), all measures get None; the caller
            is expected to set shares for those years with the standard cost-based market share
            calculation instead of splitting the market equally.
        """
        n_meas = len(first_costs)
        fracs = [{} for _ in range(n_meas)]
        for yr in (yrs if yrs is not None else self.handyvars.aeo_years):
            # Costs of measures that can compete this year; inf removes a measure from the race
            costs = []
            for i in range(n_meas):
                c = first_costs[i][yr] if yr in yrs_on_mkt[i] else None
                # Measures with no competed stock in the microsegment are not eligible
                if c is not None and n_units is not None and not numpy.any(
                        numpy.asarray(n_units[i][yr]) > 0):
                    c = None
                if c is None or (isinstance(c, (float, int)) and numpy.isnan(c)):
                    costs.append(numpy.inf)
                elif isinstance(c, numpy.ndarray):
                    c_arr = c.astype(float)
                    c_arr[numpy.isnan(c_arr)] = numpy.inf
                    costs.append(c_arr)
                else:
                    costs.append(float(c))
            # Handle case where costs are arrays (one value per sample) for any competing measure
            n_samp = max([len(c) for c in costs if isinstance(c, numpy.ndarray)] + [0])
            if n_samp > 0:
                costs = [numpy.broadcast_to(c, (n_samp,)) for c in costs]
                min_cost = numpy.min(costs, axis=0)
            else:
                min_cost = min(costs)
            # If no measure is eligible (for any sample), first costs do not determine the shares
            valid = numpy.isfinite(min_cost)
            if not numpy.all(valid):
                for i in range(n_meas):
                    fracs[i][yr] = None
                continue
            # Measures at the minimum cost share the market evenly
            at_min = [(c == min_cost) for c in costs]
            n_min = sum(at_min)
            for i in range(n_meas):
                if n_samp > 0:
                    fracs[i][yr] = numpy.where(at_min[i], 1 / numpy.maximum(n_min, 1), 0.0)
                else:
                    fracs[i][yr] = (1 / n_min) if at_min[i] else 0

        return fracs

    def state_app_reg_screen(self, measures_adj, stk_cost_dat_keys):
        """Determine whether appliance restrictions apply to competed measure mseg.

        Args:
            measures_adj (object): Competing ECM objects.
            stk_cost_dat_keys (string): Market microsegment to assess restrictions for.

        Returns:
            Years that measure is allowed to be on the market, after considering any restrictions
            on competed market microsegment (e.g., from an emissions-related appliance regulation
            at the sub-federal level). For years that the measure is on the market but a portion
            of its market is restricted by such a regulation, that portion is also reported.
        """

        # Look for any state (or local)-level appliance restrictions on the current microsegment
        state_appl_regs = (
            self.handyvars.state_appl_regs is not None and len(self.handyvars.state_appl_regs) != 0)
        if state_appl_regs:
            # Separate out components of the mseg information; use mseg information that accounts
            # for any links/dependencies between mseg and other msegs the measure applies to (
            # assume that first measure in the competing set is representative of links for all)
            mseg_separate = _literal_eval_cached(stk_cost_dat_keys[0][0])
            mseg_separate_alt = (
                _literal_eval_cached(stk_cost_dat_keys[0][1])
                if len(stk_cost_dat_keys[0]) > 1 and stk_cost_dat_keys[0][1] is not None
                else None)
            exog_tags = (
                "fossil_base_exog", "fossil_switch_exog",
                "elec_base_exog", "elec_switch_exog")
            # Skip appliance restrictions when the microsegment (or its linked anchor segment)
            # is already governed by exogenous conversion rates (which embed restriction shares)
            if ((mseg_separate[-2] is not None and any([
                    x in mseg_separate[-2] for x in exog_tags])) or
                (mseg_separate_alt is not None and mseg_separate_alt[-2] is not None and any([
                    x in mseg_separate_alt[-2] for x in exog_tags]))):
                restrict_rows = None
            else:
                # Shorthand for current mseg region, bldg. type, bldg. vintage, fuel, end use
                ctb_mseg_params_notech = [mseg_separate[1], mseg_separate[2], mseg_separate[-1],
                                          mseg_separate[3], mseg_separate[4]]
                # Determine which (if any) rows in restrictions data apply to current mseg info
                restrict_rows_no_tech = [
                    x for x in self.handyvars.state_appl_regs if
                    [x["reg"], x["bldg"], x["vint"], x["fuel"], x["eu"]] == ctb_mseg_params_notech]
                # If tech column does not cover "all" technologies, further check for tech
                # restrictions
                if not any([x["tech"] == "all" for x in restrict_rows_no_tech]):
                    # Assume that tech names in input file map to standard Scout/EIA technology
                    # names; therefore, remove any additional information that may have been
                    # appended to such names during preparation to further distinguish msegs with
                    # exogenous fuel switching rates and/or specific heating and cooling tech pairs
                    restrict_rows = [
                        x for x in restrict_rows_no_tech if
                        mseg_separate[-2].split("-")[0] in x["tech"]]
                else:
                    restrict_rows = restrict_rows_no_tech
        else:
            restrict_rows = None

        # If found, reflect restrictions as removal of measure from market (if restriction applies
        # to 100% of segment) or otherwise as a fraction that restricts the portion of the market
        # a measure applies to
        if restrict_rows:
            # Determine the % of segment the restriction applies to. Assume that overlapping
            # fractions from different jurisdictions/programs are complementary (e.g., b/c multiple
            # jurisdictions impose restrictions), except when one of the overlapping restrictions
            # applies to 100% of the segment – in this case, only apply this restriction to
            # avoid double counting. Rows that share a jurisdiction are cumulative stages of one
            # policy (e.g., 60% in 2030, 67% in 2035), so only the stage with the latest start
            # year counts. Rows of type 'state' are statewide targets that include local programs
            # (type 'local' or blank) in the same segment, which are netted out automatically.

            # Initialize effect fractions broken out by year
            effect_frac = {yr: 0 for yr in self.handyvars.aeo_years}
            # Loop through possible years for restrictions
            for yr in self.handyvars.aeo_years:
                # Find which restrictions apply to the current year (either already on the books
                # or on the books as of the current year)
                yr_rows = [x for x in restrict_rows if x["start_yr"] <= int(yr)]
                # If restrictions apply and any of them applies to 100% of the segment, set the
                # % applicability to 100%; otherwise, sum the applicability percentages of all
                # other restrictions that apply
                if any([x["apply_frac"] == 1 for x in yr_rows]):
                    effect_frac[yr] = 1
                else:
                    # Latest stage of each jurisdiction (if several share the latest start year
                    # they are tiers of the same stage, and the largest fraction is used);
                    # statewide ('state') targets are kept apart from additive ('local') programs
                    state_fracs, local_fracs = [], []
                    for jur in dict.fromkeys(
                            [x["jurisdiction"] for x in yr_rows if x["jurisdiction"] is not None]):
                        stages = [x for x in yr_rows if x["jurisdiction"] == jur]
                        last_start = max([x["start_yr"] for x in stages])
                        top = max([x for x in stages if x["start_yr"] == last_start],
                                  key=lambda x: x["apply_frac"])
                        (state_fracs if top["regu_type"] == "state" else local_fracs).append(
                            top["apply_frac"])
                    state_fracs.extend([x["apply_frac"] for x in yr_rows if
                                        x["jurisdiction"] is None and x["regu_type"] == "state"])
                    # Sum percentages of rows without a jurisdiction; remove any duplicate
                    # applicability fractions from the sum, under the assumption that they
                    # represent a policy twice (e.g., one city representing 15% of a state
                    # implements it in 2025, and then expands to more types of equipment in 2030,
                    # so for a segment affected in both years the policy shows up twice)
                    untagged = sum(numpy.unique([x["apply_frac"] for x in yr_rows if
                                                 x["jurisdiction"] is None and
                                                 x["regu_type"] != "state"]))
                    # A statewide target already includes the local programs in the segment (so
                    # these are not counted twice): the restricted share is the larger of the
                    # target and the sum of the local programs; capped at 100% in case inputs
                    # bypass the fraction-sum validation
                    effect_frac[yr] = min(1, max(
                        max(state_fracs, default=0), sum(local_fracs) + untagged))
            # Register cases where measure switches fuels entirely away from segment or switches
            # to a new fuel while retaining existing fuel as backup (assume restrictions do not
            # preclude such cases)
            meas_switch_avoids_reg = [
                (m.fuel_switch_to not in [None, mseg_separate[3]] and
                 m.backup_fuel_fraction is None) or
                (m.fuel_switch_to not in [None, mseg_separate[3]] and "existing" in
                 mseg_separate) for m in measures_adj]
            # When there is a restriction, keep measure on market only in years where: a) measure
            # fuel switches away from restricted segment, b) the restriction is not active, or c)
            # the restriction does not apply to 100% of the segment (handled subsequently)
            yrs_on_mkt = [[
                yr for yr in m.yrs_on_mkt if meas_switch_avoids_reg[m_ind] or
                effect_frac[yr] < 1] for m_ind, m in enumerate(measures_adj)]
            # Set fractions that restrict part of a measure's applicable market in cases where
            # restrictions only apply to a certain % of the segment and: a) measure does not
            # fuel switch, b) the restriction is active, and c) the restriction does not apply
            # to 100% of the segment; otherwise, set this fraction to 0
            noapply_sbmkt_fracs_regs = [{
                yr: effect_frac[yr] if not meas_switch_avoids_reg[m_ind] and (
                    effect_frac[yr] not in [0, 1]) else 0
                for yr in self.handyvars.aeo_years} for m_ind, m in enumerate(measures_adj)]
        # If no restrictions are found, do not adjust the previously calculated years a measure
        # is on the market and set further restrictions on market size to zero
        else:
            yrs_on_mkt = [m.yrs_on_mkt for m in measures_adj]
            noapply_sbmkt_fracs_regs = [
                {yr: 0 for yr in self.handyvars.aeo_years} for m in measures_adj]

        return yrs_on_mkt, noapply_sbmkt_fracs_regs

    def final_mktshare_adj(self, measures_adj, mseg_key, adopt_scheme,
                           years_on_mkt_all, mkt_fracs, noapply_sbmkt_fracs_regs,
                           fc_costs=None, fc_n_units=None):
        """Calclulate final mkt. share adjustments to reflect mkt. scaling and appliance regs.

        Args:
            measures_adj (object): Competing ECM objects.
            mseg_key (string): Competed market microsegment information.
            adopt_scheme (string): Assumed consumer adoption scenario.
            years_on_mkt_all (list): List of years in which at least one
                competing measure is on the market.
            mkt_fracs (list): ECM market shares (before considering sub-mkts.).
            noapply_sbmkt_fracs_regs (list): Share of market restricted by state-level appliance
                regulations.
            fc_costs (list): Optional per-ECM dicts of unit upfront costs by year; when given
                (lowest first cost option), market shares withheld by restricted ECMs are
                re-distributed to the eligible ECM(s) with the lowest first cost.
            fc_n_units (list): Optional per-ECM dicts of competed units, used to screen out
                ECMs without competed stock when determining the lowest first cost ECM.

        Returns:
            Market fractions to add to each ECM's competed market share to reflect sub-market
            scaling or mseg regulatory restrictions in one or more competing ECMs. Also adjusts
            original ECM market fractions downward as needed to reflect effects of the latter."""

        # Set the fraction of the competed market that each ECM does not apply to (to be
        # apportioned across the other competing ECMs), as specified in the measure's original
        # definition; this fraction is broken out by year, and draws from sub-market scaling
        # information for competing measures that may or may not also already be broken out by year
        aeo_years = self.handyvars.aeo_years
        noapply_sbmkt_fracs_scale = []
        for m in measures_adj:
            sbmkt = m.markets[adopt_scheme]["competed"]["mseg_adjust"][
                "contributing mseg keys and values"][mseg_key]["sub-market scaling"]
            if isinstance(sbmkt, dict):
                noapply_sbmkt_fracs_scale.append({yr: 1 - sbmkt[yr] for yr in aeo_years})
            else:
                _val = 1 - sbmkt
                noapply_sbmkt_fracs_scale.append({yr: _val for yr in aeo_years})
        # Check for competing ECMs that apply to but a fraction of the competed market – either
        # because their market was restricted via sub-market scaling fractions in the measure
        # definition, or they are subject to regulations that restrict a portion of their market.
        # Apportion the remaining fraction of this market across the other competing ECMs
        added_sbmkt_fracs_scale, added_sbmkt_fracs_regs = [
            self.find_added_sbmkt_fracs(
                mkt_fracs, measures_adj, mseg_key, adopt_scheme, years_on_mkt_all, x,
                fc_costs, fc_n_units)
            for x in [noapply_sbmkt_fracs_scale, noapply_sbmkt_fracs_regs]]
        # Sum both types of market addition fractions (mutate scale in-place
        # to avoid allocating extra dicts on every call)
        added_sbmkt_fracs = added_sbmkt_fracs_scale
        for m_ind in range(len(measures_adj)):
            regs = added_sbmkt_fracs_regs[m_ind]
            for yr in self.handyvars.aeo_years:
                added_sbmkt_fracs[m_ind][yr] += regs[yr]
        # After additions have been calculated, adjust measure market fractions downward to
        # account for effects of market removals from appliance restrictions, as applicable
        # (note that downward adjustments for sub-market scaling are applied earlier in measure
        # preparation in ecm_prep and thus do not need to be reflected again here.)
        # Mutate mkt_fracs in-place to avoid allocating new dicts.
        for m_ind in range(len(measures_adj)):
            regs = noapply_sbmkt_fracs_regs[m_ind]
            mf = mkt_fracs[m_ind]
            for yr in self.handyvars.aeo_years:
                r = regs[yr]
                if r != 0:
                    mf[yr] = mf[yr] * (1 - r)

        return added_sbmkt_fracs, mkt_fracs

    def find_added_sbmkt_fracs(
            self, mkt_fracs, measures_adj, mseg_key, adopt_scheme,
            years_on_mkt_all, noapply_sbmkt_fracs, fc_costs=None, fc_n_units=None):
        """Add to competed ECM market shares to account for sub-market scaling.

        Notes:
            In cases where one or more competing ECM only applies to a fraction
            of its applicable baseline market (e.g., it is assigned with a sub-market scaling
            fraction/fractions or is subject to appliance use restrictions that
            affect its markets), the fraction of the market that the ECM(s) does not apply to
            should be apportioned across the other competing ECMs and added to their competed
            market shares. This function determines the added fraction that should be added to
            each ECM's competed market share.

        Args:
            mkt_fracs (list): ECM market shares (before considering sub-mkts.).
            measures_adj (object): Competing ECM objects.
            mseg_key (string): Competed market microsegment information.
            adopt_scheme (string): Assumed consumer adoption scenario.
            years_on_mkt_all (list): List of years in which at least one
                competing measure is on the market.
            noapply_sbmkt_fracs (list): List of market fractions that each measure
                does not apply to (b/c of sub-market scaling specified in measure definition
                or b/c of appliance restrictions on the current mseg.
            fc_costs (list): Optional per-ECM dicts of unit upfront costs by year (lowest first
                cost option only).
            fc_n_units (list): Optional per-ECM dicts of competed units by year (lowest first
                cost option only).

        Returns:
            Market fractions to add to each ECM's competed market share to reflect sub-market
            scaling or mseg regulatory restrictions in one or more competing ECMs.
        """
        # Set a list used to verify that ECM gaining market share is on the
        # market in a given year
        yrs_on_mkt = [m.yrs_on_mkt for m in measures_adj]
        # Set the total number of ECMs being competed
        len_compete = len(noapply_sbmkt_fracs)
        # Use a set for O(1) year membership checks
        years_on_mkt_all_set = set(years_on_mkt_all)

        # If all of the competing ECMs apply to the full competed segment,
        # added market shares due to sub-market scaling are set to zero
        if all([x == 0 for x in noapply_sbmkt_fracs]):
            added_sbmkt_fracs = [{yr: 0 for yr in self.handyvars.aeo_years} for
                                 n in range(len_compete)]
        else:
            # For each competed ECM, set the total unaffected market segment
            # across all years in the analysis
            noapply_sbsbmkt_distrib_fracs_yr = [{
                yr: noapply_sbmkt_fracs[ind][yr] * mkt_fracs[ind][yr] for
                yr in self.handyvars.aeo_years} for
                ind in range(len(measures_adj))]

            # Initialize a list of dicts where each dict represents the
            # additional market fraction an ECM should receive to reflect the
            # presence of sub-market scaling in the competing ECM set
            added_sbmkt_fracs = [{yr: 0 for yr in self.handyvars.aeo_years} for
                                 n in range(len_compete)]
            # Loop through all competing ECMs, determining how to distribute
            # the portion of the competed segment that the ECM does not apply
            # to (if any) across other competing ECMs in the analysis
            for m in range(len_compete):
                # Skip measures that don't withhold any segment in any year
                if all(
                    (v == 0 if not isinstance(v, numpy.ndarray) else numpy.all(v == 0))
                    for v in (noapply_sbsbmkt_distrib_fracs_yr[m][yr]
                              for yr in self.handyvars.aeo_years)):
                    continue
                # Loop through all years in the analysis
                for yr in self.handyvars.aeo_years:
                    # Set the current measure's unused portion of the segment
                    # to redistribute in the current year
                    seg_redist = noapply_sbsbmkt_distrib_fracs_yr[m][yr]
                    # Fast-path: nothing to redistribute this year
                    if not isinstance(seg_redist, numpy.ndarray) and seg_redist == 0:
                        continue
                    elif isinstance(seg_redist, numpy.ndarray) and numpy.all(seg_redist == 0):
                        continue
                    # Determine which of the other competing ECMs is eligible
                    # to receive the current ECM's inapplicable segment
                    # portion. NOTE: it is assumed that competing ECMs that
                    # also do not apply to the entire segment are ineligible,
                    # as are ECMs that are not on the market in a year where
                    # at least one other competing ECM is on the market.
                    # Simplified: `yr not in years_on_mkt_all or yr in yrs_on_mkt[mc]`
                    # is logically equivalent to the original nested condition.
                    distrib_inds = [
                        1 if (noapply_sbmkt_fracs[mc][yr] == 0 and
                              (yr not in years_on_mkt_all_set or
                               yr in yrs_on_mkt[mc]))
                        else 0 for mc in range(len_compete)]

                    # Case where one or more competing ECMs applies to the full
                    # competed segment, but the market shares for these ECMs
                    # are all zero
                    if (not isinstance(
                            mkt_fracs[0][yr], numpy.ndarray) and all(
                        [(mkt_fracs[x][yr] == 0) for
                            x in range(0, len(distrib_inds)) if
                            distrib_inds[x] == 1])) or \
                       (isinstance(mkt_fracs[0][yr], numpy.ndarray) and all(
                        [all([mkt_fracs[x][yr][y] == 0 for
                             y in range(len(mkt_fracs[x][yr]))]) for
                            x in range(0, len(distrib_inds)) if
                            distrib_inds[x] == 1])):
                        # Set weights to use in distributing the current ECM's
                        # inapplicable segment portion across all other
                        # competing ECMs that apply to the full competed
                        # segment; since in this case the market shares for
                        # these other ECMs are all zero, set weights such that
                        # the re-distribution is even across these other ECMs
                        if sum(distrib_inds) == 0:
                            sbmkt_distrib_fracs_yr = [
                                0 for n in range(len_compete)]
                        else:
                            even_frac = 1 / sum(distrib_inds)
                            sbmkt_distrib_fracs_yr = [
                                even_frac if distrib_inds[mc] == 1
                                else 0 for mc in range(0, len_compete)]
                            # Under the lowest first cost option, the competing ECMs' market
                            # shares are all zero when the winning ECM is itself restricted;
                            # in this case, give the withheld segment to the eligible ECM(s)
                            # with the lowest first cost rather than splitting it evenly
                            if fc_costs is not None:
                                elig = [mc for mc in range(len_compete) if distrib_inds[mc] == 1]
                                fc_el = self.first_cost_mkt_fracs(
                                    [fc_costs[mc] for mc in elig],
                                    [[yr] for _ in elig],
                                    [fc_n_units[mc] for mc in elig]
                                    if fc_n_units is not None else None, yrs=[yr])
                                if fc_el[0][yr] is not None:
                                    sbmkt_distrib_fracs_yr = [0 for _ in range(len_compete)]
                                    for k, mc in enumerate(elig):
                                        sbmkt_distrib_fracs_yr[mc] = fc_el[k][yr]
                    # All other cases
                    else:
                        # Set weights to use in distributing the current ECM's
                        # inapplicable segment portion across all other
                        # competing ECMs that apply to the full competed
                        # segment, based on each ECM's competed market share
                        sbmkt_distrib_fracs_yr = [
                            mkt_fracs[mc][yr] if distrib_inds[mc] == 1
                            else 0 for mc in range(0, len_compete)]
                        # Re-normalize the weighting factors to ensure that
                        # they sum to 1
                        if (not isinstance(
                                sbmkt_distrib_fracs_yr[0], numpy.ndarray)
                            and sum(sbmkt_distrib_fracs_yr) != 0) or \
                           (isinstance(
                                sbmkt_distrib_fracs_yr[0], numpy.ndarray)
                            and all([sum(sbmkt_distrib_fracs_yr[x]) != 0 for
                                    x in range(len(sbmkt_distrib_fracs_yr))])):
                            sbmkt_distrib_fracs_yr = [
                                x / sum(sbmkt_distrib_fracs_yr) for
                                x in sbmkt_distrib_fracs_yr]
                        else:
                            sbmkt_distrib_fracs_yr = [
                                0 for n in range(len(sbmkt_distrib_fracs_yr))]

                    # Loop through all competing ECMs and set the portion of
                    # the current ECM's inapplicable segment that goes to each
                    for mn in range(len_compete):
                        # For each competing ECM and year, multiply the total
                        # inapplicable segment fraction by the ECM's
                        # re-distribution weights calculated above
                        try:
                            added_sbmkt_fracs[mn][yr] += (
                                seg_redist * (sbmkt_distrib_fracs_yr[mn]))
                        except FloatingPointError:  # Handle small numbers
                            pass

        return added_sbmkt_fracs

    def secondary_adj(
            self, measures_adj, mseg_key, secnd_mseg_adjkey, adopt_scheme):
        """Adjust secondary microsegments to account for primary competition.

        Notes:
            Adjust a measure's secondary energy/carbon/cost totals to reflect
            the updated market shares calculated for an associated primary
            microsegment.

        Args:
            measures_adj (list): Competing commercial measure objects.
            mseg_key (string): Competed market microsegment information
                (mseg type->czone->bldg->fuel->end use->technology type
                 ->structure type).
            adopt_scheme (string): Assumed consumer adoption scenario.
        """
        # Loop through all measures that apply to the current contributing
        # secondary microsegment
        for ind, m in enumerate(measures_adj):
            # Establish starting energy/carbon/cost totals and current
            # contributing secondary energy/carbon/cost information for measure
            mast, adj_out_break, adj, mast_list_base, mast_list_eff, \
                adj_list_eff, adj_list_base, adj_stk_trk = \
                self.compete_adj_dicts(
                    m, mseg_key, adopt_scheme, stk_cost_dat_keys=[mseg_key, None])
            # Determine whether efficient-captured energy is being reported
            eff_capt = (
                "efficient-captured" in adj["energy"]["total"].keys())

            # Adjust secondary energy/carbon/cost totals based on the measure's
            # competed market share for an associated primary contributing
            # microsegment

            # Loop through all years where at least one measure that applies
            # to the secondary microsegment is on the market
            for yr in self.handyvars.aeo_years:
                # Find the appropriate market share adjustment information
                # for the given secondary climate zone, building type, and
                # structure type in the measure's 'mseg_adjust' attribute
                # and scale down the energy/carbon/cost totals accordingly
                secnd_adj_mktshr = m.markets[adopt_scheme]["competed"][
                    "mseg_adjust"]["secondary mseg adjustments"][
                    "market share"]
                # Calculate the competed and total market share adjustment
                # factors to apply to the measure secondary energy/carbon/cost
                # totals, where the 'competed' share considers the effects
                # of primary microsegment competition for the current year
                # only, and the 'total' share considers the effects of
                # primary microsegment competition for the current and all
                # previous years the measure was on the market

                # Set competed market share adjustment
                if secnd_adj_mktshr[
                        "original energy (competed and captured)"][
                        secnd_mseg_adjkey][yr] != 0:
                    adj_frac_comp = secnd_adj_mktshr[
                        "adjusted energy (competed and captured)"][
                        secnd_mseg_adjkey][yr] / secnd_adj_mktshr[
                        "original energy (competed and captured)"][
                        secnd_mseg_adjkey][yr]
                # Set competed market share adjustment to zero if total
                # originally captured baseline stock is zero for
                # current year
                else:
                    adj_frac_comp = 0

                # Set total market share adjustment
                if secnd_adj_mktshr["original energy (total captured)"][
                        secnd_mseg_adjkey][yr] != 0:
                    adj_frac_t = secnd_adj_mktshr[
                        "adjusted energy (total captured)"][
                        secnd_mseg_adjkey][yr] / secnd_adj_mktshr[
                        "original energy (total captured)"][
                        secnd_mseg_adjkey][yr]
                # Set total market share adjustment to zero if total
                # originally captured baseline stock is zero for
                # current year
                else:
                    adj_frac_t = 0

                # Flag empty baseline and/or efficient results in the breakout dict for all vars on
                # the basis of the "energy" variable data (results are None or all zeros)
                vs_list_init = [
                    # Not None
                    v if (adj_out_break["base fuel"]["energy"][v] is not None and (
                        # Not all zeros (handle numpy arrays)
                        (not isinstance(adj_out_break["base fuel"]["energy"][v][yr], numpy.ndarray)
                            and any([adj_out_break["base fuel"]["energy"][v][yr] != 0])) or (
                            isinstance(adj_out_break["base fuel"]["energy"][v][yr], numpy.ndarray)
                            and any([any([adj_out_break["base fuel"]["energy"][v][yr] != 0])]))
                        for yr in adj_out_break["base fuel"]["energy"][v].keys()))
                    else "" for v in ["baseline", "efficient"]]

                # Adjust baseline energy/cost/carbon, efficient energy/
                # cost/carbon, and energy/cost/carbon savings totals
                # grouped by climate zone, building type, end use, and (
                # if applicable) fuel type by the appropriate fraction;
                # adjust based on segment of current microsegment that was
                # removed from competition
                for var in [x for x in self.handyvars.mast_vars if x != "stock"]:
                    # Re-initialize the results (baseline and/or efficient) to cycle through for
                    # each variable; for energy, efficient-captured results may be added to this
                    vs_list = vs_list_init.copy()
                    # Energy data may include unique efficient captured
                    # tracking if efficient breakout data are present
                    if "efficient" in vs_list and var == "energy" and eff_capt:
                        vs_list.append("efficient-captured")
                    for var_sub in [x for x in vs_list if x]:
                        # Select correct fuel split data

                        # Efficient-captured energy all with switched to fuel
                        if var_sub == "efficient-captured":
                            fs_splt = adj_out_break["captured fuel splits"]["efficient"]
                        # Efficient energy may be split across base/switched to fuel
                        else:
                            fs_splt = adj_out_break["fuel splits"][var_sub]

                        # Handle extra key on the adjusted microsegment data
                        # for the cost variables ("energy")
                        if var == "cost":
                            # Loop through all potential cost keys in the breakout data
                            for cost_brk_key in self.handyvars.cost_brk_vars:
                                cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                                    "stock" if "capital" in cost_brk_key else None))
                                adj_out_break["base fuel"][cost_brk_key][var_sub][yr] = \
                                    adj_out_break["base fuel"][cost_brk_key][var_sub][yr] - (
                                    adj[var][cost_mast_key]["total"][var_sub][yr]) * (
                                    1 - adj_frac_t) * fs_splt[cost_brk_key][yr]
                        else:
                            # Handle efficient captured energy case for fuel
                            # switching, where unless dual fuel characteristics
                            # are present, no base fuel data will be
                            # reported (go to next variable in loop)
                            try:
                                adj_out_break[
                                    "base fuel"][var][var_sub][yr] = \
                                    adj_out_break[
                                        "base fuel"][var][var_sub][yr] - (
                                    adj[var]["total"][var_sub][yr]) * (
                                    1 - adj_frac_t) * fs_splt[var][yr]
                            except KeyError:
                                continue

                    # Update savings results
                    # Handle extra key on the adjusted microsegment data
                    # for the cost variables ("energy")

                    # Ensure that savings data are present/non-zero/non-None before adjusting;
                    # anchor on energy var
                    non_zero_savings = (
                        adj_out_break["base fuel"]["energy"]["savings"] is not None and
                        len(adj_out_break["base fuel"]["energy"]["savings"].keys()) != 0)
                    if non_zero_savings:
                        if var == "cost":
                            # Loop through all potential cost keys in the breakout data
                            for cost_brk_key in self.handyvars.cost_brk_vars:
                                cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                                    "stock" if "capital" in cost_brk_key else None))
                                adj_out_break["base fuel"][cost_brk_key]["savings"][yr] = \
                                    adj_out_break["base fuel"][cost_brk_key]["savings"][yr] - ((
                                        adj[var][cost_mast_key]["total"]["baseline"][yr] -
                                        adj[var][cost_mast_key]["total"]["efficient"][yr]
                                    ) * (1 - adj_frac_t) * adj_out_break[
                                        "fuel splits"]["efficient"][cost_brk_key][yr])
                        else:
                            adj_out_break["base fuel"][var]["savings"][yr] = \
                                adj_out_break["base fuel"][var]["savings"][yr] - ((
                                    adj[var]["total"]["baseline"][yr] -
                                    adj[var]["total"]["efficient"][yr]) * (
                                    1 - adj_frac_t) * adj_out_break[
                                        "fuel splits"]["efficient"][var][yr])

                    # If the measure involves fuel switching and the user has broken out results
                    # by fuel type, make adjustments to the efficient, and savings results for the
                    # switched to fuel

                    # Ensure non-zero switched fuel results; anchor on energy var
                    non_zero_switch = (
                        adj_out_break["switched fuel"]["energy"]["efficient"] is not None)
                    if non_zero_switch:
                        # Handle extra key on the adjusted microsegment
                        # data for the cost variables ("energy")
                        if var == "cost":
                            # Loop through all potential cost keys in the breakout data
                            for cost_brk_key in self.handyvars.cost_brk_vars:
                                cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                                    "stock" if "capital" in cost_brk_key else None))
                                # Update efficient result
                                adj_out_break["switched fuel"][cost_brk_key]["efficient"][yr] = \
                                    adj_out_break["switched fuel"][cost_brk_key]["efficient"][
                                    yr] - (adj[var][cost_mast_key]["total"]["efficient"][yr]) * (
                                        1 - adj_frac_t) * (1 - adj_out_break["fuel splits"][
                                            "efficient"][cost_brk_key][yr])
                                # Update savings result; note that savings
                                # for a switched to fuel will be negative and
                                # thus the adjustment to microsegment data
                                # post-competition should be added to the
                                # original savings breakout results
                                adj_out_break["switched fuel"][cost_brk_key]["savings"][yr] = \
                                    adj_out_break["switched fuel"][cost_brk_key]["savings"][yr] + (
                                    adj[var][cost_mast_key]["total"]["efficient"][yr]) * (
                                    1 - adj_frac_t) * (1 - adj_out_break["fuel splits"][
                                        "efficient"][cost_brk_key][yr])
                        else:
                            # Update efficient result
                            # Energy data may include efficient-captured
                            # tracking
                            if var == "energy" and eff_capt:
                                vs_list = ["efficient", "efficient-captured"]
                            else:
                                vs_list = ["efficient"]
                            # Loop through efficient and (if applicable)
                            # efficient-captured data and update
                            for var_sub in vs_list:
                                # Efficient data subject to fuel splits (some
                                # may remain with original fuel)
                                if var_sub == "efficient":
                                    fs_splt = adj_out_break["fuel splits"]
                                elif var_sub == "efficient-captured":
                                    fs_splt = adj_out_break["captured fuel splits"]
                                adj_out_break["switched fuel"][var][var_sub][yr] = \
                                    adj_out_break["switched fuel"][var][var_sub][yr] - (
                                    adj[var]["total"][var_sub][yr]) * (1 - adj_frac_t) * (
                                        1 - fs_splt["efficient"][var][yr])
                            # Update savings result
                            adj_out_break["switched fuel"][var]["savings"][yr] = \
                                adj_out_break["switched fuel"][var]["savings"][yr] + (
                                adj[var]["total"]["efficient"][yr]) * (1 - adj_frac_t) * (
                                1 - adj_out_break["fuel splits"]["efficient"][var][yr])

                # Adjust total and competed baseline and efficient
                # data by the appropriate secondary adjustment factor
                for x in ["baseline", "efficient"]:
                    # Determine appropriate adjustment data to use
                    # for baseline or efficient case
                    if x == "baseline":
                        mastlist, adjlist = [mast_list_base, adj_list_base]
                    else:
                        mastlist, adjlist = [mast_list_eff, adj_list_eff]
                    # Adjust the total and competed energy, carbon, and
                    # associated cost savings by the secondary adjustment
                    # factor, both overall and for the current
                    # contributing microsegment
                    mast["cost"]["energy"]["total"][x][yr], \
                        mast["cost"]["carbon"]["total"][x][yr], \
                        mast["energy"]["total"][x][yr], \
                        mast["carbon"]["total"][x][yr] = [
                            x[yr] - (y[yr] * (1 - adj_frac_t)) for x, y in
                            zip(mastlist[1:5], adjlist[1:5])]
                    mast["cost"]["energy"]["competed"][x][yr], \
                        mast["cost"]["carbon"]["competed"][x][yr], \
                        mast["energy"]["competed"][x][yr], \
                        mast["carbon"]["competed"][x][yr] = [
                            x[yr] - (y[yr] * (1 - adj_frac_comp)) for x, y in
                            zip(mastlist[6:10], adjlist[6:10])]
                    adj["cost"]["energy"]["total"][x][yr], \
                        adj["cost"]["carbon"]["total"][x][yr], \
                        adj["energy"]["total"][x][yr], \
                        adj["carbon"]["total"][x][yr] = [
                            (x[yr] * adj_frac_t) for x in adjlist[1:5]]
                    adj["cost"]["energy"]["competed"][x][yr], \
                        adj["cost"]["carbon"]["competed"][x][yr], \
                        adj["energy"]["competed"][x][yr], \
                        adj["carbon"]["competed"][x][yr] = [
                            (x[yr] * adj_frac_comp) for x in adjlist[6:10]]
                    # Adjust fugitive methane emissions if applicable
                    if m.fug_e and "methane" in m.fug_e:
                        # Total
                        mast["fugitive emissions"]["methane"][
                            "total"][x][yr] = mastlist[10][yr] - (
                                adjlist[10][yr] * (1 - adj_frac_t))
                        adj["fugitive emissions"]["methane"][
                            "total"][x][yr] = adjlist[10][yr] * adj_frac_t
                        # Competed
                        mast["fugitive emissions"]["methane"][
                            "competed"][x][yr] = mastlist[11][yr] - (
                                adjlist[11][yr] * (1 - adj_frac_comp))
                        adj["fugitive emissions"]["methane"][
                            "competed"][x][yr] = \
                            adjlist[11][yr] * adj_frac_comp

    def htcl_adj_rec(self, htcl_adj_data, msu, msu_mkts, htcl_totals):
        """Record overlaps in heating/cooling supply and demand-side energy.

        Args:
            htcl_adj_data (dict): Overlapping supply or demand-side heating/
                cooling energy use data to update with energy data for current
                contributing microsegment.
            msu (string): Current contributing microsegment key chain.
            msu_mkts (dict): Energy, carbon, and cost data for the current
                contributing microsegment, across all ECMs that apply to
                this microsegment.
            htcl_totals: Energy use totals for all possible climate zone,
                building type, and structure type combinations.

        Returns:
            Updated supply or demand-side heating/cooling overlap data that
            include overlapping energy use data from the current contributing
            microsegment.
        """
        # Establish criteria for matching a supply-side heating/
        # cooling microsegment with a demand-side heating/cooling
        # microsegment (same climate zone, building type, and structure
        # type)

        # Convert contributing microsegment key chain string to a list
        keys = _literal_eval_cached(msu)
        # Pull out climate zone, building type, structure type, fuel type,
        # and end use
        msu_split = [str(x) for x in [keys[1], keys[2], keys[-1],
                                      keys[3], keys[4]]]
        # Convert climate zone, building type, structure type, fuel type,
        # and end use data into a string, to be used as a dict key below
        msu_split_key = str(msu_split)
        # Set the technology type of the current heating/cooling microsegment
        # ('supply' or 'demand')
        tech_typ = keys[-3]

        # Determine whether overlapping heating/cooling energy use
        # data have already been initialized for the given climate
        # zone, building type, structure type, fuel type, and end use
        # combination; if not, initialize with overlapping energy use data for
        # all ECMs that apply to the current contributing microsegment; if
        # so, add the overlapping data to what is already there
        if msu_split_key not in htcl_adj_data[tech_typ].keys():
            htcl_adj_data[tech_typ][msu_split_key] = {
                # Record total potential overlapping supply-side
                # and demand-side heating/cooling energy use for
                # the given climate zone, building type,
                # structure type, fuel type, and end use combination
                "total": htcl_totals[msu_split[0]][msu_split[1]][
                    msu_split[2]][msu_split[3]][msu_split[4]],
                # Record the overlapping energy use that is actually
                # affected by the current contributing microsegment,
                # across all ECMs that apply to this microsegment
                "total affected": {yr: sum([(
                    m["energy"]["total"]["baseline"][yr]) for
                    m in msu_mkts]) for
                    yr in self.handyvars.aeo_years},
                # Record the savings in the overlapping energy use
                # affected by the current contributing microsegment,
                # across all ECMs that apply to this microsegment
                "affected savings": {yr: sum([(
                    m["energy"]["total"]["baseline"][yr] -
                    m["energy"]["total"]["efficient"][yr]) for
                    m in msu_mkts]) for yr in self.handyvars.aeo_years}}
        else:
            for yr in self.handyvars.aeo_years:
                # Add to affected overlapping energy use
                htcl_adj_data[tech_typ][msu_split_key][
                    "total affected"][yr] += sum([(
                        m["energy"]["total"]["baseline"][yr]) for
                        m in msu_mkts])
                # Add to affected overlapping energy use savings
                htcl_adj_data[tech_typ][msu_split_key][
                    "affected savings"][yr] += sum([(
                        m["energy"]["total"]["baseline"][yr] -
                        m["energy"]["total"]["efficient"][yr]) for
                        m in msu_mkts])

        return htcl_adj_data

    def htcl_adj(self, measures_htcl_adj, adopt_scheme, htcl_adj_data):
        """Remove heating/cooling supply-demand energy/carbon/cost overlaps.

        Notes:
            These additional adjustments are required to remove overlaps
            across supply-side and demand-side heating/cooling energy

        Args:
            measures_adj (list): Measures requiring supply-demand
                adjustments to energy/carbon/cost totals.
            adopt_scheme (string): Assumed consumer adoption scenario.
            htcl_adj_data (dict): Overlapping supply or demand-side heating/
                cooling energy use data to use in scaling down energy/carbon/
                cost overlaps.
        """
        # Loop through all ECMs requiring additional energy/carbon/cost
        # adjustments
        for m in measures_htcl_adj:
            # Determine the subset of ECM contributing microsegment keys that
            # apply to supply-side or demand-side heating/cooling. NOTE:
            # EXCLUDE SECONDARY HEATING/COOLING MICROSEGMENTS FOR NOW UNTIL
            # REASONABLE APPROACH FOR ADJUSTING THESE IS IMPLEMENTED
            htcl_keys = [k for k in m.markets[adopt_scheme]["competed"][
                "mseg_adjust"]["contributing mseg keys and values"].keys() if
                "primary" in k and ("supply" in k or "demand" in k)]
            # Loop through the ECM's supply-side or demand-side heating/cooling
            # contributing microsegments and scale down energy, carbon, and
            # cost data for that microsegment to remove previously recorded
            # overlaps across the heating/cooling supply-side and demand-side
            for mseg in htcl_keys:
                # Convert contributing microsegment key chain string to a list
                keys = _literal_eval_cached(mseg)
                # Pull out climate zone, building type, structure type,
                # fuel type, and end use
                msu_split = [str(x) for x in [keys[1], keys[2], keys[-1],
                                              keys[3], keys[4]]]
                # Convert climate zone, building type, structure type, fuel
                # type, and end use data into a string, to be used as a dict
                # key below
                msu_split_key = str(msu_split)
                # Set the technology type of the current microsegment, as well
                # as the technology types of overlapping microsegments (e.g.,
                # if the current microsegment is on the supply-side of
                # heating/cooling, overlapping microsegments are on the demand
                # side, and vice versa)
                if 'supply' in mseg:
                    tech_typ, tech_typ_overlp = ["supply", "demand"]
                else:
                    tech_typ, tech_typ_overlp = ["demand", "supply"]
                # If no overlapping energy use data exist for the current
                # microsegment's climate zone, building type, structure
                # type, fuel type, and end use combination, move to next
                # contributing microsegment
                if msu_split_key not in htcl_adj_data[tech_typ].keys():
                    continue

                # If overlapping energy use data do exist for the current
                # microsegment's climate zone, building type, structure
                # type, fuel type, and end use combination, create short name
                # for current microsegment energy data dict and overlapping
                # energy data dict; Note: if no overlapping energy data dict
                # can be found, move to next heating/cooling contributing
                # microsegment in for loop
                tech_data = htcl_adj_data[tech_typ][msu_split_key]
                try:
                    overlp_data = htcl_adj_data[tech_typ_overlp][msu_split_key]
                except KeyError:
                    continue
                # Establish set of dicts used to adjust the contributing
                # microsegment energy, carbon, and cost data and master energy,
                # carbon, and cost data to remove the overlaps
                mast, adj_out_break, adj, mast_list_base, mast_list_eff, \
                    adj_list_eff, adj_list_base, adj_stk_trk = \
                    self.compete_adj_dicts(
                        m, mseg, adopt_scheme, stk_cost_dat_keys=[mseg, None])
                # Determine whether efficient-captured energy is being reported
                eff_capt = (
                    "efficient-captured" in adj["energy"]["total"].keys())
                # Adjust contributing and master energy/carbon/cost
                # data to remove recorded supply-demand overlaps
                for yr in self.handyvars.aeo_years:
                    # Find the fraction of total possibly overlapping
                    # heating/cooling energy for the given climate zone,
                    # building type, and structure type combination that is
                    # actually affected by ECMs in the analysis (e.g., if
                    # looping through a supply-side contributing microsegment,
                    # this is the portion of total energy affected by demand-
                    # side microsegments in the analysis, and vice versa)
                    if overlp_data["total"][yr] != 0:
                        affected_frac = (overlp_data["total affected"][yr] /
                                         overlp_data["total"][yr])
                    else:
                        affected_frac = 0
                    # Find overall relative performance for the technology
                    # type of the current contributing microsegment in the
                    # given climate zone, building type, and structure type
                    # combination
                    if (not isinstance(
                            tech_data["total affected"][yr], numpy.ndarray) and
                        tech_data["total affected"][yr] != 0) or (
                        isinstance(tech_data[
                            "total affected"][yr], numpy.ndarray) and
                        all([x != 0 for x in
                             tech_data["total affected"][yr]])):
                        rel_perf_tech = (1 - (
                            tech_data["affected savings"][yr] /
                            tech_data["total affected"][yr]))
                    else:
                        rel_perf_tech = 1
                    # Find overall relative performance for the overlapping
                    # technology type in the given climate zone, building
                    # type, and structure type combination
                    if (not isinstance(overlp_data["total affected"][yr],
                                       numpy.ndarray) and
                        overlp_data["total affected"][yr] != 0) or (
                        isinstance(overlp_data[
                            "total affected"][yr], numpy.ndarray) and
                        all([x != 0 for x in
                             overlp_data["total affected"][yr]])):
                        rel_perf_tech_overlp = (1 - (
                            overlp_data["affected savings"][yr] /
                            overlp_data["total affected"][yr]))
                    else:
                        rel_perf_tech_overlp = 1
                    # Calculate the ratio of relative performances between the
                    # current microsegment and overlapping microsegments'
                    # technology types in the given climate zone, building
                    # type, and structure type combination; ensure that
                    # neither performance value is negative for the comparison
                    if (all([not isinstance(x, numpy.ndarray) for x in [
                        rel_perf_tech, rel_perf_tech_overlp]]) and
                        (abs(1 - rel_perf_tech) +
                         abs(1 - rel_perf_tech_overlp) != 0)) or (
                        any([isinstance(x, numpy.ndarray) for x in [
                            rel_perf_tech, rel_perf_tech_overlp]]) and
                        all([x != 0 for x in (
                            abs(1 - rel_perf_tech) +
                            abs(1 - rel_perf_tech_overlp))])):
                        save_ratio = abs(1 - rel_perf_tech) / (abs(
                            1 - rel_perf_tech) + abs(1 - rel_perf_tech_overlp))
                    else:
                        save_ratio = 0.5

                    # Calculate baseline and efficient adjustment fractions

                    # Adjust baseline data to reflect the fraction of energy
                    # use affected by the overlapping microsegments, plus the
                    # portion of affected energy use saved by the overlapping
                    # microsegments
                    adj_frac_base = (1 - affected_frac) + \
                        affected_frac * save_ratio

                    # Adjust efficient data in the same way as baseline data,
                    # but with additional consideration for the energy savings
                    # benefits of the overlapping microsegments
                    adj_frac_eff = (1 - affected_frac) + \
                        affected_frac * save_ratio * rel_perf_tech_overlp

                    # Use the baseline/efficient adjustment fractions above to
                    # adjust the ECM's current contributing and master energy,
                    # carbon, and cost data and remove any overlaps
                    for x in ["baseline", "efficient"]:
                        # Determine appropriate adjustment data and factors to
                        # use for baseline or efficient case
                        if x == "baseline":
                            mastlist, adjlist = [mast_list_base, adj_list_base]
                            # Set adj. fraction from above to baseline case
                            adj_frac = adj_frac_base
                        else:
                            mastlist, adjlist = [mast_list_eff, adj_list_eff]
                            # Set adj. fraction from above to efficient case
                            adj_frac = adj_frac_eff
                        # Adjust the total and competed energy, carbon, and
                        # associated cost data for both the ECM's current
                        # contributing microsegment and master microsegment
                        mast["cost"]["energy"]["total"][x][yr], \
                            mast["cost"]["carbon"]["total"][x][yr], \
                            mast["energy"]["total"][x][yr], \
                            mast["carbon"]["total"][x][yr] = [
                                x[yr] - (y[yr] * (1 - adj_frac))
                                for x, y in zip(mastlist[1:5], adjlist[1:5])]
                        mast["cost"]["energy"]["competed"][x][yr], \
                            mast["cost"]["carbon"]["competed"][x][yr], \
                            mast["energy"]["competed"][x][yr], \
                            mast["carbon"]["competed"][x][yr] = [
                                x[yr] - (y[yr] * (1 - adj_frac))
                                for x, y in zip(mastlist[6:10], adjlist[6:10])]
                        # Adjust fugitive methane emissions if applicable
                        if m.fug_e and "methane" in m.fug_e:
                            # Total
                            mast["fugitive emissions"]["methane"][
                                "total"][x][yr] = mastlist[10][yr] - (
                                    adjlist[10][yr] * (1 - adj_frac))
                            # Competed
                            mast["fugitive emissions"]["methane"][
                                "competed"][x][yr] = mastlist[11][yr] - (
                                    adjlist[11][yr] * (1 - adj_frac))

                    # Flag empty baseline and/or efficient results in the breakout dict for all vars
                    # on the basis of the "energy" variable data (results are None or all zeros)
                    vs_list_init = [
                        # Not None
                        v if (adj_out_break["base fuel"]["energy"][v] is not None and (
                            # Not all zeros (handle numpy arrays)
                            (not isinstance(
                                adj_out_break["base fuel"]["energy"][v][yr], numpy.ndarray) and any(
                                [adj_out_break["base fuel"]["energy"][v][yr] != 0])) or (
                                isinstance(
                                    adj_out_break["base fuel"]["energy"][v][yr], numpy.ndarray) and
                                any([any([adj_out_break["base fuel"]["energy"][v][yr] != 0])]))
                            for yr in adj_out_break["base fuel"]["energy"][v].keys()))
                        else "" for v in ["baseline", "efficient"]]

                    # Adjust baseline energy/cost/carbon, efficient energy/
                    # cost/carbon, and energy/cost/carbon savings totals
                    # grouped by climate zone, building type, end use, and (
                    # if applicable) fuel type by the appropriate fraction;
                    # adjust based on segment of current microsegment that was
                    # removed from competition
                    for var in [x for x in self.handyvars.mast_vars if x != "stock"]:
                        # Re-initialize the results (baseline and/or efficient) to cycle through for
                        # each variable; for energy, efficient-captured results may be added to this
                        vs_list = vs_list_init.copy()
                        # Energy data may include unique efficient captured
                        # tracking if efficient breakout data are present
                        if "efficient" in vs_list and var == "energy" and \
                                eff_capt:
                            vs_list.append("efficient-captured")
                        for var_sub in [x for x in vs_list if x]:
                            # Set appropriate post-competition adjustment frac.
                            # and fuel split data
                            if var_sub == "baseline":
                                adj_frac_t = adj_frac_base
                                # Baseline data all with original fuel
                                fs_splt = adj_out_break["fuel splits"][var_sub]
                            elif var_sub == "efficient-captured":
                                adj_frac_t = adj_frac_eff
                                # Efficient-captured energy all with switched
                                # to fuel
                                fs_splt = adj_out_break["captured fuel splits"]["efficient"]
                            else:
                                adj_frac_t = adj_frac_eff
                                # Efficient energy may be split across base/
                                # switched to fuel
                                fs_splt = adj_out_break["fuel splits"][var_sub]

                            # Handle extra key on the adjusted microsegment
                            # data for the cost variables ("energy")
                            if var == "cost":
                                # Loop through all potential cost keys in the breakout data
                                for cost_brk_key in [
                                        x for x in self.handyvars.brk_vars if "cost" in x]:
                                    cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                                        "stock" if "capital" in cost_brk_key else None))
                                    adj_out_break[
                                        "base fuel"][cost_brk_key][var_sub][yr] = adj_out_break[
                                            "base fuel"][cost_brk_key][var_sub][yr] - (
                                        adj[var][cost_mast_key]["total"][var_sub][yr]) * (
                                            1 - adj_frac_t) * fs_splt[cost_brk_key][yr]
                            else:
                                # Handle case where no base fuel data is reported, which is
                                # conceivable for fuel switching (go to next variable in loop)
                                try:
                                    # Ensure baseline result is not already zero before
                                    # adjusting; if zero, no further adjustment required
                                    if (not isinstance(
                                        adj_out_break["base fuel"][var][var_sub][yr], numpy.ndarray)
                                        and adj_out_break["base fuel"][var][var_sub][yr] != 0) or (
                                        isinstance(
                                            adj_out_break["base fuel"][var][var_sub][yr],
                                            numpy.ndarray) and all(adj_out_break[
                                                "base fuel"][var][var_sub][yr]) != 0):
                                        adj_out_break[
                                            "base fuel"][var][var_sub][yr] = \
                                            adj_out_break["base fuel"][var][var_sub][yr] - (
                                            adj[var]["total"][var_sub][yr]) * (
                                            1 - adj_frac_t) * fs_splt[var][yr]
                                    else:
                                        continue
                                except KeyError:
                                    continue

                        # Ensure that savings data are present/non-zero/non-None before adjusting;
                        # anchor on energy var
                        non_zero_savings = (
                            adj_out_break["base fuel"]["energy"]["savings"] is not None and
                            len(adj_out_break["base fuel"]["energy"]["savings"].keys()) != 0)
                        if non_zero_savings:
                            # Update savings results
                            # Handle extra key on the adjusted microsegment data
                            # for the cost variables ("energy")
                            if var == "cost":
                                # Loop through all potential cost keys in the breakout data
                                for cost_brk_key in [
                                        x for x in self.handyvars.brk_vars if "cost" in x]:
                                    cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                                        "stock" if "capital" in cost_brk_key else None))
                                    adj_out_break["base fuel"][cost_brk_key]["savings"][yr] = \
                                        adj_out_break["base fuel"][cost_brk_key]["savings"][yr] - (
                                            ((adj[var][cost_mast_key]["total"]["baseline"][yr] * (
                                                1 - adj_frac_base)) -
                                             (adj[var][cost_mast_key]["total"]["efficient"][yr]) * (
                                                1 - adj_frac_eff) * adj_out_break[
                                                    "fuel splits"]["efficient"][cost_brk_key][yr]))
                            else:
                                adj_out_break["base fuel"][var]["savings"][yr] = \
                                    adj_out_break["base fuel"][var][
                                        "savings"][yr] - (
                                        ((adj[var]["total"]["baseline"][yr] * (1 - adj_frac_base)) -
                                         (adj[var]["total"]["efficient"][yr]) * (
                                            1 - adj_frac_eff) * adj_out_break[
                                                "fuel splits"]["efficient"][var][yr]))

                        # If the measure involves fuel switching and the user has broken out results
                        # by fuel type, make adjustments to the efficient, and savings results for
                        # the switched to fuel

                        # Ensure non-zero switched fuel results; anchor on energy var
                        non_zero_switch = (
                            adj_out_break["switched fuel"]["energy"]["efficient"] is not None)
                        if non_zero_switch:
                            # Handle extra key on the adjusted microsegment
                            # data for the cost variables ("energy")
                            if var == "cost":
                                # Loop through all potential cost keys in the breakout data
                                for cost_brk_key in [
                                        x for x in self.handyvars.brk_vars if "cost" in x]:
                                    cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                                        "stock" if "capital" in cost_brk_key else None))
                                    # Update efficient result
                                    adj_out_break["switched fuel"][cost_brk_key][
                                        "efficient"][yr] = adj_out_break["switched fuel"][
                                            cost_brk_key]["efficient"][yr] - (
                                        adj[var][cost_mast_key]["total"]["efficient"][yr]) * (
                                        1 - adj_frac_eff) * (1 - adj_out_break[
                                            "fuel splits"]["efficient"][cost_brk_key][yr])
                                    # Update savings result; note that savings
                                    # for a switched to fuel will be negative and
                                    # thus the adjustment to microsegment data
                                    # post-competition should be added to the
                                    # original savings breakout results
                                    adj_out_break["switched fuel"][cost_brk_key]["savings"][yr] = \
                                        adj_out_break["switched fuel"][cost_brk_key][
                                            "savings"][yr] + (
                                        adj[var][cost_mast_key]["total"]["efficient"][yr]) * (
                                        1 - adj_frac_eff) * (1 - adj_out_break[
                                            "fuel splits"]["efficient"][cost_brk_key][yr])
                            else:
                                # Update efficient result
                                # Energy data may include efficient-captured
                                # tracking
                                if var == "energy" and eff_capt:
                                    vs_list = ["efficient", "efficient-captured"]
                                else:
                                    vs_list = ["efficient"]
                                # Loop through efficient and (if applicable)
                                # efficient-captured data and update
                                for var_sub in vs_list:
                                    # Efficient data subject to fuel splits
                                    # (some may remain with original fuel)
                                    if var_sub == "efficient":
                                        fs_splt = adj_out_break["fuel splits"]
                                    elif var_sub == "efficient-captured":
                                        fs_splt = adj_out_break["captured fuel splits"]
                                    adj_out_break["switched fuel"][var][var_sub][yr] = \
                                        adj_out_break["switched fuel"][var][var_sub][yr] - (
                                        adj[var]["total"][var_sub][yr]) * (1 - adj_frac_eff) * (
                                            1 - fs_splt["efficient"][var][yr])
                                # Update savings result
                                adj_out_break["switched fuel"][var][
                                    "savings"][yr] = \
                                    adj_out_break["switched fuel"][var][
                                        "savings"][yr] + (
                                    adj[var]["total"]["efficient"][yr]) * (
                                    1 - adj_frac_eff) * (1 - adj_out_break[
                                        "fuel splits"]["efficient"][var][yr])

    def find_join_keys(self, m, mseg_key):
        """Finalize keys for pulling stock/stock cost data for competition calculations.

        Notes:
            In some cases, measure stock/stock cost calculations for a given microsegment
            are linked to that of another microsegment (e.g., for heat pumps, the cooling
            segment stock and stock cost data are linked to the heating markets for the
            measure). This function determines the mseg key information to try for pulling
            those linked stock/stock cost data.

        Args:
            m (object): Measure needing market overlap adjustments.
            mseg_key (string): Key for competed market microsegment.

        Returns:
            List including an mseg key string to try when linking stock/stock
            cost data to the current mseg, and if applicable, and alternate mseg key to try.
        """

        # Handle case where an equipment measure has multiple end uses that
        # include heating and/or cooling and the contributing microsegment
        # needs to be anchored on the stock turnover of the heating equipment
        # (or cooling if not available). Such measures might include, for
        # example, HP measures, HVAC + envelope packages, or controls measures
        # spanning heating/cooling and other end uses
        if len(m.end_use) > 1 and "demand" not in mseg_key and ((
            "heating" in m.end_use["primary"] and "heating" not in mseg_key)
            or ("heating" not in m.end_use["primary"] and (
                "cooling" in m.end_use["primary"] and
                "cooling" not in mseg_key))):
            # Decompose contributing microsegment key information into a list,
            # to be modified per comment above
            key_list = list(_literal_eval_cached(mseg_key))
            # Strip any additional information that is added to the
            # EIA technology name to further distinguish msegs with exogenous
            # rates, specific heating and cooling pairings, and/or panel upgrade needs
            exog_prefixes = (
                "fossil_base_exog-", "fossil_switch_exog-",
                "elec_base_exog-", "elec_switch_exog-")
            if key_list[-2] is not None and "-" in key_list[-2]:
                if key_list[-2].startswith(exog_prefixes):
                    tch_apnd = "-" + key_list[-2].replace("-", "", 1)
                else:
                    try:
                        # Check for panel upgrade info. on the tech. name
                        panel_info = [
                            x for x in ["-manage", "-no panel"] if x in key_list[-2]][0]
                        # Add panel info. to other appended tech. info. (after the dash)
                        tch_apnd = (panel_info + "-" + key_list[-2].split("-")[-1])
                    except IndexError:
                        # Find appended tech. info. (after the dash)
                        tch_apnd = ("-" + key_list[-2].split("-")[-1])
            else:
                tch_apnd = ""
            # Determine the building type of the contributing microsegment
            if any([x in mseg_key for x in [
                    "single family home", "mobile home",
                    "multi family home"]]):
                mseg_bldg_sect = "residential"
            else:
                mseg_bldg_sect = "commercial"
            # Case 1: heating is in the measure end uses, while heating is not
            # in the current contributing microsegment
            if "heating" in m.end_use["primary"] and (
                    "heating" not in mseg_key):
                # Reset end use
                key_list[4] = "heating"
                # Ensure the contributing microsegment information is
                # structured to have the same "supply" key as the heating
                # microsegment that will ultimately be pulled for stock
                # turnover calculations
                if "supply" not in key_list:
                    key_list = key_list[:5] + ["supply"] + key_list[5:]
                # Residential case
                if mseg_bldg_sect == "residential":
                    # Non-cooling tech. or cooling tech. is non-HP; find
                    # appropriate heating tech. to switch to
                    if any([x in mseg_key for x in [
                            "central AC", "room AC"]]) or \
                            "cooling" not in mseg_key:
                        # Set tech. to first in list of heating
                        # technologies that the measure applies to, and set
                        # the fuel as appropriate to the selected tech.
                        if "resistance heat" in m.technology["primary"]:
                            # Reset tech.
                            key_list[-2] = "resistance heat"
                            # Reset fuel
                            key_list[3] = "electricity"
                        else:
                            # Initialize list of heating technologies that would be expected for a
                            # non-HP cooling tech. Note: should match order of res heating techs in
                            # "htcl_anchor_tech_opts" var from ecm_prep_vars module.
                            tech_search = [x for x in [
                                "furnace (NG)", "boiler (NG)",
                                "furnace (distillate)", "boiler (distillate)",
                                "furnace (LPG)",
                                "stove (wood)"] if x
                                in m.technology["primary"]]
                            # If the microsegment is non-cooling (e.g.,
                            # secondary heating), expand to all commercial
                            # heating tech.
                            if "cooling" not in mseg_key:
                                tech_search.extend(["ASHP", "GSHP", "NGHP"])
                            if len(tech_search) == 0:
                                raise ValueError(
                                    "Contributing microsegment " + mseg_key +
                                    " for measure " + m.name +
                                    " has unexpected heating technology "
                                    "information for stock turnover "
                                    "calculations")
                            else:
                                # Reset tech.
                                key_list[-2] = tech_search[0]
                                # Reset fuel
                                if "NG" in tech_search[0]:
                                    key_list[3] = "natural gas"
                                elif "distillate" in tech_search[0]:
                                    key_list[3] = "distillate"
                                elif any([x in tech_search[0] for x in [
                                        "LPG", "kerosene", "wood"]]):
                                    key_list[3] = "other fuel"
                                else:
                                    key_list[3] = "electricity"
                    # Cooling tech. is HP; heating tech. is identical and no
                    # further action is needed
                    elif any([x in mseg_key for x in [
                            "ASHP", "GSHP", "NGHP"]]):
                        pass
                    # If unexpected tech. is present, throw error
                    else:
                        raise ValueError(
                            "Contributing microsegment " + mseg_key +
                            " for measure " + m.name + " has "
                            "unexpected technology information for stock "
                            "turnover calculations")
                # Commercial case
                else:
                    # Non-cooling tech. or cooling tech. is non-HP; find
                    # appropriate heating tech. to switch to
                    if any([x in mseg_key for x in [
                            "rooftop_AC", "pkg_terminal_AC-cool", "reciprocating_chiller",
                            "scroll_chiller", "centrifugal_chiller", "screw_chiller",
                            "res_type_central_AC", "gas_eng-driven_RTAC", "gas_chiller",
                            "wall-window_room_AC"]]) or "cooling" not in mseg_key:
                        # Set tech. to first in list of heating
                        # technologies that the measure applies to, and set
                        # the fuel as appropriate to the selected tech.

                        # Initialize list of heating technologies that would
                        # be expected for a non-HP cooling tech. Note: should match order of com
                        # heating techs in "htcl_anchor_tech_opts" var from ecm_prep_vars module.
                        tech_search = [x for x in [
                            "elec_boiler", "electric_res-heat", "elec_res-heater", "gas_boiler",
                            "gas_furnace", "oil_boiler", "oil_furnace"] if x in
                            m.technology["primary"]]
                        # If the microsegment is non-cooling (e.g.,
                        # ventilation), expand to all commercial heating tech.
                        if "cooling" not in mseg_key:
                            tech_search.extend([
                                "rooftop_ASHP-heat", "pkg_terminal_HP-heat", "comm_GSHP-heat",
                                "gas_eng-driven_RTHP-heat",
                                "res_type_gasHP-heat"])
                        if len(tech_search) == 0:
                            raise ValueError(
                                "Contributing microsegment " + mseg_key +
                                " for measure " + m.name + " has unexpected "
                                "heating technology information for stock "
                                "turnover calculations")
                        else:
                            # Reset tech.
                            key_list[-2] = tech_search[0]
                            # Reset fuel
                            if "elec" in tech_search[0] or any([
                                    x in tech_search[0] for
                                    x in ["ASHP", "GSHP"]]):
                                key_list[3] = "electricity"
                            elif "gas" in tech_search[0]:
                                key_list[3] = "natural gas"
                            else:
                                key_list[3] = "distillate"
                    # Cooling tech. is HP; select analogous heating HP tech.
                    # name
                    elif "comm_GSHP-cool" in mseg_key:
                        key_list[-2] = "comm_GSHP-heat"
                    elif "rooftop_ASHP-cool" in mseg_key:
                        key_list[-2] = "rooftop_ASHP-heat"
                    elif "gas_eng-driven_RTHP-cool" in mseg_key:
                        key_list[-2] = "gas_eng-driven_RTHP-heat"
                    elif "res_type_gasHP-cool" in mseg_key:
                        key_list[-2] = "res_type_gasHP-heat"
                    elif "pkg_terminal_HP-cool" in mseg_key:
                        key_list[-2] = "pkg_terminal_HP-heat"
                    # If unexpected tech. is present, throw error
                    else:
                        raise ValueError(
                            "Contributing microsegment " + mseg_key +
                            " for measure " + m.name + " has "
                            "unexpected technology information for stock "
                            "turnover calculations")
            # Case 2: heating is not in the measure end uses, cooling is in the
            # measure end uses, and cooling is not in the current contributing
            # microsegment
            elif "heating" not in m.end_use["primary"] and (
                    "cooling" in m.end_use["primary"] and "cooling" not in
                    mseg_key):
                # Reset end use
                key_list[4] = "cooling"
                # Ensure the contributing microsegment information is
                # structured to have the same "supply" key as the cooling
                # microsegment that will ultimately be pulled for stock
                # turnover calculations
                if "supply" not in key_list:
                    key_list = key_list[:5] + ["supply"] + key_list[5:]
                # Residential case
                if mseg_bldg_sect == "residential":
                    # Set tech. to first in list of cooling
                    # technologies that the measure applies to, and set
                    # the fuel as appropriate to the selected tech. Note: should match order of
                    # res cooling techs in "htcl_anchor_tech_opts" var from ecm_prep_vars module.
                    tech_search = [x for x in [
                        "central AC", "ASHP", "GSHP", "NGHP", "room AC"] if
                        x in m.technology["primary"]]
                    if len(tech_search) == 0:
                        raise ValueError(
                            "Contributing microsegment " + mseg_key +
                            " for measure " + m.name +
                            " has unexpected cooling technology "
                            "information for stock turnover calculations")
                    else:
                        # Reset tech.
                        key_list[-2] = tech_search[0]
                        # Reset fuel
                        if tech_search[0] == "NGHP":
                            key_list[3] = "natural gas"
                        else:
                            key_list[3] = "electricity"
                # Commercial case
                else:
                    # Set tech. to first in list of cooling
                    # technologies that the measure applies to, and set
                    # the fuel as appropriate to the selected tech. Note: should match order of
                    # com cooling techs in "htcl_anchor_tech_opts" var from ecm_prep_vars module.
                    tech_search = [x for x in [
                        "rooftop_AC", "rooftop_ASHP-cool", "pkg_terminal_AC-cool",
                        "reciprocating_chiller", "scroll_chiller",
                        "centrifugal_chiller", "screw_chiller",
                        "res_type_central_AC", "comm_GSHP-cool",
                        "gas_eng-driven_RTAC", "gas_chiller",
                        "res_type_gasHP-cool", "gas_eng-driven_RTHP-cool",
                        "wall-window_room_AC"] if x in
                        m.technology["primary"]]
                    if len(tech_search) == 0:
                        raise ValueError(
                            "Contributing microsegment " + mseg_key +
                            " for measure " + m.name +
                            " has unexpected cooling technology "
                            "information for stock turnover calculations")
                    else:
                        # Reset tech.
                        key_list[-2] = tech_search[0]
                        # Reset fuel
                        if "gas" in tech_search[0]:
                            key_list[3] = "natural gas"
                        else:
                            key_list[3] = "electricity"
            else:
                raise ValueError(
                    "Contributing microsegment " + mseg_key +
                    " for measure " + m.name +
                    " has unexpected information for stock turnover "
                    "calculations")
            # After making the adjustments above, convert the modified
            # contributing microsegment information back into a string
            # to use in keying in needed stock data
            stk_cost_dat_key = str(tuple(key_list))
            # For HP measures with exogenously-specified switching
            # rates or representing replacement of specific heating and
            # cooling pairs, the heating technology will be specified in
            # contributing microsegment data with an appended competition info.
            # to distinguish such considerations; develop alternate stock data
            # keys to switch to to handle this case
            if tch_apnd:
                key_list_alt1 = key_list[:]  # shallow copy is sufficient (list of primitives)
                key_list_alt1[-2] = (key_list_alt1[-2] + tch_apnd)
                stk_cost_dat_key_alt = str(tuple(key_list_alt1))
            else:
                stk_cost_dat_key_alt = None
        # Handle all other cases, where stock data will be available for
        # the contributing microsegment to be adjusted as-is
        else:
            # Use contributing microsegment info. as-is to key in stock data
            stk_cost_dat_key = mseg_key
            # Alternate stock data key does not apply in this case
            stk_cost_dat_key_alt = None

        return [stk_cost_dat_key, stk_cost_dat_key_alt]

    def find_multi_anchor_join_keys(self, m, mseg_key, ctb_dict):
        """Return resolved multi-fuel heating anchor keys when a linked segment spans >1 fuel."""
        if not (isinstance(getattr(m, "end_use", None), dict) and len(m.end_use) > 1 and
                "demand" not in mseg_key and "heating" in m.end_use.get("primary", []) and
                "heating" not in mseg_key and
                isinstance(getattr(m, "fuel_type", {}).get("primary"), list) and
                len([f for f in m.fuel_type["primary"] if f != "electricity"]) > 1 and
                any([x in mseg_key for x in [
                    "single family home", "mobile home", "multi family home"]]) and
                (any([x in mseg_key for x in ["central AC", "room AC"]]) or
                 "cooling" not in mseg_key) and
                "resistance heat" not in m.technology.get("primary", [])):
            return None

        key_list = list(_literal_eval_cached(mseg_key))
        exog_prefixes = (
            "fossil_base_exog-", "fossil_switch_exog-",
            "elec_base_exog-", "elec_switch_exog-")
        if key_list[-2] is not None and "-" in key_list[-2]:
            if key_list[-2].startswith(exog_prefixes):
                tch_apnd = "-" + key_list[-2].replace("-", "", 1)
            else:
                try:
                    panel_info = [
                        x for x in ["-manage", "-no panel"] if x in key_list[-2]][0]
                    tch_apnd = panel_info + "-" + key_list[-2].split("-")[-1]
                except IndexError:
                    tch_apnd = "-" + key_list[-2].split("-")[-1]
        else:
            tch_apnd = ""

        key_list[4] = "heating"
        if "supply" not in key_list:
            key_list = key_list[:5] + ["supply"] + key_list[5:]

        tech_search = [x for x in [
            "furnace (NG)", "boiler (NG)", "furnace (distillate)",
            "boiler (distillate)", "furnace (LPG)", "stove (wood)"]
            if x in m.technology.get("primary", [])]
        if len(tech_search) <= 1:
            return None

        resolved = []
        for ht_tech in tech_search:
            kl = key_list[:]
            kl[-2] = ht_tech
            if "NG" in ht_tech:
                kl[3] = "natural gas"
            elif "distillate" in ht_tech:
                kl[3] = "distillate"
            elif any([x in ht_tech for x in ["LPG", "kerosene", "wood"]]):
                kl[3] = "other fuel"
            else:
                kl[3] = "electricity"
            k0 = str(tuple(kl))
            if k0 in ctb_dict:
                resolved.append(k0)
            elif tch_apnd:
                kl_alt = kl[:]
                kl_alt[-2] = ht_tech + tch_apnd
                k1 = str(tuple(kl_alt))
                if k1 in ctb_dict:
                    resolved.append(k1)

        return resolved if len(resolved) > 1 else None

    def compete_adj_dicts(self, m, mseg_key, adopt_scheme, stk_cost_dat_keys):
        """Set the initial measure market data needed to adjust for overlaps.

        Notes:
            Establishes a measure's initial stock/energy/carbon/cost totals
            (pre-competition) and the contributing microsegment information
            needed to adjust these totals following measure competition.

        Args:
            m (object): Measure needing market overlap adjustments.
            mseg_key (string): Key for competed market microsegment.
            adopt_scheme (string): Assumed consumer adoption scenario.
            stk_cost_dat_keys (string): Keys used to link stock/stock cost data across msegs.

        Returns:
            Lists of initial measure master microsegment data and contributing
            microsegment data needed to adjust for competition across measures.
        """

        # Using the key chain for the current microsegment, determine the
        # output climate zone, building type, and end use breakout categories
        # to which the current microsegment applies (uncompeted data in this
        # combination of categories will be adjusted to reflect competition)

        # Look up cached mseg key metadata; these are independent of the
        # measure (m) so we only compute them once per unique mseg_key string.
        _cache = self._mseg_key_meta_cache
        if mseg_key not in _cache:
            # Convert microsegment string to a list
            key_list = _literal_eval_cached(mseg_key)
            # Establish applicable climate zone breakout
            for cz in self.handyvars.out_break_czones.items():
                if key_list[1] in cz[1]:
                    _out_cz = cz[0]
            # Establish applicable building type breakout
            for bldg in self.handyvars.out_break_bldgtypes.items():
                if all([x in bldg[1] for x in [
                        key_list[2], key_list[-1]]]):
                    _out_bldg = bldg[0]
            # Establish applicable end use breakout
            for eu in self.handyvars.out_break_enduses.items():
                # * Note: The 'other' microsegment end
                # use may map to either the 'Refrigeration' output
                # breakout or the 'Other' output breakout, depending on
                # the technology type specified in the measure
                # definition. Also note that 'supply' side
                # heating/cooling microsegments map to the
                # 'Heating (Equip.)'/'Cooling (Equip.)' end uses, while
                # 'demand' side heating/cooling microsegments map to
                # the 'Envelope' end use, with the exception of
                # 'demand' side heating/cooling microsegments that
                # represent waste heat from lights - these are
                # categorized as part of the 'Lighting' end use
                if key_list[4] == "other":
                    if key_list[5] == "freezers":
                        _out_eu = "Refrigeration"
                    else:
                        _out_eu = "Other"
                elif key_list[4] in eu[1]:
                    if (eu[0] in ["Heating (Equip.)",
                                  "Cooling (Equip.)"] and
                        key_list[5] == "supply") or (
                        eu[0] in ["Heating (Env.)",
                                  "Cooling (Env.)"] and
                        key_list[5] == "demand" and
                        key_list[0] == "primary") or (
                        eu[0] not in ["Heating (Equip.)",
                                      "Cooling (Equip.)",
                                      "Heating (Env.)",
                                      "Cooling (Env.)"]):
                        _out_eu = eu[0]
                elif "lighting gain" in key_list:
                    _out_eu = "Lighting"

            # If applicable, establish fuel type breakout
            if len(self.handyvars.out_break_fuels.keys()) != 0 and _out_eu in \
                    self.handyvars.out_break_eus_w_fsplits:
                # Flag for detailed fuel type breakout
                _detail = len(self.handyvars.out_break_fuels.keys()) > 2
                # Establish breakout of fuel type that is being reduced
                for f in self.handyvars.out_break_fuels.items():
                    if key_list[3] in f[1]:
                        if _detail and key_list[3] == "other fuel":
                            if f[0] == "Distillate/Other" and (
                                key_list[-2] is not None and any([
                                    x in key_list[-2] for x in [
                                    "coal", "kerosene"]])):
                                _out_fuel_save = f[0]
                            elif f[0] == "Distillate/Other" and (
                                    key_list[2] in self.handyvars.com_bldg_types):
                                _out_fuel_save = f[0]
                            elif f[0] == "Biomass" and (
                                key_list[-2] is not None and "wood" in
                                    key_list[-2]):
                                _out_fuel_save = f[0]
                            elif f[0] == "Propane":
                                _out_fuel_save = f[0]
                        else:
                            _out_fuel_save = f[0]
            else:
                _out_fuel_save = ""
                _detail = False
            # Store key-level (measure-independent) metadata in cache
            _cache[mseg_key] = (key_list, _out_cz, _out_bldg, _out_eu,
                                _out_fuel_save, _detail)

        key_list, out_cz, out_bldg, out_eu, out_fuel_save, detail = _cache[mseg_key]

        # Establish the fuel being switched to (measure-dependent, not cached)
        if out_fuel_save and out_fuel_save != "":
            if m.fuel_switch_to == "electricity" and out_fuel_save != "Electric":
                out_fuel_gain = "Electric"
            elif m.fuel_switch_to not in [None, "electricity"] and \
                    out_fuel_save == "Electric":
                # Check for detailed fuel types
                if detail:
                    out_fuel_gain = ""
                    for f in self.handyvars.out_break_fuels.items():
                        if m.fuel_switch_to in f[1] and \
                                key_list[3] == "other fuel":
                            if f[0] == "Distillate/Other" and (
                                key_list[-2] is not None and any([
                                    x in key_list[-2] for x in [
                                    "coal", "kerosene"]])):
                                out_fuel_gain = f[0]
                            elif f[0] == "Distillate/Other" and (
                                    key_list[2] in self.handyvars.com_bldg_types):
                                out_fuel_gain = f[0]
                            elif f[0] == "Biomass" and (
                                key_list[-2] is not None and "wood" in
                                    key_list[-2]):
                                out_fuel_gain = f[0]
                            elif f[0] == "Propane":
                                out_fuel_gain = f[0]
                        elif m.fuel_switch_to in f[1]:
                            out_fuel_gain = f[0]
                else:
                    out_fuel_gain = "Non-Electric"
            else:
                out_fuel_gain = ""
        else:
            out_fuel_gain = ""

        # Organize relevant starting master microsegment values into a list
        mast = m.markets[adopt_scheme]["competed"]["master_mseg"]
        # Set total-baseline and competed-baseline overall
        # stock/energy/carbon/cost totals to be updated in the
        # 'compete_adj', 'secondary_adj', and 'htcl_adj' functions
        mast_list_base = [
            mast["cost"]["stock"]["total"]["baseline"],
            mast["cost"]["energy"]["total"]["baseline"],
            mast["cost"]["carbon"]["total"]["baseline"],
            mast["energy"]["total"]["baseline"],
            mast["carbon"]["total"]["baseline"],
            mast["cost"]["stock"]["competed"]["baseline"],
            mast["cost"]["energy"]["competed"]["baseline"],
            mast["cost"]["carbon"]["competed"]["baseline"],
            mast["energy"]["competed"]["baseline"],
            mast["carbon"]["competed"]["baseline"]]
        # Set total-efficient and competed-efficient overall
        # stock/energy/carbon/cost totals to be updated in the
        # 'compete_adj', 'secondary_adj', and 'htcl_adj' functions
        mast_list_eff = [
            mast["cost"]["stock"]["total"]["efficient"],
            mast["cost"]["energy"]["total"]["efficient"],
            mast["cost"]["carbon"]["total"]["efficient"],
            mast["energy"]["total"]["efficient"],
            mast["carbon"]["total"]["efficient"],
            mast["cost"]["stock"]["competed"]["efficient"],
            mast["cost"]["energy"]["competed"]["efficient"],
            mast["cost"]["carbon"]["competed"]["efficient"],
            mast["energy"]["competed"]["efficient"],
            mast["carbon"]["competed"]["efficient"]]
        # Efficient energy data may include tracking of the portion captured
        # by the measure; if present, update the master data with this variable
        # and flag this for subsequent operations
        try:
            mast_list_eff.append(mast["energy"]["total"]["efficient-captured"])
            eff_capt = True
        except KeyError:
            eff_capt = False

        # Add total-baseline and competed-baseline overall fugitive emissions
        # totals to the lists above, if applicable

        # Add fugitive emissions from methane if applicable
        if m.fug_e and "methane" in m.fug_e:
            mast_list_base.extend([
                mast["fugitive emissions"]["methane"][
                    "total"]["baseline"],
                mast["fugitive emissions"]["methane"][
                    "competed"]["baseline"]])
            mast_list_eff.extend([
                mast["fugitive emissions"]["methane"][
                    "total"]["efficient"],
                mast["fugitive emissions"]["methane"][
                    "competed"]["efficient"]])
        # Add fugitive emissions from refrigerants if applicable
        if m.fug_e and "refrigerants" in m.fug_e:
            mast_list_base.extend([
                mast["fugitive emissions"]["refrigerants"][
                    "total"]["baseline"],
                mast["fugitive emissions"]["refrigerants"][
                    "competed"]["baseline"]])
            mast_list_eff.extend([
                mast["fugitive emissions"]["refrigerants"][
                    "total"]["efficient"],
                mast["fugitive emissions"]["refrigerants"][
                    "competed"]["efficient"]])

        # Initialize shorthand dict for baseline energy/cost/carbon, efficient
        # energy/cost/carbon, and energy/cost/carbon savings breakout
        # information for the current measure that falls under the climate
        # zone, building type, end use, and (if applicable) fuel type
        # categories of the currently competed microsegment

        # Use pre-built templates to avoid deepcopy overhead; since all values
        # are None a shallow dict copy is equivalent to a deepcopy here.
        _tpl = self.handyvars.results_brk_vars_tpl
        _brk_vars = self.handyvars.brk_vars
        _all_fuel_tpl = self.handyvars.all_fuel_tpl
        _no_fuel_tpl = self.handyvars.no_fuel_tpl

        def _copy_brk(tpl):
            """Fast shallow copy of the results_brk_vars template."""
            return {var: dict(tpl[var]) for var in tpl}

        # Finalize shorthand dict
        adj_out_break = {
            "base fuel": _copy_brk(_tpl),
            "switched fuel": _copy_brk(_tpl),
            # This is the fuel splits for all stock
            "fuel splits": {
                "baseline": {var: _all_fuel_tpl.copy() for var in _brk_vars},
                "efficient": {var: _all_fuel_tpl.copy() for var in _brk_vars}},
            # This is the fuel splits for only captured stock, and is only tracked for energy use
            "captured fuel splits": {
                "baseline": {"energy": _all_fuel_tpl.copy()},
                "efficient": {"energy": _all_fuel_tpl.copy()}}}
        # Keep no_fuel available for later assignments
        no_fuel = _no_fuel_tpl

        # Breakout data may include reporting of efficient-captured energy;
        # initialize if needed
        if eff_capt:
            # Efficient-captured base and switched to fuel breakouts,
            # pre-competition
            adj_out_break["base fuel"]["energy"]["efficient-captured"], \
                adj_out_break["switched fuel"]["energy"]["efficient-captured"] = (
                    None for n in range(2))

        # Add data from the current microsegment as appropriate to the
        # categories in the output breakout dict initialized above

        # Case where output breakouts are split by fuel
        if out_fuel_save:
            for var in self.handyvars.brk_vars:
                # Determine list of metrics to loop through; note that stock
                # breakouts do not cover savings, which are not meaningful
                # for the stock variable, and that energy data include unique
                # tracking of efficient-captured energy data
                if var == "stock":
                    var_list = ["baseline", "efficient"]
                elif var != "energy":
                    var_list = ["baseline", "efficient", "savings"]
                else:  # efficient captured data for energy
                    var_list = ["baseline", "efficient", "savings"]
                    if eff_capt:
                        var_list.extend(["efficient-captured"])
                # Adjust stock/energy/carbon/cost data
                for var_sub in var_list:
                    # Handle case where potential efficient-captured energy
                    # data are not present
                    try:
                        adj_out_break["base fuel"][var][var_sub] = \
                            m.markets[adopt_scheme]["competed"][
                                "mseg_out_break"][var][var_sub][out_cz][out_bldg][out_eu][
                                out_fuel_save]
                    except KeyError as ke:
                        if var_sub == "efficient-captured":
                            continue
                        else:
                            raise ke
                # Case with fuel switching
                if out_fuel_gain:
                    # Adjust stock/energy/carbon/cost data
                    for var_sub in var_list:
                        adj_out_break["switched fuel"][var][var_sub] = \
                            m.markets[adopt_scheme]["competed"][
                                "mseg_out_break"][var][var_sub][out_cz][
                                out_bldg][out_eu][out_fuel_gain]
                    if var not in ["stock", "capital cost"]:
                        # Set previously stored fuel splits for efficient case
                        # results (e.g., the efficient case may reflect some
                        # energy/carb/cost that remains with the baseline fuel
                        # type and thus is not applicable to the adjustment of
                        # the fuel being switched to)
                        fs_eff_splt = m.eff_fs_splt[adopt_scheme][mseg_key]
                        # Pull the fraction of efficient-case energy/cost/
                        # carbon that remains w/ the original fuel in each year
                        # for the contributing measure/mseg
                        adj_out_break["fuel splits"]["efficient"][var] = {
                            yr: ((fs_eff_splt[var][0][yr] + fs_eff_splt[var][1][yr]) /
                                 fs_eff_splt[var][2][yr]) if fs_eff_splt[var][2][yr] != 0 else 1
                            for yr in self.handyvars.aeo_years}
                        if var == "energy":
                            adj_out_break["captured fuel splits"]["efficient"][var] = {
                                yr: (fs_eff_splt[var][1][yr] / fs_eff_splt[var][3][yr]) if
                                fs_eff_splt[var][3][yr] != 0 else 1
                                for yr in self.handyvars.aeo_years}
                    else:
                        # None of the measure-captured stock or stock cost reported in the
                        # efficient case remains w/ original fuel by definition
                        adj_out_break["fuel splits"]["efficient"][var], adj_out_break[
                            "captured fuel splits"]["efficient"][var] = (
                                no_fuel.copy() for n in range(2))

        # Case where output breakouts are not split by fuel
        else:
            # Adjust stock/energy/carbon/cost data
            for var in self.handyvars.brk_vars:
                # Determine list of metrics to loop through
                if var == "stock":
                    var_list = ["baseline", "efficient"]
                elif var != "energy":
                    var_list = ["baseline", "efficient", "savings"]
                else:  # efficient captured data for energy
                    var_list = ["baseline", "efficient",
                                "efficient-captured", "savings"]
                for var_sub in var_list:
                    # Handle case where potential efficient-captured energy
                    # data are not present
                    try:
                        adj_out_break["base fuel"][var][var_sub] = \
                            m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                                var][var_sub][out_cz][out_bldg][out_eu]
                    except KeyError as ke:
                        if var_sub == "efficient-captured":
                            continue
                        else:
                            raise ke

        # Set up lists that will be used to determine the energy, carbon,
        # and cost totals associated with the contributing microsegment that
        # must be adjusted to reflect measure competition/interaction
        adj = m.markets[adopt_scheme]["competed"]["mseg_adjust"][
            "contributing mseg keys and values"][mseg_key]

        # Set up separate set of stock data needed to determine stock turnover
        # adjustments as part of the measure competition calculations

        # Pull data for stock turnover calculations for the current
        # contributing microsegment, using the data key information from above;
        # note that these calculations rely on pre-competition (unadjusted)
        # stock data that will be common to all measures that compete for
        # the microsegment

        # Handle case where data are keyed in with additional tech. information
        # that distinguishes segments with exogenous switching rates and
        # specifics heating/cooling pairs (use alternate data key from above),
        # and pool across anchor heating fuels when a measure spans multiple fossil fuels
        ctb_dict = m.markets[adopt_scheme]["uncompeted"]["mseg_adjust"][
            "contributing mseg keys and values"]
        multi_keys = self.find_multi_anchor_join_keys(m, mseg_key, ctb_dict)
        if multi_keys is not None:
            adj_stk_trk = {
                tot_comp: {
                    all_meas: {
                        yr: sum(ctb_dict[k]["stock"][tot_comp][all_meas][yr]
                                for k in multi_keys)
                        for yr in self.handyvars.aeo_years}
                    for all_meas in ["all", "measure"]}
                for tot_comp in ["total", "competed"]}
        else:
            try:
                adj_stk_trk = ctb_dict[stk_cost_dat_keys[0]]["stock"]
            except KeyError:
                try:
                    adj_stk_trk = ctb_dict[stk_cost_dat_keys[1]]["stock"]
                except KeyError:
                    # Handle case where expected microsegment stock data to be
                    # linked to the stock turnover calculations for the current
                    # microsegment is not available; key in stock data with the
                    # current microsegment stock info.
                    adj_stk_trk = ctb_dict[mseg_key]["stock"]

        # Set total-baseline and competed-baseline contributing microsegment
        # stock/energy/carbon/cost totals to be updated in the
        # 'compete_adj', 'secondary_adj', and 'htcl_adj' functions
        adj_list_base = [
            adj["cost"]["stock"]["total"]["baseline"],
            adj["cost"]["energy"]["total"]["baseline"],
            adj["cost"]["carbon"]["total"]["baseline"],
            adj["energy"]["total"]["baseline"],
            adj["carbon"]["total"]["baseline"],
            adj["cost"]["stock"]["competed"]["baseline"],
            adj["cost"]["energy"]["competed"]["baseline"],
            adj["cost"]["carbon"]["competed"]["baseline"],
            adj["energy"]["competed"]["baseline"],
            adj["carbon"]["competed"]["baseline"]]
        # Set total-efficient and competed-efficient contributing microsegment
        # stock/energy/carbon/cost totals to be updated in the
        # 'compete_adj', 'secondary_adj', and 'htcl_adj' functions
        adj_list_eff = [
            adj["cost"]["stock"]["total"]["efficient"],
            adj["cost"]["energy"]["total"]["efficient"],
            adj["cost"]["carbon"]["total"]["efficient"],
            adj["energy"]["total"]["efficient"],
            adj["carbon"]["total"]["efficient"],
            adj["cost"]["stock"]["competed"]["efficient"],
            adj["cost"]["energy"]["competed"]["efficient"],
            adj["cost"]["carbon"]["competed"]["efficient"],
            adj["energy"]["competed"]["efficient"],
            adj["carbon"]["competed"]["efficient"]]
        # Set efficient-captured energy data if needed/present
        if eff_capt:
            adj_list_eff.append(adj["energy"]["total"]["efficient-captured"])

        # Add total-baseline and competed-baseline contributing microsegment
        # fugitive emissions totals to the lists above, if applicable

        # Add fugitive emissions from methane if applicable
        if m.fug_e and "methane" in m.fug_e:
            adj_list_base.extend([
                adj["fugitive emissions"]["methane"][
                    "total"]["baseline"],
                adj["fugitive emissions"]["methane"][
                    "competed"]["baseline"]])
            adj_list_eff.extend([
                adj["fugitive emissions"]["methane"][
                    "total"]["efficient"],
                adj["fugitive emissions"]["methane"][
                    "competed"]["efficient"]])
        # Add fugitive emissions from refrigerants if applicable
        if m.fug_e and "refrigerants" in m.fug_e:
            adj_list_base.extend([
                adj["fugitive emissions"]["refrigerants"][
                    "total"]["baseline"],
                adj["fugitive emissions"]["refrigerants"][
                    "competed"]["baseline"]])
            adj_list_eff.extend([
                adj["fugitive emissions"]["refrigerants"][
                    "total"]["efficient"],
                adj["fugitive emissions"]["refrigerants"][
                    "competed"]["efficient"]])

        return mast, adj_out_break, adj, mast_list_base, mast_list_eff, \
            adj_list_eff, adj_list_base, adj_stk_trk

    def compete_adj(
            self, adj_fracs, added_sbmkt_fracs, mast,
            adj_out_break, adj, mast_list_base, mast_list_eff, adj_list_eff,
            adj_list_base, yr, mseg_key, measure, adopt_scheme, min_mkt_entry_yr,
            adj_stk_trk, weighting_yrs_map=None, vs_list_init=None):
        """Scale down measure totals to reflect competition.

        Notes:
            Scale stock/energy/carbon/cost totals associated with the current
            contributing market microsegment by the measure's market share for
            this microsegment; reflect these scaled down contributing
            microsegment totals in the measure's overall
            stock/energy/carbon/cost totals.

        Args:
            adj_fracs (dict): Competed market share(s) for the measure.
            added_sbmkt_fracs: Additional market share from sub-market scaling.
            mast (dict): Initial overall stock/energy/carbon/cost totals to
                adjust based on competed market share(s).
            mast_brk_base (dict): Baseline energy use data for the measure/
                microsegment broken out by climate, building, end use.
            mast_brk_eff (dict): Efficient energy use data for the measure/
                microsegment broken out by climate, building, end use.
            mast_brk_save (dict): Energy savings data for the measure/
                microsegment broken out by climate, building, end use.
            adj (dict): Contributing microsegment data to use in adjusting
                overall stock/energy/carbon/cost following competition.
            mast_list_base (dict): Overall 'baseline' scenario
                stock/energy/carbon/cost totals.
            mast_list_eff (dict): Overall 'efficient' scenario
                stock/energy/carbon/cost totals.
            adj_list_eff (dict): Contributing microsegment 'efficient' scenario
                stock/energy/carbon/cost totals.
            adj_list_base (dict): Contributing microsegment 'baseline' scenario
                stock/energy/carbon/cost totals.
            yr (string): Current year in modeling time horizon.
            mseg_key (string): Key for competed market microsegment.
            measure (object): Measure needing competition adjustments.
            adopt_scheme (string): Assumed consumer adoption scenario.
            min_mkt_entry_yr (int): Minimum market entry year across competing measures
                (pre-computed by the caller to avoid repeated min() calls).
            adj_stk_trk (dict): Stock data used to calculate baseline turnover
                rates and stock-weighted market shares in the given year.
            weighting_yrs_map (dict): Pre-computed mapping of yr -> sorted list of
                weighting years up to and including yr (avoids repeated sorted()
                listcomp inside the hot inner loop).
            vs_list_init (list): Pre-computed list flagging non-empty baseline/efficient
                breakout results; computed once per measure/mseg by the caller to avoid
                redundant full-dict scans on every year iteration.
        """
        # Set market shares for the competed stock in the current year, and
        # for the weighted combination of the competed stock for the current
        # and all previous years. Handle this calculation differently for
        # primary and secondary microsegment types

        # Set primary microsegment competed and total weighted market shares

        # Calculate the competed stock market share weight based on turnover
        # in the given year; also calculate the total cumulative captured
        # stock share for the measure up until the current year

        # Competed stock market share (adjustment for current year only)
        adj_c = adj_fracs[yr] + added_sbmkt_fracs[yr]

        # For non-technical potential cases only, add a flag for measures with market entry years
        # that begin after the minimum market entry year across competing measures. Such measures'
        # efficient performance data require further adjustment to ensure that the relative
        # performance of the captured stock after applying market shares is consistent with that
        # of the captured stock before the market share scaling was applied
        if adopt_scheme != "Technical potential" and int(
                measure.market_entry_year) > min_mkt_entry_yr:
            # Add flag
            delay_entry_adj = True
            # Initialize dicts used to make the required adjustment to the
            # measure's efficient energy, carbon, and energy cost data
            rp_adj, save_c, tot_c = ({v: 0 for v in self.handyvars.delay_adj_vars}
                                     for n in range(3))
            # Initialize tracker of cumulative competed stock (including
            # in years before measure entered market) for use in subsequent
            # measure-captured stock adjustment for measures that enter the
            # market after the minimum market entry year across competing
            # measures; if efficient-captured energy is reported, also
            # initialize trackers of the stock that is measure-captured
            # and competed since measure entered market
            cum_compete_stk = 0
        else:
            delay_entry_adj = False
            rp_adj, save_c, tot_c = (None for n in range(3))

        # Weight the market share adjustment for the stock captured by the
        # measure in the current year against that of the stock captured
        # by the measure in all previous years, yielding a total weighted
        # market share adjustment
        if int(yr) < min_mkt_entry_yr:
            adj_frac_t = adj_fracs[yr] + added_sbmkt_fracs[yr]
        else:
            # Use pre-computed weighting years for this yr
            weighting_yrs = weighting_yrs_map[yr]

            # Loop through the above set of years, successively updating the
            # weighted market share using a simple moving average.
            for ind, wyr in enumerate(weighting_yrs):
                # For non-technical potential cases, calculate the market
                # share weight based on competed stock turnover in the given
                # year, and (if necessary) track the cumulative relative
                # performance of the stock the measure competes for each year.
                # For a technical potential case, market share weight is 1
                # since all stock is competed in each year
                if adopt_scheme != "Technical potential":
                    # Stock turnover rate is ratio of competed to total stock
                    # in given weighting year; handle zero total stock
                    if adj_stk_trk["total"]["all"][wyr] != 0:
                        wt_comp_wyr = (adj_stk_trk["competed"]["all"][wyr] /
                                       adj_stk_trk["total"]["all"][wyr])
                    else:
                        wt_comp_wyr = 0
                    # For measures with delayed market entry, add current year
                    # competed stock value to tracker of cumulative competed
                    # stock (including in years before measure entered market)
                    # and, if efficient-captured energy is reported and measure
                    # has entered market, add current year measure-captured
                    # and competed stock values to trackers of those
                    # variables since measure entered market
                    if delay_entry_adj:
                        cum_compete_stk += adj_stk_trk["competed"]["all"][wyr]
                        # Ensure cumulative competed stock never exceeds
                        # base case total stock projection (competed stock
                        # includes measure-on-measure replacements)
                        if cum_compete_stk > adj_stk_trk["total"]["all"][yr]:
                            cum_compete_stk = adj_stk_trk["total"]["all"][yr]

                    # If needed, update efficient data adjustment for measures
                    # with delayed market entry; adjustment represents the
                    # relative performance of all stock the measure competes
                    # for and captures in the time it is on the market
                    if delay_entry_adj and \
                            adj_stk_trk["total"]["measure"][wyr] > 0:
                        # Calculate the relative performance for each output
                        # metric of interest
                        for v in save_c.keys():
                            # Handle unique energy cost data structure
                            if "cost" in v:
                                # Update numerator in relative performance
                                # calculation (competed-captured savings)
                                save_c[v] += (
                                    adj["cost"]["energy"]["competed"]["baseline"][wyr] -
                                    adj["cost"]["energy"]["competed"]["efficient"][wyr])
                                # Update denominator in relative performance
                                # calculation (baseline competed-captured)
                                tot_c[v] += (
                                    adj["cost"]["energy"]["competed"]["baseline"][wyr])
                            # Energy/carbon metrics
                            else:
                                # Update numerator in relative performance
                                # calculation (competed-captured savings)
                                save_c[v] += (
                                    adj[v]["competed"]["baseline"][wyr] -
                                    adj[v]["competed"]["efficient"][wyr])
                                # Update denominator in relative performance
                                # calculation (baseline competed-captured)
                                tot_c[v] += (
                                    adj[v]["competed"]["baseline"][wyr])

                else:
                    wt_comp_wyr = 1

                # Set the measure's long-run market share for the current
                # weighting year
                mms_lr = adj_fracs[wyr] + added_sbmkt_fracs[wyr]

                # First year in competed time horizon or any year in a
                # technical potential scenario; weighted market share equals
                # market share for the captured stock in this year only (a
                # "long run" market share value assuming 100% stock turnover)
                if ind == 0 or adopt_scheme == "Technical potential":
                    adj_frac_t = mms_lr
                # Subsequent year for a max adoption potential scenario;
                # weighted market share averages market share for captured
                # stock in current year and all previous years
                else:
                    # Weighted market share equals the "long run" market share
                    # for the current year weighted by the fraction of the
                    # total market that is competed, plus any market share
                    # captured in previous years
                    adj_frac_t = (1 - wt_comp_wyr) * adj_frac_t + \
                        wt_comp_wyr * mms_lr
                    # Ensure that total weighted market share is never above 1.
                    if isinstance(adj_frac_t, numpy.ndarray):
                        adj_frac_t[numpy.where(adj_frac_t > 1)] = 1
                    elif adj_frac_t > 1:
                        adj_frac_t = 1

        # Initialize variable-specific baseline and efficient data market share adjustment
        # fractions using the overall adjustment fraction calculated above.
        # Use dict.fromkeys + manual value setting to avoid repeated generator overhead.
        _adj_vars = self.handyvars.adj_vars
        adj_t_b = dict.fromkeys(_adj_vars, adj_frac_t)
        adj_t_e = dict.fromkeys(_adj_vars, adj_frac_t)

        # If necessary, implement adjustment to ensure that measure-captured
        # portion of total stock and relative performance of measure
        # post-market share adjustment is consistent with its measure-captured
        # portion of stock/relative performance pre-market share adjustment
        if delay_entry_adj:
            # Make unique calculation for each output metric of interest
            for var in self.handyvars.adj_vars:
                if var in ["stock", "capital cost"]:
                    # Develop a factor that adjusts measure-captured stock or stock cost
                    # values to account for missed competed stock in years before measure entered;
                    # use 'adj_stk_trk' so linked non-anchor segments (whose own stock is zeroed
                    # onto the anchor segment) still scale stock costs by anchor stock turnover
                    try:
                        b_e_ratio = cum_compete_stk / adj_stk_trk["total"]["measure"][yr]
                    except (ZeroDivisionError, FloatingPointError):
                        b_e_ratio = 1
                    # Adjust measure-captured stock to account for missed competed stock before
                    # measure entered market
                    if var == "stock":
                        adj_t_e[var] = adj_t_b[var] * b_e_ratio
                    # Stock costs in the baseline and measure are both a function of measure-
                    # captured stock to allow direct comparability; therefore, both the efficient
                    # and the baseline case should be subject to measure-captured stock adjustment
                    else:
                        adj_t_b[var], adj_t_e[var] = (
                            x * b_e_ratio for x in [adj_t_b[var], adj_t_e[var]])
                # Cumulative competed relative performance equals cumulatively competed-captured
                # savings for the metric divided by cumulatively competed-captured baseline; handle
                # zero denominator
                else:
                    if isinstance(tot_c[var], numpy.ndarray):
                        # Handle array data element-wise (zero denominators yield no adjustment)
                        _nz = tot_c[var] != 0
                        rp_adj[var] = numpy.where(
                            _nz, 1 - (save_c[var] / numpy.where(_nz, tot_c[var], 1)), 1)
                    elif tot_c[var] != 0:
                        rp_adj[var] = 1 - (save_c[var] / tot_c[var])
                    else:
                        rp_adj[var] = 1

                    # Since the relative performance adjustment is calculated
                    # relative to baseline data, develop a ratio that first
                    # translates efficient to baseline values, before the
                    # relative performance factor is applied

                    # Pull baseline and efficient totals; handle energy cost structure separately
                    if var == "energy cost":
                        _base_val = adj["cost"]["energy"]["total"]["baseline"][yr]
                        _eff_val = adj["cost"]["energy"]["total"]["efficient"][yr]
                    else:
                        _base_val = adj[var]["total"]["baseline"][yr]
                        _eff_val = adj[var]["total"]["efficient"][yr]

                    # Check whether baseline is zero while efficient is non-zero (e.g., added
                    # cooling in homes without existing baseline cooling). In such cases, pre-
                    # competition efficient totals already reflect only post-entry measure-
                    # captured units (with no unswitched pre-entry baseline stock), so adjust
                    # using the linked measure-captured stock ratio rather than base/eff (= 0)
                    _base_zero = (all(_base_val == 0) if isinstance(_base_val, numpy.ndarray)
                                  else _base_val == 0)
                    _eff_nonzero = (any(_eff_val != 0) if isinstance(_eff_val, numpy.ndarray)
                                    else _eff_val != 0)
                    try:
                        if _base_zero and _eff_nonzero:
                            b_e_ratio = cum_compete_stk / adj_stk_trk["total"]["measure"][yr]
                        else:
                            b_e_ratio = _base_val / _eff_val
                    except (ZeroDivisionError, FloatingPointError):
                        b_e_ratio = 1

                    # Ensure that calculated ratio is a finite number
                    if (isinstance(b_e_ratio, numpy.ndarray) and not all(
                        numpy.isfinite(b_e_ratio))) or (
                        not isinstance(b_e_ratio, numpy.ndarray) and not
                            numpy.isfinite(b_e_ratio)):
                        b_e_ratio = 1

                    # Further scale efficient market share adjustment fraction
                    # on the basis of the factors calculated above
                    adj_t_e[var] = adj_t_b[var] * b_e_ratio * rp_adj[var]

        # For measures with delayed market entry, the efficient-case adjustment above rescales
        # the efficient energy/carbon/cost totals to the performance of the measure-captured
        # stock only (no un-captured stock is left in the adjusted totals). Terms that were built
        # before this rescaling while still including un-captured stock (the efficient-captured
        # energy total and, for fuel switching, the fuel splits) must be rescaled consistently
        adj_t_cap = None
        if delay_entry_adj:
            # Efficient-captured energy after the adjustment equals total efficient energy, so
            # scale pre-competition efficient-captured energy accordingly
            _tot_e = adj["energy"]["total"]["efficient"][yr]
            _capt_e = adj["energy"]["total"]["efficient-captured"][yr] if isinstance(
                adj["energy"]["total"].get("efficient-captured"), dict) else 0
            if isinstance(_capt_e, numpy.ndarray):
                _nz_capt = _capt_e != 0
                if numpy.any(_nz_capt):
                    adj_t_cap = dict(adj_t_e)
                    adj_t_cap["energy"] = numpy.where(
                        _nz_capt,
                        adj_t_e["energy"] * _tot_e / numpy.where(_nz_capt, _capt_e, 1),
                        adj_t_e["energy"])
            elif _capt_e != 0:
                adj_t_cap = dict(adj_t_e)
                adj_t_cap["energy"] = adj_t_e["energy"] * _tot_e / _capt_e

            # Fuel switching measures reporting fuel splits: replace the pre-competition split of
            # efficient results that remains with the baseline fuel (which includes un-captured
            # stock) with the split that applies to captured stock (e.g., dual fuel backup only)
            if adj_out_break["switched fuel"]["energy"]["efficient"] is not None:
                fs_eff_splt_de = measure.eff_fs_splt[adopt_scheme][mseg_key]
                for var in ["energy", "energy cost", "carbon"]:
                    rem_base, rem_switch, tot_eff = (fs_eff_splt_de[var][i][yr] for i in range(3))
                    # Efficient total less un-captured baseline-fuel total = captured total
                    capt_eff = tot_eff - rem_base
                    if isinstance(capt_eff, numpy.ndarray):
                        _nz_ce = capt_eff != 0
                        s_capt = numpy.where(
                            _nz_ce, rem_switch / numpy.where(_nz_ce, capt_eff, 1), 0)
                    else:
                        s_capt = rem_switch / capt_eff if capt_eff != 0 else 0
                    s_pre = adj_out_break["fuel splits"]["efficient"][var][yr]
                    a_e = adj_t_e[var]
                    # After competition, baseline-fuel efficient results must equal
                    # s_capt * a_e * (pre-competition efficient total), whereas the scaling
                    # formulas below remove (1 - a_e) * split * total from the pre-competition
                    # baseline-fuel results (s_pre * total); solve for the equivalent split
                    if isinstance(a_e, numpy.ndarray):
                        _den = 1 - a_e
                        _safe = numpy.where(_den != 0, _den, 1)
                        adj_out_break["fuel splits"]["efficient"][var][yr] = numpy.where(
                            _den != 0, (s_pre - s_capt * a_e) / _safe, s_pre)
                    elif a_e != 1:
                        adj_out_break["fuel splits"]["efficient"][var][yr] = (
                            (s_pre - s_capt * a_e) / (1 - a_e))

        # For a primary microsegment with secondary effects, record market
        # share information that will subsequently be used to adjust associated
        # secondary microsegments and associated energy/carbon/cost totals
        if len(measure.markets[adopt_scheme]["competed"]["mseg_adjust"][
                "secondary mseg adjustments"]["market share"][
                "original energy (total captured)"].keys()) > 0:
            # Determine the climate zone, building type, and structure
            # type for the current contributing primary microsegment from the
            # microsegment key chain information and use as the key for linking
            # the primary and its associated secondary microsegment
            cz_bldg_struct = _literal_eval_cached(mseg_key)
            secnd_mseg_adjkey = str((
                cz_bldg_struct[1], cz_bldg_struct[2], cz_bldg_struct[-1]))

            if secnd_mseg_adjkey in measure.markets[adopt_scheme][
                "competed"]["mseg_adjust"][
                "secondary mseg adjustments"]["market share"][
                    "original energy (total captured)"].keys():
                # Record original and adjusted primary stock numbers as part of
                # the measure's 'mseg_adjust' attribute
                secnd_adj_mktshr = measure.markets[adopt_scheme][
                    "competed"]["mseg_adjust"]["secondary mseg adjustments"][
                    "market share"]
                # Total captured energy
                secnd_adj_mktshr["original energy (total captured)"][
                    secnd_mseg_adjkey][yr] += \
                    adj["energy"]["total"]["efficient"][yr]
                # Competed and captured energy
                secnd_adj_mktshr["original energy (competed and captured)"][
                    secnd_mseg_adjkey][yr] += \
                    adj["energy"]["competed"]["efficient"][yr]
                # Adjusted total captured energy
                secnd_adj_mktshr["adjusted energy (total captured)"][
                    secnd_mseg_adjkey][yr] += (
                        adj["energy"]["total"]["efficient"][yr] *
                        adj_t_e["stock"])
                # Adjusted competed and captured energy
                secnd_adj_mktshr["adjusted energy (competed and captured)"][
                    secnd_mseg_adjkey][yr] += (
                        adj["energy"]["competed"]["efficient"][yr] * adj_c)

        # Pre-compute filtered vs_list once per compete_adj call (avoids
        # repeated .copy() + list-comprehension filter on every mast_vars
        # iteration).
        _vs_filtered = [x for x in vs_list_init if x]
        _has_efficient = "efficient" in vs_list_init
        _energy_brk_keys = adj_out_break["base fuel"]["energy"].keys()
        _has_eff_captured = _has_efficient and "efficient-captured" in _energy_brk_keys
        _vs_filtered_energy = (_vs_filtered + ["efficient-captured"]) if _has_eff_captured \
            else _vs_filtered

        # Adjust baseline stock/energy/cost/carbon, efficient
        # stock/energy/cost/carbon, and energy/cost/carbon savings totals
        # grouped by climate zone, building type, end use, and (if applicable)
        # fuel type by the appropriate fraction; adjust based on segment of
        # current microsegment that was removed from competition
        for var in self.handyvars.mast_vars:
            # Select the right vs_list for this variable: energy gets the
            # efficient-captured extension, all others use the base filtered list.
            if var == "energy":
                _cur_vs = _vs_filtered_energy
            else:
                _cur_vs = _vs_filtered
            for var_sub in _cur_vs:
                # Adjustment fraction unique to baseline/efficient results
                if var_sub == "baseline":
                    adj_t = adj_t_b
                elif var_sub == "efficient-captured" and adj_t_cap is not None:
                    adj_t = adj_t_cap
                else:
                    adj_t = adj_t_e

                # Handle extra key on the adjusted mseg data for cost vars ("energy" or "stock")
                if var == "cost":
                    # Loop through all potential cost keys in the breakout data
                    for cost_brk_key in self.handyvars.cost_brk_vars:
                        cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                            "stock" if "capital" in cost_brk_key else None))
                        adj_out_break["base fuel"][cost_brk_key][var_sub][yr] = \
                            adj_out_break["base fuel"][cost_brk_key][var_sub][yr] - (
                            adj[var][cost_mast_key]["total"][var_sub][yr]) * (
                            1 - adj_t[cost_brk_key]) * adj_out_break["fuel splits"][var_sub][
                                cost_brk_key][yr]

                else:
                    # Keys for pulling baseline and efficient-case data
                    # are different for the stock variable
                    if var == "stock":
                        if var_sub == "baseline":
                            adj_key = "all"
                        else:
                            adj_key = "measure"
                    else:
                        adj_key = var_sub
                    # Handle case where no base fuel data is reported, which is conceivable
                    # for fuel switching (go to next variable in loop)
                    try:
                        # Efficient-captured energy all with switched to fuel
                        if var_sub == "efficient-captured":
                            fs_splt = adj_out_break["captured fuel splits"]["efficient"]
                        # Efficient energy may be split across base/switched to fuel
                        else:
                            fs_splt = adj_out_break["fuel splits"][var_sub]
                        # Ensure baseline result is not already zero before adjusting; if zero, no
                        # further adjustment required
                        _cur_val = adj_out_break["base fuel"][var][var_sub][yr]
                        if isinstance(_cur_val, numpy.ndarray):
                            if not all(_cur_val != 0):
                                continue
                        elif _cur_val == 0:
                            continue
                        adj_out_break["base fuel"][var][var_sub][yr] = \
                            _cur_val - (
                            adj[var]["total"][adj_key][yr]) * (
                                1 - adj_t[var]) * fs_splt[var][yr]
                    except KeyError:
                        continue

            # Ensure that savings data are present/non-zero/non-None before adjusting; anchor on
            # energy var
            non_zero_savings = (adj_out_break["base fuel"]["energy"]["savings"] is not None and
                                len(adj_out_break["base fuel"]["energy"]["savings"].keys()) != 0)
            if var != "stock" and non_zero_savings:
                # Update savings results for energy/cost/carbon
                # Handle extra key on the adjusted mseg data for cost vars ("energy" or "stock")
                if "cost" in var:
                    # Loop through all potential cost keys in the breakout data
                    for cost_brk_key in self.handyvars.cost_brk_vars:
                        cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                            "stock" if "capital" in cost_brk_key else None))
                        adj_out_break["base fuel"][cost_brk_key]["savings"][yr] = \
                            adj_out_break["base fuel"][cost_brk_key]["savings"][yr] - ((
                                adj[var][cost_mast_key]["total"]["baseline"][yr] * (
                                    1 - adj_t_b[cost_brk_key]) -
                                adj[var][cost_mast_key]["total"]["efficient"][yr] * (
                                    1 - adj_t_e[cost_brk_key]) * adj_out_break[
                                    "fuel splits"]["efficient"][cost_brk_key][yr]))
                else:
                    adj_out_break["base fuel"][var]["savings"][yr] = \
                        adj_out_break["base fuel"][var]["savings"][yr] - ((
                            adj[var]["total"]["baseline"][yr] * (
                                1 - adj_t_b[var]) -
                            adj[var]["total"]["efficient"][yr] * (
                                1 - adj_t_e[var]) * adj_out_break[
                                "fuel splits"]["efficient"][var][yr]))

            # If the measure involves fuel switching and the user has broken
            # out results by fuel type, make adjustments to the efficient, and
            # savings results for the switched to fuel

            # Ensure non-zero switched fuel results; anchor on energy var
            non_zero_switch = (adj_out_break["switched fuel"]["energy"]["efficient"] is not None)
            if non_zero_switch:
                # Handle extra key on the adjusted microsegment data for
                # the cost variables ("energy" or "stock")
                if var == "cost":
                    # Loop through all potential cost keys in the breakout data
                    for cost_brk_key in self.handyvars.cost_brk_vars:
                        cost_mast_key = ("energy" if "energy" in cost_brk_key else (
                            "stock" if "capital" in cost_brk_key else None))
                        # Update efficient result
                        adj_out_break["switched fuel"][cost_brk_key]["efficient"][yr] = \
                            adj_out_break["switched fuel"][cost_brk_key]["efficient"][yr] - (
                            adj[var][cost_mast_key]["total"]["efficient"][yr]) * (
                            1 - adj_t_e[cost_brk_key]) * (1 - adj_out_break[
                                "fuel splits"]["efficient"][cost_brk_key][yr])
                        # Update savings result; note that savings
                        # for a switched to fuel will be negative and
                        # thus the adjustment to microsegment data
                        # post-competition should be added to the
                        # original savings breakout results
                        adj_out_break["switched fuel"][cost_brk_key]["savings"][yr] = \
                            adj_out_break["switched fuel"][cost_brk_key]["savings"][yr] + (
                            adj[var][cost_mast_key]["total"]["efficient"][yr]) * (
                            1 - adj_t_e[cost_brk_key]) * (1 - adj_out_break[
                                "fuel splits"]["efficient"][cost_brk_key][yr])
                else:
                    # Keys for pulling efficient-case data are different for
                    # the stock variable; no measure-captured stock remains
                    # with base fuel under fuel switching
                    if var == "stock":
                        # Update efficient result
                        adj_out_break["switched fuel"][var]["efficient"][yr] = \
                            adj_out_break["switched fuel"][var]["efficient"][yr] - (
                            adj[var]["total"]["measure"][yr]) * (1 - adj_t_e[var])
                    else:
                        # Update efficient result
                        # Energy data may include efficient-captured tracking
                        if var == "energy" and "efficient-captured" in \
                                adj_out_break["switched fuel"]["energy"].keys():
                            vs_list = ["efficient", "efficient-captured"]
                        else:
                            vs_list = ["efficient"]
                        # Loop through efficient and (if applicable) efficient-
                        # captured data and update
                        for var_sub in vs_list:
                            if var_sub == "efficient":
                                # Efficient competition adjustment fraction
                                adj_t = adj_t_e[var]
                                # fuel splits
                                fs_splt = adj_out_break["fuel splits"]
                            elif var_sub == "efficient-captured":
                                # Efficient-captured comp. adj. fraction
                                adj_t = (adj_t_cap if adj_t_cap is not None else adj_t_e)["energy"]
                                # fuel splits
                                fs_splt = adj_out_break["captured fuel splits"]
                            adj_out_break["switched fuel"][var][var_sub][yr] = adj_out_break[
                                "switched fuel"][var][var_sub][yr] - (adj[var]["total"][var_sub][
                                    yr]) * (1 - adj_t) * (1 - fs_splt["efficient"][var][yr])
                        # Update savings result
                        adj_out_break["switched fuel"][var]["savings"][yr] = \
                            adj_out_break["switched fuel"][var]["savings"][yr] + (
                            adj[var]["total"]["efficient"][yr]) * (
                            1 - adj_t) * (1 - fs_splt["efficient"][var][yr])

        # Adjust the total and competed baseline stock captured, both overall
        # and for the current contributing microsegment

        # Overall total baseline stock
        mast["stock"]["total"]["all"][yr] = \
            mast["stock"]["total"]["all"][yr] - \
            (adj["stock"]["total"]["all"][yr] * (1 - adj_t_b["stock"]))
        # Competed total baseline stock
        mast["stock"]["competed"]["all"][yr] = \
            mast["stock"]["competed"]["all"][yr] - \
            (adj["stock"]["competed"]["all"][yr] * (1 - adj_c))
        # Current contributing mseg total baseline stock
        adj["stock"]["total"]["all"][yr] = \
            adj["stock"]["total"]["all"][yr] * adj_t_b["stock"]
        # Current contributing mseg competed baseline stock
        adj["stock"]["competed"]["all"][yr] = \
            adj["stock"]["competed"]["all"][yr] * adj_c

        # Adjust the total and competed stock captured by the measure and
        # associated measure and base-case cost totals for that captured
        # stock by the appropriate measure market share, both overall and
        # for the current contributing microsegment.

        # Overall total measure stock
        mast["stock"]["total"]["measure"][yr] = \
            mast["stock"]["total"]["measure"][yr] - \
            adj["stock"]["total"]["measure"][yr] * (1 - adj_t_e["stock"])
        # Overall total baseline stock cost
        mast["cost"]["stock"]["total"]["baseline"][yr] = \
            mast["cost"]["stock"]["total"]["baseline"][yr] - \
            adj["cost"]["stock"]["total"]["baseline"][yr] * (
                1 - adj_t_b["capital cost"])
        # Overall total measure stock cost
        mast["cost"]["stock"]["total"]["efficient"][yr] = \
            mast["cost"]["stock"]["total"]["efficient"][yr] - \
            adj["cost"]["stock"]["total"]["efficient"][yr] * (
                1 - adj_t_e["capital cost"])
        # Overall competed measure stock
        mast["stock"]["competed"]["measure"][yr] = \
            mast["stock"]["competed"]["measure"][yr] - \
            adj["stock"]["competed"]["measure"][yr] * (1 - adj_c)
        # Overall competed baseline stock cost
        mast["cost"]["stock"]["competed"]["baseline"][yr] = \
            mast["cost"]["stock"]["competed"]["baseline"][yr] - \
            adj["cost"]["stock"]["competed"]["baseline"][yr] * (1 - adj_c)
        # Overall competed measure stock cost
        mast["cost"]["stock"]["competed"]["efficient"][yr] = \
            mast["cost"]["stock"]["competed"]["efficient"][yr] - \
            adj["cost"]["stock"]["competed"]["efficient"][yr] * (
                1 - adj_c)
        # Current contributing mseg total measure stock
        adj["stock"]["total"]["measure"][yr] = \
            adj["stock"]["total"]["measure"][yr] * adj_t_e["stock"]
        # Current contributing mseg total baseline stock cost
        adj["cost"]["stock"]["total"]["baseline"][yr] = \
            adj["cost"]["stock"]["total"]["baseline"][yr] * \
            adj_t_b["capital cost"]
        # Current contributing mseg total measure stock cost
        adj["cost"]["stock"]["total"]["efficient"][yr] = \
            adj["cost"]["stock"]["total"]["efficient"][yr] * \
            adj_t_e["capital cost"]
        # Current contributing mseg competed measure stock
        adj["stock"]["competed"]["measure"][yr] = \
            adj["stock"]["competed"]["measure"][yr] * adj_c
        # Current contributing mseg competed baseline stock cost
        adj["cost"]["stock"]["competed"]["baseline"][yr] = \
            adj["cost"]["stock"]["competed"]["baseline"][yr] * adj_c
        # Current contributing mseg competed measure stock cost
        adj["cost"]["stock"]["competed"]["efficient"][yr] = \
            adj["cost"]["stock"]["competed"]["efficient"][yr] * adj_c

        # Adjust total and competed baseline and efficient energy, carbon,
        # and cost data by measure market share.
        # Loop unrolled (was `for x in ["baseline", "efficient"]`) to eliminate
        # the per-iteration branch and temporary list, saving ~2.1M branches.

        # --- baseline ---
        _ec_adj_b = adj_t_b["energy cost"]
        _ec_1m_b = 1 - _ec_adj_b
        _e_adj_b = adj_t_b["energy"]
        _c_adj_b = adj_t_b["carbon"]
        _ac1 = 1 - adj_c
        mast["cost"]["energy"]["total"]["baseline"][yr] = (
            mast_list_base[1][yr] - adj_list_base[1][yr] * _ec_1m_b)
        mast["cost"]["carbon"]["total"]["baseline"][yr] = (
            mast_list_base[2][yr] - adj_list_base[2][yr] * _ec_1m_b)
        adj["cost"]["energy"]["total"]["baseline"][yr] = adj_list_base[1][yr] * _ec_adj_b
        adj["cost"]["carbon"]["total"]["baseline"][yr] = adj_list_base[2][yr] * _ec_adj_b
        mast["energy"]["total"]["baseline"][yr] = (
            mast_list_base[3][yr] - adj_list_base[3][yr] * (1 - _e_adj_b))
        mast["carbon"]["total"]["baseline"][yr] = (
            mast_list_base[4][yr] - adj_list_base[4][yr] * (1 - _c_adj_b))
        adj["energy"]["total"]["baseline"][yr] = adj_list_base[3][yr] * _e_adj_b
        adj["carbon"]["total"]["baseline"][yr] = adj_list_base[4][yr] * _c_adj_b
        if measure.fug_e:
            if "methane" in measure.fug_e:
                mast["fugitive emissions"]["methane"]["total"]["baseline"][yr] = \
                    mast_list_base[-4][yr] - (adj_list_base[-4][yr] * (1 - _e_adj_b))
                adj["fugitive emissions"]["methane"]["total"]["baseline"][yr] = \
                    adj_list_base[-4][yr] * _e_adj_b
                mast["fugitive emissions"]["methane"]["competed"]["baseline"][yr] = \
                    mast_list_base[-3][yr] - (adj_list_base[-3][yr] * _ac1)
                adj["fugitive emissions"]["methane"]["competed"]["baseline"][yr] = \
                    adj_list_base[-3][yr] * adj_c
            if "refrigerants" in measure.fug_e:
                mast["fugitive emissions"]["refrigerants"]["total"]["baseline"][yr] = \
                    mast_list_base[-2][yr] - (adj_list_base[-2][yr] * (1 - adj_t_b["stock"]))
                adj["fugitive emissions"]["refrigerants"]["total"]["baseline"][yr] = \
                    adj_list_base[-2][yr] * adj_t_b["stock"]
                mast["fugitive emissions"]["refrigerants"]["competed"]["baseline"][yr] = \
                    mast_list_base[-1][yr] - (adj_list_base[-1][yr] * _ac1)
                adj["fugitive emissions"]["refrigerants"]["competed"]["baseline"][yr] = \
                    adj_list_base[-1][yr] * adj_c
        mast["cost"]["energy"]["competed"]["baseline"][yr] = (
            mast_list_base[6][yr] - adj_list_base[6][yr] * _ac1)
        mast["cost"]["carbon"]["competed"]["baseline"][yr] = (
            mast_list_base[7][yr] - adj_list_base[7][yr] * _ac1)
        mast["energy"]["competed"]["baseline"][yr] = (
            mast_list_base[8][yr] - adj_list_base[8][yr] * _ac1)
        mast["carbon"]["competed"]["baseline"][yr] = (
            mast_list_base[9][yr] - adj_list_base[9][yr] * _ac1)
        adj["cost"]["energy"]["competed"]["baseline"][yr] = adj_list_base[6][yr] * adj_c
        adj["cost"]["carbon"]["competed"]["baseline"][yr] = adj_list_base[7][yr] * adj_c
        adj["energy"]["competed"]["baseline"][yr] = adj_list_base[8][yr] * adj_c
        adj["carbon"]["competed"]["baseline"][yr] = adj_list_base[9][yr] * adj_c

        # --- efficient ---
        _ec_adj_e = adj_t_e["energy cost"]
        _ec_1m_e = 1 - _ec_adj_e
        _e_adj_e = adj_t_e["energy"]
        _c_adj_e = adj_t_e["carbon"]
        mast["cost"]["energy"]["total"]["efficient"][yr] = (
            mast_list_eff[1][yr] - adj_list_eff[1][yr] * _ec_1m_e)
        mast["cost"]["carbon"]["total"]["efficient"][yr] = (
            mast_list_eff[2][yr] - adj_list_eff[2][yr] * _ec_1m_e)
        adj["cost"]["energy"]["total"]["efficient"][yr] = adj_list_eff[1][yr] * _ec_adj_e
        adj["cost"]["carbon"]["total"]["efficient"][yr] = adj_list_eff[2][yr] * _ec_adj_e
        mast["energy"]["total"]["efficient"][yr] = (
            mast_list_eff[3][yr] - adj_list_eff[3][yr] * (1 - _e_adj_e))
        mast["carbon"]["total"]["efficient"][yr] = (
            mast_list_eff[4][yr] - adj_list_eff[4][yr] * (1 - _c_adj_e))
        adj["energy"]["total"]["efficient"][yr] = adj_list_eff[3][yr] * _e_adj_e
        adj["carbon"]["total"]["efficient"][yr] = adj_list_eff[4][yr] * _c_adj_e
        # Adjust efficient-captured energy if these data are present
        try:
            _capt_adj_e = _e_adj_e if adj_t_cap is None else adj_t_cap["energy"]
            mast["energy"]["total"]["efficient-captured"][yr] = \
                mast_list_eff[10][yr] - (adj_list_eff[10][yr] * (1 - _capt_adj_e))
            adj["energy"]["total"]["efficient-captured"][yr] = \
                adj_list_eff[10][yr] * _capt_adj_e
        except (KeyError, IndexError):
            pass
        if measure.fug_e:
            if "methane" in measure.fug_e:
                mast["fugitive emissions"]["methane"]["total"]["efficient"][yr] = \
                    mast_list_eff[-4][yr] - (adj_list_eff[-4][yr] * (1 - _e_adj_e))
                adj["fugitive emissions"]["methane"]["total"]["efficient"][yr] = \
                    adj_list_eff[-4][yr] * _e_adj_e
                mast["fugitive emissions"]["methane"]["competed"]["efficient"][yr] = \
                    mast_list_eff[-3][yr] - (adj_list_eff[-3][yr] * _ac1)
                adj["fugitive emissions"]["methane"]["competed"]["efficient"][yr] = \
                    adj_list_eff[-3][yr] * adj_c
            if "refrigerants" in measure.fug_e:
                mast["fugitive emissions"]["refrigerants"]["total"]["efficient"][yr] = \
                    mast_list_eff[-2][yr] - (adj_list_eff[-2][yr] * (1 - adj_t_b["stock"]))
                adj["fugitive emissions"]["refrigerants"]["total"]["efficient"][yr] = \
                    adj_list_eff[-2][yr] * adj_t_b["stock"]
                mast["fugitive emissions"]["refrigerants"]["competed"]["efficient"][yr] = \
                    mast_list_eff[-1][yr] - (adj_list_eff[-1][yr] * _ac1)
                adj["fugitive emissions"]["refrigerants"]["competed"]["efficient"][yr] = \
                    adj_list_eff[-1][yr] * adj_c
        mast["cost"]["energy"]["competed"]["efficient"][yr] = (
            mast_list_eff[6][yr] - adj_list_eff[6][yr] * _ac1)
        mast["cost"]["carbon"]["competed"]["efficient"][yr] = (
            mast_list_eff[7][yr] - adj_list_eff[7][yr] * _ac1)
        mast["energy"]["competed"]["efficient"][yr] = (
            mast_list_eff[8][yr] - adj_list_eff[8][yr] * _ac1)
        mast["carbon"]["competed"]["efficient"][yr] = (
            mast_list_eff[9][yr] - adj_list_eff[9][yr] * _ac1)
        adj["cost"]["energy"]["competed"]["efficient"][yr] = adj_list_eff[6][yr] * adj_c
        adj["cost"]["carbon"]["competed"]["efficient"][yr] = adj_list_eff[7][yr] * adj_c
        adj["energy"]["competed"]["efficient"][yr] = adj_list_eff[8][yr] * adj_c
        adj["carbon"]["competed"]["efficient"][yr] = adj_list_eff[9][yr] * adj_c

        # If applicable, update fuel/tech conversions shares after competition
        if self.opts.write_elec_conv_fracs and adopt_scheme == "Max adoption potential" and any([
                x in mseg_key for x in self.handyvars.conversion_eus + ["unspecified"]]):
            # Determine whether current measure converts baseline equipment fuel to electricity
            # and/or otherwise changes tech type (e.g., electric resistance to HPs). Note:
            # technically this would register switch away from electric fuel as well, were that
            # specified
            conversion = (measure.fuel_switch_to == "electricity" or (
                measure.tech_switch_to not in [None, "NA", "same", "NGHP"]))
            info = self._conv_mseg_info(list(_literal_eval_cached(mseg_key)))
            if info is not None:
                reg, bldg_type, base_fuel_out, eu, vint = info
                # Update conversion numbers for total and competed stock
                for c_typ in ["total", "competed"]:
                    # If applicable, add to the total converted equipment numbers
                    if conversion:
                        self.handyvars.conversion_fracs[c_typ][reg][bldg_type][base_fuel_out][eu][
                            vint][yr]["converted"] += adj["stock"][c_typ]["measure"][yr]
                    # For competed, add to the total conversion-eligible equipment numbers
                    if c_typ == "competed":
                        self.handyvars.conversion_fracs[c_typ][reg][bldg_type][base_fuel_out][
                            eu][vint][yr]["all"] += adj["stock"][c_typ]["all"][yr]

    def finalize_outputs(
            self, adopt_scheme, trim_out, trim_yrs, report_stk_units, report_stk_costs):
        """Prepare selected measure outputs to write to a summary JSON file.

        Args:
            adopt_scheme (string): Consumer adoption scenario to summarize
                outputs for.
            trim_out (boolean): Flag for trimmed down results file.
            trim_yrs (list): Optional list of years to focus results on.
        """
        # Set up subscript translator for carbon variable strings
        sub = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
        # If user has specified a reduced results file size, check for whether
        # years of focus should be used
        if trim_yrs is not False:
            focus_yrs = [str(x) for x in trim_yrs]
        else:
            focus_yrs = self.handyvars.aeo_years
        # Initialize markets and savings totals across all ECMs

        # Set total # of market variables that could be reported across ECMs
        n_vars_all = 18
        # Initialize summary variable values at zero
        summary_vals_all_ecms = [{
            yr: 0 for yr in focus_yrs} for n in range(n_vars_all)]
        # Initialize fugitive markets and savings totals across all ECMs
        # as None (re-initialized below in case where fugitive emissions are
        # assessed)
        summary_vals_all_ecms_f_e = None

        # Loop through all measures and populate above dict of summary outputs
        for m in self.measures:
            # Set competed measure markets and savings and financial metrics
            mkts = m.markets[adopt_scheme]["competed"]["master_mseg"]
            # Set shorthand for efficient-captured market data if these are
            # available, and if they are not set shorthand to None
            try:
                eff_capt = mkts["energy"]["total"]["efficient-captured"]
                # Recalculate efficient-captured-envelope data based on
                # adjusted efficient captured data, if applicable
                try:
                    # Check if efficient-captured-envelope data are in keys
                    eff_capt_env = mkts["energy"]["total"][
                        "efficient-captured-envelope"]
                    # Reset these data based on the original (pre-competition)
                    # ratio between efficient-captured-envelope and
                    # efficient-captured, applied to adjusted (post-comp.)
                    # efficient-captured data; only applies when envelope data
                    # are present (non-None)
                    if eff_capt_env is not None:
                        pre_comp_mkts = m.markets[adopt_scheme][
                            "uncompeted"]["master_mseg"]["energy"]["total"]
                        eff_capt_env = {
                            yr: (eff_capt[yr] * (
                                 pre_comp_mkts["efficient-captured-envelope"][yr] /
                                 pre_comp_mkts["efficient-captured"][yr])) if
                            pre_comp_mkts["efficient-captured"][yr] != 0
                            else 0 for yr in self.handyvars.aeo_years}
                except KeyError:
                    eff_capt_env = None
            except KeyError:
                eff_capt, eff_capt_env = (None for n in range(2))

            save = m.savings[adopt_scheme]["competed"]
            metrics_finance = m.financial_metrics

            # Add stock costs if reported, otherwise set to NoneTypes
            if report_stk_costs:
                stk_cost_base, stk_cost_eff = [
                    mkts["cost"]["stock"]["total"]["baseline"],
                    mkts["cost"]["stock"]["total"]["efficient"]]
            else:
                stk_cost_base, stk_cost_eff = (None for n in range(2))

            # Group baseline/efficient markets, savings, and financial
            # metrics into list for updates
            summary_vals = [
                mkts["stock"]["total"]["all"],
                mkts["energy"]["total"]["baseline"],
                mkts["carbon"]["total"]["baseline"],
                stk_cost_base,
                mkts["cost"]["energy"]["total"]["baseline"],
                mkts["cost"]["carbon"]["total"]["baseline"],
                mkts["stock"]["total"]["measure"],
                mkts["energy"]["total"]["efficient"],
                eff_capt, eff_capt_env,
                mkts["carbon"]["total"]["efficient"],
                stk_cost_eff,
                mkts["cost"]["energy"]["total"]["efficient"],
                mkts["cost"]["carbon"]["total"]["efficient"],
                save["energy"]["savings"],
                save["energy"]["cost savings"],
                save["carbon"]["savings"],
                save["carbon"]["cost savings"],
                metrics_finance["cce"],
                metrics_finance["cce (w/ carbon cost benefits)"],
                metrics_finance["ccc"],
                metrics_finance["ccc (w/ energy cost benefits)"],
                metrics_finance["irr (w/ energy costs)"],
                metrics_finance["irr (w/ energy and carbon costs)"],
                metrics_finance["payback (w/ energy costs)"],
                metrics_finance["payback (w/ energy and carbon costs)"]]
            # Order the year entries in the above markets, savings,
            # and portfolio metrics outputs
            summary_vals_init = [OrderedDict(
                sorted(x.items())) if isinstance(x, dict) else x
                for x in summary_vals]
            # Apply focus year range, if applicable
            summary_vals = [{
                yr: summary_vals_init[v][yr] if
                isinstance(summary_vals_init[v], dict) else 0
                for yr in focus_yrs}
                for v in range(len(summary_vals))]
            # Add ECM markets and savings totals to totals across all ECMs
            # (mutate in-place to avoid allocating new dicts on each iteration)
            for v in range(n_vars_all):
                sv = summary_vals[v]
                sae = summary_vals_all_ecms[v]
                for yr in focus_yrs:
                    sae[yr] += sv[yr]

            # If fugitive emissions are being assessed for the measure,
            # initialize a summary list for those data
            if m.fug_e:
                # Set baseline and efficient fugitive emissions results
                summary_vals_f_e = [
                    mkts["fugitive emissions"][x]["total"][y] for x in
                        ["methane", "refrigerants"] for y in
                        ["baseline", "efficient"]]
                # Set fugitive emissions savings results
                summary_vals_f_e.extend([
                    save["fugitive emissions"][x]["savings"] for x in
                    ["methane", "refrigerants"]])
                # Order the year entries in the above markets, savings,
                # and portfolio metrics outputs
                summary_vals_init_f_e = [OrderedDict(
                    sorted(x.items())) if x is not None else None
                    for x in summary_vals_f_e]
                # Apply focus year range, if applicable
                for ind, v in enumerate(summary_vals_f_e):
                    # Exclude None values from operation (e.g.,
                    # when methane is assessed without refrigerants,
                    # refrigerant values will be None and vice versa)
                    if v is not None:
                        summary_vals_f_e[ind] = {
                            yr: summary_vals_init_f_e[ind][yr]
                            for yr in focus_yrs}
                # If summary list of fugitive emissions results across all
                # ECMs has not already been re-initialized, do so while adding
                # the fugitive emissions data for the current measure
                if summary_vals_all_ecms_f_e is None:
                    summary_vals_all_ecms_f_e = []
                    for ind, v in enumerate(summary_vals_f_e):
                        # Exclude None values from operation
                        if v is not None:
                            summary_vals_all_ecms_f_e.append({
                                yr: summary_vals_f_e[ind][yr] for
                                yr in focus_yrs})
                        else:
                            summary_vals_all_ecms_f_e.append(v)
                # Otherwise, add fugitive emissions data for the current
                # measure to the previously initialized sum of fugitive
                # emissions data across all ECMs
                else:
                    for ind, v in enumerate(summary_vals_f_e):
                        # Exclude None values from operation
                        if v is not None:
                            summary_vals_all_ecms_f_e[ind] = {
                                yr: (summary_vals_all_ecms_f_e[ind][yr] +
                                     summary_vals_f_e[ind][yr]) for
                                yr in focus_yrs}
            # Find mean and 5th/95th percentile values of each output
            # (note: if output is point value, all three of these values
            # will be the same). Compute all three stats in a single pass
            # to avoid iterating summary_vals three times and calling
            # numpy.percentile twice per scalar value.

            def _stats(z):
                """Return (mean, p5, p95) dicts for a year-keyed dict z."""
                avg, low, high = {}, {}, {}
                for k, v in z.items():
                    if v is None:
                        avg[k] = low[k] = high[k] = None
                    elif isinstance(v, numpy.ndarray):
                        avg[k] = float(numpy.mean(v))
                        low[k] = float(numpy.percentile(v, 5))
                        high[k] = float(numpy.percentile(v, 95))
                    else:
                        # Scalar – mean == p5 == p95
                        avg[k] = low[k] = high[k] = v
                return avg, low, high

            _stats_results = [_stats(z) for z in summary_vals]
            stk_base_avg, energy_base_avg, carb_base_avg, stk_base_cost_avg, \
                energy_cost_base_avg, carb_cost_base_avg, stk_eff_avg, \
                energy_eff_avg, energy_eff_capt_avg, energy_eff_capt_avg_env, \
                carb_eff_avg, stk_eff_cost_avg, energy_cost_eff_avg, carb_cost_eff_avg, \
                energy_save_avg, energy_costsave_avg, carb_save_avg, \
                carb_costsave_avg, cce_avg, cce_c_avg, ccc_avg, ccc_e_avg, \
                irr_e_avg, irr_ec_avg, payback_e_avg, payback_ec_avg = [
                    s[0] for s in _stats_results]
            stk_base_low, energy_base_low, carb_base_low, stk_base_cost_low, \
                energy_cost_base_low, carb_cost_base_low, stk_eff_low, \
                energy_eff_low, energy_eff_capt_low, energy_eff_capt_low_env, \
                carb_eff_low, stk_eff_cost_low, energy_cost_eff_low, carb_cost_eff_low, \
                energy_save_low, energy_costsave_low, carb_save_low, \
                carb_costsave_low, cce_low, cce_c_low, ccc_low, ccc_e_low, \
                irr_e_low, irr_ec_low, payback_e_low, payback_ec_low = [
                    s[1] for s in _stats_results]
            stk_base_high, energy_base_high, carb_base_high, stk_base_cost_high, \
                energy_cost_base_high, carb_cost_base_high, stk_eff_high, \
                energy_eff_high, energy_eff_capt_high, \
                energy_eff_capt_high_env, carb_eff_high, stk_eff_cost_high, \
                energy_cost_eff_high, carb_cost_eff_high, energy_save_high, \
                energy_costsave_high, carb_save_high, \
                carb_costsave_high, cce_high, cce_c_high, \
                ccc_high, ccc_e_high, irr_e_high, irr_ec_high, \
                payback_e_high, payback_ec_high = [
                    s[2] for s in _stats_results]

            # Record updated markets and savings in Engine 'output'
            # attribute; initialize markets/savings breakouts by category as
            # total markets/savings (e.g., not broken out in any way). These
            # initial values will be adjusted by breakout fractions below.
            # If user desires pared down outputs, only report savings values.
            if trim_out is False:
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme], self.output_ecms[m.name][
                        "Markets and Savings (by Category)"][
                        adopt_scheme] = (OrderedDict([
                            ("Baseline Energy Use (MMBtu)", energy_base_avg),
                            ("Efficient Energy Use (MMBtu)", energy_eff_avg),
                            ("Baseline CO2 Emissions (MMTons)".translate(sub),
                                carb_base_avg),
                            ("Efficient CO2 Emissions (MMTons)".translate(sub),
                                carb_eff_avg),
                            ("Baseline Energy Cost (USD)",
                             energy_cost_base_avg),
                            ("Efficient Energy Cost (USD)",
                             energy_cost_eff_avg),
                            ("Baseline CO2 Cost (USD)".translate(sub),
                                carb_cost_base_avg),
                            ("Efficient CO2 Cost (USD)".translate(sub),
                                carb_cost_eff_avg),
                            ("Energy Savings (MMBtu)", energy_save_avg),
                            ("Energy Cost Savings (USD)", energy_costsave_avg),
                            ("Avoided CO2 Emissions (MMTons)".
                                translate(sub), carb_save_avg),
                            ("CO2 Cost Savings (USD)".
                                translate(sub), carb_costsave_avg)]) for
                            n in range(2))

                # Add efficient-captured data to reporting if present
                if eff_capt:
                    self.output_ecms[m.name][
                        "Markets and Savings (Overall)"][adopt_scheme][
                        "Efficient Energy Use, Measure (MMBtu)"], \
                        self.output_ecms[m.name][
                            "Markets and Savings (by Category)"][
                            adopt_scheme][
                            "Efficient Energy Use, Measure (MMBtu)"] = (
                                energy_eff_capt_avg for n in range(2))
                    # Add efficient-captured-envelope data to reporting if
                    # present
                    if eff_capt_env:
                        self.output_ecms[m.name][
                            "Markets and Savings (Overall)"][adopt_scheme][
                            "Efficient Energy Use, Measure-"
                            "Envelope (MMBtu)"], \
                            self.output_ecms[m.name][
                                "Markets and Savings (by Category)"][
                                adopt_scheme][
                                "Efficient Energy Use, Measure-"
                                "Envelope (MMBtu)"] = (
                                    energy_eff_capt_avg_env for n in range(2))

                # Record list of baseline variable names for use in finalizing
                # output breakouts below
                mkt_base_keys = [
                    "Baseline Energy Use (MMBtu)",
                    "Baseline CO2 Emissions (MMTons)".translate(sub),
                    "Baseline Energy Cost (USD)",
                    "Baseline CO2 Cost (USD)".translate(sub)]
                # Record list of efficient variable names for use in finalizing
                # output breakouts below
                mkt_eff_keys = [
                    "Efficient Energy Use (MMBtu)",
                    "Efficient CO2 Emissions (MMTons)".translate(sub),
                    "Efficient Energy Cost (USD)",
                    "Efficient CO2 Cost (USD)".translate(sub)]
                # Add efficient-captured to efficient breakout names if present
                if eff_capt:
                    mkt_eff_keys.append(
                        "Efficient Energy Use, Measure (MMBtu)")
                    # Add efficient-captured-envelope to efficient breakout
                    # names if present
                    if eff_capt_env:
                        mkt_eff_keys.append(
                            "Efficient Energy Use, Measure-Envelope (MMBtu)")
                # Record list of savings variable names for use in finalizing
                # output breakouts below
                save_keys = [
                    "Energy Savings (MMBtu)",
                    "Avoided CO2 Emissions (MMTons)".translate(sub),
                    "Energy Cost Savings (USD)",
                    "CO2 Cost Savings (USD)".translate(sub)]
            else:
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme], self.output_ecms[m.name][
                        "Markets and Savings (by Category)"][
                        adopt_scheme] = (OrderedDict([
                            ("Baseline Energy Use (MMBtu)", energy_base_avg),
                            ("Efficient Energy Use (MMBtu)", energy_eff_avg),
                            ("Baseline Energy Cost (USD)", energy_cost_base_avg),
                            ("Efficient Energy Cost (USD)", energy_cost_eff_avg)])
                        for n in range(2))
                if eff_capt:
                    self.output_ecms[m.name][
                        "Markets and Savings (Overall)"][adopt_scheme][
                        "Efficient Energy Use, Measure (MMBtu)"], \
                        self.output_ecms[m.name][
                            "Markets and Savings (by Category)"][
                            adopt_scheme][
                            "Efficient Energy Use, Measure (MMBtu)"] = (
                                energy_eff_capt_avg for n in range(2))
                    if eff_capt_env:
                        self.output_ecms[m.name][
                            "Markets and Savings (Overall)"][adopt_scheme][
                            "Efficient Energy Use, Measure-"
                            "Envelope (MMBtu)"], \
                            self.output_ecms[m.name][
                                "Markets and Savings (by Category)"][
                                adopt_scheme][
                                "Efficient Energy Use, Measure-"
                                "Envelope (MMBtu)"] = (
                                    energy_eff_capt_avg_env for n in range(2))
                # Record list of baseline variable names for use in finalizing
                # output breakouts below
                mkt_base_keys = [
                    "Baseline Energy Use (MMBtu)",
                    "Baseline Energy Cost (USD)"]
                # Record list of efficient variable names for use in finalizing
                # output breakouts below
                mkt_eff_keys = [
                    "Efficient Energy Use (MMBtu)",
                    "Efficient Energy Cost (USD)".translate(sub)]
                # Add efficient-captured to efficient breakout names if present
                if eff_capt:
                    mkt_eff_keys.append(
                        "Efficient Energy Use, Measure (MMBtu)")
                    # Add efficient-captured-envelope to efficient breakout
                    # names if present
                    if eff_capt_env:
                        mkt_eff_keys.append(
                            "Efficient Energy Use, Measure-Envelope (MMBtu)")
                # Do not report savings variables when reduced set of outputs is desired
                save_keys = []

            # Record updated (post-competed) fugitive emissions results
            # for individual ECM if applicable
            if m.fug_e:
                # Record updated baseline/efficient methane results
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme][
                    "Baseline Fugitive Methane (MMTons CO2e)"], \
                    self.output_ecms[m.name][
                        "Markets and Savings (Overall)"][adopt_scheme][
                    "Efficient Fugitive Methane (MMTons CO2e)"] = \
                    summary_vals_f_e[0:2]
                # Record updated methane savings results
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme][
                    "Fugitive Methane Savings (MMTons CO2e)"] = \
                    summary_vals_f_e[4]
                # Record updated baseline/efficient refrigerant results
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme][
                    "Baseline Fugitive Refrigerants (MMTons CO2e)"], \
                    self.output_ecms[m.name][
                        "Markets and Savings (Overall)"][adopt_scheme][
                    "Efficient Fugitive Refrigerants (MMTons CO2e)"] = \
                    summary_vals_f_e[2:4]
                # Record updated refrigerant savings results
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme][
                    "Fugitive Refrigerants Savings (MMTons CO2e)"] = \
                    summary_vals_f_e[5]

            # Determine stock units, if necessary (for the Scout stock
            # reporting option)
            if report_stk_units:
                # Determine correct units to use for stock reporting
                # Envelope tech.; use units of ft^2 floor
                if "demand" in m.technology_type["primary"]:
                    if any([x in m.bldg_type for x in [
                        "single family home", "multi family home",
                            "mobile home"]]):
                        stk_units = "(# homes served)"
                    else:
                        stk_units = "(ft^2 floor served)"
                # Non-envelope residential tech.; use equipment units
                elif any([x in m.bldg_type for x in [
                    "single family home", "multi family home",
                        "mobile home"]]):
                    stk_units = "(units equipment)"
                # Non-envelope commercial tech.; units vary by end use
                else:
                    # If measure affects heating, units are always in terms
                    # of heating service
                    if "heating" in m.end_use["primary"]:
                        stk_units = "(TBtu heating served)"
                    # If measure affects cooling but does not affect
                    # heating, units are always in terms of cooling service
                    elif "cooling" in m.end_use["primary"]:
                        stk_units = "(TBtu cooling served)"
                    elif "lighting" in m.end_use["primary"]:
                        stk_units = "(giga-lm-years served)"
                    elif "ventilation" in m.end_use["primary"]:
                        stk_units = "(giga-CFM-years served)"
                    elif any([x in m.end_use["primary"] for x in [
                            "water heating", "refrigeration", "cooking"]]):
                        # Find end use name
                        eu = [x for x in [
                            "water heating", "refrigeration", "cooking"]
                            if x in m.end_use["primary"]][0]
                        stk_units = "(TBtu " + eu + " served)"
                    # Computers and other equipment in units of ft^2 floor
                    else:
                        stk_units = "(ft^2 floor served)"
                # Finalize baseline and measure stock keys/units
                base_stk_key, meas_stk_key = [(x + stk_units) for x in [
                    "Baseline Stock ", "Measure Stock "]]
                # Add baseline and measure stock data to markets and
                # savings dicts initialized above
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme][base_stk_key], self.output_ecms[m.name][
                        "Markets and Savings (by Category)"][adopt_scheme][
                        base_stk_key] = (stk_base_avg for n in range(2))
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme][meas_stk_key], self.output_ecms[m.name][
                        "Markets and Savings (by Category)"][adopt_scheme][
                        meas_stk_key] = (stk_eff_avg for n in range(2))
                # Add baseline/efficient keys for stock reporting
                mkt_base_keys.append(base_stk_key)
                mkt_eff_keys.append(meas_stk_key)
            else:
                stk_units = None

            # Determine stock cost names for reporting, if necessary
            if report_stk_costs:
                # Finalize baseline and measure stock keys/units
                base_stk_cost_key, meas_stk_cost_key = [
                    "Capital Investment, Baseline Unit Cost (USD)",
                    "Capital Investment, Measure Unit Cost (USD)"]
                # Add baseline and measure stock data to markets and
                # savings dicts initialized above
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme][base_stk_cost_key], self.output_ecms[m.name][
                        "Markets and Savings (by Category)"][adopt_scheme][
                        base_stk_cost_key] = (stk_base_cost_avg for n in range(2))
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme][meas_stk_cost_key], self.output_ecms[m.name][
                        "Markets and Savings (by Category)"][adopt_scheme][
                        meas_stk_cost_key] = (stk_eff_cost_avg for n in range(2))
                mkt_base_keys.append(base_stk_cost_key)
                mkt_eff_keys.append(meas_stk_cost_key)

            # If competition adjustment fractions must be reported, find/store
            # those data
            if self.opts.report_cfs is True:
                # Loop through and pull energy/energy cost/carbon factors
                for k in [x for x in self.handyvars.mast_vars if x != "stock"]:
                    for mt in ["baseline", "efficient", "savings"]:
                        dat_c, dat_uc = [
                            m.markets[adopt_scheme][scn][
                                "mseg_out_break"][k][mt] for scn in [
                                "competed", "uncompeted"]]
                        # Loop through all regions, building types, and
                        # end uses in the output breakout data to calculate
                        # the competition factors
                        for reg in self.handyvars.out_break_czones:
                            # Initialize competed/uncompeted data dicts
                            tot_uc, tot_c = ({yr: 0 for yr in focus_yrs} for
                                             n in range(2))
                            for b in self.handyvars.out_break_bldgtypes:
                                for eu in self.handyvars.out_break_enduses:
                                    # Ensure that data exist for the
                                    # current combination of region,
                                    # building type and end use
                                    try:
                                        dat_c_ms, dat_uc_ms = [
                                            dat_c[reg][b][eu],
                                            dat_uc[reg][b][eu]]
                                    except KeyError:
                                        continue
                                    # Loop through focus years and pull
                                    # data to add to post-competition
                                    # totals; handle case where data are
                                    # split by fuel type
                                    try:
                                        # Competed totals
                                        tot_c = {
                                            yr: tot_c[yr] + dat_c_ms[yr]
                                            for yr in focus_yrs}
                                        # Uncompeted totals
                                        tot_uc = {
                                            yr: tot_uc[yr] + dat_uc_ms[yr]
                                            for yr in focus_yrs}
                                    except KeyError:
                                        try:
                                            dat_c_ms_add, dat_uc_ms_add = [{
                                                yr: sum([
                                                    d[x][yr] if yr in
                                                    d[x].keys() else 0 for
                                                    x in self.handyvars.
                                                    out_break_fuels.keys()])
                                                for yr in focus_yrs} for d in [
                                                    dat_c_ms, dat_uc_ms]]
                                            # Competed totals
                                            tot_c = {
                                                yr: tot_c[yr] +
                                                dat_c_ms_add[yr]
                                                for yr in focus_yrs}
                                            # Uncompeted totals
                                            tot_uc = {yr: tot_uc[yr] +
                                                      dat_uc_ms_add[yr]
                                                      for yr in focus_yrs}
                                        except KeyError:
                                            continue
                            # Finalize energy/carbon/cost scaling fraction
                            # for meas/metric/case/region
                            self.output_ecms_cfs[m.name][k][mt][reg] = {
                                yr: (tot_c[yr] / tot_uc[yr]) if
                                tot_uc[yr] != 0 else 0 for yr in focus_yrs}
                            # Check for and if possible handle energy/carbon/
                            # cost competition fractions that are not between
                            # 0 and 1
                            yrs_v_adj = [
                                yr for yr in self.output_ecms_cfs[
                                    m.name][k][mt][reg].keys()
                                if (self.output_ecms_cfs[
                                    m.name][k][mt][reg][yr] > 1 or
                                    self.output_ecms_cfs[
                                        m.name][k][mt][reg][yr] < 0)]
                            for yva in yrs_v_adj:
                                # Screen for small savings
                                if (tot_c[yva] > -1 and tot_c[yva] < 1):
                                    self.output_ecms_cfs[
                                        m.name][k][mt][reg][yva] = 0

                # Finalize stock scaling fraction for measure
                stk_c, stk_uc = [
                    m.markets[adopt_scheme][scn]["master_mseg"]["stock"][
                        "total"]["measure"] for scn in [
                        "competed", "uncompeted"]]
                self.output_ecms_cfs[m.name]["stock"] = {
                    yr: (stk_c[yr] / stk_uc[yr]) if stk_uc[yr] != 0 else 1
                    for yr in focus_yrs}
                # Check for and if possible handle stock competition fractions
                # that are not between 0 and 1
                yrs_v_adj = [
                    yr for yr in self.output_ecms_cfs[m.name]["stock"].keys()
                    if (self.output_ecms_cfs[m.name]["stock"][yr] > 1 or
                        self.output_ecms_cfs[m.name]["stock"][yr] < 0)]
                for yva in yrs_v_adj:
                    # Screen for small numbers/artifacts
                    if (stk_c[yva] > -1 and stk_c[yva] < 1):
                        self.output_ecms_cfs[m.name]["stock"][yva] = 0

            # Normalize the baseline energy/carbon/cost and efficient energy/
            # carbon/cost for the measure that falls into each of the climate,
            # building type, and end use output categories by the total
            # baseline energy/carbon/cost and efficient energy/carbon/cost for
            # the measure (all post-competition); this yields fractions to use
            # in apportioning energy, carbon, and cost results by category

            # Energy
            # Calculate baseline energy fractions by output breakout category
            frac_base_energy = self.out_break_walk(
                m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                    "energy"]["baseline"], energy_base_avg, focus_yrs,
                divide=True)
            # Calculate efficient energy fractions by output breakout category
            frac_eff_energy = self.out_break_walk(
                m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                    "energy"]["efficient"], energy_eff_avg, focus_yrs,
                divide=True)
            # Calculate efficient-captured energy fractions by output breakout
            # category if efficient-captured energy data are present
            if eff_capt:
                frac_eff_energy_capt = self.out_break_walk(
                    m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                        "energy"]["efficient-captured"], energy_eff_capt_avg,
                    focus_yrs, divide=True)
            # Cost
            # Calculate baseline energy cost fractions by output breakout
            # category
            frac_base_cost = self.out_break_walk(
                m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                    "energy cost"]["baseline"], energy_cost_base_avg,
                focus_yrs, divide=True)
            # Calculate efficient energy cost fractions by output breakout
            # category
            frac_eff_cost = self.out_break_walk(
                m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                    "energy cost"]["efficient"], energy_cost_eff_avg,
                focus_yrs, divide=True)
            # Carbon
            # Calculate baseline carbon fractions by output breakout category
            frac_base_carb = self.out_break_walk(
                m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                    "carbon"]["baseline"], carb_base_avg, focus_yrs,
                divide=True)
            # Calculate efficient carbon fractions by output breakout category
            frac_eff_carb = self.out_break_walk(
                m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                    "carbon"]["efficient"], carb_eff_avg, focus_yrs,
                divide=True)
            # Add stock breakouts if desired
            if any([x for x in [self.opts.mkt_fracs, report_stk_units]]):
                if report_stk_units:
                    # Calculate baseline stock fractions by breakout category
                    frac_base_stk = self.out_break_walk(
                        m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                            "stock"]["baseline"], stk_base_avg, focus_yrs,
                        divide=True)
                # Case with market penetration fractions/breakouts; copy
                # measure stock totals to avoid manipulation via "frac_eff_stk"
                # calculation
                if all([x for x in [self.opts.mkt_fracs, report_stk_units]]):
                    eff_stk = _fast_copy_nested_dict(m.markets[adopt_scheme][
                        "competed"]["mseg_out_break"]["stock"]["efficient"])
                else:
                    eff_stk = m.markets[adopt_scheme][
                        "competed"]["mseg_out_break"]["stock"]["efficient"]
                if report_stk_units:
                    # Calculate efficient stock fractions by breakout category
                    frac_eff_stk = self.out_break_walk(
                        m.markets[adopt_scheme]["competed"][
                            "mseg_out_break"]["stock"]["efficient"],
                        stk_eff_avg, focus_yrs, divide=True)
                if self.opts.mkt_fracs is True:
                    # Calculate market penetration percentages for the current
                    # measure and scenario by output breakout category; divide
                    # post-competition measure stock by the total stock that
                    # the measure could possibly affect (before competition)
                    frac_mkt_stk = self.out_break_walk(
                        eff_stk, m.markets[adopt_scheme]["uncompeted"][
                            "master_mseg"]["stock"]["total"]["all"],
                        focus_yrs, divide=True, mkt_frac=True)
            # Add stock cost breakouts if desired
            if report_stk_costs:
                # Calculate baseline stock cost fractions by breakout category
                frac_base_stk_cost = self.out_break_walk(
                    m.markets[adopt_scheme]["competed"]["mseg_out_break"][
                        "capital cost"]["baseline"], stk_base_cost_avg, focus_yrs,
                    divide=True)
                # Calculate efficient stock cost fractions by breakout category
                frac_eff_stk_cost = self.out_break_walk(
                    m.markets[adopt_scheme]["competed"][
                        "mseg_out_break"]["capital cost"]["efficient"],
                    stk_eff_cost_avg, focus_yrs, divide=True)

            # Create shorthand variable for results by breakout category
            mkt_save_brk = self.output_ecms[m.name][
                "Markets and Savings (by Category)"][adopt_scheme]
            # Create combined list of baseline and efficient variables to
            # loop through below in finalizing baseline/efficient breakouts
            mkt_keys = mkt_base_keys + mkt_eff_keys

            # Pre-build per-key copies of the frac_* dicts so out_break_walk
            # (which mutates its first argument) gets a fresh copy each time
            # without redundant deepcopy inside the loop.
            _frac_copies = {}
            for k in mkt_keys:
                if "Baseline" in k:
                    if "Stock" in k and report_stk_units:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_base_stk)
                    elif "Capital" in k and report_stk_costs:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_base_stk_cost)
                    elif "Energy Use" in k:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_base_energy)
                    elif "Energy Cost" in k:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_base_cost)
                    else:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_base_carb)
                elif any([x in k for x in ["Efficient", "Measure"]]):
                    if "Stock" in k and report_stk_units:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_eff_stk)
                    elif "Capital" in k and report_stk_costs:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_eff_stk_cost)
                    elif "Energy Use" in k and "Measure" not in k:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_eff_energy)
                    elif eff_capt and "Energy Use" in k and "Measure" in k:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_eff_energy_capt)
                    elif "Energy Cost" in k:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_eff_cost)
                    else:
                        _frac_copies[k] = _fast_copy_nested_dict(frac_eff_carb)
            # Apply output breakout fractions to total baseline and efficient
            # stock, energy, carbon, and cost results initialized above
            for k in mkt_keys:
                if k not in _frac_copies:
                    continue
                # Apply baseline partitioning fractions to baseline values
                if "Baseline" in k:
                    # Stock results
                    if "Stock" in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Capital cost results
                    elif "Capital" in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Energy results
                    elif "Energy Use" in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Energy cost results
                    elif "Energy Cost" in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Carbon results
                    else:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                # Apply efficient partitioning fractions to efficient values
                elif any([x in k for x in ["Efficient", "Measure"]]):
                    # Stock results
                    if "Stock" in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Capital cost results
                    elif "Capital" in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Energy results excluding efficient captured
                    elif "Energy Use" in k and "Measure" not in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Efficient captured energy results
                    elif eff_capt and "Energy Use" in k and "Measure" in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k],
                            mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Energy cost results
                    elif "Energy Cost" in k:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
                    # Carbon results
                    else:
                        mkt_save_brk[k] = self.out_break_walk(
                            _frac_copies[k], mkt_save_brk[k],
                            focus_yrs, divide=False)
            # Assess final output breakouts of savings as the difference
            # between finalized baseline and efficient breakouts from above
            for ind_k, k in enumerate(save_keys):
                # Copy baseline breakouts dict to use in establishing the
                # structure of the final savings output breakouts dict
                orig_dict_struct = _fast_copy_nested_dict(
                    mkt_save_brk[mkt_base_keys[ind_k]])
                # Loop through all nested levels of the dict above; when
                # reaching terminal nodes, finalize savings values as
                # difference between finalized baseline and efficient results
                mkt_save_brk[k] = self.out_break_walk_subtr(
                    orig_dict_struct, mkt_save_brk[mkt_base_keys[ind_k]],
                    mkt_save_brk[mkt_eff_keys[ind_k]], focus_yrs)

            # Record low and high estimates on markets, if available and
            # user has not specified trimmed output
            if trim_out is False:
                # Set shorter name for markets and savings output dict
                mkt_sv = self.output_ecms[m.name][
                    "Markets and Savings (Overall)"][adopt_scheme]
                # Record low and high baseline market values
                if energy_base_avg != energy_base_low:
                    # for x in [output_dict_overall, output_dict_bycat]:
                    mkt_sv["Baseline Energy Use (low) (MMBtu)"] = \
                        energy_base_low
                    mkt_sv["Baseline Energy Use (high) (MMBtu)"] = \
                        energy_base_high
                    mkt_sv["Baseline CO2 Emissions (low) (MMTons)".
                           translate(sub)] = carb_base_low
                    mkt_sv["Baseline CO2 Emissions (high) (MMTons)".
                           translate(sub)] = carb_base_high
                    mkt_sv["Baseline Energy Cost (low) (USD)"] = \
                        energy_cost_base_low
                    mkt_sv["Baseline Energy Cost (high) (USD)"] = \
                        energy_cost_base_high
                    mkt_sv["Baseline CO2 Cost (low) (USD)".translate(sub)] = \
                        carb_cost_base_low
                    mkt_sv["Baseline CO2 Cost (high) (USD)".translate(sub)] = \
                        carb_cost_base_high
                # Record low and high efficient market values
                if energy_eff_avg != energy_eff_low:
                    # for x in [output_dict_overall, output_dict_bycat]:
                    mkt_sv["Efficient Energy Use (low) (MMBtu)"] = \
                        energy_eff_low
                    mkt_sv["Efficient Energy Use (high) (MMBtu)"] = \
                        energy_eff_high
                    mkt_sv["Efficient CO2 Emissions (low) (MMTons)".
                           translate(sub)] = carb_eff_low
                    mkt_sv["Efficient CO2 Emissions (high) (MMTons)".
                           translate(sub)] = carb_eff_high
                    mkt_sv["Efficient Energy Cost (low) (USD)"] = \
                        energy_cost_eff_low
                    mkt_sv["Efficient Energy Cost (high) (USD)"] = \
                        energy_cost_eff_high
                    mkt_sv["Efficient CO2 Cost (low) (USD)".translate(sub)] = \
                        carb_cost_eff_low
                    mkt_sv[
                        "Efficient CO2 Cost (high) (USD)".translate(sub)] = \
                        carb_cost_eff_high
                    # Record efficient-captured data if present
                    if eff_capt:
                        mkt_sv[
                            "Efficient Energy Use, Measure (low) (MMBtu)"] = \
                            energy_eff_capt_low
                        mkt_sv[
                            "Efficient Energy Use, Measure (high) (MMBtu)"] = \
                            energy_eff_capt_high
                        # Record efficient-captured-envelope data if present
                        if eff_capt_env:
                            mkt_sv[
                                "Efficient Energy Use, Measure-Envelope"
                                " (low) (MMBtu)"] = \
                                energy_eff_capt_low_env
                            mkt_sv[
                                "Efficient Energy Use, Measure-Envelope"
                                " (high) (MMBtu)"] = \
                                energy_eff_capt_high_env

            # Record updated financial metrics in Engine 'output' attribute;
            # yield low and high estimates on the metrics if available
            if trim_out is False and cce_avg != cce_low:
                self.output_ecms[m.name]["Financial Metrics"] = OrderedDict([
                    ("Cost of Conserved Energy ($/MMBtu saved)",
                     cce_avg),
                    ("Cost of Conserved Energy (low) ($/MMBtu saved)",
                     cce_low),
                    ("Cost of Conserved Energy (high) ($/MMBtu saved)",
                     cce_high),
                    (("Cost of Conserved CO2 "
                      "($/MTon CO2 avoided)").
                     translate(sub), ccc_avg),
                    (("Cost of Conserved CO2 (low) "
                      "($/MTon CO2 avoided)").
                     translate(sub), ccc_low),
                    (("Cost of Conserved CO2 (high) "
                      "($/MTon CO2 avoided)").
                     translate(sub), ccc_high),
                    ("IRR (%)", irr_e_avg),
                    ("IRR (low) (%)", irr_e_low),
                    ("IRR (high) (%)", irr_e_high),
                    ("Payback (years)", payback_e_avg),
                    ("Payback (low) (years)", payback_e_low),
                    ("Payback (high) (years)", payback_e_high)])
            elif trim_out is False:
                self.output_ecms[m.name]["Financial Metrics"] = OrderedDict([
                    ("Cost of Conserved Energy ($/MMBtu saved)",
                     cce_avg),
                    (("Cost of Conserved CO2 "
                      "($/MTon CO2 avoided)").
                     translate(sub), ccc_avg),
                    ("IRR (%)", irr_e_avg),
                    ("Payback (years)", payback_e_avg)])
            else:
                self.output_ecms[m.name]["Financial Metrics"] = OrderedDict([
                    ("Payback (years)", payback_e_avg)])

            # If a user desires measure market penetration percentages as an
            # output, calculate and report these fractions
            if self.opts.mkt_fracs is True:
                # Calculate market penetration percentages for the current
                # measure and scenario; divide post-competition measure stock
                # by the total stock that the measure could possibly affect
                mkt_fracs = {yr: round(
                    ((mkts["stock"]["total"]["measure"][yr] / m.markets[
                      adopt_scheme]["uncompeted"]["master_mseg"]["stock"][
                      "total"]["all"][yr]) * 100), 1) if m.markets[
                    adopt_scheme]["uncompeted"]["master_mseg"]["stock"][
                    "total"]["all"][yr] != 0 else 0 for
                    yr in focus_yrs}
                # Calculate average and low/high penetration fractions
                mkt_fracs_avg = {
                    k: numpy.mean(v) for k, v in mkt_fracs.items()}
                mkt_fracs_low = {
                    k: numpy.percentile(v, 5) for k, v in mkt_fracs.items()}
                mkt_fracs_high = {
                    k: numpy.percentile(v, 95) for k, v in mkt_fracs.items()}
                # Set the average market penetration fraction output
                self.output_ecms[m.name]["Markets and Savings (Overall)"][
                    adopt_scheme]["Stock Penetration (%)"] = mkt_fracs_avg
                # Set low/high market penetration fractions (as applicable)
                if mkt_fracs_avg != mkt_fracs_low:
                    self.output_ecms[m.name]["Markets and Savings (Overall)"][
                        adopt_scheme]["Stock Penetration (low) (%)"] = \
                        mkt_fracs_low
                    self.output_ecms[m.name]["Markets and Savings (Overall)"][
                        adopt_scheme]["Stock Penetration (high) (%)"] = \
                        mkt_fracs_high
                # Report market penetration percentages for detailed breakouts;
                # the dict with these is calculated above
                self.output_ecms[m.name]["Markets and Savings (by Category)"][
                    adopt_scheme]["Stock Penetration (%)"] = frac_mkt_stk

        # Find mean and 5th/95th percentile values of each market/savings
        # total across all ECMs (note: if total is point value, all three of
        # these values will be the same)

        # Mean of outputs across all ECMs
        stock_base_all_avg, energy_base_all_avg, carb_base_all_avg, stock_cost_base_all_avg, \
            energy_cost_base_all_avg, carb_cost_base_all_avg, \
            stock_eff_all_avg, energy_eff_all_avg, energy_eff_all_capt_avg, \
            energy_eff_all_capt_avg_env, carb_eff_all_avg, stock_cost_eff_all_avg, \
            energy_cost_eff_all_avg, carb_cost_eff_all_avg, \
            energy_save_all_avg, energy_costsave_all_avg, carb_save_all_avg, \
            carb_costsave_all_avg = [{
                k: numpy.mean(v) if v is not None else v
                for k, v in z.items()} for z in summary_vals_all_ecms]
        # 5th percentile of outputs across all ECMs
        stock_base_all_low, energy_base_all_low, carb_base_all_low, stock_cost_base_all_low, \
            energy_cost_base_all_low, carb_cost_base_all_low, \
            stock_eff_all_low, energy_eff_all_low, energy_eff_all_capt_low, \
            energy_eff_all_capt_low_env, carb_eff_all_low, stock_cost_eff_all_low, \
            energy_cost_eff_all_low, carb_cost_eff_all_low, \
            energy_save_all_low, energy_costsave_all_low, carb_save_all_low, \
            carb_costsave_all_low = [{
                k: numpy.percentile(v, 5) if v is not None else v
                for k, v in z.items()} for z in summary_vals_all_ecms]
        # 95th percentile of outputs across all ECMs
        stock_base_all_high, energy_base_all_high, carb_base_all_high, stock_cost_base_all_high, \
            energy_cost_base_all_high, carb_cost_base_all_high, \
            stock_eff_all_high, energy_eff_all_high, \
            energy_eff_all_capt_high, energy_eff_all_capt_high_env, \
            carb_eff_all_high, stock_cost_eff_all_high, energy_cost_eff_all_high, \
            carb_cost_eff_all_high, energy_save_all_high, \
            energy_costsave_all_high, carb_save_all_high, \
            carb_costsave_all_high = [{
                k: numpy.percentile(v, 95) if v is not None else v
                for k, v in z.items()} for z in summary_vals_all_ecms]

        # Record mean markets and savings across all ECMs
        self.output_all["All ECMs"]["Markets and Savings (Overall)"][
            adopt_scheme] = OrderedDict([
                ("Baseline Energy Use (MMBtu)", energy_base_all_avg),
                ("Baseline CO2 Emissions (MMTons)".translate(sub),
                 carb_base_all_avg),
                ("Baseline Energy Cost (USD)", energy_cost_base_all_avg),
                ("Baseline CO2 Cost (USD)".translate(sub),
                 carb_cost_base_all_avg),
                ("Energy Savings (MMBtu)", energy_save_all_avg),
                ("Energy Cost Savings (USD)", energy_costsave_all_avg),
                ("Avoided CO2 Emissions (MMTons)".translate(sub),
                 carb_save_all_avg),
                ("CO2 Cost Savings (USD)".translate(sub),
                 carb_costsave_all_avg),
                ("Efficient Energy Use (MMBtu)", energy_eff_all_avg),
                ("Efficient Energy Use, Measure (MMBtu)", energy_eff_all_capt_avg),
                ("Efficient CO2 Emissions (MMTons)".translate(sub),
                 carb_eff_all_avg),
                ("Efficient Energy Cost (USD)", energy_cost_eff_all_avg),
                ("Efficient CO2 Cost (USD)".translate(sub),
                 carb_cost_eff_all_avg)])

        # Record efficient-captured data across all ECMs if present
        if eff_capt and energy_eff_all_capt_avg is not None:
            self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme]["Efficient Energy Use, Measure (MMBtu)"] = \
                energy_eff_all_capt_avg
            # Record efficient-captured-envelope data across all ECMs if
            # present
            if eff_capt_env and energy_eff_all_capt_avg_env is not None:
                self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                    adopt_scheme][
                        "Efficient Energy Use, Measure-Envelope (MMBtu)"] = \
                    energy_eff_all_capt_avg_env

        # Record updated (post-competed) fugitive emissions results across all
        # ECMs if applicable
        if summary_vals_all_ecms_f_e is not None:
            # Record updated baseline/efficient methane results
            self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme]["Baseline Fugitive Methane (MMTons CO2e)"], \
                self.output_all["All ECMs"][
                    "Markets and Savings (Overall)"][adopt_scheme][
                "Efficient Fugitive Methane (MMTons CO2e)"] = \
                summary_vals_all_ecms_f_e[0:2]
            # Record updated methane savings results
            self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme]["Fugitive Methane Savings (MMTons CO2e)"] = \
                summary_vals_all_ecms_f_e[4]
            # Record updated baseline/efficient refrigerant results
            self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme][
                    "Baseline Fugitive Refrigerants (MMTons CO2e)"], \
                self.output_all["All ECMs"][
                    "Markets and Savings (Overall)"][adopt_scheme][
                "Efficient Fugitive Refrigerants (MMTons CO2e)"] = \
                summary_vals_all_ecms_f_e[2:4]
            # Record updated refrigerant savings results
            self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme][
                    "Fugitive Refrigerants Savings (MMTons CO2e)"] = \
                summary_vals_all_ecms_f_e[5]

        # If necessary, record stock costs across all ECMs
        if report_stk_costs:
            self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme][base_stk_cost_key] = stock_cost_base_all_avg
            self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme][meas_stk_cost_key] = stock_cost_eff_all_avg

        # Add in data from codes and BPS measures, if applicable
        for m in [x for x in self.output_ecms if any([y in x for y in ["Codes", "Standards"]])]:
            # Pull codes/BPS measure results data
            results_dat_codes_bps = self.output_ecms[m][
                "Markets and Savings (Overall)"][adopt_scheme]
            # Pull all aggregated measure data (pre-codes/BPS integration)
            results_dat_all_ecms = self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                adopt_scheme]
            # Loop through all codes/BPS output metrics and add to aggregated data. Note that stock
            # totals are not summed across ECMs due to potentially differing units. Also note that
            # for operational costs, codes/BPS outputs will not include CO2 cost savings, since only
            # energy costs are broken out in a way that allows these costs to be allocated to the
            # codes/BPS measures
            for met in [x for x in results_dat_codes_bps.keys() if "Stock" not in x]:
                # Ensure that terminal node was reached (projection year keys) before adding data
                if focus_yrs[0] in results_dat_codes_bps[met].keys():
                    for yr in focus_yrs:
                        results_dat_all_ecms[met][yr] += results_dat_codes_bps[met][yr]

        # Record low/high estimates on efficient markets across all ECMs, if
        # available and user has not specified trimmed output
        if trim_out is False and energy_eff_all_avg != energy_eff_all_low:

            # Set shorter name for markets and savings output dict across all
            # ECMs
            mkt_sv_all = self.output_all["All ECMs"][
                "Markets and Savings (Overall)"][adopt_scheme]

            mkt_sv_all["Efficient Energy Use (low) (MMBtu)"] = \
                energy_eff_all_low
            mkt_sv_all["Efficient Energy Use (high) (MMBtu)"] = \
                energy_eff_all_high
            mkt_sv_all["Efficient CO2 Emissions (low) (MMTons)".
                       translate(sub)] = carb_eff_all_low
            mkt_sv_all["Efficient CO2 Emissions (high) (MMTons)".
                       translate(sub)] = carb_eff_all_high
            mkt_sv_all["Efficient Energy Cost (low) (USD)"] = \
                energy_cost_eff_all_low
            mkt_sv_all["Efficient Energy Cost (high) (USD)"] = \
                energy_cost_eff_all_high
            mkt_sv_all["Efficient CO2 Cost (low) (USD)".translate(sub)] = \
                carb_cost_eff_all_low
            mkt_sv_all["Efficient CO2 Cost (high) (USD)".translate(sub)] = \
                carb_cost_eff_all_high
            # Record low/high efficient-captured data across all ECMs if
            # present
            if eff_capt and all([x is not None for x in [
                    energy_eff_all_capt_low, energy_eff_all_capt_high]]):
                self.output_all["All ECMs"]["Markets and Savings (Overall)"][
                    adopt_scheme][
                    "Efficient Energy Use, Measure (low) (MMBtu)"], \
                    self.output_all["All ECMs"][
                    "Markets and Savings (Overall)"][adopt_scheme][
                    "Efficient Energy Use, Measure (high) (MMBtu)"] = \
                    [energy_eff_all_capt_low, energy_eff_all_capt_high]
                # Record low/high efficient-captured-envelope data across all
                # ECMs if present
                if eff_capt_env and all([x is not None for x in [
                        energy_eff_all_capt_low_env,
                        energy_eff_all_capt_high_env]]):
                    self.output_all["All ECMs"][
                        "Markets and Savings (Overall)"][adopt_scheme][
                        "Efficient Energy Use, Measure-Envelope"
                        " (low) (MMBtu)"], \
                        self.output_all["All ECMs"][
                        "Markets and Savings (Overall)"][adopt_scheme][
                        "Efficient Energy Use, Measure-Envelope"
                        "(high) (MMBtu)"] = [
                        energy_eff_all_capt_low_env,
                        energy_eff_all_capt_high_env]

    def out_break_walk(self, adjust_dict, adjust_vals, focus_yrs, divide,
                       mkt_frac=False):
        """Partition measure results by climate, building sector, and end use.

        Args:
            adjust_dict (dict): Results partitioning structure and fractions
                for climate zone, building sector, and end use.
            adjust_vals (dict): Unpartitioned energy, carbon, and cost
                markets/savings.
            focus_yrs (list): Optional years of focus within overall yr. range
            divide (boolean): Optional flag to divide terminal values instead
                of multiplying them (the default option).
            mkt_frac (boolean): Optional flag to convert terminal values to
                percentages for market penetration percentages (the default
                option is False)

        Returns:
            Measure baseline or efficient results partitioned by climate,
            building sector, end use, and possibly fuel type.
        """
        for (k, i) in sorted(adjust_dict.items()):
            if isinstance(i, dict) and len(i.keys()) > 0:
                self.out_break_walk(i, adjust_vals, focus_yrs, divide,
                                    mkt_frac)
            elif isinstance(i, dict):
                del adjust_dict[k]
            elif k in focus_yrs:
                # Apply appropriate climate zone/building type/end use
                # partitioning fraction to the overall market/savings
                # value
                if divide is False:
                    adjust_dict[k] = adjust_dict[k] * adjust_vals[k]
                else:
                    if adjust_vals[k] != 0:
                        adjust_dict[k] = adjust_dict[k] / adjust_vals[k]
                        if mkt_frac is True:
                            adjust_dict[k] = adjust_dict[k] * 100
                    else:
                        adjust_dict[k] = 0
            else:
                del adjust_dict[k]
        return adjust_dict

    def out_break_walk_subtr(self, orig_dict, base_val, eff_val, focus_yrs):
        """Subtract efficient from base values in nested dicts to get savings.

        Args:
            orig_dict (dict): The final dict/dict structure to be produced.
            base_val (dict): Baseline values in nested dict.
            eff_val (list): Efficient values in nested dict.
            focus_yrs (list): Optional years of focus within overall yr. range

        Returns:
            Measure savings results partitioned by climate, building sector,
            end use, and possibly fuel type.
        """
        for (k, i) in sorted(orig_dict.items()):
            if isinstance(i, dict) and len(i.keys()) > 0:
                self.out_break_walk_subtr(
                    i, base_val[k], eff_val[k], focus_yrs)
            elif isinstance(i, dict):
                del orig_dict[k]
            elif k in focus_yrs:
                # Subtract efficient from baseline values at terminal nodes
                orig_dict[k] = base_val[k] - eff_val[k]
            else:
                del orig_dict[k]
        return orig_dict

    def process_codes_bps(self, opts, adopt_scheme, msegs, handyvars, trim_yrs,
                          code_comply_res, code_comply_com, bps_comply_res, bps_comply_com,
                          report_stk_units, report_stk_costs):
        """Read in and apply the effects of codes/BPS to measure stock/energy/carbon/energy costs.

        Args:
            adopt_scheme (string): Assumed consumer adoption scenario.
            msegs: Baseline stock, energy, and square footage data for building microsegments.
            handyvars (object): Global variables useful across class methods.
            trim_yrs (list): Optional list of years to focus results on.
            code_comply_res (float): Compliance rate to assume for residential codes.
            code_comply_com (float): Compliance rate to assume for commercial codes.
            bps_comply_res (float): Compliance rate to assume for residential BPS.
            bps_comply_com (float): Compliance rate to assume for commercial BPS.
            report_stk_units (boolean): Flag for number of stock units reporting.
            report_stk_costs (boolean): Flag for stock cost reporting
        """
        # Set time horizon for assessing code/BPS impacts
        focus_yrs = self.handyvars.aeo_years
        # Set tracker for applicability stacking within a given region/building type
        onsite_frac_already_in_place, add_energy_frac_already_in_place = ({
            "code": {"duplicates": {}, "cum_fracs": {}},
            "bps": {"duplicates": {}, "cum_fracs": {}}} for n in range(2))
        onsite_times_apply_fracs, add_energy_times_apply_fracs = (None for n in range(2))
        # Track cumulative converted stock on non-Heating end uses across stacked policy passes
        # (since non-Heating breakout stock is intentionally left out of the measure reporting)
        self._cdbps_non_ht_stk_conv = {}
        # Compile all codes/BPS policies into a master list; handle possible assessment of codes
        # without BPS, and vice versa
        if self.handyvars.codes is not None:
            codes_list = [{**x, "policy_type": "code"} for x in self.handyvars.codes]
        else:
            codes_list = []
        if self.handyvars.bps is not None:
            bps_list = [{**y, "policy_type": "bps"} for y in self.handyvars.bps]
        else:
            bps_list = []
        codes_plus_bps_list = codes_list + bps_list
        # Initialize separate code/BPS measure instances; data from existing measures in the
        # analysis will be pulled into these code/BPS measures to reflect code/BPS impacts
        codes_res_measure, bps_res_measure, codes_com_measure, bps_com_measure = [
            Codes_BPS_Measure(handyvars, name, report_stk_units, report_stk_costs) for name in [
                "(R) Building Codes", "(R) Building Performance Standards",
                "(C) Building Codes", "(C) Building Performance Standards"]]
        # Ensure that codes/BPS are ordered by start year such that their impacts are reflected
        # with the proper staging in cases where there are multiple start years per affected segment
        codes_plus_bps_list = sorted(codes_plus_bps_list, key=lambda x: x["start_yr"])

        # Parse policy parameters first so all onsite electrification provisions can be applied in
        # Stage 1 before evaluating and applying additional energy/EUI reductions in Stage 2
        parsed_policies = []
        for code_std in codes_plus_bps_list:
            # Set up conditions from input data: flag for code vs. standard, region and building
            # type, settings for level of onsite emissions reductions (if applicable), the years
            # the code/BPS is in effect, and the portion of the state the code/BPS applies to
            code_std_flag = code_std["policy_type"]
            reg, bldg, onsite_reduce, start_yr, apply_frac, regu_type, jurisdiction = [
                code_std[x] for x in [
                    "reg", "bldg", "onsite_reduce", "start_yr", "apply_frac", "regu_type",
                    "jurisdiction"]]
            end_yr = code_std.get("end_yr")
            if end_yr is not None and (
                    end_yr < start_yr or end_yr < int(self.handyvars.aeo_years[0])):
                continue
            # Flag for whether current policy applies to residential buildings (or not)
            res_focus = any(
                [x in self.handyvars.out_break_bldgtypes[bldg] for x in [
                    "single family home", "multi family home", "mobile home"]])

            # Determine code/BPS-specific information and the relative level of energy reduction
            # from the base case that the code/BPS requires, which is handled differently for codes
            # vs. BPS.
            if code_std_flag == "code":
                # Set codes/BPS measure to update to codes measure – res or com based on the
                # current policy's applicable building type
                if res_focus:
                    m_cdbps = codes_res_measure
                    # Further apply any assumed residential compliance fraction
                    apply_frac *= code_comply_res
                else:
                    m_cdbps = codes_com_measure
                    # Further apply any assumed commercial compliance fraction
                    apply_frac *= code_comply_com
                # Years in which the code is actively enforced on newly constructed buildings; when
                # an end year is set, buildings constructed during [start_yr, end_yr] retain their
                # code impacts in subsequent years while post-end_yr new construction is unaffected
                active_yrs = [
                    yr for yr in self.handyvars.aeo_years
                    if int(yr) >= start_yr and (end_yr is None or int(yr) <= end_yr)]
                if not active_yrs:
                    continue
                apply_yrs = [yr for yr in self.handyvars.aeo_years if int(yr) >= start_yr]
                end_yr_cap = active_yrs[-1] if end_yr is not None else None
                # For codes, set applicable building vintage to new (assume codes only apply to new
                # buildings)
                vint = "new"
                bench_yr = None
                bench_yr_fin = None
                # For new building codes, energy use improvements apply only to new buildings
                # constructed after the starting year of the policy and not to buildings that were
                # constructed before the policy starting year but after the starting year in the
                # model time horizon (classified as 'new' in Scout). Find the latest in the year
                # range for which the codes do not apply, to be assessed further below
                prior_yr_rmv = str(start_yr - 1)
                # If year is before model time horizon, set to None
                if prior_yr_rmv not in self.handyvars.aeo_years:
                    prior_yr_rmv = None
                # Set the energy index improvement level from updating to the current code in the
                # given state/building type, if applicable. (Note that this will already have been
                # processed into a fraction format.) If state does not update code or its code is
                # already consistent with the latest version, this will be set to zero. Stretch code
                # adoption is applied on top of this gain
                lag_reduce = code_std["lag_reduce"]
                # For cases with stretch code adoption, set the energy index improvement level
                # beyond current base code that is represented by stretch code
                stretch = code_std["stretch_reduce"]
                # Finalize energy index gain by adding the stretch code adoption impact on top
                # of the impact from updating to the latest code version, if applicable
                if stretch != 0 and lag_reduce != 0:
                    impact_thres_tyr = lag_reduce + (stretch / 100)
                elif stretch != 0:
                    impact_thres_tyr = (stretch / 100)
                else:
                    impact_thres_tyr = lag_reduce
                # Breakout energy index impact by year, for further application below
                impact_thres = {yr: impact_thres_tyr if yr in active_yrs else 0
                                for yr in self.handyvars.aeo_years}
            else:
                # Set codes/BPS measure to update to BPS measure – res or com based on the
                # current policy's applicable building type
                if res_focus:
                    m_cdbps = bps_res_measure
                    # Further apply any assumed residential compliance fraction
                    apply_frac *= bps_comply_res
                else:
                    m_cdbps = bps_com_measure
                    # Further apply any assumed commercial compliance fraction
                    apply_frac *= bps_comply_com
                # Set year to use in benchmarking EUI improvements in the BPS target year
                bench_yr = code_std["eui_bench_yr"]
                # Ensure that benchmark year exists; if not, assume it's 5 years before the
                # starting year
                if bench_yr is None:
                    bench_yr = start_yr - 5
                # Determine the year range for which the current BPS onsite reduction applies
                active_yrs = [
                    yr for yr in self.handyvars.aeo_years if int(yr) >= bench_yr]
                if not active_yrs:
                    continue
                apply_yrs = active_yrs
                end_yr_cap = None
                # BPS applies to existing buildings only
                vint = "existing"
                # New building applicability constraint (see above for codes) not relevant for BPS
                prior_yr_rmv = None
                # If benchmark year is before available data in year range, set to earliest
                # year in year range
                if str(bench_yr) not in self.handyvars.aeo_years:
                    bench_yr_fin = self.handyvars.aeo_years[0]
                else:
                    bench_yr_fin = str(bench_yr)
                # Convert raw input data (in percentage units) to fraction
                if code_std["eui_pct_reduce"] != 0:
                    impact_thres_tyr = code_std["eui_pct_reduce"] / 100
                else:
                    impact_thres_tyr = 0
                # Breakout energy index impact by year, for further application below
                impact_thres = {}
                for yr in self.handyvars.aeo_years:
                    # For BPS, assume compliance/progress towards reduction begins in
                    # the benchmark year and proceeds linearly towards the target reduction
                    if yr not in active_yrs:
                        impact_thres[yr] = 0
                    elif int(yr) >= bench_yr and int(yr) < start_yr:
                        frac_yr = (int(yr) - bench_yr) / (start_yr - bench_yr)
                        impact_thres[yr] = impact_thres_tyr * frac_yr
                    elif int(yr) >= start_yr:
                        impact_thres[yr] = impact_thres_tyr
                    else:
                        impact_thres[yr] = 0

            parsed_policies.append({
                "code_std_flag": code_std_flag, "reg": reg, "bldg": bldg,
                "onsite_reduce": onsite_reduce, "start_yr": start_yr,
                "apply_frac": apply_frac, "regu_type": regu_type,
                "jurisdiction": jurisdiction, "res_focus": res_focus,
                "m_cdbps": m_cdbps, "active_yrs": active_yrs,
                "apply_yrs": apply_yrs, "end_yr_cap": end_yr_cap,
                "vint": vint, "prior_yr_rmv": prior_yr_rmv,
                "bench_yr": bench_yr, "bench_yr_fin": bench_yr_fin,
                "impact_thres_tyr": impact_thres_tyr, "impact_thres": impact_thres})

        # Exclude 'unspecified' building microsegments during code/BPS assessment and restore
        # them afterward so non-building SEDS fuel stays in reported sector totals untouched
        held_unspecified = self._hold_aside_unspecified_for_codes_bps(adopt_scheme)
        try:
            self._apply_parsed_codes_bps(
                opts, adopt_scheme, msegs, focus_yrs, parsed_policies,
                onsite_frac_already_in_place, add_energy_frac_already_in_place,
                codes_res_measure, codes_com_measure, bps_res_measure, bps_com_measure)
        finally:
            self._restore_unspecified_after_codes_bps(held_unspecified)

        # Ensure that no blank codes or BPS measures are returned and written out
        fin_code_bps_meas = [m for m in [
            codes_res_measure, codes_com_measure, bps_res_measure, bps_com_measure] if
            len(m.reg_brk) != 0]

        return fin_code_bps_meas

    def _hold_aside_unspecified_for_codes_bps(self, adopt_scheme):
        """Temporarily subtract 'unspecified' building microsegments before code/BPS processing."""
        held = []
        cost_conv = getattr(self.handyvars, "cost_convert", None) or {}
        out_fuels = getattr(self.handyvars, "out_break_fuels", {}) or {}
        eus_w_fsplits = getattr(self.handyvars, "out_break_eus_w_fsplits", []) or []
        com_bldgs = getattr(
            self.handyvars, "com_bldg_types",
            ["assembly", "education", "food sales", "food service", "health care", "lodging",
             "large office", "small office", "mercantile/service", "warehouse", "other",
             "unspecified"])

        def _sub_dict(target, delta_by_yr, scale=1.0):
            if not isinstance(target, dict) or not target:
                return
            applied = {}
            for yr, dval in delta_by_yr.items():
                if yr not in target or dval == 0:
                    continue
                old_val = target[yr]
                new_val = old_val - (dval * scale)
                if not isinstance(new_val, numpy.ndarray) and -1e-9 < new_val < 0:
                    new_val = 0.0
                applied[yr] = old_val - new_val
                target[yr] = new_val
            if applied:
                held.append((target, applied))

        for m in self.measures:
            btypes = getattr(m, "bldg_type", None)
            has_unspec = ("unspecified" in btypes if isinstance(btypes, (list, tuple, set))
                          else btypes == "unspecified")
            if not has_unspec:
                continue
            comp_mkts = getattr(m, "markets", {}).get(adopt_scheme, {}).get("competed", {})
            ctb = comp_mkts.get("mseg_adjust", {}).get("contributing mseg keys and values")
            if not ctb:
                continue
            for mseg_key, adj in ctb.items():
                key_list = _literal_eval_cached(mseg_key)
                if len(key_list) < 6 or key_list[2] != "unspecified":
                    continue
                out_cz = next((cz[0] for cz in self.handyvars.out_break_czones.items()
                               if key_list[1] in cz[1]), None)
                out_bldg = next((b[0] for b in self.handyvars.out_break_bldgtypes.items()
                                 if key_list[2] in b[1] and key_list[-1] in b[1]), None)
                if out_cz is None or out_bldg is None:
                    continue
                out_eu = None
                if key_list[4] == "other":
                    out_eu = "Refrigeration" if key_list[5] == "freezers" else "Other"
                elif "lighting gain" in key_list:
                    out_eu = "Lighting"
                else:
                    for eu_k, eu_v in self.handyvars.out_break_enduses.items():
                        if key_list[4] in eu_v and (
                            (eu_k in ["Heating (Equip.)", "Cooling (Equip.)"] and
                                key_list[5] == "supply") or
                            (eu_k in ["Heating (Env.)", "Cooling (Env.)"] and
                                key_list[5] == "demand" and key_list[0] == "primary") or
                            eu_k not in ["Heating (Equip.)", "Cooling (Equip.)",
                                         "Heating (Env.)", "Cooling (Env.)"]):
                            out_eu = eu_k
                if out_eu is None:
                    continue
                out_fuel_save = ""
                detail = len(out_fuels) > 2
                if len(out_fuels) != 0 and out_eu in eus_w_fsplits:
                    for f_k, f_v in out_fuels.items():
                        if key_list[3] in f_v:
                            if detail and key_list[3] == "other fuel":
                                if f_k == "Distillate/Other" and (
                                    (key_list[-2] is not None and any(
                                        x in key_list[-2] for x in ["coal", "kerosene"])) or
                                        key_list[2] in com_bldgs):
                                    out_fuel_save = f_k
                                elif (f_k == "Biomass" and key_list[-2] is not None and
                                      "wood" in key_list[-2]):
                                    out_fuel_save = f_k
                                elif f_k == "Propane":
                                    out_fuel_save = f_k
                            else:
                                out_fuel_save = f_k
                fs_to = getattr(m, "fuel_switch_to", None)
                out_fuel_gain = ""
                if out_fuel_save:
                    if fs_to == "electricity" and out_fuel_save != "Electric":
                        out_fuel_gain = "Electric"
                    elif fs_to not in [None, "electricity"] and out_fuel_save == "Electric":
                        if detail:
                            for f_k, f_v in out_fuels.items():
                                if fs_to in f_v and (
                                    key_list[3] != "other fuel" or
                                        (f_k == "Distillate/Other" and key_list[2] in com_bldgs)):
                                    out_fuel_gain = f_k
                        else:
                            out_fuel_gain = "Non-Electric"

                for brk_var in self.handyvars.brk_vars:
                    bm = self.handyvars.brk_mast_map[brk_var]
                    mast_var, mast_sub_var = bm if isinstance(bm, list) else (bm, False)
                    if brk_var == "stock":
                        adj_base = adj["stock"]["total"]["all"]
                        adj_eff = adj["stock"]["total"]["measure"]
                        mast_base = comp_mkts["master_mseg"]["stock"]["total"]["all"]
                        mast_eff = comp_mkts["master_mseg"]["stock"]["total"]["measure"]
                        mast_save = None
                        save_scale = 1.0
                    elif not mast_sub_var:
                        adj_base = adj[mast_var]["total"]["baseline"]
                        adj_eff = adj[mast_var]["total"]["efficient"]
                        mast_base = comp_mkts["master_mseg"][mast_var]["total"]["baseline"]
                        mast_eff = comp_mkts["master_mseg"][mast_var]["total"]["efficient"]
                        mast_save = getattr(m, "savings", {}).get(adopt_scheme, {}).get(
                            "competed", {}).get(mast_var, {}).get("savings")
                        save_scale = 1.0
                    else:
                        adj_base = adj[mast_var][mast_sub_var]["total"]["baseline"]
                        adj_eff = adj[mast_var][mast_sub_var]["total"]["efficient"]
                        mast_base = (
                            comp_mkts["master_mseg"][mast_var][mast_sub_var]["total"]["baseline"])
                        mast_eff = (
                            comp_mkts["master_mseg"][mast_var][mast_sub_var]["total"]["efficient"])
                        mast_save = getattr(m, "savings", {}).get(adopt_scheme, {}).get(
                            "competed", {}).get(mast_sub_var, {}).get("cost savings")
                        save_scale = cost_conv.get(mast_sub_var, 1.0)

                    brk_var_dict = comp_mkts["mseg_out_break"][brk_var]

                    def _leaf(case_key, fuel_key, _bvd=brk_var_dict):
                        d = _bvd.get(case_key, {}).get(out_cz, {}).get(out_bldg, {}).get(out_eu)
                        if isinstance(d, dict) and fuel_key:
                            d = d.get(fuel_key)
                        return d if isinstance(d, dict) else None

                    eff_fuel = out_fuel_gain if out_fuel_gain else out_fuel_save
                    _sub_dict(_leaf("baseline", out_fuel_save), adj_base)
                    _sub_dict(_leaf("efficient", eff_fuel), adj_eff)
                    if brk_var == "energy":
                        adj_ec = adj["energy"]["total"].get("efficient-captured")
                        if adj_ec:
                            _sub_dict(_leaf("efficient-captured", eff_fuel), adj_ec)
                    if brk_var != "stock":
                        if not out_fuel_gain:
                            save_delta = {yr: adj_base[yr] - adj_eff[yr] for yr in adj_base}
                            _sub_dict(_leaf("savings", out_fuel_save), save_delta)
                        else:
                            _sub_dict(_leaf("savings", out_fuel_save), adj_base)
                            _sub_dict(_leaf("savings", out_fuel_gain),
                                      {yr: -v for yr, v in adj_eff.items()})
                    _sub_dict(mast_base, adj_base)
                    _sub_dict(mast_eff, adj_eff)
                    if mast_save is not None:
                        save_delta = {yr: adj_base[yr] - adj_eff[yr] for yr in adj_base}
                        _sub_dict(mast_save, save_delta, scale=save_scale)
        return held

    @staticmethod
    def _restore_unspecified_after_codes_bps(held):
        """Restore 'unspecified' building microsegments held aside during code/BPS processing."""
        for target, applied in reversed(held):
            for yr, dval in applied.items():
                target[yr] += dval

    def _apply_parsed_codes_bps(self, opts, adopt_scheme, msegs, focus_yrs, parsed_policies,
                                onsite_frac_already_in_place, add_energy_frac_already_in_place,
                                codes_res_measure, codes_com_measure,
                                bps_res_measure, bps_com_measure):
        """Run Stage 1 (onsite conversions) and Stage 2 (EUI/energy cuts) across parsed policies."""
        # Snapshot energy and capital cost sums per unique segment/cutoff before any onsite
        # conversions, to set the average incremental capital cost of energy savings used in Stage
        # 2. This keeps that cost independent of how Stage 1 reallocates converted units (and their
        # baseline and efficient costs, which are on different cost bases) between the existing
        # measures and the code/BPS measures
        pre_onsite_sums = {}
        for p in parsed_policies:
            if p["impact_thres_tyr"] == 0:
                continue
            sum_key = (
                p["code_std_flag"], p["reg"], p["bldg"], p["vint"], p["prior_yr_rmv"])
            if sum_key not in pre_onsite_sums:
                pre_onsite_sums[sum_key] = self.sum_energy_and_cost_data(
                    p["reg"], p["bldg"], p["vint"], adopt_scheme, p["prior_yr_rmv"], [])

        # Stage 1: Apply all onsite emissions reduction (electrification) requirements across
        # policies first, so stacked electrification provisions do not operate on energy pools
        # already shrunk by earlier energy/EUI reductions and Stage 2 EUI/stretch checks reflect
        # full post-electrification building energy performance
        for p in parsed_policies:
            if p["onsite_reduce"] == 0:
                continue
            code_std_flag, reg, bldg, onsite_reduce, start_yr, apply_frac, regu_type, \
                jurisdiction, res_focus, m_cdbps, active_yrs, apply_yrs, end_yr_cap, \
                vint, prior_yr_rmv, bench_yr = [p[k] for k in [
                    "code_std_flag", "reg", "bldg", "onsite_reduce", "start_yr", "apply_frac",
                    "regu_type", "jurisdiction", "res_focus", "m_cdbps", "active_yrs",
                    "apply_yrs", "end_yr_cap", "vint", "prior_yr_rmv", "bench_yr"]]
            # Convert onsite reduction input to a fraction (input as a percentage when there)
            onsite_reduce_frac_tyr = onsite_reduce / 100
            # Breakout onsite reduction requirements by year
            onsite_reduce_frac = {}
            for yr in self.handyvars.aeo_years:
                if yr not in active_yrs:
                    onsite_reduce_frac[yr] = 0
                elif code_std_flag == "bps" and not (bench_yr is None) and \
                        int(yr) >= bench_yr and int(yr) < start_yr:
                    # For BPS, assume compliance/progress towards reduction begins in
                    # the benchmark year and proceeds linearly towards the target reduction
                    frac_yr = (int(yr) - bench_yr) / (start_yr - bench_yr)
                    onsite_reduce_frac[yr] = onsite_reduce_frac_tyr * frac_yr
                elif int(yr) >= start_yr:
                    onsite_reduce_frac[yr] = onsite_reduce_frac_tyr
                else:
                    onsite_reduce_frac[yr] = 0
            # Set default assumed conversion efficiency (1:1) to be updated below
            rel_elec_eff = {var: {
                eu: {yr: 1 for yr in self.handyvars.aeo_years}
                for eu in self.handyvars.out_break_enduses.keys()}
                for var in self.handyvars.brk_vars}
            # Pull electric measure stock/energy/carbon/energy cost data from all min.
            # efficiency measures in the current set to use in determining the relative
            # efficiency of switching from fossil-based to electric equipment to reduce onsite
            # emissions (electrification is assumed method of to meet such code/BPS provisions).
            # Supporting function sum_unit_elec_data yields ValueError when no minimum
            # efficiency measure is available in the analysis for the current region/bldg type
            # and vintage; allow code to continue while delivering a warning in such cases.
            try:
                rel_elec_eff_init = self.sum_unit_elec_data(
                    reg, bldg, vint, adopt_scheme, apply_yrs)
                # Finalize unit relative electric efficiency data; divide electric energy/carb/
                # cost by stock, do the same for fossil energy/carb/cost, and then compare the
                # unit-level elec. to the unit-level fossil performance. Handle zeros.
                rel_elec_eff = {var: {eu: {
                    yr: ((rel_elec_eff_init["electric"][var][eu][yr] /
                          rel_elec_eff_init["electric"]["stock"][eu][yr]) /
                         (rel_elec_eff_init["fossil"][var][eu][yr] /
                          rel_elec_eff_init["fossil"]["stock"][eu][yr]))
                    if all([x != 0 for x in [
                        rel_elec_eff_init["electric"]["stock"][eu][yr],
                        rel_elec_eff_init["fossil"][var][eu][yr],
                        rel_elec_eff_init["fossil"]["stock"][eu][yr]]]) else 1
                    for yr in apply_yrs} for eu in rel_elec_eff_init[
                        "electric"][var].keys()} for var in self.handyvars.brk_vars}
            except ValueError:
                fmt.verboseprint(opts.verbose,
                                 ("No measures flagged as basis for setting relative "
                                  "efficiency of electric equipment for current region and "
                                  "building type. Setting relative efficiency of conversion "
                                  "to 1 across end uses and proceeding."),
                                 "warning")
            # Adjust onsite reduction frac. times apply frac. to account for overlaps
            onsite_frac_already_in_place, onsite_times_apply_fracs = self.stack_impacts(
                code_std_flag, reg, bldg, regu_type, onsite_frac_already_in_place,
                onsite_reduce_frac, apply_frac, active_yrs, jurisdiction)
            if end_yr_cap is not None:
                for yr in apply_yrs:
                    if yr not in onsite_times_apply_fracs:
                        onsite_times_apply_fracs[yr] = onsite_times_apply_fracs[end_yr_cap]
            # Determine per-unit capital costs of electric benchmark measures by technology class,
            # used to price units converted to electric in the capital cost calculations
            e_unit = self.sum_unit_elec_cost(reg, bldg, vint, adopt_scheme, apply_yrs)
            # Determine the cooling performance and capital cost of the electric benchmark
            # measures (heat pumps) that replace the cooling equipment (e.g., AC) paired with
            # converted fossil heating equipment
            cool_unit = self.sum_unit_elec_cooling(reg, bldg, vint, adopt_scheme, apply_yrs)
            # Apply the effects of the onsite reduction
            self.apply_code_bps_impacts(
                reg, bldg, vint, adopt_scheme, apply_yrs, onsite_times_apply_fracs,
                None, rel_elec_eff, prior_yr_rmv, m_cdbps, focus_yrs,
                res_focus, end_yr_cap=end_yr_cap, e_unit=e_unit, cool_unit=cool_unit)

        # Snapshot post-Stage-1 (post-electrification, pre-energy-reduction) energy and capital
        # cost sums per unique segment/cutoff so stacked Stage 2 energy/EUI policies measure
        # building-wide baseline/efficient gaps and incremental capital costs before Stage 2
        # transfers baseline/efficient energy onto the code/BPS measures
        pre_energy_reduce_sums = {}
        for p in parsed_policies:
            if p["impact_thres_tyr"] == 0:
                continue
            sum_key = (
                p["code_std_flag"], p["reg"], p["bldg"], p["vint"], p["prior_yr_rmv"])
            if sum_key not in pre_energy_reduce_sums:
                if p["code_std_flag"] == "code":
                    code_bps_meas_to_sum = [m for m in [
                        codes_res_measure, codes_com_measure] if len(
                        m.reg_brk) != 0 and p["reg"] in m.reg_brk and p["bldg"] in m.bldg_vnt_brk]
                else:
                    code_bps_meas_to_sum = [m for m in [
                        bps_res_measure, bps_com_measure] if len(
                        m.reg_brk) != 0 and p["reg"] in m.reg_brk and p["bldg"] in m.bldg_vnt_brk]
                pre_energy_reduce_sums[sum_key] = self.sum_energy_and_cost_data(
                    p["reg"], p["bldg"], p["vint"], adopt_scheme, p["prior_yr_rmv"],
                    code_bps_meas_to_sum)

        # Stage 2: Determine and apply any additional energy/EUI reductions needed to meet code/BPS
        # requirements after reflecting all onsite electrification impacts from Stage 1
        for p in parsed_policies:
            if p["impact_thres_tyr"] == 0:
                continue
            code_std_flag, reg, bldg, apply_frac, regu_type, jurisdiction, res_focus, \
                m_cdbps, active_yrs, apply_yrs, end_yr_cap, vint, prior_yr_rmv, \
                bench_yr_fin, impact_thres = [p[k] for k in [
                    "code_std_flag", "reg", "bldg", "apply_frac", "regu_type", "jurisdiction",
                    "res_focus", "m_cdbps", "active_yrs", "apply_yrs", "end_yr_cap", "vint",
                    "prior_yr_rmv", "bench_yr_fin", "impact_thres"]]
            energy_capcost_sums = pre_energy_reduce_sums[(
                code_std_flag, reg, bldg, vint, prior_yr_rmv)]
            # Sums before any onsite conversions, used to set incremental capital costs below
            inc_capcost_sums = pre_onsite_sums[(code_std_flag, reg, bldg, vint, prior_yr_rmv)]

            # Calculate average incremental capital cost of energy savings across energy-saving
            # non-reference-case measures in the segment (before any onsite conversions), floored
            # at zero; if a year has no positive energy savings, carry forward the most recent
            # positive-savings year's incremental cost (or default to zero if none exists)
            if "capital cost" in inc_capcost_sums:
                inc_capcost = {}
                last_pos_inc_capcost = 0.0
                inc_e = inc_capcost_sums["inc_capcost_energy"]
                inc_c = inc_capcost_sums["capital cost"]
                for yr in self.handyvars.aeo_years:
                    denom = inc_e["baseline"][yr] - inc_e["efficient"][yr]
                    if denom > 0:
                        yr_inc_capcost = max(
                            (inc_c["efficient"][yr] - inc_c["baseline"][yr]) / denom,
                            0.0)
                        last_pos_inc_capcost = yr_inc_capcost
                        inc_capcost[yr] = yr_inc_capcost
                    else:
                        inc_capcost[yr] = last_pos_inc_capcost
            else:
                inc_capcost = False

            # Finalize determination of relative energy reduction in the efficient case. For
            # BPS, this is normalized by sf and compared to a benchmark baseline year. For
            # codes, this is relative to the baseline energy use in each year.
            if code_std_flag == "bps":
                energy_sums_sf = self.sf_norm(
                    {k: dict(v) for k, v in energy_capcost_sums["energy"].items()},
                    msegs, reg, bldg, vint)
                energy_reduce_frac = {
                    yr: 1 - (energy_sums_sf["efficient"][yr] /
                             energy_sums_sf["baseline"][bench_yr_fin]) if
                    (yr in active_yrs and energy_sums_sf["baseline"][bench_yr_fin] != 0) else 0
                    for yr in self.handyvars.aeo_years}
            else:
                energy_reduce_frac = {
                    yr: 1 - (energy_capcost_sums["energy"]["efficient"][yr] /
                             energy_capcost_sums["energy"]["baseline"][yr])
                    if (yr in active_yrs and energy_capcost_sums["energy"][
                        "baseline"][yr] != 0) else 0
                    for yr in self.handyvars.aeo_years}

            # Determine additional fractional energy (and carbon/cost) reduction vs. baseline
            # that must be applied to meet codes/BPS requirements in each year, if any; if
            # relative reduction in efficient case already meets or exceeds code/BPS
            # requirement, set to zero
            if energy_reduce_frac:
                added_energy_reduce_frac = {
                    yr: impact_thres[yr] - energy_reduce_frac[yr] if
                    impact_thres[yr] > energy_reduce_frac[yr] else 0 for
                    yr in self.handyvars.aeo_years}
                # Ensure that the added energy reduction fraction never goes above 1
                added_energy_reduce_frac = {
                    yr: added_energy_reduce_frac[yr] if added_energy_reduce_frac[yr] <= 1 else 1
                    for yr in self.handyvars.aeo_years
                }
                # Adjust energy reduction frac. times apply frac. to account for overlaps
                add_energy_frac_already_in_place, add_energy_times_apply_fracs = \
                    self.stack_impacts(code_std_flag, reg, bldg, regu_type,
                                       add_energy_frac_already_in_place,
                                       added_energy_reduce_frac, apply_frac, active_yrs,
                                       jurisdiction)
                if end_yr_cap is not None:
                    for yr in apply_yrs:
                        if yr not in add_energy_times_apply_fracs:
                            add_energy_times_apply_fracs[yr] = \
                                add_energy_times_apply_fracs[end_yr_cap]
                # Apply additional energy reduction requirements to the efficient case data for
                # a given region/bldg/vintage
                self.apply_code_bps_impacts(
                    reg, bldg, vint, adopt_scheme, apply_yrs, None,
                    add_energy_times_apply_fracs, None, prior_yr_rmv, m_cdbps,
                    focus_yrs, res_focus, inc_capcost, end_yr_cap=end_yr_cap)

    def stack_impacts(self, code_std_flag, reg, bldg, regu_type, frac_already_in_place, impact_frac,
                      apply_frac, apply_yrs, jurisdiction=None):
        """Account for any overlaps in impact across code/BPS policies that apply to the same mseg.

        Args:
            code_std_flag (str): Flag for whether current policy is a code or BPS.
            reg (str): Region name used for current mseg in Scout input/measure definitions.
            bldg (str): Building name used for current mseg in Scout input/measure definitions.
            regu_type (str): Flag for whether policy is at the full state or local level.
            frac_already_in_place (dict): Onsite or energy reductions already assessed for mseg.
            impact_frac (float): Level of impact (on onsite fuel or energy use) for current policy.
            apply_frac (float): Portion of mseg to apply the current policy to.
            apply_yrs (list): Applicable years range for code/BPS policy.
            jurisdiction (str): Jurisdiction tag of the policy.

        Returns:
            Updated dict that tracks code/BPS policies that have been applied for the current mseg,
            as well as an updated estimate of their composite impact on onsite fuel use or
            total energy use for the current mseg.
        """

        impact_times_apply_frac = {yr: apply_frac * impact_frac[yr] for yr in apply_yrs}
        # Adjust applicability factor to account for codes/BPS that are already in place
        if reg in frac_already_in_place[code_std_flag]["cum_fracs"].keys():
            if bldg in frac_already_in_place[code_std_flag]["cum_fracs"][reg].keys():
                # Check if policy already exists for jurisdiction (jurisdiction tag and apply_frac).
                # Policies sharing both are assumed to be staged versions (e.g., different start
                # years) of one policy, not distinct policies that happen to share a fraction
                if jurisdiction is not None:
                    dup_policy = any(isinstance(item, tuple) and item[0] == jurisdiction and
                                     item[1] == apply_frac for item in
                                     frac_already_in_place[code_std_flag]["duplicates"][reg][bldg])
                else:
                    dup_policy = any(
                        (isinstance(item, tuple) and item[1] == apply_frac) or item == apply_frac
                        for item in frac_already_in_place[code_std_flag]["duplicates"][reg][bldg]
                    )
                for yr in apply_yrs:
                    if yr in frac_already_in_place[code_std_flag]["cum_fracs"][reg][bldg].keys():
                        prev_cum = frac_already_in_place[code_std_flag][
                            "cum_fracs"][reg][bldg][yr]
                        # Compute additive share of the original unadjusted segment first, then
                        # convert to the conditional fraction of the remaining (1 - prev_cum)
                        # residual pool since apply_onsite_reduce / adjust_data mutate in place
                        if dup_policy or regu_type != "local":
                            add_frac = max(0, min(
                                impact_times_apply_frac[yr] - prev_cum, 1 - prev_cum))
                        else:
                            add_frac = max(0, min(
                                impact_times_apply_frac[yr], 1 - prev_cum))
                        frac_already_in_place[code_std_flag]["cum_fracs"][reg][bldg][yr] = \
                            prev_cum + add_frac
                        impact_times_apply_frac[yr] = (
                            add_frac / (1 - prev_cum) if (add_frac > 0 and prev_cum < 1) else 0)
                    else:
                        # Set applicability fraction for given region and bldg type
                        add_frac = max(0, min(impact_times_apply_frac[yr], 1))
                        frac_already_in_place[code_std_flag]["cum_fracs"][reg][bldg][yr] = \
                            add_frac
                        impact_times_apply_frac[yr] = add_frac
                # Record the jurisdiction of the policy that was represented
                policy_key = (jurisdiction, apply_frac) if jurisdiction is not None else apply_frac
                frac_already_in_place[code_std_flag]["duplicates"][reg][bldg].append(policy_key)
            else:
                frac_already_in_place[code_std_flag]["cum_fracs"][reg][bldg] = {
                    yr: impact_times_apply_frac[yr] for yr in apply_yrs}
                # Record the jurisdiction of the policy that was represented
                policy_key = (jurisdiction, apply_frac) if jurisdiction is not None else apply_frac
                frac_already_in_place[code_std_flag]["duplicates"][reg][bldg] = [policy_key]
        else:
            frac_already_in_place[code_std_flag]["cum_fracs"][reg] = {
                bldg: {yr: impact_times_apply_frac[yr] for yr in apply_yrs}}
            # Record the jurisdiction of the policy that was represented
            policy_key = (jurisdiction, apply_frac) if jurisdiction is not None else apply_frac
            frac_already_in_place[code_std_flag]["duplicates"][reg] = {bldg: [policy_key]}

        return frac_already_in_place, impact_times_apply_frac

    def apply_code_bps_impacts(
            self, reg, bldg, vint, adopt_scheme, apply_yrs, onsite_times_apply_fracs,
            add_energy_times_apply_fracs, rel_elec_eff, prior_yr_rmv, m_cdbps,
            focus_yrs, res_focus, inc_capcost=False, end_yr_cap=None, e_unit=None, cool_unit=None):
        """Apply both onsite emissions and energy reduction impacts of code/BPS.

        Args:
            reg (str): Region name used for current mseg in Scout input/measure definitions.
            bldg (str): Building name used for current mseg in Scout input/measure definitions.
            vint (str): Vintage name used for current mseg in Scout input/measure definitions.
            adopt_scheme (string): Assumed consumer adoption scenario.
            apply_yrs (list): Applicable years range for code/BPS policy.
            apply_frac (float): Applicable portion of energy (or buildings) affected by code/BPS.
            onsite_reduce_frac (float or NoneType): Frac. of onsite emissions removed via code/BPS.
            rel_elec_eff (dict): Pre-determined relative unit-level relative efficiency given
                switch from fossil to electric equipment in given region/bldg/vint.
            added_energy_reduce_frac (float): Added portion of baseline energy use to remove to
                meet code/BPS.
            prior_yr_rmv (str): Year before policy goes into affect (all stock/energy/carbon/cost
                from this yr. is removed from policy impact in the case of new building additions.
            m_cdbps (object): Code or BPS measure data to modify to reflect specific policy impacts.
            focus_yrs (str): Years to report the output data for (can be full AEO range or trimmed).
            res_focus (str): Flag for whether current building type is residential (or not).
            inc_capcost (boolean): Flag for incremental efficiency cost counting.
            end_yr_cap (int or NoneType): Flag for end year cap on new building codes.
            e_unit (dict or NoneType): Per-unit electric capital cost of fuel switching benchmark
                measures (see sum_unit_elec_cost), by technology link and end use; when available,
                capital costs of units converted to electric are set directly from these unit
                costs rather than from a ratio of cumulative costs.
            cool_unit (dict or NoneType): Cooling performance and per-unit capital cost of the
                electric benchmark measures that replace cooling equipment paired with converted
                fossil heating equipment (see sum_unit_elec_cooling).
        """

        # Reset the record of units converted by the onsite reduction (stock) pass of the current
        # policy; this record is used to price converted units in the capital cost pass below,
        # and must not carry over from a previous policy
        self._cdbps_conv_units = {}
        # Set shorthands for applicable code/BPS measure region, building type/vintage, and end use
        # breakout categories; these will be updated as the measure is adjusted below
        cdbps_regs, cdbps_bldgs, cdbps_eus = [
            m_cdbps.reg_brk, m_cdbps.bldg_vnt_brk, m_cdbps.end_use_brk]
        # Set shorthand for code/BPS ComStock gap fraction attribute
        cdbps_gap_fracs = m_cdbps.gap_wts

        # Loop through all existing non-code/BPS measures that pertain to the current combination
        # of region, building type and vintage and adjust their data and the code/BPS measure data
        # to reflect the impacts of code/BPS policy; exclude data center measures
        for m in [m_s for m_s in self.measures if (
                "Data Centers" not in m_s.name and
                any([x in self.handyvars.out_break_czones[reg] for x in m_s.climate_zone]) and
                any([x in self.handyvars.out_break_bldgtypes[bldg] for x in m_s.bldg_type]) and
                vint in m_s.structure_type)]:

            # Set measure fuel, end use, and technology attributes for tracking fuel switching
            # and checking exogenous conversion rate coverage
            meas_fuel, meas_eus = [m.fuel_type["primary"], m.end_use["primary"]]
            m_tech = getattr(m, "technology", None)
            meas_tech = m_tech["primary"] if isinstance(m_tech, dict) else m_tech
            m_usr_opts = getattr(m, "usr_opts", {}) or {}
            if getattr(self.handyvars, "exog_rates", False):
                exog_eus = (
                    m_usr_opts.get("exog_hp_end_uses") or
                    getattr(self.handyvars, "conversion_eus", None) or
                    ["heating", "water heating", "drying", "cooking", "other"])
            else:
                exog_eus = None

            # Set shorthand for measure ComStock gap fraction attribute
            if hasattr(m, "gap_wts"):
                meas_gap_fracs = m.gap_wts
            else:
                meas_gap_fracs = None
            # Loop through metrics that are broken out in measure data. (Note that carbon costs are
            # not broken out/won't be adjusted)
            for brk_var in self.handyvars.brk_vars:
                # Map high-level cost variable to energy or capital cost vars in breakout data
                if isinstance(self.handyvars.brk_mast_map[brk_var], list):
                    mast_var, mast_sub_var = self.handyvars.brk_mast_map[brk_var]
                else:
                    mast_var, mast_sub_var = [self.handyvars.brk_mast_map[brk_var], False]
                # Shorthands for breakout baseline/efficient data for existing measures (all
                # post-competition)
                brk_dat_base, brk_dat_eff = [
                    m.markets[adopt_scheme]["competed"]["mseg_out_break"][brk_var][x] for
                    x in ["baseline", "efficient"]]
                # Shorthands for breakout efficient-captured data for existing measures (all
                # post-competition), if applicable
                if brk_var == "energy":
                    try:
                        brk_dat_eff_capt = \
                            m.markets[adopt_scheme][
                                "competed"]["mseg_out_break"]["energy"]["efficient-captured"]
                        # Recalculate efficient-captured-envelope data based on
                        # adjusted efficient captured data, if applicable
                        try:
                            # Check if efficient-captured-envelope data are in keys
                            brk_dat_eff_capt_env = m.markets[adopt_scheme][
                                "competed"]["mseg_out_break"]["energy"]["total"][
                                "efficient-captured-envelope"]
                        except KeyError:
                            brk_dat_eff_capt_env = None
                    except KeyError:
                        brk_dat_eff_capt, brk_dat_eff_capt_env = (None for n in range(2))
                else:
                    brk_dat_eff_capt, brk_dat_eff_capt_env = (None for n in range(2))

                # Shorthands for breakout base/eff data for code/BPS measure
                brk_dat_cdbps_base, brk_dat_cdbps_eff = [
                    m_cdbps.markets[adopt_scheme]["mseg_out_break"][brk_var][x] for x in [
                        "baseline", "efficient"]]
                # Pull shorthands for savings breakouts and high-level master markets/savings data
                # conditionally based on metric
                if brk_var == "stock":
                    # Breakouts for existing and code/BPS measure stock savings are not applicable
                    brk_dat_save, brk_dat_cdbps_save = (None for n in range(2))
                    # Shorthands for existing and code/BPS measure master base/eff markets data
                    mast_dat_base, mast_dat_cdbps_base = [
                        m.markets[adopt_scheme][
                            "competed"]["master_mseg"][mast_var]["total"]["all"],
                        m_cdbps.markets[adopt_scheme][
                            "master_mseg"][mast_var]["total"]["all"]]
                    mast_dat_eff, mast_dat_cdbps_eff = [
                        m.markets[adopt_scheme][
                            "competed"]["master_mseg"][mast_var]["total"]["measure"],
                        m_cdbps.markets[adopt_scheme]["master_mseg"][mast_var]["total"]["measure"]]
                    # Savings data are N/A for stock
                    mast_dat_save, mast_dat_cdbps_save = (None for n in range(2))
                else:
                    # Shorthand breakouts for existing and code/BPS measure energy/carb/ecost save
                    brk_dat_save, brk_dat_cdbps_save = [
                        m.markets[
                            adopt_scheme]["competed"]["mseg_out_break"][brk_var]["savings"],
                        m_cdbps.markets[adopt_scheme]["mseg_out_break"][brk_var]["savings"]]
                    # Shorthands for existing and code/BPS measure master markets/savings

                    # Non-cost high-level variables (stock/energy/carbon) do not have sub-variables
                    if not mast_sub_var:
                        mast_shrt, mast_shrt_cdbps = [
                            m.markets[adopt_scheme]["competed"]["master_mseg"][mast_var]["total"],
                            m_cdbps.markets[adopt_scheme]["master_mseg"][mast_var]["total"]]
                        save_shrt, save_shrt_cdbps = [
                            m.savings[adopt_scheme]["competed"][mast_var]["savings"],
                            m_cdbps.savings[adopt_scheme][mast_var]["savings"]]
                    # Cost variable has sub-variables (energy and possibly stock)
                    else:
                        mast_shrt, mast_shrt_cdbps = [
                            m.markets[adopt_scheme][
                                "competed"]["master_mseg"][mast_var][mast_sub_var]["total"],
                            m_cdbps.markets[adopt_scheme][
                                "master_mseg"][mast_var][mast_sub_var]["total"]]
                        save_shrt, save_shrt_cdbps = [
                            m.savings[adopt_scheme]["competed"][mast_sub_var]["cost savings"],
                            m_cdbps.savings[adopt_scheme][mast_sub_var]["cost savings"]]
                    mast_dat_base, mast_dat_cdbps_base = [
                        mast_shrt["baseline"], mast_shrt_cdbps["baseline"]]
                    mast_dat_eff, mast_dat_cdbps_eff = [
                        mast_shrt["efficient"], mast_shrt_cdbps["efficient"]]
                    mast_dat_save, mast_dat_cdbps_save = [save_shrt, save_shrt_cdbps]
                # Apply any onsite energy reduction (e.g., electrification) requirements,
                # leveraging data shorthands above
                if onsite_times_apply_fracs:
                    self.apply_onsite_reduce(
                        brk_dat_eff, brk_dat_eff_capt, brk_dat_eff_capt_env, brk_dat_base,
                        brk_dat_save, mast_dat_eff, mast_dat_base, mast_dat_save, brk_dat_cdbps_eff,
                        brk_dat_cdbps_base, brk_dat_cdbps_save, mast_dat_cdbps_eff,
                        mast_dat_cdbps_base, mast_dat_cdbps_save, reg, bldg, apply_yrs,
                        onsite_times_apply_fracs, rel_elec_eff[brk_var], prior_yr_rmv, brk_var,
                        cdbps_regs, cdbps_bldgs, cdbps_eus, focus_yrs, reg, bldg, vint, meas_fuel,
                        meas_eus, res_focus, meas_gap_fracs, cdbps_gap_fracs, adopt_scheme,
                        end_yr_cap=end_yr_cap, meas_tech=meas_tech, exog_eus=exog_eus,
                        meas_id=id(m),
                        e_unit=(self._e_unit_for_measure(e_unit, m)
                                if brk_var == "capital cost" else None),
                        cool_unit=self._cool_unit_for_measure(cool_unit, m))
                # Apply any additional energy reduction requirements, leveraging data shorthands
                # above. Note that stock and stock cost totals are currently unadjusted for energy
                # code reductions, such that per unit energy/carb/energy cost will be reduced and
                # per unit capital costs will remain the same
                elif brk_var not in ["stock", "capital cost"]:
                    # When capital costs are available in breakouts, account for additional costs
                    # of meeting energy codes/BPS
                    if brk_var == "energy" and "capital cost" in self.handyvars.brk_vars:
                        brk_dat_cdbps_capcost_base, brk_dat_cdbps_capcost_eff, \
                            brk_dat_cdbps_capcost_save = [m_cdbps.markets[adopt_scheme][
                                "mseg_out_break"]["capital cost"][x] for x in [
                                "baseline", "efficient", "savings"]]
                        mast_dat_cdbps_capcost_base, mast_dat_cdbps_capcost_eff = [
                            m_cdbps.markets[adopt_scheme]["master_mseg"]["cost"]["stock"][
                                "total"][x] for x in ["baseline", "efficient"]]
                        mast_dat_cdbps_capcost_save = \
                            m_cdbps.savings[adopt_scheme]["stock"]["cost savings"]
                    else:
                        brk_dat_cdbps_capcost_base, brk_dat_cdbps_capcost_eff, \
                            brk_dat_cdbps_capcost_save, mast_dat_cdbps_capcost_base, \
                            mast_dat_cdbps_capcost_eff, mast_dat_cdbps_capcost_save = (
                                False for n in range(6))
                    self.apply_energy_reduce(
                        brk_dat_eff, brk_dat_eff_capt, brk_dat_eff_capt_env, brk_dat_base,
                        brk_dat_save, mast_dat_eff, mast_dat_base, mast_dat_save, brk_dat_cdbps_eff,
                        brk_dat_cdbps_base, brk_dat_cdbps_save, mast_dat_cdbps_eff,
                        mast_dat_cdbps_base, mast_dat_cdbps_save, reg, bldg, apply_yrs,
                        add_energy_times_apply_fracs, prior_yr_rmv, cdbps_regs, cdbps_bldgs,
                        cdbps_eus, focus_yrs, brk_dat_cdbps_capcost_base, brk_dat_cdbps_capcost_eff,
                        brk_dat_cdbps_capcost_save, mast_dat_cdbps_capcost_base,
                        mast_dat_cdbps_capcost_eff, mast_dat_cdbps_capcost_save, inc_capcost,
                        meas_gap_fracs, cdbps_gap_fracs, end_yr_cap=end_yr_cap)

        return

    def apply_onsite_reduce(
            self,  brk_dat_eff, brk_dat_eff_capt, brk_dat_eff_capt_env, brk_dat_base, brk_dat_save,
            mast_dat_eff, mast_dat_base, mast_dat_save, brk_dat_cdbps_eff, brk_dat_cdbps_base,
            brk_dat_cdbps_save, mast_dat_cdbps_eff, mast_dat_cdbps_base, mast_dat_cdbps_save,
            reg, bldg, apply_yrs, onsite_times_apply_fracs, rel_elec_eff,
            prior_yr_rmv, var, cdbps_regs, cdbps_bldgs, cdbps_eus, focus_yrs, reg_in, bldg_in,
            vint_in, meas_fuel, meas_eus, res_focus, meas_gap_fracs, cdbps_gap_fracs, adopt_scheme,
            end_yr_cap=None, meas_tech=None, exog_eus=None, meas_id=None, e_unit=None,
            cool_unit=None):
        """Apply onsite emissions reductions required via code/BPS.

        Args:
            brk_dat_eff (dict): Efficient stock/energy/carbon/ecost breakouts for indiv. measure.
            brk_dat_eff_capt (dict): Efficient-captured energy breakouts for indiv. measure.
            brk_dat_eff_capt_env (dict): Efficient-captured-envelope breakouts for indiv. measure.
            brk_dat_base (dict): Baseline stock/energy/carbon/ecost breakouts for indiv. measure.
            brk_dat_save (dict): Energy/carbon/ecost savings breakouts for indiv. measure.
            mast_dat_eff (dict): Master efficient data for indiv. measure.
            mast_dat_base (dict): Master baseline data for indiv. measure.
            mast_dat_save (dict): Master savings data for indiv. measure.
            brk_dat_cdbps_eff (dict): Eff. stock/energy/carbon/cost breakouts for codes/BPS measure.
            brk_dat_cdbps_base (dict): Base stock/energy/carbon/cost breaks for codes/BPS measure.
            brk_dat_cdbps_save (dict): Energy/carbon/ecost savings breakouts for codes/BPS measure.
            mast_dat_cdbps_eff (dict): Master efficient data for codes/BPS measure.
            mast_dat_cdbps_base (dict): Master baseline data for codes/BPS measure.
            mast_dat_cdbps_save (dict): Master savings data for codes/BPS measure.
            reg (str): Region name used for current mseg in Scout breakout data.
            bldg (str): Building type and vintage uses for current mseg in breakout data.
            apply_yrs (list): Applicable years range for code/BPS policy.
            apply_frac (float): Applicable portion of energy (or buildings) affected by code/BPS.
            onsite_reduce_frac (float or NoneType): Frac. of onsite emissions removed via code/BPS.
            rel_elec_eff (dict): Pre-determined relative unit-level relative efficiency given
                switch from fossil to electric equipment in given region/bldg/vint.
            prior_yr_rmv (str): Year before policy goes into affect (all stock/energy/carbon/cost
                from this yr. is removed from policy impact in the case of new building additions.)
            var (string): Metric being updated (e.g., stock, energy, carbon, energy cost, cap cost).
            cdbps_regs (list): Applicable region categories for codes/BPS measure.
            cdbps_bldgs (list): Applicable building type/vintage categories for codes/BPS measure.
            cdbps_eus (list): Applicable end use categories for codes/BPS measure.
            focus_yrs (str): Years to report the output data for (can be full AEO range or trimmed).
            reg_in (str): Region name used for current mseg in Scout input/measure definitions.
            bldg_in (str): Building name used for current mseg in Scout input/measure definitions.
            vint_in (str): Vintage name used for current mseg in Scout input/measure definitions.
            meas_fuel (str): Measure fuel type (used to track fuel and/or technology switch to HPs).
            meas_eus (str): Measure end uses (used to track fuel and/or tech. switch to HPs).
            res_focus (str): Flag for whether current building type is residential (or not).
            meas_gap_fracs (dict or None): Measure ComStock gap shape weight.
            cdbps_gap_frac (dict): Code/BPS measure ComStock gap shape weight.
            adopt_scheme (string): Assumed consumer adoption scenario.
            end_yr_cap (int or NoneType): Flag for end year cap on new building codes.
            e_unit (dict or NoneType): Per-unit capital cost of electric benchmark measures by end
                use and year, for pricing converted units in the capital cost pass (None for all
                other metrics, or when unavailable, in which case the ratio approach is used).
            cool_unit (dict or NoneType): Cooling performance ratios (by metric) and cap. cost per
                converted heating unit of the electric benchmark measures that replace cooling
                equipment paired with the converted fossil heating equipment (None when
                unavailable, in which case the paired cooling equipment is left unchanged).
        """

        meas_is_wood_or_hp = (
            meas_tech is not None and (
                (isinstance(meas_tech, str) and (
                    "HP" in meas_tech or "stove (wood)" in meas_tech)) or
                (isinstance(meas_tech, list) and (
                    "stove (wood)" in meas_tech or
                    all(["HP" in str(t) for t in meas_tech])))))

        # Loop through all applicable end uses for the given region/building type/vintage breakout
        for eu in brk_dat_base[reg][bldg].keys():
            # Ensure that all electric unit performance data are complete/non-null for end use;
            # if not, move on to next end use
            if eu not in rel_elec_eff.keys():
                continue
            # Skip onsite code/BPS electrification for segments already governed by exogenous
            # conversion rates (which embed code/BPS switching shares from the source scenario)
            if exog_eus is not None and not meas_is_wood_or_hp:
                if (eu == "Heating (Equip.)" and "heating" in exog_eus) or \
                   (eu == "Cooling (Equip.)" and "heating" in exog_eus and
                        meas_eus is not None and "heating" in meas_eus) or \
                   (eu == "Water Heating" and "water heating" in exog_eus) or \
                   (eu == "Cooking" and "cooking" in exog_eus) or \
                   (eu == "Other" and meas_eus is not None and (
                       ("drying" in meas_eus and "drying" in exog_eus) or
                       (any([x in meas_eus for x in ["other", "unspecified"]]) and
                           "other" in exog_eus))):
                    continue
            # If no fuel breakouts are present for the given end use, no onsite reductions
            # are reflected b/c there is no opportunity for electrification/onsite reductions
            if self.handyvars.aeo_years[0] in brk_dat_base[reg][bldg][eu].keys():
                continue
            # Reflect onsite fuel reductions/conversions to electricity when applicable.
            else:
                # Set electric and non-electric keys
                elec_key = "Electric"
                nelec_keys = [
                    x for x in brk_dat_base[reg][bldg][eu].keys() if x != elec_key]
                # Reflect onsite reductions/conversions in breakout and master data for both
                # the existing measure and the codes/BPS measure
                for fossil_fuel in nelec_keys:
                    # Ensure that terminal node w/ year keys is reached under fuel type
                    if self.handyvars.aeo_years[0] in brk_dat_base[reg][bldg][eu][
                            fossil_fuel].keys():
                        # For new building codes, onsite reductions apply only to the stock/energy/
                        # carbon/cost from new buildings constructed after the starting year and
                        # not to buildings that were constructed after the starting year in the
                        # model time horizon (classified as 'new' in Scout) but before the starting
                        # year of the code provision. Set inapplicable result for base/eff case.
                        non_ht_stk_trk = (
                            getattr(self, "_cdbps_non_ht_stk_conv", None)
                            if (var == "stock" and "Heating" not in eu and meas_id is not None)
                            else None)
                        stk_conv_prev = (
                            non_ht_stk_trk.setdefault((meas_id, reg, bldg, eu, fossil_fuel), {})
                            if non_ht_stk_trk is not None else None)
                        if prior_yr_rmv:
                            na_eff = max(0, (
                                brk_dat_eff[reg][bldg][eu][fossil_fuel][prior_yr_rmv] -
                                (stk_conv_prev.get(prior_yr_rmv, 0) if stk_conv_prev else 0)))
                        else:
                            na_eff = 0
                        # Set portion of segment that the policy applies to; when end_yr_cap is set
                        # on a new-building code, post-cutoff years retain the [start_yr, end_yr]
                        # cohort without converting additional new construction after end_yr
                        eff_by_yr = brk_dat_eff[reg][bldg][eu][fossil_fuel]
                        elig_convert = {}
                        for yr in apply_yrs:
                            cap_yr = (end_yr_cap if (end_yr_cap and int(yr) > int(end_yr_cap))
                                      else yr)
                            eff_yr = max(0, (
                                eff_by_yr[yr] - (stk_conv_prev.get(yr, 0) if stk_conv_prev else 0)))
                            eff_cap = max(0, (
                                eff_by_yr[cap_yr] -
                                (stk_conv_prev.get(cap_yr, 0) if stk_conv_prev else 0)))
                            ref_eff = min(eff_yr, eff_cap)
                            elig_convert[yr] = (ref_eff - na_eff) if na_eff < ref_eff else 0
                        # Pull number of converted fossil units (units that would have otherwise
                        # remained with the fossil fuel in the efficient case) and converted energy/
                        # carbon/cost totals for all applicable years of code/BPS. Note that
                        # converted units are subject to the onsite reduction fraction, which may be
                        # specified as less than 100% (e.g., to represent a 'soft' onsite
                        # restriction where a builder has a strong financial incentive to electrify
                        # but is not 100% required to do so by the regulation); also subject to
                        # applicability fraction, which can be used to represent, e.g., sub-state/
                        # local codes that affect a percentage of the state's energy use. Remove
                        # inapplicable portion of stock/energy/carbon/cost from result (see
                        # 'prior_yr_rmv').
                        convert_fossil = {
                            yr: elig_convert[yr] * onsite_times_apply_fracs[yr] for yr in apply_yrs}
                        # Ensure that converted fossil fuel energy never exceeds fossil fuel
                        # available to be converted in the baseline case in each year
                        for yr in convert_fossil.keys():
                            avail_base = max(0, (
                                brk_dat_base[reg][bldg][eu][fossil_fuel][yr] -
                                (stk_conv_prev.get(yr, 0) if stk_conv_prev else 0)))
                            if convert_fossil[yr] > avail_base:
                                convert_fossil[yr] = avail_base
                        # Amount removed from the baseline case node of the existing measure;
                        # defaults to the same amount as removed from the efficient case node (see
                        # capital cost handling below for the exception)
                        rm_base = convert_fossil
                        # In the stock pass, record the number of converted units and the fraction
                        # of the efficient-case stock node that they represent, for use in pricing
                        # the converted units in the subsequent capital cost pass for this same
                        # policy/measure/segment
                        if var == "stock" and meas_id is not None:
                            conv_units_rec = getattr(self, "_cdbps_conv_units", None)
                            if conv_units_rec is None:
                                conv_units_rec = {}
                                self._cdbps_conv_units = conv_units_rec
                            conv_rec = {}
                            for yr in apply_yrs:
                                stk_avail = max(0, (
                                    eff_by_yr[yr] -
                                    (stk_conv_prev.get(yr, 0) if stk_conv_prev else 0)))
                                conv_rec[yr] = (
                                    convert_fossil[yr],
                                    min(1.0, convert_fossil[yr] / stk_avail) if stk_avail > 0
                                    else 0.0)
                            conv_units_rec[(meas_id, reg, bldg, eu, fossil_fuel)] = conv_rec
                        if stk_conv_prev is not None:
                            for yr in [a_y for a_y in apply_yrs if a_y in focus_yrs]:
                                stk_conv_prev[yr] = stk_conv_prev.get(yr, 0) + convert_fossil[yr]
                        # If applicable, reflect effect of codes/BPS conversions on electric
                        # equipment conversion shares after competition
                        if var == "stock" and self.handyvars.conversion_fracs and \
                            not meas_is_wood_or_hp and \
                            adopt_scheme == "Max adoption potential" and any([
                                x in self.handyvars.out_break_enduses[eu]
                                for x in self.handyvars.conversion_eus + ["unspecified"]]):
                            for yr in apply_yrs:
                                # Set end use and fuel type
                                eu_in = self.handyvars.out_break_enduses[eu]
                                # Manage cases where multiple detailed end uses match the
                                # higher-level end-use breakout of the codes/BPS calculations
                                if len(eu_in) > 1:
                                    if "secondary heating" in eu_in:
                                        eu_in = "heating"
                                    elif any([x in eu_in for x in ["other", "unspecified"]]):
                                        eu_matches = [x for x in eu_in if x in meas_eus]
                                        if not eu_matches:
                                            continue
                                        eu_in = ("other" if eu_matches[0] == "unspecified"
                                                 else eu_matches[0])
                                    else:
                                        raise ValueError("Unable to determine end use to assign "
                                                         "conversions, given multiple candidates: "
                                                         + str(eu_in))
                                else:
                                    eu_in = "other" if eu_in[0] == "unspecified" else eu_in[0]
                                if eu_in not in self.handyvars.conversion_eus:
                                    continue
                                # Fuel types in conversion factors are consistent with those
                                # in code/BPS output breakouts, but are reported in lower case
                                ft_out = fossil_fuel.lower()
                                # Find higher-level residential vs. commercial building type for
                                # current mseg
                                if res_focus:
                                    bldg_type = "residential"
                                else:
                                    bldg_type = "commercial"
                                # Add to reported total conversion numbers
                                self.handyvars.conversion_fracs["total"][reg_in][bldg_type][
                                    ft_out][eu_in][vint_in][yr]["converted"] += convert_fossil[yr]

                        # Record conversions across measure variables. Only record stock conversions
                        # for the heating end use, which is considered a default "anchor" use to
                        # avoid issues interpreting stock totals for these measures when they apply
                        # to several end use techs.
                        if var != "stock" or "Heating" in eu:
                            # When looping through energy data, check to ensure that relative
                            # performance of electric vs. fossil-based equipment is always less than
                            # 1; if not, throw error.
                            for yr in apply_yrs:
                                if var == "energy" and not isinstance(
                                    rel_elec_eff[eu][yr], numpy.ndarray) and \
                                    rel_elec_eff[eu][yr] > 1 or isinstance(
                                        rel_elec_eff[eu][yr], numpy.ndarray) and \
                                        any(rel_elec_eff[eu][yr] > 1):
                                    raise ValueError(
                                        "Conversion to electric tech. at relative efficiency of >1 "
                                        "(" + str(rel_elec_eff[eu][yr]) + ") for year " + yr +
                                        " in region " + reg + ", building type " +
                                        bldg + " and end use " + eu)
                            # Determine the added electric energy from converted fossil units. For
                            # accounting purposes, set the baseline for converted units to the same
                            # efficiency as the fossil units. Converted units are assessed an
                            # efficient-case performance improvement consistent with switching to a
                            # minimum level of comparable electric equipment performance on the
                            # market in a given year (calculated previously).
                            added_elec_base = {yr: convert_fossil[yr] * 1 for yr in apply_yrs}
                            added_elec_eff = {
                                yr: convert_fossil[yr] * rel_elec_eff[eu][yr] for yr in apply_yrs}
                            # Capital cost of converted units: price the converted units directly
                            # at the unit cost of the electric benchmark measure for the same
                            # technology class (which includes any incentives and electric upgrade
                            # costs). The converted share of each of the existing measure's
                            # capital cost nodes is removed from the node itself (such that the
                            # baseline and efficient nodes each keep their own cost basis); the
                            # code/BPS measure carries the removed baseline cost as its baseline,
                            # and the units converted x electric unit cost as its efficient cost.
                            # Fall back to the ratio approach when unit cost data or records of the
                            # converted units are unavailable for the segment.
                            if var == "capital cost" and e_unit is not None and \
                                    meas_id is not None:
                                e_unit_eu = e_unit.get(eu)
                                conv_rec = (getattr(self, "_cdbps_conv_units", None) or {}).get(
                                    (meas_id, reg, bldg, eu, fossil_fuel))
                                if e_unit_eu is not None and conv_rec is not None:
                                    cap_eff_nd = brk_dat_eff[reg][bldg][eu][fossil_fuel]
                                    cap_base_nd = brk_dat_base[reg][bldg][eu][fossil_fuel]
                                    convert_fossil = {
                                        yr: conv_rec[yr][1] * cap_eff_nd[yr] for yr in apply_yrs}
                                    rm_base = {
                                        yr: conv_rec[yr][1] * cap_base_nd[yr] for yr in apply_yrs}
                                    added_elec_base = {yr: rm_base[yr] for yr in apply_yrs}
                                    # Price only the units added in each year at that year's unit
                                    # cost, and accumulate over time (the units converted in a
                                    # given year are the cumulative total of those converted by
                                    # that year). When the converted units fall (e.g.,
                                    # due to competition transfers of the underlying stock), cost
                                    # is removed at the average price already paid for the units
                                    # held, such that the cost always tracks the units in place.
                                    added_elec_eff = self._price_added_units(
                                        {yr: conv_rec[yr][0] for yr in apply_yrs}, e_unit_eu,
                                        apply_yrs)
                            # Shorthand for code/BPS savings breakout data to update (if applicable,
                            # note that the stock metric won't have this), distinguished
                            # by the same fuels as for the base/eff data above
                            if brk_dat_cdbps_save is not None:
                                brk_dat_cdbps_save_bfuel = \
                                    brk_dat_cdbps_save[reg][bldg][eu][fossil_fuel]
                                brk_dat_cdbps_save_efuel = \
                                    brk_dat_cdbps_save[reg][bldg][eu][elec_key]
                            # Check if code/BPS measure breakout data have not already been updated/
                            # added to for current region/bldg/vint/end use/fuel; if not, initialize
                            # these data as zero
                            # Initialize baseline data
                            if len(brk_dat_cdbps_base[reg][bldg][eu][fossil_fuel].keys()) == 0:
                                for yr in focus_yrs:
                                    brk_dat_cdbps_base[reg][bldg][eu][fossil_fuel][yr] = 0
                                # Initialize gap fractions if needed
                                if meas_gap_fracs and bldg in meas_gap_fracs.keys() and \
                                        bldg not in cdbps_gap_fracs.keys():
                                    cdbps_gap_fracs[bldg] = {
                                        "total": {yr: 0 for yr in focus_yrs},
                                        "gap": {yr: 0 for yr in focus_yrs}}
                            # Initialize efficient data
                            if len(brk_dat_cdbps_eff[reg][bldg][eu][elec_key].keys()) == 0:
                                for yr in focus_yrs:
                                    brk_dat_cdbps_eff[reg][bldg][eu][elec_key][yr] = 0
                            # Initialize savings data (if applicable to variable)
                            if brk_dat_cdbps_save is not None:
                                if len(brk_dat_cdbps_save_bfuel.keys()) == 0:
                                    for yr in focus_yrs:
                                        brk_dat_cdbps_save_bfuel[yr] = 0
                                if len(brk_dat_cdbps_save_efuel.keys()) == 0:
                                    for yr in focus_yrs:
                                        brk_dat_cdbps_save_efuel[yr] = 0
                            # Check if code/BPS measure master base/eff and savings have not already
                            # been updated/added to for current region/bldg/vint/end use/fuel; if
                            # not, initialize these data as zero
                            if len(mast_dat_cdbps_base.keys()) == 0:
                                for yr in focus_yrs:
                                    mast_dat_cdbps_base[yr], mast_dat_cdbps_eff[yr] = (
                                        0 for n in range(2))
                                    # Initialize savings data if applicable
                                    if mast_dat_cdbps_save is not None:
                                        mast_dat_cdbps_save[yr] = 0
                            # Update both the existing measure and code/BPS measure data to reflect
                            # the effect of the onsite emission reduction policy
                            for yr in [a_y for a_y in apply_yrs if a_y in focus_yrs]:
                                # Remove stock/energy/carbon/cost from the fossil breakout and
                                # master data of the existing measure
                                brk_dat_base[reg][bldg][eu][fossil_fuel][yr] -= \
                                    rm_base[yr]
                                brk_dat_eff[reg][bldg][eu][fossil_fuel][yr] -= \
                                    convert_fossil[yr]
                                # Update efficient-captured energy breakout (if available) to ensure
                                # that its level never surpasses that of the adjusted-down efficient
                                # energy use result
                                if brk_dat_eff_capt and (brk_dat_eff_capt[reg][bldg][
                                        eu][fossil_fuel][yr] > brk_dat_eff[reg][bldg][
                                        eu][fossil_fuel][yr]):
                                    # Record original ratio of efficient-captured-envelope to total
                                    # efficient-captured energy such that it is preserved with any
                                    # adjustments below; set to None if not applicable
                                    if brk_dat_eff_capt_env:
                                        capt_env_eqp_ratio = (
                                            brk_dat_eff_capt_env[reg][bldg][eu][fossil_fuel][yr] /
                                            brk_dat_eff_capt[reg][bldg][eu][
                                                fossil_fuel][yr])
                                    else:
                                        capt_env_eqp_ratio = None
                                    # Adjust efficient-captured
                                    brk_dat_eff_capt[reg][bldg][eu][fossil_fuel][yr] = \
                                        brk_dat_eff[reg][bldg][eu][fossil_fuel][yr]
                                    # Adjust efficient-captured-envelope if necessary
                                    if capt_env_eqp_ratio:
                                        brk_dat_eff_capt_env[reg][bldg][eu][fossil_fuel][yr] = \
                                            brk_dat_eff_capt[reg][bldg][eu][
                                                fossil_fuel][yr] * capt_env_eqp_ratio
                                mast_dat_base[yr] -= rm_base[yr]
                                mast_dat_eff[yr] -= convert_fossil[yr]
                                # Note: no change to original measure savings (additional savings
                                # from conversion are accounted for in the codes/BPS measures)

                                # Add stock/energy/carbon/cost to the fossil/electric breakout and
                                # master data for the codes/BPS measure
                                brk_dat_cdbps_base[reg][bldg][eu][fossil_fuel][yr] += \
                                    added_elec_base[yr]  # This will be fossil
                                # Adjust gap fractions if needed
                                if meas_gap_fracs and bldg in meas_gap_fracs.keys() and \
                                        bldg in cdbps_gap_fracs.keys():
                                    cdbps_gap_fracs[bldg]["total"][yr] += added_elec_base[yr]
                                    cdbps_gap_fracs[bldg]["gap"][yr] += (
                                        added_elec_base[yr] * meas_gap_fracs[bldg][yr])
                                brk_dat_cdbps_eff[reg][bldg][eu][elec_key][yr] += \
                                    added_elec_eff[yr]  # This will be electric
                                # Only update savings breakout data if applicable
                                if brk_dat_cdbps_save is not None:
                                    brk_dat_cdbps_save_bfuel[yr] += added_elec_base[yr]
                                    brk_dat_cdbps_save_efuel[yr] -= added_elec_eff[yr]
                                mast_dat_cdbps_base[yr] += added_elec_base[yr]
                                mast_dat_cdbps_eff[yr] += added_elec_eff[yr]
                                # Only update master savings data if applicable
                                if mast_dat_cdbps_save is not None:
                                    mast_dat_cdbps_save[yr] += (
                                        added_elec_base[yr] - added_elec_eff[yr])

                            # If calculations have proceeded to this point, append to measure
                            # category data
                            for cdbps_orig, cdbps_update in zip(
                                    [cdbps_regs, cdbps_bldgs, cdbps_eus],
                                    [reg, bldg, eu]):
                                if cdbps_update not in cdbps_orig:
                                    cdbps_orig.append(cdbps_update)

        # Cooling equipment paired with converted fossil heating equipment (e.g., the AC that goes
        # with a furnace) is replaced by the electric equipment (heat pump) the heating equipment is
        # converted to; convert the paired cooling equipment's cost and energy along with it
        if cool_unit is not None and var != "stock" and meas_id is not None and \
                not meas_is_wood_or_hp:
            self.apply_linked_cooling_conversion(
                var, reg, bldg, apply_yrs, focus_yrs, meas_id, cool_unit, brk_dat_eff,
                brk_dat_eff_capt, brk_dat_eff_capt_env, brk_dat_base, mast_dat_eff, mast_dat_base,
                brk_dat_cdbps_eff, brk_dat_cdbps_base, brk_dat_cdbps_save, mast_dat_cdbps_eff,
                mast_dat_cdbps_base, mast_dat_cdbps_save, cdbps_regs, cdbps_bldgs, cdbps_eus,
                meas_gap_fracs, cdbps_gap_fracs)

    def apply_linked_cooling_conversion(
            self, var, reg, bldg, apply_yrs, focus_yrs, meas_id, cool_unit, brk_dat_eff,
            brk_dat_eff_capt, brk_dat_eff_capt_env, brk_dat_base, mast_dat_eff, mast_dat_base,
            brk_dat_cdbps_eff, brk_dat_cdbps_base, brk_dat_cdbps_save, mast_dat_cdbps_eff,
            mast_dat_cdbps_base, mast_dat_cdbps_save, cdbps_regs, cdbps_bldgs, cdbps_eus,
            meas_gap_fracs, cdbps_gap_fracs):
        """Convert cooling equipment paired with converted fossil heating equipment.

        Notes:
            Fossil heating equipment that is converted to electric by code/BPS is typically paired
            with electric cooling equipment (e.g., a furnace with an AC) in the same measure, and
            is replaced by a heat pump that serves both end uses. The cost of the heat pump is
            counted in the heating end use, such that the paired cooling equipment is also removed
            by the conversion. The share of the measure's cooling end use data that corresponds to
            the converted heating units is therefore moved to the code/BPS measure: its cost is
            removed from the efficient case and replaced with the (typically zero) cost of the
            benchmark heat pump's cooling end use, and its energy is set to the cooling energy of
            the benchmark heat pump relative to the cooling equipment it replaces.

        Args:
            var (str): Metric being updated (energy, carbon, energy cost, or capital cost).
            reg (str): Region name used for current mseg in Scout breakout data.
            bldg (str): Building type and vintage name used for current mseg in breakout data.
            apply_yrs (list): Applicable years range for code/BPS policy.
            focus_yrs (list): Years to report the output data for.
            meas_id (int): Identifier of the existing measure the conversions are recorded for.
            cool_unit (dict): Cooling performance ratios and capital cost per converted heating
                unit of the electric benchmark (see sum_unit_elec_cooling).
            brk_dat_eff (dict): Efficient breakouts for the existing measure.
            brk_dat_eff_capt (dict): Efficient-captured energy breakouts for the existing measure.
            brk_dat_eff_capt_env (dict): Efficient-captured-envelope breakouts for the measure.
            brk_dat_base (dict): Baseline breakouts for the existing measure.
            mast_dat_eff (dict): Master efficient data for the existing measure.
            mast_dat_base (dict): Master baseline data for the existing measure.
            brk_dat_cdbps_eff (dict): Efficient breakouts for the code/BPS measure.
            brk_dat_cdbps_base (dict): Baseline breakouts for the code/BPS measure.
            brk_dat_cdbps_save (dict): Savings breakouts for the code/BPS measure (None if N/A).
            mast_dat_cdbps_eff (dict): Master efficient data for the code/BPS measure.
            mast_dat_cdbps_base (dict): Master baseline data for the code/BPS measure.
            mast_dat_cdbps_save (dict): Master savings data for the code/BPS measure (None if N/A).
            cdbps_regs (list): Applicable region categories for codes/BPS measure.
            cdbps_bldgs (list): Applicable building type/vintage categories for codes/BPS measure.
            cdbps_eus (list): Applicable end use categories for codes/BPS measure.
            meas_gap_fracs (dict or None): Measure ComStock gap shape weight.
            cdbps_gap_fracs (dict): Code/BPS measure ComStock gap shape weight.
        """

        cool_eu, heat_eu, elec_key = ["Cooling (Equip.)", "Heating (Equip.)", "Electric"]
        first_yr = self.handyvars.aeo_years[0]
        # Existing measure data for the paired cooling equipment: both fuel breakouts and an
        # electric node are required
        try:
            eff_nd, base_nd = [x[reg][bldg][cool_eu][elec_key] for x in [brk_dat_eff, brk_dat_base]]
        except KeyError:
            return
        if first_yr not in eff_nd.keys() or first_yr not in base_nd.keys():
            return
        # Fraction of the measure's heating units converted (across fossil fuels), by year
        recs = [v for k, v in (getattr(self, "_cdbps_conv_units", None) or {}).items() if (
            k[0] == meas_id and k[1] == reg and k[2] == bldg and k[3] == heat_eu)]
        if not recs:
            return
        conv_units, conv_frac = ({}, {})
        for yr in apply_yrs:
            units = sum(r[yr][0] for r in recs)
            avail = sum(r[yr][0] / r[yr][1] for r in recs if r[yr][1] > 0)
            conv_units[yr] = units
            conv_frac[yr] = min(1.0, units / avail) if avail > 0 else 0.0
        # Determine the amounts removed from the existing measure and added to the code/BPS measure
        if var == "capital cost":
            cost_unit = cool_unit.get("capital cost")
            if cost_unit is None:
                return
            rm_base = {yr: conv_frac[yr] * base_nd[yr] for yr in apply_yrs}
            convert = {yr: conv_frac[yr] * eff_nd[yr] for yr in apply_yrs}
            added_base = dict(rm_base)
            added_eff = self._price_added_units(conv_units, cost_unit, apply_yrs)
        else:
            ratio = cool_unit.get("ratio", {}).get(var)
            if ratio is None:
                return
            convert = {yr: conv_frac[yr] * eff_nd[yr] for yr in apply_yrs}
            rm_base = dict(convert)
            added_base = dict(convert)
            added_eff = {yr: convert[yr] * ratio[yr] for yr in apply_yrs}
        # Initialize code/BPS measure data for the cooling end use, if needed
        if len(brk_dat_cdbps_base[reg][bldg][cool_eu][elec_key].keys()) == 0:
            for yr in focus_yrs:
                brk_dat_cdbps_base[reg][bldg][cool_eu][elec_key][yr] = 0
        if len(brk_dat_cdbps_eff[reg][bldg][cool_eu][elec_key].keys()) == 0:
            for yr in focus_yrs:
                brk_dat_cdbps_eff[reg][bldg][cool_eu][elec_key][yr] = 0
        if brk_dat_cdbps_save is not None and len(
                brk_dat_cdbps_save[reg][bldg][cool_eu][elec_key].keys()) == 0:
            for yr in focus_yrs:
                brk_dat_cdbps_save[reg][bldg][cool_eu][elec_key][yr] = 0
        if len(mast_dat_cdbps_base.keys()) == 0:
            for yr in focus_yrs:
                mast_dat_cdbps_base[yr], mast_dat_cdbps_eff[yr] = (0 for n in range(2))
                if mast_dat_cdbps_save is not None:
                    mast_dat_cdbps_save[yr] = 0
        for yr in [a_y for a_y in apply_yrs if a_y in focus_yrs]:
            # Remove the converted share from the existing measure
            base_nd[yr] -= rm_base[yr]
            eff_nd[yr] -= convert[yr]
            # Keep efficient-captured energy (if available) from exceeding the adjusted efficient
            # energy use, preserving the ratio of captured envelope energy
            if brk_dat_eff_capt and brk_dat_eff_capt[reg][bldg][cool_eu][elec_key][yr] > eff_nd[yr]:
                capt_nd = brk_dat_eff_capt[reg][bldg][cool_eu][elec_key]
                capt_env_ratio = (
                    brk_dat_eff_capt_env[reg][bldg][cool_eu][elec_key][yr] / capt_nd[yr]
                    if brk_dat_eff_capt_env and capt_nd[yr] != 0 else None)
                capt_nd[yr] = eff_nd[yr]
                if capt_env_ratio:
                    brk_dat_eff_capt_env[reg][bldg][cool_eu][elec_key][yr] = \
                        capt_nd[yr] * capt_env_ratio
            mast_dat_base[yr] -= rm_base[yr]
            mast_dat_eff[yr] -= convert[yr]
            # Add the converted share to the code/BPS measure
            brk_dat_cdbps_base[reg][bldg][cool_eu][elec_key][yr] += added_base[yr]
            brk_dat_cdbps_eff[reg][bldg][cool_eu][elec_key][yr] += added_eff[yr]
            if meas_gap_fracs and bldg in meas_gap_fracs.keys() and bldg in cdbps_gap_fracs.keys():
                cdbps_gap_fracs[bldg]["total"][yr] += added_base[yr]
                cdbps_gap_fracs[bldg]["gap"][yr] += added_base[yr] * meas_gap_fracs[bldg][yr]
            if brk_dat_cdbps_save is not None:
                brk_dat_cdbps_save[reg][bldg][cool_eu][elec_key][yr] += (
                    added_base[yr] - added_eff[yr])
            mast_dat_cdbps_base[yr] += added_base[yr]
            mast_dat_cdbps_eff[yr] += added_eff[yr]
            if mast_dat_cdbps_save is not None:
                mast_dat_cdbps_save[yr] += added_base[yr] - added_eff[yr]
        for cdbps_orig, cdbps_update in zip(
                [cdbps_regs, cdbps_bldgs, cdbps_eus], [reg, bldg, cool_eu]):
            if cdbps_update not in cdbps_orig:
                cdbps_orig.append(cdbps_update)

    @staticmethod
    def _price_added_units(units, unit_cost, apply_yrs):
        """Calculate the cumulative cost of converted units, pricing only units added each year.

        Units added in a given year are priced at that year's unit cost, so a change in unit cost
        does not re-price units converted earlier. When the converted units fall, cost is removed
        at the average price already paid for the units held, such that cost tracks units in place.

        Args:
            units (dict): Cumulative converted units by year.
            unit_cost (dict): Unit cost by year.
            apply_yrs (list): Applicable years (ascending).

        Returns:
            Cumulative cost of the converted units by year.
        """
        cost, cum_cost, held_units = {}, 0.0, 0.0
        for yr in apply_yrs:
            units_yr = units[yr]
            if units_yr > held_units:
                cum_cost += (units_yr - held_units) * unit_cost[yr]
            elif units_yr < held_units:
                cum_cost *= (units_yr / held_units)
            held_units = units_yr
            cost[yr] = cum_cost
        return cost

    def apply_energy_reduce(
            self, brk_dat_eff, brk_dat_eff_capt, brk_dat_eff_capt_env, brk_dat_base, brk_dat_save,
            mast_dat_eff, mast_dat_base, mast_dat_save, brk_dat_cdbps_eff, brk_dat_cdbps_base,
            brk_dat_cdbps_save, mast_dat_cdbps_eff, mast_dat_cdbps_base, mast_dat_cdbps_save,
            reg, bldg, apply_yrs, add_energy_times_apply_fracs, prior_yr_rmv,
            cdbps_regs, cdbps_bldgs, cdbps_eus, focus_yrs, brk_dat_cdbps_capcost_base,
            brk_dat_cdbps_capcost_eff, brk_dat_cdbps_capcost_save, mast_dat_cdbps_capcost_base,
            mast_dat_cdbps_capcost_eff, mast_dat_cdbps_capcost_save, inc_capcost,
            meas_gap_fracs, cdbps_gap_fracs, end_yr_cap=None):
        """Apply additional energy reduction impacts needed to meet code/BPS.

        Args:
            brk_dat_eff (dict): Efficient stock/energy/carbon/ecost breakouts for indiv. measure.
            brk_dat_eff_capt (dict): Efficient-captured energy breakouts for indiv. measure.
            brk_dat_eff_capt_env (dict): Efficient-captured-envelope breakouts for indiv. measure.
            brk_dat_base (dict): Baseline stock/energy/carbon/ecost breakouts for indiv. measure.
            brk_dat_save (dict): Energy/carbon/ecost savings breakouts for indiv. measure.
            mast_dat_eff (dict): Master efficient data for indiv. measure.
            mast_dat_base (dict): Master baseline data for indiv. measure.
            mast_dat_save (dict): Master savings data for indiv. measure.
            brk_dat_cdbps_eff (dict): Eff. stock/energy/carbon/cost breakouts for codes/BPS measure.
            brk_dat_cdbps_base (dict): Base stock/energy/carbon/cost breaks for codes/BPS measure.
            brk_dat_cdbps_save (dict): Energy/carbon/ecost savings breakouts for codes/BPS measure.
            mast_dat_cdbps_eff (dict): Master efficient data for codes/BPS measure.
            mast_dat_cdbps_base (dict): Master baseline data for codes/BPS measure.
            mast_dat_cdbps_save (dict): Master savings data for codes/BPS measure.
            reg (str): Region name used for current mseg in Scout breakout data.
            bldg (str): Building type and vintage uses for current mseg in breakout data.
            apply_yrs (list): Applicable years range for code/BPS policy.
            apply_frac (float): Applicable portion of energy (or buildings) affected by code/BPS.
            added_energy_reduce_frac (float): Added portion of baseline energy use to remove to
                meet code/BPS.
            prior_yr_rmv (str): Year before policy goes into affect (all energy/carbon/cost
                from this yr. is removed from policy impact in the case of new building additions.)
            cdbps_regs (list): Applicable region categories for codes/BPS measure.
            cdbps_bldgs (list): Applicable building type/vintage categories for codes/BPS measure.
            cdbps_eus (list): Applicable end use categories for codes/BPS measure.
            focus_yrs (str): Years to report the output data for (can be full AEO range or trimmed).
            meas_gap_fracs (dict or None): Measure ComStock gap shape weight.
            cdbps_gap_frac (dict): Code/BPS measure ComStock gap shape weight.
            end_yr_cap (int or NoneType): Flag for end year cap on new building codes.
        """

        # Loop through all end uses for the given region and building type/vintage breakout
        for eu in brk_dat_base[reg][bldg].keys():
            # If applicable, restrict efficient-captured data to region, vintage, and end use
            try:
                # Efficient-captured
                brk_dat_eff_capt_eu = brk_dat_eff_capt[reg][bldg][eu]
                try:
                    # Efficient-captured-envelope
                    brk_dat_eff_capt_env_eu = brk_dat_eff_capt_env[reg][bldg][eu]
                except TypeError:
                    brk_dat_eff_capt_env_eu = None
            except TypeError:
                brk_dat_eff_capt_eu, brk_dat_eff_capt_env_eu = (None for n in range(2))
            # Handle fuel breakouts vs. no fuel breakouts; ensure that terminal node w/
            # projection year keys is reached in either case
            if self.handyvars.aeo_years[0] in \
                    brk_dat_base[reg][bldg][eu].keys():
                # If applicable, set capital cost breakouts to use in function inputs
                if brk_dat_cdbps_capcost_base is not False:
                    brk_dat_cdbps_capcost_base_reg_bldg_eu, brk_dat_cdbps_capcost_eff_reg_bldg_eu, \
                        brk_dat_cdbps_capcost_save_reg_bldg_eu = [
                            brk_dat_cdbps_capcost_base[reg][bldg][eu],
                            brk_dat_cdbps_capcost_eff[reg][bldg][eu],
                            brk_dat_cdbps_capcost_save[reg][bldg][eu]]
                else:
                    brk_dat_cdbps_capcost_base_reg_bldg_eu, \
                        brk_dat_cdbps_capcost_eff_reg_bldg_eu, \
                        brk_dat_cdbps_capcost_save_reg_bldg_eu = (
                            False for n in range(3))

                # Update energy data to reflect policy
                self.adjust_data(
                    brk_dat_eff[reg][bldg][eu],
                    brk_dat_eff_capt_eu, brk_dat_eff_capt_env_eu,
                    brk_dat_base[reg][bldg][eu],
                    brk_dat_save[reg][bldg][eu],
                    mast_dat_eff, mast_dat_base, mast_dat_save,
                    brk_dat_cdbps_eff[reg][bldg][eu],
                    brk_dat_cdbps_base[reg][bldg][eu],
                    brk_dat_cdbps_save[reg][bldg][eu],
                    mast_dat_cdbps_eff, mast_dat_cdbps_base, mast_dat_cdbps_save,
                    reg, bldg, eu, apply_yrs, add_energy_times_apply_fracs,
                    prior_yr_rmv, cdbps_regs, cdbps_bldgs, cdbps_eus, focus_yrs,
                    brk_dat_cdbps_capcost_base_reg_bldg_eu,
                    brk_dat_cdbps_capcost_eff_reg_bldg_eu,
                    brk_dat_cdbps_capcost_save_reg_bldg_eu,
                    mast_dat_cdbps_capcost_base, mast_dat_cdbps_capcost_eff,
                    mast_dat_cdbps_capcost_save, inc_capcost, meas_gap_fracs, cdbps_gap_fracs,
                    end_yr_cap=end_yr_cap)
            else:
                # Loop through fuel types under end use breakout
                for fuel in brk_dat_base[reg][bldg][eu].keys():
                    # Ensure that terminal node w/ year keys is reached under fuel type
                    if self.handyvars.aeo_years[0] in \
                            brk_dat_base[reg][bldg][eu][fuel].keys():
                        # If applicable, restrict efficient-captured data to region, vintage, end
                        # use, and fuel
                        try:
                            # Efficient-captured
                            brk_dat_eff_capt_eu_fuel = \
                                brk_dat_eff_capt[reg][bldg][eu][fuel]
                            try:
                                # Efficient-captured-envelope
                                brk_dat_eff_capt_env_eu_fuel = \
                                    brk_dat_eff_capt_env[reg][bldg][eu][fuel]
                            except TypeError:
                                brk_dat_eff_capt_env_eu_fuel = None
                        except TypeError:
                            brk_dat_eff_capt_eu_fuel, brk_dat_eff_capt_env_eu_fuel = (
                                None for n in range(2))
                        # If applicable, set capital cost breakouts to use in function inputs
                        if brk_dat_cdbps_capcost_base is not False:
                            brk_dat_cdbps_capcost_base_reg_bldg_eu_fuel, \
                                brk_dat_cdbps_capcost_eff_reg_bldg_eu_fuel, \
                                brk_dat_cdbps_capcost_save_reg_bldg_eu_fuel = [
                                    brk_dat_cdbps_capcost_base[reg][bldg][eu][fuel],
                                    brk_dat_cdbps_capcost_eff[reg][bldg][eu][fuel],
                                    brk_dat_cdbps_capcost_save[reg][bldg][eu][fuel]]
                        else:
                            brk_dat_cdbps_capcost_base_reg_bldg_eu_fuel, \
                                brk_dat_cdbps_capcost_eff_reg_bldg_eu_fuel, \
                                brk_dat_cdbps_capcost_save_reg_bldg_eu_fuel = (
                                    False for n in range(3))
                        # Update energy data to reflect policy
                        self.adjust_data(
                            brk_dat_eff[reg][bldg][eu][fuel],
                            brk_dat_eff_capt_eu_fuel, brk_dat_eff_capt_env_eu_fuel,
                            brk_dat_base[reg][bldg][eu][fuel],
                            brk_dat_save[reg][bldg][eu][fuel],
                            mast_dat_eff, mast_dat_base, mast_dat_save,
                            brk_dat_cdbps_eff[reg][bldg][eu][fuel],
                            brk_dat_cdbps_base[reg][bldg][eu][fuel],
                            brk_dat_cdbps_save[reg][bldg][eu][fuel],
                            mast_dat_cdbps_eff, mast_dat_cdbps_base, mast_dat_cdbps_save,
                            reg, bldg, eu, apply_yrs, add_energy_times_apply_fracs, prior_yr_rmv,
                            cdbps_regs, cdbps_bldgs, cdbps_eus, focus_yrs,
                            brk_dat_cdbps_capcost_base_reg_bldg_eu_fuel,
                            brk_dat_cdbps_capcost_eff_reg_bldg_eu_fuel,
                            brk_dat_cdbps_capcost_save_reg_bldg_eu_fuel,
                            mast_dat_cdbps_capcost_base, mast_dat_cdbps_capcost_eff,
                            mast_dat_cdbps_capcost_save, inc_capcost,
                            meas_gap_fracs, cdbps_gap_fracs, end_yr_cap=end_yr_cap)

    def adjust_data(self, brk_dat_eff, brk_dat_eff_capt, brk_dat_eff_capt_env, brk_dat_base,
                    brk_dat_save, mast_dat_eff, mast_dat_base, mast_dat_save, brk_dat_cdbps_eff,
                    brk_dat_cdbps_base, brk_dat_cdbps_save, mast_dat_cdbps_eff, mast_dat_cdbps_base,
                    mast_dat_cdbps_save, reg, bldg, eu, apply_yrs,
                    add_energy_times_apply_fracs, prior_yr_rmv, cdbps_regs,
                    cdbps_bldgs, cdbps_eus, focus_yrs, brk_dat_cdbps_capcost_base,
                    brk_dat_cdbps_capcost_eff, brk_dat_cdbps_capcost_save,
                    mast_dat_cdbps_capcost_base, mast_dat_cdbps_capcost_eff,
                    mast_dat_cdbps_capcost_save, inc_capcost, meas_gap_fracs, cdbps_gap_fracs,
                    end_yr_cap=None):
        """Make the actual adjustments to reflect additional energy reductions to meet code/BPS.

        brk_dat_eff (dict): Efficient stock/energy/carbon/ecost breakouts for indiv. measure.
        brk_dat_eff_capt (dict): Efficient-captured energy breakouts for indiv. measure.
        brk_dat_eff_capt_env (dict): Efficient-captured-envelope breakouts for indiv. measure.
        brk_dat_base (dict): Baseline stock/energy/carbon/ecost breakouts for indiv. measure.
        brk_dat_save (dict): Energy/carbon/ecost savings breakouts for indiv. measure.
        mast_dat_eff (dict): Master efficient data for indiv. measure.
        mast_dat_base (dict): Master baseline data for indiv. measure.
        mast_dat_save (dict): Master savings data for indiv. measure.
        brk_dat_cdbps_eff (dict): Eff. stock/energy/carbon/cost breakouts for codes/BPS measure.
        brk_dat_cdbps_base (dict): Base stock/energy/carbon/cost breaks for codes/BPS measure.
        brk_dat_cdbps_save (dict): Energy/carbon/ecost savings breakouts for codes/BPS measure.
        mast_dat_cdbps_eff (dict): Master efficient data for codes/BPS measure.
        mast_dat_cdbps_base (dict): Master baseline data for codes/BPS measure.
        mast_dat_cdbps_save (dict): Master savings data for codes/BPS measure.
        reg (str): Region name used for current mseg in Scout breakout data.
        bldg (str): Building type and vintage uses for current mseg in breakout data.
        eu (str): End use for current mseg in breakout data.
        apply_yrs (list): Applicable years range for code/BPS policy.
        apply_frac (float): Applicable portion of energy (or buildings) affected by code/BPS.
        added_energy_reduce_frac (float): Added portion of baseline energy use to remove to
            meet code/BPS.
        prior_yr_rmv (str): Year before policy goes into affect (all energy/carbon/cost
            from this yr. is removed from policy impact in the case of new building additions.)
        cdbps_regs (list): Applicable region categories for codes/BPS measure.
        cdbps_bldgs (list): Applicable building type/vintage categories for codes/BPS measure.
        cdbps_eus (list): Applicable end use categories for codes/BPS measure.
        focus_yrs (str): Years to report the output data for (can be full AEO range or trimmed).
        meas_gap_fracs (dict or None): Measure ComStock gap shape weight.
        cdbps_gap_frac (dict): Code/BPS measure ComStock gap shape weight.
        end_yr_cap (int or NoneType): Flag for end year cap on new building codes.
        """

        # Determine energy/carbon/cost data that should be removed from the additional energy
        # savings impacts (relevant to codes for new buildings built in years before code went
        # into effect); uniquely determined for baseline vs. efficient case
        if prior_yr_rmv:
            na_base = brk_dat_base[prior_yr_rmv]
        else:
            na_base = 0
        # Determine absolute energy/carbon/ecost reductions that result from the additional
        # energy reductions required in the code/BPS; when end_yr_cap is set on a new-building
        # code, post-cutoff years retain the [start_yr, end_yr] cohort reduction
        reduce_base_to_meet_thres = {}
        for yr in self.handyvars.aeo_years:
            if yr in apply_yrs:
                cap_yr = end_yr_cap if (end_yr_cap and int(yr) > int(end_yr_cap)) else yr
                ref_base = min(brk_dat_base[yr], brk_dat_base[cap_yr])
                reduce_base_to_meet_thres[yr] = (
                    (ref_base - na_base) * add_energy_times_apply_fracs[yr]
                    if na_base < ref_base else 0)
            else:
                reduce_base_to_meet_thres[yr] = 0

        # Initialize incremental capital costs to add to meet additional reduction in energy use;
        # these are filled in below from the baseline reduction that is actually applied
        if brk_dat_cdbps_capcost_base is not False:
            add_cost_to_meet_thres = {yr: 0 for yr in self.handyvars.aeo_years}
        else:
            add_cost_to_meet_thres = False

        # Reflect reductions as removals from the original measure breakout and master data
        for yr in apply_yrs:
            # No further adjustment for years in which the baseline energy use is already negative
            # (this may occur in some edge "unspecified" cases in the underlying AEO data)
            if brk_dat_base[yr] <= 0:
                reduce_base_to_meet_thres[yr] = 0
                continue
            # Set the segment of the baseline market to remove to meet threshold; ensure this never
            # pushes baseline result below zero
            if (brk_dat_base[yr] - reduce_base_to_meet_thres[yr]) >= 0:
                reduction_base_yr = reduce_base_to_meet_thres[yr]
            else:
                reduction_base_yr = brk_dat_base[yr]
            # Cost of the additional reduction follows the baseline reduction actually applied
            if add_cost_to_meet_thres is not False:
                add_cost_to_meet_thres[yr] = reduction_base_yr * inc_capcost[yr]
            # Set segment of efficient market to remove to meet threshold; ensure this never
            # pushes efficient result below zero
            if (brk_dat_eff[yr] - reduce_base_to_meet_thres[yr]) >= 0:
                reduction_eff_yr = reduce_base_to_meet_thres[yr]
            else:
                reduction_eff_yr = brk_dat_eff[yr]
            # Update baseline and efficient breakouts to remove additional savings
            brk_dat_base[yr], brk_dat_eff[yr] = [
                (brk[yr] - reduction) for brk, reduction in zip(
                    [brk_dat_base, brk_dat_eff], [reduction_base_yr, reduction_eff_yr])]

            # Update efficient-captured energy breakout (if available) to ensure that its level
            # never surpasses that of the adjusted-down efficient energy use result
            if brk_dat_eff_capt and brk_dat_eff_capt[yr] > brk_dat_eff[yr]:
                # Record original ratio of efficient-captured-envelope to total efficient-captured
                # energy such that it is preserved with any adjustments below; set to None if
                # not applicable
                if brk_dat_eff_capt_env:
                    capt_env_eqp_ratio = brk_dat_eff_capt_env[yr] / brk_dat_eff_capt[yr]
                else:
                    capt_env_eqp_ratio = None
                # Adjust efficient-captured
                brk_dat_eff_capt[yr] = brk_dat_eff[yr]
                # Adjust efficient-captured-envelope if necessary
                if capt_env_eqp_ratio:
                    brk_dat_eff_capt_env[yr] = brk_dat_eff_capt[yr] * capt_env_eqp_ratio

            brk_dat_save[yr] = (brk_dat_base[yr] - brk_dat_eff[yr])
            # Update baseline and efficient master dicts to remove additional savings
            mast_dat_base[yr], mast_dat_eff[yr] = [
                (mast_dat[yr] - reduction) for mast_dat, reduction in zip(
                    [mast_dat_base, mast_dat_eff], [reduction_base_yr, reduction_eff_yr])]
            mast_dat_save[yr] = mast_dat_base[yr] - mast_dat_eff[yr]

        # Add reduced baseline segment to code/BPS measure breakouts and master data; note that
        # since the whole codes/BPS portion of the segment is removed, efficient segment values
        # are set to zero to reflect the correct savings amounts

        # Initialize baseline breakout data if needed
        if len(brk_dat_cdbps_base.keys()) == 0:
            for yr in focus_yrs:
                brk_dat_cdbps_base[yr] = reduce_base_to_meet_thres[yr]
                # Set added capital costs to zero in baseline
                if brk_dat_cdbps_capcost_base is not False and add_cost_to_meet_thres is not False:
                    brk_dat_cdbps_capcost_base[yr] = 0
        # Add to baseline breakout data if already initialized
        else:
            # All of removed baseline segment adds to savings
            for yr in focus_yrs:
                brk_dat_cdbps_base[yr] += reduce_base_to_meet_thres[yr]

        # Initialize gap fractions if needed
        if (meas_gap_fracs is not None) and (bldg in meas_gap_fracs.keys()) and (
                bldg not in cdbps_gap_fracs.keys()):
            cdbps_gap_fracs[bldg] = {
                "total": {yr: reduce_base_to_meet_thres[yr] for yr in focus_yrs},
                "gap": {yr: reduce_base_to_meet_thres[yr] * meas_gap_fracs[bldg][yr]
                        for yr in focus_yrs}}
        # Add to gap fractions if needed
        elif (meas_gap_fracs is not None) and (bldg in meas_gap_fracs.keys()):
            cdbps_gap_fracs[bldg]["total"] = {
                yr: cdbps_gap_fracs[bldg]["total"][yr] + reduce_base_to_meet_thres[yr]
                for yr in focus_yrs}
            cdbps_gap_fracs[bldg]["gap"] = {
                yr: cdbps_gap_fracs[bldg]["gap"][yr] + (
                    reduce_base_to_meet_thres[yr] * meas_gap_fracs[bldg][yr]) for yr in focus_yrs}
        # Initialize efficient breakout data if needed as zero; since this is always zero for
        # codes/BPS measures, no subsequent update is needed
        if len(brk_dat_cdbps_eff.keys()) == 0:
            for yr in focus_yrs:
                # Set efficient case to zero
                brk_dat_cdbps_eff[yr] = 0
                # Set added capital costs to the full incremental cost in efficient case
                if brk_dat_cdbps_capcost_eff is not False and add_cost_to_meet_thres is not False:
                    brk_dat_cdbps_capcost_eff[yr] = add_cost_to_meet_thres[yr]
        elif brk_dat_cdbps_capcost_eff is not False and add_cost_to_meet_thres is not False:
            for yr in focus_yrs:
                brk_dat_cdbps_capcost_eff[yr] += add_cost_to_meet_thres[yr]

        # Initialize savings breakout data if needed
        if len(brk_dat_cdbps_save.keys()) == 0:
            for yr in focus_yrs:
                brk_dat_cdbps_save[yr] = reduce_base_to_meet_thres[yr]
                # Set added cap costs savings (baseline less efficient; baseline cost is zero)
                if brk_dat_cdbps_capcost_save is not False and add_cost_to_meet_thres is not False:
                    brk_dat_cdbps_capcost_save[yr] = -add_cost_to_meet_thres[yr]
        else:
            for yr in focus_yrs:
                brk_dat_cdbps_save[yr] += reduce_base_to_meet_thres[yr]
                # Added capital costs reduce savings (baseline cost is zero)
                if brk_dat_cdbps_capcost_save is not False and add_cost_to_meet_thres is not False:
                    brk_dat_cdbps_capcost_save[yr] -= add_cost_to_meet_thres[yr]

        # Initialize code/BPS master data if it hasn't already been added to, otherwise add to it

        # Initialize baseline and efficient master data if needed
        if len(mast_dat_cdbps_base.keys()) == 0:
            for yr in focus_yrs:
                # Additional reductions are zero in years outside the applicable year window
                if yr in apply_yrs:
                    mast_dat_cdbps_base[yr] = reduce_base_to_meet_thres[yr]
                else:
                    mast_dat_cdbps_base[yr] = 0
                # Efficient
                mast_dat_cdbps_eff[yr] = 0
        # Add to baseline master data if already initialized
        else:
            for yr in focus_yrs:
                mast_dat_cdbps_base[yr] += reduce_base_to_meet_thres[yr]
        # Calculate master savings data
        for yr in focus_yrs:
            mast_dat_cdbps_save[yr] = (mast_dat_cdbps_base[yr] - mast_dat_cdbps_eff[yr])

        # Update code/BPS master capital cost data if available
        if mast_dat_cdbps_capcost_base is not False and add_cost_to_meet_thres is not False:
            if len(mast_dat_cdbps_capcost_base.keys()) == 0:
                for yr in focus_yrs:
                    mast_dat_cdbps_capcost_base[yr] = 0.0
                    mast_dat_cdbps_capcost_eff[yr] = add_cost_to_meet_thres[yr]
            else:
                for yr in focus_yrs:
                    mast_dat_cdbps_capcost_eff[yr] += add_cost_to_meet_thres[yr]
            for yr in focus_yrs:
                mast_dat_cdbps_capcost_save[yr] = (
                    mast_dat_cdbps_capcost_base[yr] - mast_dat_cdbps_capcost_eff[yr]
                )

        # If calculations have proceeded to this point, append to measure category data
        for cdbps_orig, cdbps_update in zip([
                cdbps_regs, cdbps_bldgs, cdbps_eus], [reg, bldg, eu]):
            if cdbps_update not in cdbps_orig:
                cdbps_orig.append(cdbps_update)

    def sum_unit_elec_data(self, reg, bldg, vint, adopt_scheme, apply_yrs):
        """Find relative performance improvement by end use from min. efficiency electrification.

        Args:
            reg (str): Region name used in Scout input measure definitions for current mseg.
            bldg (str): Building type name used in Scout input measure defs. for current mseg.
            vint (str): Building vintage name used in Scout input measure defs. for current mseg.
            adopt_scheme (string): Assumed consumer adoption scenario.
            apply_yrs (list): Applicable years range for code/BPS policy.

        Returns:
            Sums of electric (efficient-case) and fossil (baseline-case) stock/energy/cost/carbon
            data by end use, pulled from benchmark minimum efficiency measures in the analysis that
            represent each end use and are applicable to the current region, building, type, and
            vintage being assessed for the code/BPS policy in applicable years for policy.
        """

        # Initialize set of metrics to sum breakout data for.
        metrics = self.handyvars.brk_vars
        # Initialize electric and fossil equipment performance data, broken out by metric
        rel_elec_eff_init = {
            "electric": {var: {} for var in metrics},
            "fossil": {var: {} for var in metrics}}
        # Determine the measures in the current analysis to use as benchmarks for relative
        # performance gains from minimum efficiency electrification. Choose all measures that fuel
        # switch to an electric technology at a minimum electric efficiency level and apply to the
        # current region and building type, and that are on the market by the time the code/BPS
        # policy goes into effect.
        unit_elec_meas_reg_bldg = [m for m in self.measures if (
            m.fuel_switch_to == "electricity" and (m.min_eff_elec_flag is not None or any(
                x in m.name for x in ["Min.", "min.", "Minimum", "minimum"])) and
            any([x in self.handyvars.out_break_czones[reg] for x in m.climate_zone]) and
            any([x in self.handyvars.out_break_bldgtypes[bldg] for x in m.bldg_type]) and
            vint in m.structure_type)]
        all_elec_fs_meas = [m for m in self.measures if (
            m.fuel_switch_to == "electricity" and
            any([x in self.handyvars.out_break_czones[reg] for x in m.climate_zone]) and
            any([x in self.handyvars.out_break_bldgtypes[bldg] for x in m.bldg_type]) and
            vint in m.structure_type)]
        # If no relevant measure benchmarks were discovered, throw an error to prevent
        # further processing of this function (handled in the code block the function is called
        # within)
        if len(unit_elec_meas_reg_bldg) == 0 and len(all_elec_fs_meas) == 0:
            raise ValueError

        def _accum_meas_eu(m, eu_filter=None, adjust_backup=False):
            brk_dat = m.markets[adopt_scheme]["uncompeted"]["mseg_out_break"]
            first_yr = self.handyvars.aeo_years[0]
            # For dual-fuel (Pt. FS) fallback measures, compute the electric load share
            # (1 - backup_fuel_fraction) by end use and year so unit HP efficiency is unskewed
            elec_load_share = {}
            if adjust_backup and getattr(m, "backup_fuel_fraction", None):
                for eu in brk_dat["energy"]["baseline"][reg][bldg].keys():
                    if eu_filter is not None and eu not in eu_filter:
                        continue
                    e_base = brk_dat["energy"]["baseline"][reg][bldg][eu]
                    e_eff = brk_dat["energy"]["efficient"][reg][bldg][eu]
                    s_base = brk_dat["stock"]["baseline"][reg][bldg][eu]
                    s_eff = brk_dat["stock"]["efficient"][reg][bldg][eu]
                    if first_yr in e_base.keys() or "Electric" not in s_eff.keys() or \
                            first_yr not in s_eff["Electric"].keys():
                        continue
                    nelec_f = [
                        f for f in e_base.keys()
                        if f != "Electric" and first_yr in e_base[f].keys()]
                    elec_load_share[eu] = {}
                    for yr in apply_yrs:
                        sm = s_eff["Electric"][yr]
                        sb = sum(s_base[f][yr] for f in nelec_f if yr in s_base.get(f, {}))
                        eb = sum(e_base[f][yr] for f in nelec_f)
                        ec = sum(
                            max(0.0, e_base[f][yr] - e_eff.get(f, {}).get(yr, 0))
                            for f in nelec_f)
                        if sm != 0 and sb != 0 and eb != 0:
                            elec_load_share[eu][yr] = (ec / sm) / (eb / sb)
                        else:
                            elec_load_share[eu][yr] = 1.0

            for met in metrics:
                for eu in brk_dat[met]["baseline"][reg][bldg].keys():
                    if eu_filter is not None and eu not in eu_filter:
                        continue
                    if eu not in rel_elec_eff_init["electric"][met].keys():
                        rel_elec_eff_init["electric"][met][eu], \
                            rel_elec_eff_init["fossil"][met][eu] = (
                                {yr: 0 for yr in self.handyvars.aeo_years} for n in range(2))
                    brk_dat_eu_base, brk_dat_eu_eff = [
                        brk_dat[met][x][reg][bldg][eu] for x in ["baseline", "efficient"]]
                    if first_yr in brk_dat_eu_base.keys():
                        continue
                    elec_key = "Electric"
                    nelec_keys = [x for x in brk_dat_eu_base.keys() if x != elec_key]
                    if elec_key in brk_dat_eu_eff.keys() and \
                            first_yr in brk_dat_eu_eff[elec_key].keys():
                        shares_eu = elec_load_share.get(eu)
                        for yr in apply_yrs:
                            sh = shares_eu.get(yr, 1.0) if shares_eu is not None else 1.0
                            if shares_eu is not None and sh <= 0:
                                continue
                            elec_val = brk_dat_eu_eff[elec_key][yr]
                            if shares_eu is not None and met in [
                                    "energy", "carbon", "energy cost"]:
                                elec_val = elec_val / sh
                            rel_elec_eff_init["electric"][met][eu][yr] += elec_val
                            for fuel in nelec_keys:
                                if first_yr in brk_dat_eu_base[fuel].keys():
                                    rel_elec_eff_init["fossil"][met][eu][yr] += \
                                        brk_dat_eu_base[fuel][yr]

        # Loop through primary minimum-efficiency benchmark measures first
        for m in unit_elec_meas_reg_bldg:
            _accum_meas_eu(m, eu_filter=None, adjust_backup=True)

        # For any end use lacking minimum-efficiency electric benchmarks (e.g., dual-fuel-only
        # sensitivity scenarios), fall back to active electric fuel-switching measures for that
        # end use, preferring standalone ESTAR measures when available
        first_yr = self.handyvars.aeo_years[0]
        candidate_eus = set()
        for m in all_elec_fs_meas:
            stk_base = m.markets[adopt_scheme]["uncompeted"][
                "mseg_out_break"]["stock"]["baseline"][reg][bldg]
            stk_eff = m.markets[adopt_scheme]["uncompeted"][
                "mseg_out_break"]["stock"]["efficient"][reg][bldg]
            for eu in stk_base.keys():
                if first_yr in stk_base[eu].keys():
                    continue
                if "Electric" in stk_eff[eu].keys() and \
                        first_yr in stk_eff[eu]["Electric"].keys() and \
                        any(stk_eff[eu]["Electric"][yr] > 0 for yr in apply_yrs):
                    candidate_eus.add(eu)

        missing_eus = {
            eu for eu in candidate_eus
            if eu not in rel_elec_eff_init["electric"]["stock"] or
            all(rel_elec_eff_init["electric"]["stock"][eu][yr] == 0 for yr in apply_yrs)}

        for eu in sorted(missing_eus):
            eu_meas = [
                m for m in all_elec_fs_meas
                if "Electric" in m.markets[adopt_scheme]["uncompeted"][
                    "mseg_out_break"]["stock"]["efficient"][reg][bldg].get(eu, {}) and
                first_yr in m.markets[adopt_scheme]["uncompeted"][
                    "mseg_out_break"]["stock"]["efficient"][reg][bldg][eu]["Electric"] and
                any(m.markets[adopt_scheme]["uncompeted"][
                    "mseg_out_break"]["stock"]["efficient"][reg][bldg][eu]["Electric"][yr] > 0
                    for yr in apply_yrs)]
            standalone_estar = [
                m for m in eu_meas
                if not getattr(m, "contributing_ECMs", None) and "ESTAR" in m.name]
            standalone_any = [
                m for m in eu_meas if not getattr(m, "contributing_ECMs", None)]
            chosen = (
                standalone_estar if standalone_estar else
                (standalone_any if standalone_any else eu_meas))
            for m in chosen:
                _accum_meas_eu(m, eu_filter={eu}, adjust_backup=True)

        return rel_elec_eff_init

    def sum_unit_elec_cost(self, reg, bldg, vint, adopt_scheme, apply_yrs):
        """Find per-unit capital costs of electric fuel switching benchmarks by technology class.

        The capital cost of units converted to electric by code/BPS onsite emissions reductions is
        set from the unit cost (efficient-case electric capital cost per unit of efficient-case
        electric stock, taken from the same breakout node, such that cost and stock bases always
        match) of benchmark fuel switching measures for the same class of baseline technology.
        These unit costs reflect any incentives and electric upgrade costs applied to the measure.

        Benchmarks are chosen separately for each technology class (the 'htcl_tech_link' of the
        measure), end use, and year range: minimum efficiency electric measures when available,
        otherwise ENERGY STAR level measures, otherwise any other standalone fuel switching measure
        in the class. A pooled set of unit costs across all classes is also returned, for use when
        no benchmark exists for the technology class of the measure being converted.

        Args:
            reg (str): Region name used in Scout input measure definitions for current mseg.
            bldg (str): Building type name used in Scout input measure defs. for current mseg.
            vint (str): Building vintage name used in Scout input measure defs. for current mseg.
            adopt_scheme (string): Assumed consumer adoption scenario.
            apply_yrs (list): Applicable years range for code/BPS policy.

        Returns:
            Dict with 'by_link' (technology class -> end use -> year -> unit cost) and 'pooled'
            (end use -> year -> unit cost), or None if capital costs are not reported.
        """
        if "capital cost" not in self.handyvars.brk_vars:
            return None
        aeo_years = self.handyvars.aeo_years
        first_yr = aeo_years[0]
        elec_key = "Electric"

        cands = [m for m in self.measures if (
            m.fuel_switch_to == "electricity" and not getattr(m, "contributing_ECMs", None) and
            "Data Centers" not in m.name and
            any([x in self.handyvars.out_break_czones[reg] for x in m.climate_zone]) and
            any([x in self.handyvars.out_break_bldgtypes[bldg] for x in m.bldg_type]) and
            vint in m.structure_type)]

        # Sum efficient-case electric capital cost and stock by group (technology class or
        # pooled), end use, and benchmark tier
        sums = {}
        for m in cands:
            brk_dat = m.markets[adopt_scheme]["uncompeted"]["mseg_out_break"]
            try:
                cap_eff = brk_dat["capital cost"]["efficient"][reg][bldg]
                stk_eff = brk_dat["stock"]["efficient"][reg][bldg]
            except KeyError:
                continue
            link = getattr(m, "htcl_tech_link", None) or None
            tier = self._elec_benchmark_tier(m)
            for eu in cap_eff.keys():
                if eu not in stk_eff.keys() or first_yr in cap_eff[eu].keys():
                    continue
                cap_node, stk_node = [x[eu].get(elec_key) for x in (cap_eff, stk_eff)]
                if not cap_node or not stk_node or first_yr not in cap_node.keys() or \
                        first_yr not in stk_node.keys():
                    continue
                for grp in ([link, "pooled"] if link else ["pooled"]):
                    tot = sums.setdefault((grp, eu), {}).setdefault(tier, {
                        "cap": {yr: 0 for yr in aeo_years}, "stk": {yr: 0 for yr in aeo_years}})
                    for yr in aeo_years:
                        tot["cap"][yr] += cap_node.get(yr, 0)
                        tot["stk"][yr] += stk_node.get(yr, 0)

        # Finalize unit costs from the lowest tier with electric stock in the applicable years
        out = {"by_link": {}, "pooled": {}}
        for (grp, eu), tiers in sums.items():
            for tier in sorted(tiers.keys()):
                tot = tiers[tier]
                if not any(tot["stk"][yr] > 0 for yr in apply_yrs):
                    continue
                valid = {yr: tot["cap"][yr] / tot["stk"][yr] for yr in aeo_years
                         if tot["stk"][yr] > 0}
                # Fill years without stock using the nearest year with valid data
                unit_cost = {}
                for yr in aeo_years:
                    if yr in valid:
                        unit_cost[yr] = valid[yr]
                    else:
                        near = sorted(valid.keys(), key=lambda v: abs(int(v) - int(yr)))[0]
                        unit_cost[yr] = valid[near]
                if grp == "pooled":
                    out["pooled"][eu] = unit_cost
                else:
                    out["by_link"].setdefault(grp, {})[eu] = unit_cost
                break
        return out

    @staticmethod
    def _elec_benchmark_tier(m):
        """Rank a fuel switching measure as an electric benchmark (lower is preferred).

        Args:
            m (object): Fuel switching measure.

        Returns:
            0 for minimum efficiency measures, 1 for ENERGY STAR measures, and 2 otherwise.
        """
        if m.min_eff_elec_flag is not None or any(
                x in m.name for x in ["Min.", "min.", "Minimum", "minimum"]):
            return 0
        return 1 if "ESTAR" in m.name else 2

    def sum_unit_elec_cooling(self, reg, bldg, vint, adopt_scheme, apply_yrs):
        """Find cooling performance and cost of electric benchmarks that replace paired cooling.

        Fossil heating equipment converted to electric by code/BPS is typically paired with cooling
        equipment (e.g., a furnace and AC) that the electric benchmark (a heat pump) also replaces.
        For each technology class (htcl_tech_link), this finds, from benchmark fuel switching
        measures chosen as in sum_unit_elec_cost, (1) the efficient-case electric energy, carbon,
        and energy cost of the cooling end use relative to the baseline-case values for the cooling
        equipment replaced, and (2) the efficient-case capital cost of the cooling end use per
        converted heating unit (zero when the cost of the heat pump is counted in heating). Only
        benchmarks that report cooling energy for the replaced cooling equipment are used.

        Args:
            reg (str): Region name used in Scout input measure definitions for current mseg.
            bldg (str): Building type name used in Scout input measure defs. for current mseg.
            vint (str): Building vintage name used in Scout input measure defs. for current mseg.
            adopt_scheme (string): Assumed consumer adoption scenario.
            apply_yrs (list): Applicable years range for code/BPS policy.

        Returns:
            Dict with 'by_link' (technology class -> dict) and 'pooled' (dict), each with 'ratio'
            (metric -> year -> relative cooling performance, no higher than 1) and 'capital cost'
            (year -> cost per converted heating unit; absent when capital costs are not reported),
            or None if no benchmark with cooling is available.
        """
        aeo_years = self.handyvars.aeo_years
        first_yr = aeo_years[0]
        elec_key, cool_eu, heat_eu = ["Electric", "Cooling (Equip.)", "Heating (Equip.)"]
        ratio_vars = [v for v in ["energy", "carbon", "energy cost"] if
                      v in self.handyvars.brk_vars]
        cost_var = "capital cost" in self.handyvars.brk_vars

        def _node(brk_dat, var, case):
            try:
                nd = brk_dat[var][case][reg][bldg][cool_eu][elec_key]
            except KeyError:
                return None
            return nd if first_yr in nd.keys() else None

        cands = [m for m in self.measures if (
            m.fuel_switch_to == "electricity" and not getattr(m, "contributing_ECMs", None) and
            "Data Centers" not in m.name and
            any([x in self.handyvars.out_break_czones[reg] for x in m.climate_zone]) and
            any([x in self.handyvars.out_break_bldgtypes[bldg] for x in m.bldg_type]) and
            vint in m.structure_type)]
        sums = {}
        for m in cands:
            brk_dat = m.markets[adopt_scheme]["uncompeted"]["mseg_out_break"]
            # Benchmark must report the cooling equipment it replaces (baseline) and its own cooling
            base_nds = {v: _node(brk_dat, v, "baseline") for v in ratio_vars}
            eff_nds = {v: _node(brk_dat, v, "efficient") for v in ratio_vars}
            if not ratio_vars or any(base_nds[v] is None or eff_nds[v] is None for v in ratio_vars):
                continue
            try:
                stk_nd = brk_dat["stock"]["efficient"][reg][bldg][heat_eu][elec_key]
            except KeyError:
                continue
            if first_yr not in stk_nd.keys():
                continue
            cap_nd = _node(brk_dat, "capital cost", "efficient") if cost_var else None
            link = getattr(m, "htcl_tech_link", None) or None
            tier = self._elec_benchmark_tier(m)
            for grp in ([link, "pooled"] if link else ["pooled"]):
                tot = sums.setdefault(grp, {}).setdefault(tier, {
                    "base": {v: {yr: 0 for yr in aeo_years} for v in ratio_vars},
                    "eff": {v: {yr: 0 for yr in aeo_years} for v in ratio_vars},
                    "cap": {yr: 0 for yr in aeo_years}, "stk": {yr: 0 for yr in aeo_years}})
                for yr in aeo_years:
                    for v in ratio_vars:
                        tot["base"][v][yr] += base_nds[v].get(yr, 0)
                        tot["eff"][v][yr] += eff_nds[v].get(yr, 0)
                    tot["stk"][yr] += stk_nd.get(yr, 0)
                    if cap_nd is not None:
                        tot["cap"][yr] += cap_nd.get(yr, 0)

        def _fill(valid):
            return {yr: (valid[yr] if yr in valid else valid[sorted(
                valid.keys(), key=lambda v: abs(int(v) - int(yr)))[0]]) for yr in aeo_years}

        out = {"by_link": {}, "pooled": None}
        for grp, tiers in sums.items():
            for tier in sorted(tiers.keys()):
                tot = tiers[tier]
                if not any(tot["stk"][yr] > 0 and all(
                        tot["base"][v][yr] > 0 for v in ratio_vars) for yr in apply_yrs):
                    continue
                res = {"ratio": {v: _fill({
                    yr: min(1.0, tot["eff"][v][yr] / tot["base"][v][yr]) for yr in aeo_years
                    if tot["base"][v][yr] > 0}) for v in ratio_vars}}
                if cost_var:
                    res["capital cost"] = _fill({
                        yr: tot["cap"][yr] / tot["stk"][yr] for yr in aeo_years
                        if tot["stk"][yr] > 0})
                if grp == "pooled":
                    out["pooled"] = res
                else:
                    out["by_link"][grp] = res
                break
        return out if (out["by_link"] or out["pooled"]) else None

    @staticmethod
    def _cool_unit_for_measure(cool_unit, m):
        """Select cooling benchmark data that match a measure's technology class.

        Args:
            cool_unit (dict or NoneType): Output of sum_unit_elec_cooling.
            m (object): Existing measure whose fossil heating use is converted by code/BPS.

        Returns:
            Cooling benchmark data for the technology class of the measure where available and
            pooled data otherwise; None if unavailable.
        """
        if not cool_unit:
            return None
        link = getattr(m, "htcl_tech_link", None)
        if link and link in cool_unit.get("by_link", {}):
            return cool_unit["by_link"][link]
        return cool_unit.get("pooled")

    @staticmethod
    def _e_unit_for_measure(e_unit, m):
        """Select electric unit capital costs by end use that match a measure's technology class.

        Args:
            e_unit (dict or NoneType): Output of sum_unit_elec_cost.
            m (object): Existing measure whose fossil use is converted by code/BPS.

        Returns:
            Unit costs by end use and year, using benchmarks for the technology class of the
            measure where available and pooled benchmarks otherwise; None if unavailable.
        """
        if not e_unit:
            return None
        out = dict(e_unit.get("pooled", {}))
        link = getattr(m, "htcl_tech_link", None)
        if link and link in e_unit.get("by_link", {}):
            out.update(e_unit["by_link"][link])
        return out if out else None

    def sum_energy_and_cost_data(
            self, reg, bldg, vint, adopt_scheme, prior_yr_rmv, code_bps_meas_to_sum):
        """Sum energy use and capital cost across all measure data for a region/building/vintage.

        reg_brk (str): Region name used for current mseg in Scout breakout data.
        bldg_vnt_brk (str): Building type and vintage uses for current mseg in breakout data.
        reg (str): Region name used in Scout input measure definitions for current mseg.
        bldg (str): Building type name used in Scout input measure defs. for current mseg.
        vint (str): Building vintage name used in Scout input measure defs. for current mseg.
        adopt_scheme (string): Assumed consumer adoption scenario.
        prior_yr_rmv (str): Year before policy goes into affect (all stock/energy/carbon/cost
            from this yr. is removed from policy impact in the case of new building additions.)
        code_bps_meas_to_sum (list): Code or BPS measure objects to include in energy calculations.

        Returns:
            Dict of baseline/efficient case energy use sums (and capital cost sums, when capital
            cost breakouts are available) across applicable regions, building types, and building
            vintages of the code/BPS policy, in applicable years for policy.
        """

        # Initialize whole-segment energy sums (used for EUI/energy reduction compliance checks)
        # and, when capital cost breakouts are active, energy and capital cost sums restricted to
        # non-reference-case measures with positive energy savings (used for inc_capcost)
        aeo_years = self.handyvars.aeo_years
        has_capcost = "capital cost" in self.handyvars.brk_vars
        brk_vars_to_sum = ["energy", "capital cost"] if has_capcost else ["energy"]
        energy_capcost_sums = {
            "energy": {
                case: {yr: 0 for yr in aeo_years} for case in ["baseline", "efficient"]}
        }
        if has_capcost:
            energy_capcost_sums["capital cost"] = {
                case: {yr: 0 for yr in aeo_years} for case in ["baseline", "efficient"]}
            energy_capcost_sums["inc_capcost_energy"] = {
                case: {yr: 0 for yr in aeo_years} for case in ["baseline", "efficient"]}

        # Input measure set to sum (exclusive of data center measures and any code/BPS measures
        # added on top of the input measure set). Ensure measures apply to current region,
        # building type, and building vintage being processed
        start_meas_to_sum = [m_s for m_s in self.measures if (
            "Data Centers" not in m_s.name and
            any([x in self.handyvars.out_break_czones[reg] for x in m_s.climate_zone]) and
            any([x in self.handyvars.out_break_bldgtypes[bldg] for x in m_s.bldg_type]) and
            vint in m_s.structure_type)]

        # Add any code/BPS measures to the original measure set to get a full picture of energy use,
        # inclusive of the energy effects of any code/BPS policies that require reductions of
        # onsite emissions (and fuel switching to electric equipment, which may be more efficient).
        # These onsite policies will have already been reflected.
        meas_to_sum = start_meas_to_sum + code_bps_meas_to_sum

        # Loop through all measures (including previously-assessed code/BPS policies), sum per
        # measure first across end uses/fuels, accumulate whole-segment energy across all measures,
        # and accumulate inc_capcost terms only for non-Ref. Case measures with positive savings
        for m in meas_to_sum:
            m_sums = {
                brk_var: {
                    case: {yr: 0 for yr in aeo_years} for case in ["baseline", "efficient"]}
                for brk_var in brk_vars_to_sum}
            for brk_var in brk_vars_to_sum:
                # Shorthand for measure breakout data; handle code/BPS measure data, which won't
                # be broken out by 'uncompeted' and 'competed' keys (Codes_BPS_Measure object)
                try:
                    brk_dat = m.markets[adopt_scheme]["competed"]["mseg_out_break"][brk_var]
                except KeyError:
                    brk_dat = m.markets[adopt_scheme]["mseg_out_break"][brk_var]
                # Loop through baseline and efficient cases
                for out in ["baseline", "efficient"]:
                    # Loop through end uses
                    for eu in brk_dat[out][reg][bldg].keys():
                        # Further constrain shorthand to current end use
                        brk_dat_eu = brk_dat[out][reg][bldg][eu]
                        # Check if year keys have been reached (no further fuel type breakout for
                        # end use); if so, proceed with sum
                        if aeo_years[0] in brk_dat_eu.keys():
                            # Find any new energy/cost data that the code/BPS does not apply to
                            # b/c it was incurred before it went into effect
                            energy_capcost_na = brk_dat_eu[prior_yr_rmv] if prior_yr_rmv else 0
                            for yr in aeo_years:
                                if energy_capcost_na < brk_dat_eu[yr]:
                                    m_sums[brk_var][out][yr] += (
                                        brk_dat_eu[yr] - energy_capcost_na)
                        # Otherwise loop through assumed further fuel type breakouts and sum across
                        else:
                            for fuel in brk_dat_eu.keys():
                                # Handle cases where data are broken out by fuel but null
                                try:
                                    energy_capcost_na = (
                                        brk_dat_eu[fuel][prior_yr_rmv] if prior_yr_rmv else 0)
                                    for yr in aeo_years:
                                        if energy_capcost_na < brk_dat_eu[fuel][yr]:
                                            m_sums[brk_var][out][yr] += (
                                                brk_dat_eu[fuel][yr] - energy_capcost_na)
                                except KeyError:
                                    continue

            for out in ["baseline", "efficient"]:
                for yr in aeo_years:
                    energy_capcost_sums["energy"][out][yr] += m_sums["energy"][out][yr]

            if has_capcost and not getattr(m, "ref_case_flag", False):
                for yr in aeo_years:
                    if m_sums["energy"]["baseline"][yr] > m_sums["energy"]["efficient"][yr]:
                        for out in ["baseline", "efficient"]:
                            energy_capcost_sums["inc_capcost_energy"][out][yr] += (
                                m_sums["energy"][out][yr])
                            energy_capcost_sums["capital cost"][out][yr] += (
                                m_sums["capital cost"][out][yr])

        return energy_capcost_sums

    def sf_norm(self, energy_sums, msegs, reg, bldg, vint, sf_reg_bldg=None):
        """Divide a dict's energy values by a single square footage number.

        Args:
            energy_sums (dict): Dictionary with values to divide.
            msegs (dict): Input square footage data.
            reg (str): Region name used for current mseg in Scout input/measure definitions.
            bldg (str): Building name used for current mseg in Scout input/measure definitions.
            vint (str): Vintage name used for current mseg in Scout input/measure definitions.
            sf_reg_bldg (dict, optional): Pre-calculated square footage map by year.

        Returns:
            An updated dict with all original values divided by the square footage number.
        """
        # Find the square footage that maps to policy's region/building type
        # Calculate the square footage dictionary only on the initial outer call
        if sf_reg_bldg is None:
            # Initialize square footage dict
            sf_reg_bldg = {yr: 0 for yr in self.handyvars.aeo_years}
            # Find detailed regions that map to current regional breakout
            det_regs = [x[1] for x in self.handyvars.out_break_czones.items() if reg == x[0]][0]
            # Ensure that detailed region set is a list
            if not isinstance(det_regs, list):
                det_regs = [det_regs]
            # Find detailed building types that map to current building type breakout
            det_bldgs = [x[1] for x in self.handyvars.out_break_bldgtypes.items() if
                         bldg == x[0]][0]
            if not isinstance(det_bldgs, list):
                det_bldgs = [det_bldgs]
            # Loop through and sum square footage values from applicable regions
            for rg in det_regs:
                # Loop through and sum square footage values from applicable building types; exclude
                # potential mapping to vintage and unspecified building type, which lacks sf data
                for bd in [b for b in det_bldgs if b not in ["new", "existing", "unspecified"]]:
                    msegs_reg_bldg = msegs[rg][bd]
                    # Set total square footage (should be available for all building types)
                    mseg_sf_bldg_tot = msegs_reg_bldg["total square footage"]
                    # Pull annual new and total building stock/floor space series to compute
                    # cumulative new-construction shares consistent with ecm_prep.py
                    try:
                        annual_new = msegs_reg_bldg["new square footage"]
                        tot_stock = mseg_sf_bldg_tot
                    except KeyError:
                        # Handle residential case where new square footage data are not directly
                        # available, but new vs. total homes data are available
                        try:
                            annual_new = msegs_reg_bldg["new homes"]
                            tot_stock = msegs_reg_bldg["total homes"]
                        except KeyError:
                            raise ValueError("Unexpected structured in square footage data "
                                             "for building type " + bd)
                    cum_new = {}
                    new_frac = {}
                    for yr in self.handyvars.aeo_years:
                        if yr == self.handyvars.aeo_years[0]:
                            cum_new[yr] = annual_new[yr]
                        else:
                            try:
                                cum_new[yr] = annual_new[yr] + cum_new[str(int(yr) - 1)]
                            except KeyError:
                                cum_new[yr] = annual_new[yr]
                        if tot_stock[yr] == 0:
                            new_frac[yr] = 0
                        elif cum_new[yr] <= tot_stock[yr]:
                            new_frac[yr] = cum_new[yr] / tot_stock[yr]
                        else:
                            new_frac[yr] = 1
                    mseg_sf_bldg_new = {yr: mseg_sf_bldg_tot[yr] * new_frac[yr]
                                        for yr in self.handyvars.aeo_years}
                    mseg_sf_bldg_exist = {yr: mseg_sf_bldg_tot[yr] * (1 - new_frac[yr])
                                          for yr in self.handyvars.aeo_years}
                    # Add to master square footage dict
                    sf_reg_bldg = {yr: ((sf_reg_bldg[yr] + mseg_sf_bldg_new[yr]) if
                                        vint == "new" else
                                   (sf_reg_bldg[yr] + mseg_sf_bldg_exist[yr]))
                                   for yr in self.handyvars.aeo_years}
        # Normalize values
        for (k, i) in energy_sums.items():
            if isinstance(i, dict):
                self.sf_norm(i, msegs, reg, bldg, vint, sf_reg_bldg=sf_reg_bldg)
            else:
                # If zero value is encountered, leave energy values unnormalized
                if sf_reg_bldg[k] != 0:
                    # Multiply input square footage data from AEO by 1M (AEO reports in MSF)
                    energy_sums[k] = energy_sums[k] / (sf_reg_bldg[k] * 1e6)
        return energy_sums

    def finalize_codes_bps_outputs(self, cbps, adopt_scheme, handyvars, trim_out, trim_yrs,
                                   report_stk_units, report_stk_costs):
        """Format codes/BPS measure data in a dict consistent w/ individual ECM result format.

        Args:
            cbps (object): Codes/BPS measure object.
            adopt_scheme (string): Assumed consumer adoption scenario.
            handyvars (object): Global variables useful across class methods.
            trim_out (boolean): Flag for need to report reduced set of outputs.
            trim_yrs (list): Optional list of years to focus results on.
        Returns:
            Code/BPS results dict that reflects final formatting.
        """

        # Set up subscript translator for carbon variable strings
        sub = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")

        # If the Code/BPS measure has not already been added to the final output dict (e.g., as
        # would happen when tech potential and max adoption potential are both executed, in the
        # max adoption potential case) initialize the measure in that dict and all of its highest-
        # level attributes
        if cbps.name not in self.output_ecms.keys():
            # Initialize final dict
            self.output_ecms[cbps.name] = {}
            # Set shorthand for dict to update
            codes_bps_dict_out = self.output_ecms[cbps.name]
            # Add applicable regions, building classes, and end uses
            codes_bps_dict_out["Filter Variables"] = OrderedDict([
                ("Applicable Regions", cbps.reg_brk),
                ("Applicable Building Classes", cbps.bldg_vnt_brk),
                ("Applicable End Uses", cbps.end_use_brk)])
            # Initialize markets data
            codes_bps_dict_out["Markets and Savings (Overall)"], \
                codes_bps_dict_out["Markets and Savings (by Category)"] = (
                    OrderedDict() for n in range(2))
            # Finalize gap fractions data, if applicable
            if len(cbps.gap_wts.keys()) != 0:
                codes_bps_dict_out["ComStock Electric Gap Weights"] = \
                    self.finalize_gap_wts(cbps.gap_wts)
        # Otherwise update the existing dict for the measure
        else:
            # Set shorthand for dict to update
            codes_bps_dict_out = self.output_ecms[cbps.name]

        # Finalize format of markets data

        # Shorthands for measure's high-level markets, savings, and breakout data
        cbps_mkt, cbps_save, cbps_brk = [
            cbps.markets[adopt_scheme]["master_mseg"], cbps.savings[adopt_scheme],
            cbps.markets[adopt_scheme]["mseg_out_break"]]
        # Report reduced variable set if outputs are trimmed
        if trim_out:
            # Finalize measure overall markets and savings
            codes_bps_dict_out["Markets and Savings (Overall)"][
                adopt_scheme] = OrderedDict([
                    ("Baseline Energy Use (MMBtu)", cbps_mkt["energy"]["total"]["baseline"]),
                    ("Efficient Energy Use (MMBtu)", cbps_mkt["energy"]["total"]["efficient"]),
                    ("Efficient Energy Use, Measure (MMBtu)",
                        cbps_mkt["energy"]["total"]["efficient"]),
                    ("Baseline Energy Cost (USD)",
                        cbps_mkt["cost"]["energy"]["total"]["baseline"]),
                    ("Efficient Energy Cost (USD)",
                        cbps_mkt["cost"]["energy"]["total"]["efficient"])])
            # Finalize measure markets and savings broken out by region, bldg sector, and end
            # use categories
            codes_bps_dict_out["Markets and Savings (by Category)"][
                adopt_scheme] = OrderedDict([
                    ("Baseline Energy Use (MMBtu)", cbps_brk["energy"]["baseline"]),
                    ("Efficient Energy Use (MMBtu)", cbps_brk["energy"]["efficient"]),
                    ("Efficient Energy Use, Measure (MMBtu)", cbps_brk["energy"]["efficient"]),
                    ("Baseline Energy Cost (USD)", cbps_brk["energy cost"]["baseline"]),
                    ("Efficient Energy Cost (USD)", cbps_brk["energy cost"]["efficient"])])
        else:
            # Finalize measure overall markets and savings
            codes_bps_dict_out["Markets and Savings (Overall)"][
                adopt_scheme] = OrderedDict([
                    ("Baseline Energy Use (MMBtu)", cbps_mkt["energy"]["total"]["baseline"]),
                    ("Efficient Energy Use (MMBtu)", cbps_mkt["energy"]["total"]["efficient"]),
                    ("Efficient Energy Use, Measure (MMBtu)",
                        cbps_mkt["energy"]["total"]["efficient"]),
                    ("Baseline CO2 Emissions (MMTons)".translate(sub),
                        cbps_mkt["carbon"]["total"]["baseline"]),
                    ("Efficient CO2 Emissions (MMTons)".translate(sub),
                        cbps_mkt["carbon"]["total"]["efficient"]),
                    ("Baseline Energy Cost (USD)",
                     cbps_mkt["cost"]["energy"]["total"]["baseline"]),
                    ("Efficient Energy Cost (USD)",
                     cbps_mkt["cost"]["energy"]["total"]["efficient"]),
                    ("Energy Savings (MMBtu)", cbps_save["energy"]["savings"]),
                    ("Energy Cost Savings (USD)", cbps_save["energy"]["cost savings"]),
                    ("Avoided CO2 Emissions (MMTons)".translate(sub),
                        cbps_save["carbon"]["savings"])])
            # Finalize measure markets and savings broken out by region, bldg sector, and end
            # use categories
            codes_bps_dict_out["Markets and Savings (by Category)"][
                adopt_scheme] = OrderedDict([
                    ("Baseline Energy Use (MMBtu)", cbps_brk["energy"]["baseline"]),
                    ("Efficient Energy Use (MMBtu)", cbps_brk["energy"]["efficient"]),
                    ("Efficient Energy Use, Measure (MMBtu)", cbps_brk["energy"]["efficient"]),
                    ("Baseline CO2 Emissions (MMTons)".translate(sub),
                        cbps_brk["carbon"]["baseline"]),
                    ("Efficient CO2 Emissions (MMTons)".translate(sub),
                        cbps_brk["carbon"]["efficient"]),
                    ("Baseline Energy Cost (USD)", cbps_brk["energy cost"]["baseline"]),
                    ("Efficient Energy Cost (USD)", cbps_brk["energy cost"]["efficient"]),
                    ("Energy Savings (MMBtu)", cbps_brk["energy"]["savings"]),
                    ("Energy Cost Savings (USD)", cbps_brk["energy cost"]["savings"]),
                    ("Avoided CO2 Emissions (MMTons)".translate(sub),
                     cbps_brk["carbon"]["savings"])])
        # Report stock totals, if desired by the user
        if report_stk_units:
            # By default, stock units correspond to heating equipment units (only code/BPS-
            # driven heating stock fuel switching is captured in reporting) which differ
            # between residential and commercial codes/BPS measures
            if "(R)" in cbps.name:
                stk_units = "(units equipment)"
            elif "(C)" in cbps.name:
                stk_units = "(TBtu heating served)"
            else:
                ValueError("Cannot classify codes/BPS measure as residential or commercial"
                           " for the purpose of assuming stock units; check that measure "
                           "name includes (R) or (C) tag.")
            # Finalize baseline and measure stock keys/units
            base_stk_key, meas_stk_key = [(x + stk_units) for x in [
                "Baseline Stock ", "Measure Stock "]]
            # Add total stock and stock breakouts if given as user option
            codes_bps_dict_out["Markets and Savings (Overall)"][adopt_scheme][base_stk_key], \
                codes_bps_dict_out["Markets and Savings (Overall)"][adopt_scheme][
                    meas_stk_key] = [cbps_mkt["stock"]["total"][x] for x in ["all", "measure"]]
            codes_bps_dict_out["Markets and Savings (by Category)"][
                adopt_scheme][base_stk_key], codes_bps_dict_out[
                    "Markets and Savings (by Category)"][adopt_scheme][
                    meas_stk_key] = [cbps_brk["stock"][x] for x in ["baseline", "efficient"]]
        if report_stk_costs:
            # Add total stock and stock breakouts if given as user option
            codes_bps_dict_out["Markets and Savings (Overall)"][adopt_scheme][
                "Capital Investment, Baseline Unit Cost (USD)"], codes_bps_dict_out[
                "Markets and Savings (Overall)"][adopt_scheme][
                "Capital Investment, Measure Unit Cost (USD)"] = [
                    cbps_mkt["cost"]["stock"]["total"][x] for x in ["baseline", "efficient"]]
            codes_bps_dict_out["Markets and Savings (by Category)"][adopt_scheme][
                "Capital Investment, Baseline Unit Cost (USD)"], codes_bps_dict_out[
                    "Markets and Savings (by Category)"][adopt_scheme][
                    "Capital Investment, Measure Unit Cost (USD)"] = [
                        cbps_brk["capital cost"][x] for x in ["baseline", "efficient"]]
        # Report code/BPS measure results for reduced set of years if desired by user
        if trim_yrs is not False:
            # Determine the reduced year set
            focus_yrs = [str(x) for x in trim_yrs]
            # Reduce the reported results to the trimmed year set
            for var in codes_bps_dict_out["Markets and Savings (by Category)"][
                    adopt_scheme].keys():
                codes_bps_dict_out["Markets and Savings (Overall)"], \
                    codes_bps_dict_out["Markets and Savings (by Category)"] = [
                    self.trim_code_bps_yrs(codes_bps_dict_out[x], focus_yrs) for x in [
                        "Markets and Savings (Overall)",
                        "Markets and Savings (by Category)"]]


def measure_opts_match(option_dicts: list[dict]) -> bool:
    """Checks if a list of measure options have common argument values, excluding those that
        do not influence final results

    Args:
        option_dicts (list[dict]): List of dictionaries containing user options for measures

    Returns:
        bool: if True, then all options dicts are alike, otherwise False
    """

    ignore_opts = ["verbose", "yaml", "ecm_directory", "ecm_files", "ecm_files_user",
                   "ecm_packages", "ecm_files_regex"]
    keys_to_check = [key for key in option_dicts[0].keys() if key not in ignore_opts]
    if any(opts[x] != option_dicts[0][x] for opts in option_dicts[1:] for x in keys_to_check):
        return False

    return True


def main(opts: argparse.NameSpace):  # noqa: F821
    """Import, finalize, and write out measure savings and financial metrics.

    Note:
        Import measures from a JSON, calculate competed and uncompeted
        savings and financial metrics for each measure, and write a summary
        of key results to an output JSON.
    """
    # Reset process-global warning tracking so sequential/batch runs in the
    # same process (e.g., BatchRun in run_batch.py looping over configs)
    # each get a fresh chance to show a one-per-run warning, rather than
    # having it permanently suppressed after the first run that triggers it.
    _SHOWN_WARNINGS.clear()
    try:
        _run_main(opts)
    finally:
        # Reset the module-level literal_eval cache so repeated main() calls
        # in one process (e.g., BatchRun in run_batch.py looping over
        # configs) don't carry stale entries from a prior, unrelated run
        # into the next one's hit/miss accounting.
        _literal_eval_cached.cache_clear()


def _run_main(opts: argparse.NameSpace):  # noqa: F821
    """Implementation of main(); see main() for details."""

    # Raise numpy errors as exceptions
    numpy.seterr('raise')
    # Initialize user opts variable (elements: S-S calculation method;
    # daily hour range of focus for TSV metrics (all hours, peak, low demand
    # hours); output type for TSV metrics (energy or power); calculation type
    # for TSV metrics (sum, max, avg); season of focus for TSV metrics (summer,
    # winter, intermediate)
    energy_out = ["fossil_equivalent", "NA", "NA", "NA", "NA"]
    # Set the base variables that should always be used for output breakout information
    brk_vars = ["stock", "energy", "carbon", "energy cost"]
    # Instantiate useful input files object (fossil fuel equivalency method
    # used by default to calculate site-source conversions, with no TSV metrics
    # and AIA regions and a baseline grid scenario)
    handyfiles = UsefulInputFiles(
        energy_out=energy_out, regions="AIA", grid_decarb=False)
    # Instantiate useful variables object
    handyvars = UsefulVars(
        handyfiles, opts, brk_vars=["stock", "energy", "carbon", "energy cost"],
        brkout="basic", regions="AIA", state_appl_regs=None, codes=None, bps=None, exog_rates=None)

    # User desires trimmed down variable reporting
    if opts.trim_vars:
        trim_out = True
    else:
        trim_out = False
    # User desires custom year reporting
    if len(opts.report_custom_yrs) > 0:
        # Ensure that all custom years are within the current range
        trim_yrs = [x for x in opts.report_custom_yrs if str(x) in handyvars.aeo_years]
    else:
        trim_yrs = False

    # Import measure files
    meas_summary = JsonIO.load_json(handyfiles.meas_summary_data)

    # Import list of all unique active measures
    run_setup = JsonIO.load_json(handyfiles.active_measures)
    active_meas_all = numpy.unique(run_setup["active"])
    print('ECM attributes data load complete')

    active_ecms_w_jsons = 0
    # Check that all ECM names included in the active list have a
    # matching ECM definition in ./ecm_definitions; warn users about ECMs
    # that do not have a matching ECM definition, which will be excluded
    for mn in active_meas_all:
        if mn not in [m["name"] for m in meas_summary]:
            warnings.warn(
                "WARNING: ECM '" + mn + "' in 'run_setup.json' active " +
                "list does not match any of the ECM names found in " +
                f"{fp.ECM_DEF} JSONs and will not be simulated")
        else:
            active_ecms_w_jsons += 1

    # Warn the user if skipped ECMs remain in the run_setup file (may need
    # to be edited and re-prepared)
    if len(run_setup["skipped"]) != 0:
        warnings.warn(
            f"WARNING: Run setup file ({handyfiles.active_measures}) "
            "indicates ECM preparation routine skipped over some measures. "
            "Check names of these measures under the 'skipped' key within "
            "this setup file and if needed, edit their measure definitions "
            f"in {fp.ECM_DEF} and re-prepare via ecm_prep.")

    # After verifying that there are active measures to simulate with
    # corresponding JSON definitions, loop through measures data in JSON,
    # initialize objects for all measures that are active and valid
    if active_ecms_w_jsons == 0:
        raise (ValueError("No active measures found; ensure that the " +
                          "'active' list in run_setup.json is not empty " +
                          "and that all active measure names match those " +
                          "found in the 'name' field for corresponding " +
                          "measure definitions in ./ecm_definitions"))
    # Further check to ensure that no active measures are tagged for removal
    meas_summary_restrict = [
        m for m in meas_summary if m["name"] in active_meas_all and
        m["remove"] is False]
    if len(meas_summary_restrict) == 0:
        raise ValueError(
            "Active measures were found but all tagged for removal.")

    # Set flag for fuel splits
    split_fuel = (meas_summary_restrict[0]["usr_opts"]["split_fuel"] is True)

    # Develop lookup dictionary to set the level of detail in output breakouts
    brkout_lookup = {
        "1": {"fuel splits": "detail", "no fuel splits": "detail_reg_bldg"},
        "2": "detail_reg", "3": "detail_bldg", "4": "detail_fuel", "5": "detail_reg_bldg",
        "6": "detail_reg_fuel", "7": "detail_bldg_fuel", "8": "detail_reg_fuel_codesbps",
        "9": "detail_codesbps", "10": "detail_reg_codesbps", "11": "detail_codesbps_fuel"}
    # Set detailed output breakouts, if any are desired by user
    try:
        brkout = brkout_lookup[meas_summary_restrict[0]["usr_opts"]["detail_brkout"]]
        # When user asks for full level of detail in reporting, condition reporting on whether
        # or not they have also prepared the data with fuel splits
        if isinstance(brkout, dict):
            # Given fuel splits in the data, full level of detail (reg, bldg, fuel) in breakouts
            if split_fuel is True:
                brkout = brkout["fuel splits"]
            # Without fuel splits in the data, only use detailed reg and bldg breakouts
            else:
                brkout = brkout["no fuel splits"]
    # In the absence of user-specified detail in output breakouts, use basic breakouts
    except KeyError:
        brkout = "basic"

    # Set a flag for geographical breakout (currently possible to breakout
    # by AIA climate zone, NEMS EMM region, or state).
    if meas_summary_restrict[0]["usr_opts"]["alt_regions"] == "EMM":
        regions = "EMM"
    elif meas_summary_restrict[0]["usr_opts"]["alt_regions"] == "State":
        regions = "State"
    else:  # Otherwise, set regional breakdown to AIA climate zones
        regions = "AIA"

    # Set flag for presence of appliance regulations, codes, and/or BPS policies and compliance
    state_appl_regs, codes, bps, code_comply_res, code_comply_com, bps_comply_res, \
        bps_comply_com = [meas_summary_restrict[0]["usr_opts"][x] for x in [
            "state_appl_regs", "codes", "bps", "bps_comply_res", "bps_comply_com",
            "code_comply_res", "code_comply_com"]]

    # Set flag for use of exogenous electric conversion rates when preparing measures; when
    # present, the later option to report out conversion rates from the run module is suppressed
    exog_rates = meas_summary_restrict[0]["usr_opts"]["exog_hp_rates"]

    # Instantiate active measure objects
    measures_objlist = [
        Measure(handyvars, **m) for m in meas_summary_restrict]

    # Check to ensure that all active/valid measure definitions used consistent
    # user option settings
    try:
        if not measure_opts_match([m.usr_opts for m in measures_objlist]):
            raise ValueError(
                "Attempting to compete measures with different user option settings. To address"
                f" this issue, ensure that all active ECMs in {fp.GENERATED / 'run_setup.json'}"
                " were prepared using the same command line options, or delete the file"
                " ./supporting_data/ and rerun ecm_prep.py with desired command line options.")
    except AttributeError:
        raise ValueError(
            "One or more active ECMs lacks information needed to determine what energy units or"
            " conversions were used in its definition. To address this issue, delete the file"
            " ./supporting_data/ and rerun ecm_prep.py with desired command line options.")

    # Set a flag for the type of user option desired (site, source-fossil
    # fuel equivalent, source-captured energy)
    if measures_objlist[0].usr_opts["site_energy"] is True:
        # Set user option to site energy
        energy_out[0] = "site"
    elif measures_objlist[0].usr_opts["captured_energy"] is True:
        # Set user option to source energy using captured energy S-S
        energy_out[0] = "captured"
    else:
        # Otherwise, set user option to source energy, fossil equivalent S-S
        energy_out[0] = "fossil_equivalent"
    # Set a flag for TSV metrics
    if measures_objlist[0].usr_opts["tsv_metrics"] is not False:
        # TSV metrics - Hour range
        if measures_objlist[0].usr_opts["tsv_metrics"][1] == "1":
            energy_out[1] = "All"
        elif measures_objlist[0].usr_opts["tsv_metrics"][1] == "2":
            energy_out[1] = "Pk."
        else:
            energy_out[1] = "Low"
        # TSV metrics  - Output type
        if measures_objlist[0].usr_opts["tsv_metrics"][0] == "1":
            energy_out[2] = "Prd."
        else:
            energy_out[2] = "Hr."
        # TSV metrics - Calc type
        if measures_objlist[0].usr_opts["tsv_metrics"][3] == "1" and \
                measures_objlist[0].usr_opts["tsv_metrics"][0] == "1":
            energy_out[3] = "Sum."
        elif measures_objlist[0].usr_opts["tsv_metrics"][3] == "1":
            energy_out[3] = "Max."
        else:
            energy_out[3] = "Avg."
        # TSV metrics - Season (S - Summer, W - Winter, I - Intermediate)
        if measures_objlist[0].usr_opts["tsv_metrics"][2] == "1":
            energy_out[4] = "(S)"
        elif measures_objlist[0].usr_opts["tsv_metrics"][2] == "2":
            energy_out[4] = "(W)"
        else:
            energy_out[4] = "(I)"
    else:
        energy_out[1:] = ("NA" for n in range(len(energy_out) - 1))

    # Set a flag for the assumption of a high grid decarbonization case on
    # the supply-side, which is relevant to site-source conversion factors
    # and the selection of heating/cooling totals for use in adjusting
    # envelope/HVAC overlaps
    if measures_objlist[0].usr_opts["grid_decarb"] is not False:
        grid_decarb = True
    else:
        grid_decarb = False

    # Flag to report stock units
    if measures_objlist[0].usr_opts["num_units"] is not False:
        report_stk_units = True
    else:
        report_stk_units = False
    # Flag to report stock costs
    if measures_objlist[0].usr_opts["cap_invest"] is not False:
        report_stk_costs = True
        brk_vars.append("capital cost")
    else:
        report_stk_costs = False

    # Set a flag for the high data center side case baseline
    if measures_objlist[0].usr_opts.get("high_data_ctr") is True:
        high_data_ctr = True
    else:
        high_data_ctr = False

    # Re-instantiate useful input files object when site energy is output
    # instead of the default source energy or regional breakdown other than
    # default AIA climate zone breakdown is chosen or a high grid decarb.
    # scheme is assumed or the high data center baseline is chosen
    if energy_out[0] != "fossil_equivalent" or regions != "AIA" or \
            grid_decarb is True or high_data_ctr is True:
        handyfiles = UsefulInputFiles(energy_out, regions, grid_decarb, high_data_ctr)
    # Re-instantiate useful variables object
    handyvars = UsefulVars(
        handyfiles, opts, brk_vars, brkout, regions, state_appl_regs, codes, bps, exog_rates)

    # Load and set competition data for active measure objects (provided competition is not
    # suppressed by user); suppress new line if not in verbose mode ('Data load complete' is
    # appended to this message on the same line of the console upon data load completion)
    if opts.no_comp is not True:
        if opts.verbose:
            print('Importing ECM competition data...')
        else:
            print('Importing ECM competition data...', end="", flush=True)

        for m in measures_objlist:
            # Assemble file name for measure competition data
            meas_file_name = m.name + ".pkl.gz"
            # Assemble folder path for measure competition data
            comp_folder_name = handyfiles.meas_compete_data
            with gzip.open(comp_folder_name / meas_file_name, 'r') as zp:
                try:
                    meas_comp_data = pickle.load(zp)
                except Exception as e:
                    raise Exception(
                        f"Error reading in competition data of ECM '{m.name}': {str(e)}") from None
            # Assemble folder path for measure efficient fuel split data
            fs_splt_folder_name = handyfiles.meas_eff_fs_splt_data
            try:
                with gzip.open(fs_splt_folder_name / meas_file_name, 'r') as zp:
                    meas_eff_fs_data = pickle.load(zp)
            except FileNotFoundError:
                meas_eff_fs_data = None
            for adopt_scheme in handyvars.adopt_schemes:
                # Reset measure microsegment data attribute to imported values;
                # initialize an uncompeted and post-competition copy of these data
                # (the former of which will be used to establish a common set of
                # stock turnover constraints in the competition, the latter of
                # which will be adjusted by the competition)
                m.markets[adopt_scheme]["uncompeted"]["mseg_adjust"] = \
                    meas_comp_data[adopt_scheme]
                m.markets[adopt_scheme]["competed"]["mseg_adjust"] = \
                    _fast_copy_markets(
                        m.markets[adopt_scheme]["uncompeted"]["mseg_adjust"])
                # Reset measure fuel split attribute to imported values
                m.eff_fs_splt = meas_eff_fs_data
            # Add in technical potential data needed to support mseg-specific cost/competition
            # calculations, if these data have not already been pulled in
            if opts.high_res_comp is True and \
                    "Technical potential" not in handyvars.adopt_schemes:
                m.markets["Technical potential"]["uncompeted"]["mseg_adjust"] = \
                    meas_comp_data["Technical potential"]
            # Print data import message for each ECM if in verbose mode
            fmt.verboseprint(opts.verbose, f"Imported ECM {m.name} competition data", "info")

        # Import total absolute heating and cooling energy use data, used in
        # removing overlaps between supply-side and demand-side heating/cooling
        # ECMs in the analysis
        htcl_totals = JsonIO.load_json(handyfiles.htcl_totals)

    # Print message to console; if in verbose mode, print to new line,
    # otherwise append to existing message on the console
    if opts.verbose:
        print('ECM competition data load complete')
    else:
        print('Data load complete')

    # Instantiate an Engine object using active measures list
    a_run = Engine(handyvars, opts, measures_objlist, energy_out, brkout)
    # Import baseline microsegments
    if regions in ['EMM', 'State']:  # Extract compressed EMM/state data
        bjszip = handyfiles.msegs_in
        with gzip.GzipFile(bjszip, 'r') as zip_ref:
            msegs = JsonIO.loads_bytes(zip_ref.read())
    else:
        msegs = JsonIO.load_json(handyfiles.msegs_in)

    # Calculate uncompeted and competed measure savings and financial
    # metrics, and write key outputs to JSON file
    for adopt_scheme in handyvars.adopt_schemes:
        # Calculate each measure's uncompeted savings and metrics,
        # and print progress update to user
        print("Calculating uncompeted '" + adopt_scheme +
              "' savings/metrics...", end="", flush=True)
        a_run.calc_savings_metrics(adopt_scheme, "uncompeted", opts)
        print("Calculations complete")
        # Update each measure's competed markets to reflect the
        # removal of savings overlaps with competing measures,
        # and print progress update to user
        if opts.no_comp is not True:
            print("Competing ECMs for '" + adopt_scheme + "' scenario...",
                  end="", flush=True)
            a_run.compete_measures(adopt_scheme, htcl_totals, opts)
            print("Competition complete")
        # Finalize potential converted energy of all measures in analysis
        if a_run.handyvars.conversion_fracs and adopt_scheme == "Max adoption potential":
            a_run.finalize_conv_denoms(adopt_scheme, a_run.handyvars.conversion_fracs)
        # Calculate each measure's competed measure savings and metrics
        # using updated competed markets, and print progress update to user
        print("Calculating competed '" + adopt_scheme +
              "' savings/metrics...", end="", flush=True)
        a_run.calc_savings_metrics(adopt_scheme, "competed", opts)
        print("Calculations complete")
        # Add the effects of codes and standards, if applicable
        if any([x is not None and len(x) != 0 for x in [codes, bps]]) \
            and (brkout == "detail" or (
                "reg" in brkout and any([x in brkout for x in ["bldg", "codesbps"]]))) \
                and split_fuel is True:
            print("Post-processing impacts of state-level codes and/or performance standards...",
                  end="", flush=True)
            cbpslist = a_run.process_codes_bps(
                opts, adopt_scheme, msegs, handyvars, trim_yrs, code_comply_res, code_comply_com,
                bps_comply_res, bps_comply_com, report_stk_units, report_stk_costs)
            print("Calculations complete")
        elif any([x is not None and len(x) != 0 for x in [codes, bps]]):
            warnings.warn(
                "WARNING: Detailed building type and region breakouts (via 'detail_brkout' option "
                "for ecm_prep) and/or fuel splits (via 'split_fuel') option are both required to "
                "apply the effects of codes and standards, but were not both used. These effects "
                "were not applied.")
            cbpslist = None
        else:
            cbpslist = None
        # Finalize outputs
        print("Finalizing results...", end="", flush=True)
        # Finalize formatting of and add codes/BPS measures to measure results output dict before
        # those data are finalized/written out
        if cbpslist is not None:
            # Loop through available codes/BPS measure objects and finalize data format
            for x in [y for y in cbpslist if y is not None]:
                # Data are formatted as a dict that matches format of other individual measures
                # in the analysis to facilitate plotting and other post-processing work
                a_run.finalize_codes_bps_outputs(x, adopt_scheme, handyvars, trim_out, trim_yrs,
                                                 report_stk_units, report_stk_costs)
        a_run.finalize_outputs(adopt_scheme, trim_out, trim_yrs, report_stk_units, report_stk_costs)
        # If necessary, write out electric/heat pump conversion fractions for the scenario
        if a_run.handyvars.conversion_fracs and adopt_scheme == "Max adoption potential":
            print("\nWriting out endogenous electric/heat pump conversion fractions...",
                  end="", flush=True)
            conv_fracs = a_run.finalize_conv_fracs(a_run.handyvars.conversion_fracs)
            # Pull scenario name used in YAML file for scenario
            # *** Prepend bss flag for now since this feature is only being used for bss; THIS
            # MAY NEED TO CHANGE IN THE FUTURE ***
            scn_name = "bss-" + \
                os.path.splitext(measures_objlist[0].usr_opts["yaml"])[0].split("/")[-1]
            # Open existing electric/HP conversion rates file, read in and append to the data
            existing_dict = JsonIO.load_json(handyfiles.elec_conv_fracs)
            existing_dict["data (by scenario)"][scn_name] = conv_fracs
            # Write out updated data. Keep this file pretty-printed (unlike
            # run.py's other JSON writes): it's a small, hand-curated
            # reference dataset under supporting_data/, not a large generated
            # results file, and staying diffable in git matters more here
            # than write speed.
            JsonIO.dump_json(existing_dict, handyfiles.elec_conv_fracs, indent=True)
            print("Calculations complete")
        print("Results finalized")

    # Notify user that all analysis engine calculations are completed
    print("All calculations complete; writing output data...", end="",
          flush=True)

    # Import site-source conversions
    cost_ss_carb = JsonIO.load_json(handyfiles.ss_data)
    ss_conv = cost_ss_carb['electricity']['site to source conversion']['data']

    # Import electricity price and CO2 emissions intensity
    elec_cost_carb = JsonIO.load_json(handyfiles.elec_price_co2)
    # Extract separate price and CO2 emissions intensity variables
    try:
        elec_carb = elec_cost_carb['CO2 intensity of electricity']['data']
        elec_cost = elec_cost_carb['End-use electricity price']['data']
        format_data = True  # Boolean for indicating data key substructure
    except KeyError:
        # Data are structured as in the site_source_co2_conversions files
        elec_carb = elec_cost_carb['electricity']['CO2 intensity']['data']
        elec_cost = elec_cost_carb['electricity']['price']['data']
        format_data = False

    # Determine regions and building types used by active measures for
    # aggregating onsite generation data
    czgrp = set([cz for m in meas_summary
                 if m["name"] in active_meas_all and m["remove"] is False
                 for cz in m['climate_zone']])
    czgrp = sorted(czgrp)
    btgrp = [bt for m in meas_summary
             if m["name"] in active_meas_all and m["remove"] is False
             for bt in m['bldg_type']]
    # Drop multi family and mobile homes, along with commercial unspecified
    # building type; no onsite generation data provided for these bldg. types
    btgrp = set([
        bt for bt in btgrp if bt not in ['mobile home', 'multi family home', 'unspecified']])
    btgrp = sorted(btgrp)
    # Set up recursively extensible empty dict to populate with onsite
    # generation data
    def variable_depth_dict(): return defaultdict(variable_depth_dict)
    osg_temp = variable_depth_dict()

    # Aggregate onsite generation data
    osg = {k: 0 for k in handyvars.aeo_years}
    osgcarb = {k: 0 for k in handyvars.aeo_years}
    osgcost = {k: 0 for k in handyvars.aeo_years}
    for cz in czgrp:
        for bt in btgrp:
            z = msegs[cz][bt]['electricity']['onsite generation']['energy']
            # Get onsite generation and adjust by appropriate factor
            # unless site user opts are expected
            if not measures_objlist[0].usr_opts["site_energy"]:
                z = {k: z.get(k, 0)*ss_conv.get(k, 0)
                     for k in handyvars.aeo_years}
            # Get building sector from building type
            if bt in ["single family home", "multi family home",
                      "mobile home"]:
                bt_bin = 'residential'
            else:
                bt_bin = 'commercial'
            # Get CO2 intensity and electricity cost data and convert units
            if format_data:  # Data (and data structure) from emm_region files
                # Convert Mt/TWh to Mt/MMBtu
                carbtmp = {k: elec_carb[cz].get(k, 0)/3.41214e6
                           for k in elec_carb[cz].keys()}
                # Convert $/kWh to $/MMBtu
                costtmp = {k: elec_cost[bt_bin][cz].get(k, 0)/3.41214e-3
                           for k in elec_cost[bt_bin][cz].keys()}
            else:
                if not measures_objlist[0].usr_opts["site_energy"]:
                    # Convert Mt/quads to Mt/MMBtu
                    carbtmp = {k: elec_carb[bt_bin].get(k, 0)/1e9
                               for k in elec_carb[bt_bin].keys()}
                    costtmp = elec_cost[bt_bin]
                else:
                    # Convert Mt/quads to Mt/MMBtu and account for need to
                    # add site-source conversion factor to the carbon and
                    # cost multiplications
                    carbtmp = {k: (elec_carb[bt_bin].get(k, 0)/1e9) *
                               ss_conv.get(k, 0) for k in
                               elec_carb[bt_bin].keys()}
                    costtmp = {k: elec_cost[bt_bin].get(k, 0) *
                               ss_conv.get(k, 0) for k in
                               elec_cost[bt_bin].keys()}
            # Report out onsite generation and corresponding emissions
            # and energy cost savings at the AEO building type level
            osg_temp['Energy (MMBtu)']['By Category'][cz][bt] = z
            osg_temp['CO\u2082 Emissions (MMTons)']['By Category'][cz][bt] = {
                k: z.get(k, 0)*carbtmp.get(k, 0) for k in handyvars.aeo_years}
            osg_temp['Energy Cost (USD)']['By Category'][cz][bt] = {
                k: z.get(k, 0)*costtmp.get(k, 0) for k in handyvars.aeo_years}
            # Calculate total annual onsite generation and corresponding
            # emissions and energy cost savings
            osg = {k: osg.get(k, 0) + z.get(k, 0)
                   for k in handyvars.aeo_years}
            osgcarb = {k: osgcarb.get(k, 0) + z.get(k, 0)*carbtmp.get(k, 0)
                       for k in handyvars.aeo_years}
            osgcost = {k: osgcost.get(k, 0) + z.get(k, 0)*costtmp.get(k, 0)
                       for k in handyvars.aeo_years}
    # Report out onsite generation and corresponding emissions and
    # energy cost savings in aggregate
    osg_temp['Energy (MMBtu)']['Overall'] = osg
    osg_temp['CO\u2082 Emissions (MMTons)']['Overall'] = osgcarb
    osg_temp['Energy Cost (USD)']['Overall'] = osgcost

    # Add onsite generation data as additional measure-level data
    # written with ECM results output
    a_run.output_ecms['On-site Generation'] = osg_temp

    # Recursively navigate dictionary and round values
    def round_values(data, precision):
        if isinstance(data, dict):
            for k, v in data.items():
                data[k] = round_values(v, precision)
        elif type(data) is float:
            data = round(data, precision)
        elif isinstance(data, float):
            # catches numpy floating types
            data = round(float(data), precision)
        return data

    a_run.output_ecms = round_values(a_run.output_ecms, 6)
    a_run.output_all = round_values(a_run.output_all, 6)

    # Write summary outputs for individual measures to a JSON
    JsonIO.dump_json(a_run.output_ecms, handyfiles.meas_engine_out_ecms)
    # Write summary outputs across all measures to a JSON
    JsonIO.dump_json(a_run.output_all, handyfiles.meas_engine_out_agg, indent=True)
    print("Data writing complete")
    # Write competition adjustment fractions to a JSON, if applicable
    if a_run.output_ecms_cfs is not None:
        JsonIO.dump_json(a_run.output_ecms_cfs, handyfiles.comp_fracs_out)

    # Do not plot for the case where a user has trimmed down the results
    # (not all data required for the plots will be available)
    if all([x is False for x in [trim_out, trim_yrs]]):
        # Notify user that the output data are being plotted
        print("Plotting output data...", end="", flush=True)
        run_plot(meas_summary, a_run, handyvars, measures_objlist,
                 regions, cbpslist, trim_out)
        print("Plotting complete")


def parse_args(args: list = None) -> argparse.NameSpace:  # noqa: F821
    """Parse arguments for run.py using Config class

    Args:
        args (list, optional): run.py input arguments, if not provided, command line arguments
            will be used in Config. Defaults to None.

    Returns:
        argparse.NameSpace: Arguments object to be used in main()
    """

    # Retrieve config file and CLI arguments
    parser = ArgumentParser(formatter_class=ArgumentDefaultsHelpFormatter)
    config = Config(parser, "run", args)
    opts = config.parse_args()

    return opts


if __name__ == '__main__':
    import time
    start_time = time.time()
    opts = parse_args()
    main(opts)

    hours, rem = divmod(time.time() - start_time, 3600)
    minutes, seconds = divmod(rem, 60)
    print("--- Runtime: %s (HH:MM:SS.mm) ---" %
          "{:0>2}:{:0>2}:{:05.2f}".format(int(hours), int(minutes), seconds))
