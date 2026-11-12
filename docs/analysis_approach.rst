.. _analysis-approach:

Analysis Approach
=================

A full analysis in Scout has three primary steps, which are detailed further in the sections below. 

1. Develop an initial ECM definition.
2. Finalize ECM definition by retrieving additional performance and market data.
3. Simulate ECM impact across multiple adoption scenarios, with and without ECM competition.

.. .. _scout-overview:
.. .. figure:: images/Scout_OverviewSteps_r1.jpg

..    Scout ECM analyses require establishing an initial ECM definition; finalizing the ECM definition through integration of additional performance data and retrieval of baseline and efficient energy, carbon, and cost markets; and simulating ECM impacts with and without competition among ECMs considered.

These steps rely on baseline data that are processed before any analysis is run, as described in :ref:`step 0 <analysis-step-0>`.

.. _analysis-step-0:

Step 0: Baseline data processing
--------------------------------

Scout calculates measure inputs relative to baseline energy use segments from the EIA Annual Energy Outlook (AEO) Reference Case forecast (see :ref:`analysis-baseline-calc`). Before these data are used in Scout simulations, however, two post-processing steps are taken to enable more finely resolved geographic and temporal analyses: :ref:`spatial disaggregation <data-disagg>` of the baseline data from census divisions to EMM regions and states, and :ref:`temporal disaggregation <data-load-shapes>` of annual electricity use to hourly demand. Both steps use building-level data from the ComStock and ResStock models developed by the National Laboratory of the Rockies (NLR).

.. _data-disagg:

Spatial disaggregation from census divisions to EMM regions and states
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Purpose
^^^^^^^

The AEO data behind Scout's baseline are resolved by census division, while Scout analyses run on :ref:`EMM regions or states <ecm-baseline_climate-zone>`. Scout therefore splits each census division's stock and energy data across the regions it overlaps, using factors derived from ComStock and ResStock building-level data.

Method
^^^^^^

For each census division, a factor is the share of that division's total that falls in a given EMM region or state. Factors are calculated from the ComStock and ResStock data and normalized so that the factors for each census division sum to 1. They are calculated separately for:

* the residential and commercial sectors,
* EMM regions and states,
* electricity, natural gas, distillate, and other fuels,
* energy use and stock, and
* end uses and, for electric heating and cooling, technologies.

Energy factors use modeled energy consumption. Stock factors use weighted floor area for commercial buildings and dwelling unit weights for residential buildings.

Factor files
^^^^^^^^^^^^

Factors are stored in |html-filepath| ./scout/supporting_data/convert_data/geo_map |html-fp-end|, in files named as follows: ::

   <Res|Com>_Cdiv_<EMM|State>_amy2018_<fuel>[_Stock][_Tech].csv

Files with ``_Stock`` in the name hold stock factors, and all others hold energy factors. Files with ``_Tech`` in the name hold the technology-level electricity factors. The ComStock and ResStock releases used are recorded in |html-filepath| ./scout/supporting_data/convert_data/geo_map/sdr_version.json\ |html-fp-end|.

The factors are applied by ``final_mseg_converter.py``, which prompts for the level of disaggregation to use. Scout's default baseline files use factors for all fuels and technology-level factors for electricity. These choices and the data release are written to the ``_cdiv_disagg_info`` key at the top of each output file.

Regenerating the factors
^^^^^^^^^^^^^^^^^^^^^^^^

Rerun this process when a new ComStock or ResStock release should be used, or when the mapping or disaggregation logic changes. The process has four steps, and each must be run from a specific directory:

#. Download the data using ``download_buildstock.py``, run from |html-filepath| ./scout/supporting_data/base_disagg\ |html-fp-end|.
#. Generate the factors using ``generate_geo_maps.py``, run from the same directory. With no flags, this regenerates the factors and copies them to the directory that Scout reads them from. Use ``--no-install`` to write them to the local ``output/`` directory without copying them, ``--install-only`` to copy files already in ``output/`` without regenerating them, or ``--help`` to see all options.
#. Regenerate the baseline files using ``final_mseg_converter.py``, run from the repository root. This script is interactive and must be run twice: once for EMM regions and once for states.
#. Regenerate the heating and cooling totals using ``htcl_totals.py``, run from the repository root.

See the :repo_file:`disaggregation README <scout/supporting_data/base_disagg/README.md>` for the commands, prompt selections, and files to commit.

.. _data-load-shapes:

Temporal disaggregation from annual to hourly demand
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Purpose
^^^^^^^

Hourly load shapes describe how annual baseline electricity use is distributed across the 8760 hours of the year. Scout uses them to support :ref:`time sensitive ECM features <ecm-features-tsv>`, :ref:`time sensitive valuation metrics <tsv-metrics-opt>`, and :ref:`sector-level hourly energy loads <sect-shapes-opt>`.

Source and processing
^^^^^^^^^^^^^^^^^^^^^

The load shapes are derived from ComStock and ResStock timeseries data, using AMY 2018 weather. By default, the data come from ComStock release 2025.3 and ResStock release 2025.1.

The source data are reported at 15-minute intervals, but Scout's load shapes are hourly. The data are processed as follows:

#. Each 15-minute value is assigned to the hour in which its interval falls, and each hour is labeled by its start time.
#. ComStock and ResStock report all timeseries in Eastern Standard Time, so each region's shape is shifted to that region's local standard time. Where a region spans multiple time zones, the time zone that covers most of its population is used.
#. Each shape is normalized so that its 8760 values sum to approximately 1. Shapes with no load in the source data remain all zero.

Load shape files
^^^^^^^^^^^^^^^^

Scout reads |html-filepath| ./scout/supporting_data/tsv_data/tsv_load_EMM.gz |html-fp-end| when regions are set to EMM and |html-filepath| ./scout/supporting_data/tsv_data/tsv_load_State.gz |html-fp-end| when regions are set to State. Both files use the same structure: ::

   {"residential" or "commercial": {
      <end use>: {
        <building type>: {
          "represented building types": ...,
          "load shape": {
            <region>: [<8760 hourly values>]}}}}}

The top level of each file also records the assumptions behind the data, including the weather basis, the time zone treatment, and the starting day of the week.

The EMM file covers all 25 EMM regions. The state file covers all 50 states and the District of Columbia. State-level analyses currently exclude Alaska and Hawaii, because Scout lacks the grid data needed to project their emissions and retail rates, so the data for those two states are not yet used.

Some load shapes are all zero because the source data show no load for that combination of end use, building type, and region. For example, the source data show no portable electric spa load for mobile homes in some states. Scout uses these shapes as zero load and does not issue a warning.

.. note::
   The source data show no commercial water heating load for California, so this shape is all zero for CA in the state file and for CANO and CASO in the EMM file. All commercial building types use this one water heating shape, so commercial water heating in these regions contributes no load to hourly calculations.

Building types
""""""""""""""

Residential load shapes are provided for each of three building types: single family homes (``SF``), drawn from ResStock single-family detached homes; multifamily homes (``MF``), drawn from buildings with five or more units; and mobile homes (``MH``). The pool heater and pool pump shapes for multifamily and mobile homes are copied from the single family shapes.

Commercial load shapes are named after the U.S. Department of Energy commercial reference building types used in EnergyPlus (for example, ``MediumOfficeDetailed``). Each shape is calculated from the ComStock buildings of one type, and the shape's ``represented building types`` key lists the EnergyPlus reference building types that it is applied to. The representative types follow the approach in Section 2.2.1, "Determining representative commercial building load shapes," of the `supplemental information <https://ars.els-cdn.com/content/image/1-s2.0-S2542435121002907-mmc1.pdf>`__ for Langevin et al. (2021). [#]_

.. [#] Langevin, J., Harris, C. B., Satre-Meloy, A., Chandra-Putra, H., Speake, A., Present, E., et al., and Satchwell, A. J. (2021). US building energy efficiency and flexibility as an electric grid resource. *Joule*, 5(8), 2102--2128. https://doi.org/10.5281/zenodo.4737655

Commercial heating, lighting, water heating, and plug loads use the medium office shape for all building types, and commercial refrigeration uses the large hotel shape for all building types. For these end uses, ``represented building types`` is ``"all"``. Commercial cooling, ventilation, and pumps use five shapes, each applied to a group of building types as shown in :numref:`tsv-com-bldg-types`.

.. _tsv-com-bldg-types:
.. table:: Commercial load shapes for cooling, ventilation, and pumps, and the EnergyPlus reference building types that each represents.

   +--------------------------+-----------------------------------------------------------------+
   | Load shape               | Represented building types                                      |
   +==========================+=================================================================+
   | ``LargeHotel``           | Large hotel, hospital                                           |
   +--------------------------+-----------------------------------------------------------------+
   | ``LargeOfficeDetailed``  | Large office, outpatient healthcare, small hotel                |
   +--------------------------+-----------------------------------------------------------------+
   | ``MediumOfficeDetailed`` | Medium office, primary school, secondary school, midrise        |
   |                          | apartment                                                       |
   +--------------------------+-----------------------------------------------------------------+
   | ``RetailStandalone``     | Standalone retail, strip mall retail, quick service restaurant, |
   |                          | full service restaurant, supermarket, small office              |
   +--------------------------+-----------------------------------------------------------------+
   | ``Warehouse``            | Warehouse                                                       |
   +--------------------------+-----------------------------------------------------------------+

.. _data-load-shapes-regen:

Regenerating the load shapes
""""""""""""""""""""""""""""

The load shapes are regenerated using ``update_tsv.py``, which requires access to the project's AWS Athena database. Run these commands from |html-filepath| ./scout/supporting_data/tsv_data/code\ |html-fp-end|, and run the commercial step before the residential step: ::

   python update_tsv.py --get_stockdata
   python update_tsv.py --insert_scouttsv --bstock commercial
   python update_tsv.py --insert_scouttsv --bstock residential

Use ``--stock_version`` to select a different ComStock and ResStock release, and ``--diag`` to run diagnostic checks on the results. See the :repo_file:`load shape README <scout/supporting_data/tsv_data/code/README.md>` for details.

.. _data-peak-periods:

Peak period definitions
^^^^^^^^^^^^^^^^^^^^^^^

The hourly data also make it possible to define peak periods. Scout uses two separate inputs to define them: *peak days*, which are based on building electricity load, and *peak and low demand hours*, which are based on electric system load.

Peak days
"""""""""

Scout uses a separate winter and summer peak day for each region. A region's peak day is the day containing its highest hourly total of commercial and residential electricity load in that season. This total is summed across all end uses and building types from the hourly ComStock and ResStock data downloaded in the first step of :ref:`data-load-shapes-regen`, in energy units, rather than from Scout's normalized load shape files. As with the load shapes, the hours are first shifted to each region's local standard time. Peak days apply to :ref:`time sensitive valuation metrics <tsv-metrics-opt>` that report maximum power, where ``--tsv_type`` is "power" and ``--tsv_power_agg`` is "peak".

Peak days are stored in two files in |html-filepath| ./scout/supporting_data/tsv_data\ |html-fp-end|:

* When regions are set to EMM, Scout uses each EMM region's peak day from ``tsv_peak_days_EMM.csv``.
* When regions are set to State, Scout uses each state's own peak day from ``tsv_peak_days_State.csv``. If a peak day is missing for Alaska or Hawaii, Scout uses the peak day of the state's representative EMM region. A missing peak day for any other region raises an error.

Season windows
''''''''''''''

Peak days are found within the following windows. The winter window is narrower than the winter season used for time sensitive valuation metrics, which runs through March 31. With the wider window, the highest "winter" load in warm and western regions can fall at the end of March, as load rises toward the cooling season.

.. table:: Windows used to find peak days, compared with the seasons used for time sensitive valuation metrics.

   +--------+-------------------------------+-------------------------------+
   | Season | Peak day window               | Metrics season                |
   +========+===============================+===============================+
   | Winter | Dec 1--Feb 28 (days 335--365, | Dec 1--Mar 31 (days 335--365, |
   |        | 1--59)                        | 1--90)                        |
   +--------+-------------------------------+-------------------------------+
   | Summer | Jun 1--Sep 30 (days 152--273) | Jun 1--Sep 30 (days 152--273) |
   +--------+-------------------------------+-------------------------------+

Flagged regions
'''''''''''''''

A peak near the edge of a window may reflect the window rather than a true seasonal peak. To check for this, the calculation extends each window by 30 days. If the extended window gives a different peak day with load more than 5% higher than the peak inside the official window, the region is flagged in the ``WinterPeakAtWindowBoundary`` or ``SummerPeakAtWindowBoundary`` column. The flag does not change the peak day that Scout uses.

Regenerating the peak days
''''''''''''''''''''''''''

After downloading the source data with the first ``update_tsv.py`` command in :ref:`data-load-shapes-regen`, run the following from the same directory: ::

   python compute_peak_days.py --stock_version 2025

See the :repo_file:`load shape README <scout/supporting_data/tsv_data/code/README.md>` for details.

Peak and low demand hours
"""""""""""""""""""""""""

Peak and low demand hours are daily hour ranges, set by season, EMM region, and year. Unlike peak days, they are not derived from ComStock and ResStock data: they are based on system-level load profiles that come directly from EIA's Electricity Market Module (EMM) simulations for the AEO. They apply when ``--tsv_daily_hr_restrict`` is "peak" or "low". The ``tsv_hrs_tot_*.csv`` files are based on total system demand and the ``tsv_hrs_net_*.csv`` files are based on system demand net of renewable generation. The ``base`` files use the AEO Reference Case and the ``lowogs`` files use the AEO Low Oil and Gas Supply side case.

The EMM system load visualizations used to help define these periods are available in this `shared folder <https://drive.google.com/drive/folders/1dzbYCJVXH4Rt0Yj9iuAYncY1arQzHf2J?usp=drive_link>`__.

State-level analyses use the hour ranges of each state's representative EMM region. See :numref:`tsv-nl-tab` for an example of these periods by climate zone.

.. _analysis-step-1:

Step 1: Develop initial ECM definition(s)
-----------------------------------------

Users may define entirely new ECMs or modify existing ECM definitions located in the |html-filepath| ./ecm_definitions |html-fp-end| directory. Each Scout ECM definition centers around seven user-specified attributes. Three of these seven attributes -- energy efficiency, installed cost, and lifetime -- may be assigned a probability distribution [#]_ instead of a point value; these attributes also require source information from the user. 

.. _ecm-sources:

Acceptable sources for ECM input definitions include: RSMeans_ (for installed cost); databases from EIA_, `ENERGY STAR`_, and national labs; peer-reviewed journal publications or reports; and product literature.

.. Acceptable sources for ECM input definitions include: RSMeans_ (for installed cost); `EnergyPlus/OpenStudio`_ (for energy efficiency, see :ref:`step 2 <analysis-step-2>`); databases from EIA_, `ENERGY STAR`_, and national labs; peer-reviewed journal publications or reports; and product literature.

Selections for the applicable baseline market parameters are used in :ref:`step 2 <analysis-step-2>` to retrieve total energy use, |CO2|, and operating cost data for the baseline market. The ECM can then be applied to that baseline market to calculate savings impacts. The specific values available for all of the applicable baseline market parameters are included in the :ref:`ecm-applicable-baseline-market` section.

.. _RSMeans: https://www.rsmeans.com/
.. _EnergyPlus/OpenStudio: http://apps1.eere.energy.gov/buildings/energyplus/
.. _EIA: https://www.eia.gov/analysis/studies/buildings/equipcosts/
.. _ENERGY STAR: https://www.energystar.gov/products/energy_star_most_efficient

.. _three residential: https://www.eia.gov/outlooks/aeo/assumptions/pdf/residential.pdf
.. _eleven commercial: https://www.eia.gov/outlooks/aeo/assumptions/pdf/commercial.pdf
.. _AEO: https://www.eia.gov/analysis/studies/buildings/equipcosts/pdf/full.pdf

.. _ecm-contents:

* Applicable baseline market parameters

   * Region (correspond to the 25 :ref:`EIA Electricity Market Module (EMM) regions <emm-reg>` by default; alternatively, the :ref:`contiguous U.S. states <state-reg>` or the five :ref:`AIA climate zones <cz-reg>`).
   * Building type (correspond to `three residential`_ and `eleven commercial`_ building types used in the EIA Annual Energy Outlook (AEO)).
   * Building vintage ("new" and/or "existing").
   * Fuel type ("electricity", "natural gas", "distillate", or -- for residential buildings only -- "other fuel").
   * End use (correspond to the major residential__ and commercial__ energy end uses defined in the AEO).
   * Technology name (for envelope components, technology names correspond to the names of residential__ and commercial__ thermal load components; for building equipment, technology names generally correspond to major equipment types used in the AEO_ [#]_).

.. anonymous links for the multiple cases of "residential" or "commercial" as the link text
.. __: https://www.eia.gov/outlooks/aeo/data/browser/#/?id=4-AEO2026&cases=cb2026&sourcekey=0
.. __: https://www.eia.gov/outlooks/aeo/data/browser/#/?id=5-AEO2026&cases=cb2026&sourcekey=0
.. __: https://github.com/trynthink/scout/blob/master/scout/supporting_data/thermal_loads_data/1999%20Residential%20heating%20and%20cooling%20loads%20component%20analysis.pdf
.. __: https://github.com/trynthink/scout/blob/master/scout/supporting_data/thermal_loads_data/1999%20Commercial%20heating%20and%20cooling%20loads%20component%20analysis.pdf

* Market entry and exit year                                

   * Market entry year reflects the first year the ECM is commercially available, while market exit year typically reflects a future efficiency standard that would render the ECM obsolete. 

* Energy efficiency                                        

   * Energy efficiency is specified at the unit level in absolute terms (e.g., U-value and solar heat gain coefficient for a window, or COP for a heat pump) using the :ref:`required units <ecm-performance-units>` or as a percentage relative savings value. 

..   * Relative savings percentages can be drawn from results of EnergyPlus/OpenStudio simulations. In such cases, the user flags the use of EnergyPlus/OpenStudio results in the energy efficiency input definition, and these results are filled in as part of :ref:`step 2 <analysis-step-2>` of the ECM analysis process.

* Installed cost

   * Product or technology :ref:`installed cost <first-ecm-installed-cost>` should be specified in absolute (not incremental) terms.
   * Cost units vary by building sector and technology type, as specified in the :ref:`ECM Definition Reference <ecm-installed-cost-units>`.

* Lifetime

   * Expected lifetime of the ECM in years.

* Additional ECM features

   * Is the ECM a service add-on or replacement?

      * ECMs may either directly replace the service of a comparable "business-as-usual" technology (e.g., a more efficient air source heat pump) or enhance the efficiency of this incumbent technology (e.g., a window film or HVAC controls retrofit).  
      * The choice of whether an ECM is of the "replacement" or "add-on" type has implications for cost calculations. In the former case, the ECM's incremental installed cost is calculated relative to that of the comparable baseline unit; in the latter case, the baseline cost is zero and the ECM's incremental installed cost is equal to its installed cost.

   * Does the ECM require fuel switching?

      * In cases where an ECM has a different fuel type than a comparable "business-as-usual" technology (e.g., an electric cold climate heat pump replacing a gas furnace for heating service), the user must specify the fuel type switched to (e.g., "electricity").

   * Time sensitive valuation of energy efficiency

      * Optionally, a user may specify one or more ECM features that apply efficiency impacts differently according to time of day and season, using hourly baseline energy load shapes, electricity costs, and average |CO2| emissions factors.

   * Will the ECM be combined with other ECMs in a package?

      * Individual ECMs may be combined into :ref:`package ECMs <analysis-packages>` that capture interactions between HVAC equipment and envelope and/or controls improvements, or between lighting equipment and controls improvements.

.. _analysis-step-2:

Step 2: Finalize ECM definition
-------------------------------

ECM definitions from :ref:`step 1 <analysis-step-1>` are finalized using the |html-filepath| ecm_prep.py |html-fp-end| module. The total (stock-wide) energy use, |CO2| emissions, and operating costs of the ECM are calculated for baseline and efficient cases, not accounting for ECM competition.

.. ECM definitions from :ref:`step 1 <analysis-step-1>` are finalized in two ways using the |html-filepath| ecm_prep.py |html-fp-end| script: 1) ECM energy efficiency is updated with results from EnergyPlus/OpenStudio simulations, and 2) the total (stock-wide) energy use, |CO2| emissions, and operating costs of the ECM are calculated for baseline and efficient cases, without accounting for ECM competition. Note that the former is only required when a user has flagged EnergyPlus/OpenStudio as the source of energy efficiency data in :ref:`step 1 <analysis-step-1>`.

.. _OpenStudio Measures: http://nrel.github.io/OpenStudio-user-documentation/getting_started/about_measures/
.. _EnergyPlus whole building energy simulation engine: https://energyplus.net/
.. _commercial reference building models: http://energy.gov/eere/buildings/commercial-reference-buildings
.. _on GitHub: https://github.com/NREL/OpenStudio-PTool/tree/master/design_docs

.. analysis-step-2-energyplus: (CONVERT BACK TO SECTION REFERENCE TAG)

.. Finalizing ECM efficiency input via EnergyPlus/OpenStudio
   ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. * Scout ECMs applicable to commercial buildings can be represented as `OpenStudio Measures`_ and simulated with the `EnergyPlus whole building energy simulation engine`_. EnergyPlus is capable of representing detailed heating, cooling, lighting, and other energy uses in buildings; it is thus well suited to represent ECMs that may affect energy use across multiple end uses (e.g., advanced envelope materials that affect both heating and cooling loads; high efficiency lighting that reduces cooling loads and increases heating loads; integrated heat pumps that save heating, cooling, and water heating energy; and building controls that save heating, cooling, lighting, and/or plug load energy).
   * OpenStudio Measures are applied to 16 `commercial reference building models`_ across five building vintages [#]_ and eight Building America climate zones [#]_.
   * Measure energy use outputs are specified by climate zone, building type, building vintage, fuel type, and end use. By comparing Measure energy use outputs against the energy use outputs of an equivalent baseline model with no Measures applied and mapping OpenStudio building types and vintages to those of Scout, relative energy savings percentages can be calculated and then used to specify a Scout ECM's energy efficiency.  
   * An initial set of OpenStudio Measures for Scout is under active development `on GitHub`_.  

.. _Annual Energy Outlook (AEO) reference case: https://www.eia.gov/outlooks/aeo/tables_ref.php

.. _analysis-baseline-calc:

Calculating total baseline energy, |CO2|, and cost (uncompeted)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

   * Total uncompeted energy use, |CO2| emissions, and operating cost baselines are calculated for each ECM from a projection of U.S. building stock, energy use, and unit characteristics over the _`modeling time horizon`, which runs from the AEO base year (e.g., 2026 for AEO 2026 data) through 2050. These baseline data are mostly drawn from the inputs and outputs of the EIA `Annual Energy Outlook (AEO) reference case`_ simulations. [#]_ Where AEO data are not available, such as for building envelope component and electronics technologies, BTO develops original datasets using multiple sources external to DOE.

      * Baseline stock data represent the total number of units of a certain incumbent or "business-as-usual" technology associated with a given baseline market and year in the projection period. An example is the number of air-source heat pump units in all existing single family homes in mixed dry climates in the year 2020. When a number of units value is not available or not applicable for a baseline market, such as for building envelope component technologies, total building floor area square footage associated with that baseline market and year is used to quantify the baseline stock.
      * Baseline energy use data represent the total energy use attributed to a certain baseline market and year in the projection period. For example, the energy used to provide heating in all existing single family homes in mixed dry climates in the year 2031.
      * Baseline technology characteristics data represent the primary attributes of an incumbent or "business-as-usual" building technology, namely the technology's energy efficiency (in absolute units, e.g., COP), installed cost, and lifetime. Additionally, these data include consumer choice parameters for each technology, which are used for ECM competition (see :ref:`step 3 <analysis-step-3>`).

   * Once baseline energy use numbers are established for each technology, these energy use numbers are by default translated from site to source (or "primary") energy using the fossil fuel equivalence method, with site-source conversion factors calculated from the electricity and electricity related losses data in the `AEO energy consumption by sector and source table`_. Users may instead select the `captured energy method`_ for site-source conversion or report results in site energy terms (see the ``--captured_energy`` and ``--site_energy`` :ref:`ecm_prep.py options <tuts-3-cmd-opts>`).
   * `Fuel-specific energy costs`_ and |CO2| emission intensities, calculated by dividing fuel-specific |CO2| emissions_ by fuel-specific `energy use`_, are also derived from AEO data. When the default EMM regions or states are used, electricity prices and |CO2| emission intensities are resolved by region (e.g., by EMM region from AEO Table 54); otherwise, national values are used. Users may also substitute alternative grid scenarios for the AEO electricity emissions intensities (see the ``--alt_ref_carb`` and ``--grid_decarb`` :ref:`ecm_prep.py options <tuts-3-cmd-opts>`). |CO2| emissions costs are drawn from the U.S. Environmental Protection Agency `social cost of greenhouse gases`_ estimates [#]_.

.. _energy use: 
.. _AEO energy consumption by sector and source table: https://www.eia.gov/outlooks/aeo/data/browser/#/?id=2-AEO2026&cases=cb2026&sourcekey=0
.. _Fuel-specific energy costs: https://www.eia.gov/outlooks/aeo/data/browser/#/?id=3-AEO2026&cases=cb2026&sourcekey=0
.. _emissions: https://www.eia.gov/outlooks/aeo/data/browser/#/?id=17-AEO2026&cases=cb2026&sourcekey=0
.. _stocks-and-flows: https://en.wikipedia.org/wiki/Stock_and_flow
.. _captured energy method: https://www.energy.gov/sites/prod/files/2016/10/f33/Source%20Energy%20Report%20-%20Final%20-%2010.21.16.pdf
.. _social cost of greenhouse gases: https://www.epa.gov/system/files/documents/2023-12/epa_scghg_2023_report_final.pdf

.. ADD LINK TO FIRST BULLET IN THIS SECTION WITH FURTHER DETAILS REGARDING THE DEVELOPMENT OF ORIGINAL DATASETS TO AUGMENT THE AEO DATA

Calculating total efficient energy, |CO2|, and cost (uncompeted)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

   * Total uncompeted energy use, |CO2|  emissions, and operating cost baselines calculated for an ECM from the input data are used to generate the total uncompeted energy use, |CO2| emissions, and operating costs with the ECM implemented - herein referred to as the "efficient" case - as follows:

      * calculate an efficient energy fraction for the ECM; this is the fraction of per unit energy use under a full ECM implementation compared to the per unit energy use of a baseline case with no ECM implementation,
      * multiply the efficient energy fraction by the ECM's total baseline energy use to yield an efficient energy use total, and
      * use the ECM's total efficient energy use to calculate its total efficient |CO2| emissions and operating costs, using |CO2| emission intensities, fuel-specific energy cost data, and the `social cost of greenhouse gases`_.

   * The magnitude of the difference between an ECM's total baseline and efficient energy, |CO2|, and operating costs depends on what portion of the ECM's baseline market it can affect in each year of the projected time period. This available market portion is determined by `stocks-and-flows`_ in the baseline markets over time. The primary stock-and-flow variables accounted for in Scout are listed here.

      * Stock variables (measured at a point in time, i.e., in a given year)

         * Competed stock – defined as the number of technology units that are new or up for retrofit/replacement in a given year.
         * Non-competed stock – defined as the number of existing technology units not up for retrofit/replacement.

      * Flow variables (measured over a period of time, i.e., from year to year)

         * New additions – defined as the technology units associated with new building construction; it is a fraction of the total existing technology units, determined by the ratio of new buildings to total buildings (residential) or new square footage to total square footage (commercial). The NEMS residential__ and commercial__ sub-module documentation outlines the derivation of the new and total buildings stock and square footage data.
         * Retrofits – defined as the technology units up for replacement before the end of their useful lifetime; it is a fraction of the total existing technology units. Early retrofits are not modeled by default (i.e., the retrofit rate is zero); users may enable :ref:`component-specific early retrofit rates <retro-tab>` derived from renovation data in the Commercial Buildings Energy Consumption Survey (CBECS) and the American Housing Survey, either held constant or increasing over time (see the ``--retrofit_type`` :ref:`ecm_prep.py option <tuts-3-cmd-opts>`).
         * Replacements – defined as the technology units at the end of their useful lifetime; it is a fraction of the total existing technology units, determined by 1/lifetime of the existing technology, excepting technical potential cases (see next bullet).

.. __: https://www.eia.gov/analysis/pdfpages/m067index.php
.. __: https://www.eia.gov/analysis/pdfpages/m066index.php

   * _`ECM diffusion` into baseline markets is modeled under technical potential and maximum adoption potential scenarios. In both cases, the available market portion is entirely captured by ECMs (e.g., no competed stock remains with a "business-as-usual" technology). [#]_ The primary difference between the two scenarios is in how they define competed stock for the first year of ECM market entry:

      * in the technical potential case, an ECM competes for all new and existing stock in its market entry year, while 
      * in the maximum adoption potential scenario, an ECM competes for all new stock and existing stock that is up for retrofit or replacement in its market entry year.   

   * Under these two scenarios, the portions of a baseline market that are captured by an ECM never return to a "business-as-usual" technology option. In a technical potential case, this means the complete market saturation an ECM secures upon market entry is sustained across the entire projection period.
   * Because baseline markets are comprised mostly of existing stock (typically 97% or more in each year) and existing stock retrofit rates are zero by default and low when enabled (generally less than 2% in each year), the market diffusion of an ECM in a maximum adoption potential scenario is mostly driven by existing stock replacement rates. As shown in the maximum adoption scenario results of :numref:`ecm-diffusion-example`, replacement of technologies with short lifetimes yields immediate market saturation for an ECM (:numref:`ecm-diffusion-example`\ a) and no difference between the technical potential and maximum adoption potential scenario results, while replacement of technologies with moderate to long lifetimes yields more gradual diffusion of an ECM into its baseline market (:numref:`ecm-diffusion-example`\ b and :numref:`ecm-diffusion-example`\ c).

.. _ecm-diffusion-example:
.. figure:: images/Scout_Diffusion_Example.jpg

   Scout ECMs are applied to a baseline energy market under two technology diffusion scenarios: maximum adoption and technical potential. In a maximum adoption case, diffusion rates depend on realistic rates of new construction and retrofits in a given year, as well as the rate of turnover in the existing baseline equipment that an ECM could replace. The three ECMs shown represent (from left to right) fast, moderate, and slow diffusion rates under a maximum adoption scenario.

   * While the total baseline and efficient ECM energy, |CO2|, and operating costs calculated in this step account for stocks-and-flows, they do not account for competition across multiple ECMs for the same baseline market. ECM competition is handled in :ref:`step 3 <analysis-step-3>`.

.. _analysis-packages:

Combining ECMs into packages
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

   * Package ECMs combine individual ECMs to represent the interactions among them; see :ref:`package-ecms` for how packages are defined and which types of ECMs can be packaged.
   * The uncompeted baseline and efficient energy, |CO2|, and operating costs of each contributing ECM are first calculated as described above and then merged into a single package, as follows:

      * where contributing ECMs apply to the same baseline market segment (i.e., the same region, building type and vintage, fuel type, end use, and technology), the overlap is removed so that the baseline market is counted once and savings are not double counted [#]_;
      * where HVAC equipment and envelope ECMs both affect heating or cooling energy use in the same region, building type and vintage, fuel type, and end use, the equipment ECM's energy, |CO2|, and operating costs are further adjusted to reflect the combined performance of the equipment and envelope improvements, rather than the sum of their separate savings [#]_; and
      * any user-specified benefits from packaging are applied: an ``energy savings increase`` reduces the package's efficient-case energy use, |CO2| emissions, and associated costs by the given fraction, and a ``cost reduction`` reduces the package's installed cost by the given fraction.

   * The package's market entry year is the earliest, and its market exit year the latest, across its contributing equipment ECMs; its lifetime is the average lifetime of those ECMs.
   * By default, the installed cost of an HVAC equipment and envelope package includes only the HVAC equipment costs. With the ``--pkg_env_costs`` :ref:`option <tuts-3-cmd-opts>`, envelope costs are added (for commercial buildings, after converting them from units of floor area to the heating or cooling service demand units of the equipment costs). Its "include HVAC" setting also keeps the contributing equipment-only ECMs in the analysis to compete with the packages; its "exclude HVAC" setting does not.
   * With the ``--pkg_env_sep`` :ref:`option <tuts-3-cmd-opts>`, each HVAC equipment and envelope package is also prepared as a "(CF)" counterfactual in which the contributing HVAC equipment ECMs are held at baseline performance and cost, so that the impacts of the envelope portion of the package can be isolated.

.. Time sensitive adjustment of total energy, |CO2|, and cost
.. ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

..    * In cases where an ECM's efficiency impacts differ according to time of day and season, adjustment factors are applied to the annual energy, |CO2|, and cost totals calculated above to reflect these sub-annual effects. [#]_ :numref:`tsv-approach` summarizes the general approach used to develop the adjustments; data sources and preparation are further described below.

..    * The adjustment factors rely on four data sources:

..       * `geographical mapping data`_ developed by the U.S. Department of Energy that associate states, NERC regions and AIA climate zones with U.S. county-level population data,
..       * seasonal hourly `energy load shapes data`_ from the Electric Power Research Institute (EPRI),
..       * monthly `time of use utility rate data`_ from the Utility Rate Database (URDB), and
..       * seasonal hourly `marginal emissions data`_ from a 2012 Carnegie Mellon University (CMU) study of the U.S. electricity system.

..    * The data are translated into the format needed to support adjustment factors as follows:

..       * EPRI hourly load shapes, which are originally specified by NERC region, residential and commercial sector, end use, and peak (Jun--Sep) and off-peak (Oct--May) seasons, are translated to AIA climate zones using the geographical mapping data, then translated to summer (May--Sep), winter (Nov--Feb), and intermediate (all other months) seasons.
..       * URDB rates, which are originally specified by individual utility, residential and commercial sector, and month, are first translated to state-level geographic breakdown using `Form EIA-861`_, and then to AIA climate zones using the geographical mapping data; the monthly data are also aggregated into summer (May--Sep), winter (Nov--Feb), and intermediate (all other months) seasons.
..       * CMU hourly marginal emissions estimates, which are originally specified by NERC region and summer (May--Sep), winter (Nov--Feb), and intermediate (all other months) seasons, are translated to  AIA climate zones using the geographical mapping data.

..    .. _tsv-approach:
..    .. figure:: images/TSV_Approach.* 

..       This figure shows the three types of adjustment factors used to re-weight energy, |CO2|, and cost totals by time of day and season. First, the energy use adjustment distributes the annual energy use of a given climate zone, building type, and end use across all 24 hours of the day in summer, winter, and intermediate seasons (using the type of curves shown at bottom left). Second, the energy cost adjustment multiplies the hourly and seasonal energy use totals by hourly electricity prices for each season (using the type of curves shown at bottom center), which are specified by climate zone and building type. Finally, the |CO2| adjustment multiplies the hourly and seasonal energy use totals by associated hourly marginal emissions factors for each season (using the type of curves shown at bottom right), which are specified by climate zone. Form EIA-861 data are used to map utility rate data from utility region to state, and county-level population data are used to develop mappings from state and NERC region to the AIA climate zones.


.. Once user ECM definitions have been finalized in this step, the names of the ECMs are added to |html-filepath| run_setup.json |html-fp-end|, which contains a list of active ECM names to analyze in :ref:`step 3 <analysis-step-3>`. Users may choose to analyze only a subset of these existing ECMs by moving the names of ECMs that are not of interest in their analysis from the "active" to "inactive" lists in the |html-filepath| run_setup.json |html-fp-end| file. For example, such ECM subsets might exclude "add-on" ECMs, ECMs that involve fuel switching, or ECMs based on prospective cost or efficiency targets. Users may also run the |html-filepath| run_setup.py |html-fp-end| module, which can automatically move ECMs based on keyword searches of ECM names, as well as select ECMs based on the user's desired climate zone(s), building type(s), and structure type(s).

.. .. _geographical mapping data: https://docs.google.com/spreadsheets/d/1zT7DFaBNU8Oq2ofPv4SBKvbhk15n-Daz-ayhpczr8Q4/edit?usp=sharing
.. .. _energy load shapes data: http://loadshape.epri.com/enduse
.. .. _time of use utility rate data: https://openei.org/apps/USURDB/
.. .. _marginal emissions data: https://pubs.acs.org/doi/abs/10.1021/es300145v
.. .. _Form EIA-861: https://www.eia.gov/electricity/data/eia861/


.. _analysis-step-3:

Step 3: Simulate ECM impact
---------------------------

The final step, contained in the |html-filepath| run.py |html-fp-end| module, calculates each ECM's total energy savings, avoided |CO2| emissions, and operating cost savings impacts based on the total uncompeted energy use, |CO2| emissions, and operating costs calculated in :ref:`step 2 <analysis-step-2>`. Cost savings impacts are used to calculate per-unit financial metrics for the ECMs. Here, both competed and uncompeted ECM impacts and financial metrics are calculated. 

Calculating uncompeted ECM energy savings and financial metrics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* Uncompeted ECM energy savings, avoided |CO2| emissions, and operating cost savings impacts are calculated by subtracting the total uncompeted efficient energy, |CO2|, and operating costs calculated in :ref:`step 2 <analysis-step-2>` from total uncompeted baseline energy, |CO2|, and operating costs calculated in :ref:`step 2 <analysis-step-2>`. Note that each of these total figures are calculated for technical potential and maximum adoption potential scenarios, and therefore ECM impacts and financial metrics are also described in terms of these scenarios.

* ECM _`financial metrics` are calculated by normalizing ECM savings impacts to the total number of stock units and comparing unit savings to the ECM's incremental capital cost over the comparable "business-as-usual" technology.

   * Internal Rate of Return (IRR) is the discount rate that balances the net present value of the ECM cost (negative cash flow) against the savings realized by the ECM on a per-unit basis (positive effective cash flow). 
   * Simple Payback Period divides the per-unit cost of the ECM by its per-unit annual energy savings compared to the "business-as-usual" unit.
   * Cost of Conserved Energy (CCE) divides the per-unit cost of the ECM by its discounted [#]_ per-unit lifetime savings compared to the "business-as-usual" unit. In one variant of the CCE calculation, discounted lifetime cost savings from avoided |CO2| emissions are added to the numerator of the calculation, using `social cost of greenhouse gases`_ estimates for |CO2| as a carbon tax.
   * Cost of Conserved |CO2| (CCC) follows the same calculation as CCE, but uses avoided |CO2| emissions in the denominator and energy cost savings in the numerator (if applicable).

.. _ECM-competition:

Competing ECMs and updating savings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* ECMs with overlaps in their applicable baseline markets compete for the overlapping portions of these markets on the basis of their cost effectiveness from a consumer perspective. In general, ECMs with lower incremental capital costs and higher operational cost savings across their lifetimes capture larger portions of the overlapping baseline markets.
* For example, R-5, R-7, or R-10 window ECMs could each replace the same "business-as-usual" window technology. The initial savings impacts calculated for each of these ECMs will be based on the entire applicable baseline market. Those savings impacts must be scaled by the share of the baseline window market each ECM is modeled as capturing to avoid double counting of savings. Assuming the R-7 window is most cost effective and R-10 is least cost effective, the market shares might be R-5, 35%; R-7, 45%; and R-10, 20%.
* This use of market shares to reflect ECM competition ensures that competing ECMs with similar levels of cost effectiveness will have similar savings impacts after adjusting for competition.
* In general, ECM competition calculations in Scout weigh an ECM's annualized capital and operating costs against the capital and operating costs for competing ECMs to determine each ECM's competed market share. However, the specific calculation steps differ somewhat between the residential and commercial building sectors.
* :ref:`Package ECMs <analysis-packages>` compete in the same way as individual ECMs. The individual ECMs that contribute to a package do not compete separately, with the exception of equipment-only ECMs retained using the "include HVAC" setting of the ``--pkg_env_costs`` option.
* Once ECM market shares are determined, uncompeted ECM savings impact estimates are multiplied by these market shares to arrive at competed ECM energy savings, avoided |CO2| emissions, and operating cost savings impacts. 
* For heating and cooling ECMs, a post-competition calculation is needed to ensure that total supply-side heating/cooling energy use (e.g., as consumed by a heat pump, or furnace) equals total demand-side heating/cooling energy use (e.g., that attributable to heat transfer through the envelope and other thermal load components). 

.. IN BULLET 4, ADD LINK TO COMPETITION CALCULATION DETAILS FOR RESIDENTIAL AND COMMERCIAL

ECM-specific results from the analysis of the portfolio of ECMs
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* Filter variables summarize an ECM's applicable region(s), building class(es), and end use(s).
* Baseline and efficient results summarize an ECM's total baseline and efficient energy use, |CO2| emissions, and operating costs, as well as the savings realized by comparing the efficient case to the baseline case. Baseline and efficient results are reported as totals for the ECM and also broken down by region, building class (residential/commercial and new/existing), and end use [#]_. Users may optionally add a breakdown by fuel type and request more detailed region, building type, and fuel type breakdowns (see the ``--split_fuel`` and ``--detail_brkout`` :ref:`ecm_prep.py options <tuts-3-cmd-opts>`).
* Financial metrics summarize an ECM's `financial metrics`_.
* If applicable, average and 5th/95th percentile values are reported for all efficient markets, savings, and financial metrics outputs to accommodate ECM input uncertainty analysis.

.. _ASHRAE 90.1-2004: https://www.ashrae.org/resources--publications/bookstore/standard-90-1-document-history
.. _ASHRAE 90.1-2010: https://www.ashrae.org/resources--publications/bookstore/standard-90-1-document-history
.. _ASHRAE 90.1-2013: https://www.ashrae.org/resources--publications/bookstore/standard-90-1-document-history
.. __: https://www.eia.gov/analysis/pdfpages/m067index.php
.. __: https://www.eia.gov/analysis/pdfpages/m066index.php
.. _real discount rate: https://en.wikipedia.org/wiki/Real_interest_rate
.. _Guidelines and Discount Rates for Benefit-Cost Analysis of Federal Programs: https://www.whitehouse.gov/wp-content/uploads/legacy_drupal_files/omb/circulars/A94/a094.pdf

.. rubric:: Footnotes

.. [#] Currently supported distributions: |supported-distributions|.
.. [#] Note that this document does not cover lighting, where varying bulb types are used, or Miscellaneous Electric Loads (MELs), which are not broken into specific technologies in the Annual Energy Outlook.
.. [#] EIA provides detailed documentation on the assumptions of the National Energy Modeling System (NEMS) it uses to project residential__ and commercial__ sector energy use out to 2050 for the AEO.
.. [#] Data derived from Table A.5 (annual, unrounded social cost of |CO2|) of the EPA 2023 report, assuming a 2% near-term discount rate.
.. [#] This is the default behavior. Users may optionally retain some of the available market portion with "business-as-usual" technology by automatically adding ECMs with typical efficiency to compete with user-defined ECMs (``--add_typ_eff``) or by applying exogenous rates of conversion to heat pumps and other electric equipment (``--exog_hp_rate_scenario``); see the :ref:`ecm_prep.py options <tuts-3-cmd-opts>`.
.. [#] The segment's baseline is split among the ECMs in proportion to their savings, and each ECM's efficient-case results are reduced by the other ECMs' savings, scaled by its baseline share and its own relative performance on the stock it captures. E.g., for a 100-unit baseline, a heat pump ECM (A) that saves 30% on the 50% of the stock it captures saves 15 units, and a controls ECM (B) for the same heat pumps that saves 10% on the 80% of the stock it captures saves 8 units. A receives 15/23 = 65% of the baseline and B receives 35%. A's efficient energy use is 85 × 0.65 − 8 × 0.65 × (1 − 0.3) = 51.8 units and B's is 92 × 0.35 − 15 × 0.35 × (1 − 0.1) = 27.3 units, where 85 and 92 are each ECM's efficient energy use on its own. The package's efficient energy use is thus 79.1 units and its savings are 20.9 units, rather than the 23 units from adding the two ECMs' separate savings.
.. [#] The equipment ECM's efficient-case results are multiplied by one minus the envelope ECMs' fractional savings of heating or cooling energy, so the savings combine multiplicatively: e.g., 40% equipment savings and a 20% envelope load reduction yield 1 − (0.6 × 0.8) = 52% package savings, not 60%.
.. [#] We use a default `real discount rate`_ of 7%, based on the Office of Management and Budget's `Guidelines and Discount Rates for Benefit-Cost Analysis of Federal Programs`_, p. 9 ("Base-Case Analysis"). 
.. [#] End use categories for the markets and savings are not the same as the AEO end uses. The reported categories are: Heating (Equip.), Cooling (Equip.), Heating (Env.), Cooling (Env.), Ventilation, Lighting, Water Heating, Refrigeration, Cooking, Computers and Electronics, and Other. Heating and cooling are split between equipment (e.g., heat pumps, furnaces) and envelope (e.g., windows, insulation) impacts; "Other" includes drying, fans and pumps, ceiling fans, and miscellaneous electric loads.
.. .. [#] The vintages are: pre-1980, 1980-2004, `ASHRAE 90.1-2004`_, `ASHRAE 90.1-2010`_, and `ASHRAE 90.1-2013`_.
.. .. [#] A representative city is simulated for each climate zone: Houston, TX (hot humid); Baltimore, MD (mixed humid); El Paso, TX (hot dry); Albuquerque, NM (mixed dry); San Francisco, CA (marine); Chicago, IL (cold); Duluth, NM (very cold), Fairbanks, AK (sub arctic).
.. .. [#] Effectively, these adjustment factors assign value to ECMs that would not otherwise show any benefits. For example: in the absence of time-sensitive valuation, an ECM that shifted loads from peak periods of energy demand to off-peak periods of demand would not have any value in terms of energy savings, cost, or avoided |CO2|; under time-sensitive valuation, however, the ECM moves energy from a high energy price period to a low energy price period, which will be reflected as energy cost savings for the ECM.
