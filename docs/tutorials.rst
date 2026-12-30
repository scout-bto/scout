.. Substitutions
.. |--| unicode:: U+2013   .. en dash
.. |---| unicode:: U+2014  .. em dash, trimming surrounding whitespace
   :trim:

.. |br| raw:: html

   <br />

.. _tutorials:

Local Execution Tutorials
=========================

.. _tuts-1:

Tutorial 1: Creating and editing ECMs
-------------------------------------

Before beginning this tutorial, it is recommended that you review the :ref:`list of parameters <ecm-contents>` in an ECM definition.

The :ref:`json-schema` should always be in your back pocket as a reference. This section includes brief descriptions, allowable options, and examples for each of the fields in an ECM definition. You might want to have it open in a separate tab in your browser while you complete this tutorial, and any time you're authoring or editing an ECM.

The example in this tutorial will demonstrate how to write new ECMs so that they will be compliant with all relevant formatting requirements and provide the :ref:`needed information <ecm-contents>` about a technology in the structure expected by the Scout analysis engine. This example is intentionally plain to illustrate the basic features of an ECM definition and is *not* an exhaustive description of all of the detailed options available to specify an ECM. These additional options are presented in the :ref:`ecm-features` section, and the :ref:`json-schema` has detailed specifications for each field in an ECM definition. In addition, this tutorial includes information about how to :ref:`edit existing ECMs <editing-ecms>` and :ref:`define package ECMs <package-ecms>`.

As a starting point for writing new ECMs, an empty ECM definition file is available for :download:`download </examples/blank_ecm.json>`. Reference versions of the tutorial ECMs are also provided for download to check one's own work following completion of the examples. To create or update many ECMs at once, they can instead be described in a spreadsheet and converted to JSON files, as described in :ref:`ecm-spreadsheet`.

Each new ECM created should be saved in a separate file. To add new or edited ECMs to the analysis, the files should be placed in the |html-filepath| ./ecm_definitions |html-fp-end| directory, or in a :ref:`directory specified by the user <opts_specify_ecm>`. Further details regarding where ECM definitions should be saved and how to ensure that they are included in new analyses are included in :ref:`Tutorial 3 <tuts-3>`.

JSON syntax basics
~~~~~~~~~~~~~~~~~~

Each ECM for Scout is stored in a JSON_-formatted file. JSON files are human-readable (they appear as plain text) and are structured as (nested) pairs of *keys* and *values*, separated by a colon and enclosed with braces. [#]_ ::

   {"key": "value"}

.. warning::
   JSON files have important `formatting rules`_ that must be strictly observed. JSON files that do not follow these rules are "invalid" and cannot be used by any program.

.. _formatting rules:
.. _JSON: http://www.json.org

Keys are *always* text – both letters and numbers are acceptable – enclosed in double quotes. Values can take one of several forms, such as numbers, boolean values (i.e., true, false), or lists (multiple values separated by commas and enclosed in brackets). A value must always be provided for each key. ::

   {"temperature": 450}
   {"activated": true}
   {"preferred colors": ["red", "green", "blue"]}
   {"reported heights": [1.79, 1.83, 1.64, 1.91]}

There can be multiple key-value pairs at the same level, separated by commas. ::

   {"name": "HAL", "model": 9000, "service date": "1992-01-12"}

Values can also be additional key-value pairs, thus creating a nested structure. ::

   {"vehicle 1": {"make": "Ford", "model": "F-150"}}
   {"name": "HAL", "model": 9000, "service date": "1992-01-12",
    "manufacturing location": {"country": "US", "state": "IL", "city": "Urbana"}}

Among key-value pairs at the same level, the order of entries does not matter.

We will use these formatting guidelines to write new ECMs.


.. _example-ecm-1:

Your first ECM definition
~~~~~~~~~~~~~~~~~~~~~~~~~

The required information for defining this ECM will be covered in the same order as the :ref:`list of parameters <ecm-contents>` in the :ref:`analysis-approach` section. For all of the fields in the ECM definition, details regarding acceptable values, structure, and formatting are provided in the :ref:`ECM JSON schema <json-schema>`.

If after completing this tutorial you feel that you would benefit from looking at additional ECM definitions, you can browse the :repo_file:`ECM definition JSON files <ecm_definitions>` available on GitHub.

For this example, we will be creating an ECM for LED troffers for commercial buildings. Troffers are square or rectangular light fixtures designed to be used in a modular dropped ceiling grid commonly seen in offices and other commercial spaces.

The finished ECM specification is available to :download:`download </examples/led_troffers.json>` for reference.

To begin, the ECM should be given a descriptive name less than 40 characters long (including spaces). Details regarding the characteristics of the technology that will be included elsewhere in the ECM definition, such as the cost, efficiency, or lifetime, need not be included in the name. The key for the name is simply ``name``. ::

   {"name": "LED Troffers"}

If the ECM describes a technology currently under development, the name should contain the word "Prospective" in parentheses. If the ECM describes or is derived from a published standard or specification, its version number or year should be included in the name.

.. note::
   In this tutorial, JSON entries will be shown with leading and trailing ellipses to indicate that there is additional data in the ECM definition that appears before and/or after the text of interest. ::

      {...
       "key_text": "value",
       ...}

.. _base_mkt:

Applicable baseline market
**************************

The applicable baseline market parameters specify the climate zones, building types, structure types, end uses, fuel types, and specific technologies for the ECM.

The climate zone(s) can be given as a single string, if only one climate zone applies, or as a list if a few climate zones apply. The climate zone entry options are outlined in the :ref:`ecm-baseline_climate-zone` section, and formatting details are in the :ref:`applicable section <json-climate_zone>` of the JSON schema. If the ECM is suitable for all climate zones, the shorthand string ``"all"`` can be used in place of a list of all of the climate zone names. These shorthand terms are discussed further in the :ref:`ecm-features-shorthand` section.

LED troffers can be installed in buildings in any climate zone, and for convenience, the available shorthand term will be used in place of a list of all of the climate zone names. ::

   {...
    "climate_zone": "all",
    ...}

Building type options include specific residential and commercial building types, given in the :ref:`ecm-baseline_building-type` section, as well as several shorthand terms. A single string, list of strings, or shorthand value(s) are all allowable entries, as indicated in the :ref:`json-bldg_type` field reference.

Though LED troffers are most commonly found in office and other small commercial settings, they are found to some limited extent in most types of commercial buildings. Rather than limiting the ECM to only some building types, the technology field will be used to restrict the applicability of the ECM to only the energy used by lighting types that could be replaced by LED troffers. ::

   {...
    "bldg_type": "all commercial",
    ...}

ECMs can apply to only new construction, only existing buildings, or all buildings both new and existing. This is specified under the :ref:`json-structure_type` key with the values "new," "existing," or "all," respectively.

LED troffers can be installed in both new construction and existing buildings, thus the "all" shorthand is used. ::

   {...
    "structure_type": "all",
    ...}

The end use(s) correspond to the major building functions or other energy uses provided by the technology described in the ECM. End uses can be specified as a single string or, if multiple end uses apply, as a list. The acceptable formats for the end use(s) are in the :ref:`ECM JSON schema <json-end_use>` and the acceptable values are listed in the :ref:`ecm-baseline_end-use` ECM reference section. [#]_ If the ECM describes a technology that affects the thermal load of a building (e.g., insulation), the end use should be given as "heating" and "cooling" in a list.

The only applicable end use for LED troffers is lighting. Changing from fluorescent bulbs typically found in troffers to LEDs will reduce the heat output from the fixture, thus reducing the cooling load and increasing the heating load for the building. These changes in heating and cooling energy use that arise from changes to lighting systems in commercial buildings are accounted for automatically in the energy use calculations for the ECM. ::

   {...
    "end_use": "lighting",
    ...}

The fuel type generally corresponds to the energy source used for the technology described by an ECM -- natural gas for a natural gas heat pump and electricity for an air-source heat pump, for example. The fuel type should be consistent with the end use(s) already specified, based on the :ref:`end use reference tables <ecm-baseline_end-use>`. Fuel types are listed in the :ref:`ecm-baseline_fuel-type` ECM reference section, and can be specified as a single entry or a list if multiple fuel types are relevant (as indicated in the :ref:`ECM JSON schema <json-fuel_type>`). If the ECM describes a technology that affects the thermal load of a building (e.g., insulation), the fuel type should be given as "all" because heating and cooling energy from all fuel types could be affected by those types of technologies.

In the case of LED troffers, electricity is the only relevant fuel type. ::

   {...
    "fuel_type": "electricity",
    ...}

The technology field drills down into the specific technologies or device types that apply to the end use(s) for the ECM. In some cases, an ECM might be able to replace the full range of incumbent technologies in its end use categories, while in others, only specific technologies might be subject to replacement. As indicated in the :ref:`ECM JSON schema <json-technology>`, applicable technologies can be given as a single string, a list of technology names, or using :ref:`shorthand values <ecm-features-shorthand>`. If applicable, a technology list can also be specified with a mix of shorthand end use references (e.g., "all lighting") and specific technology names, such as ``["all heating", "F28T8 HE w/ OS", "F28T8 HE w/ SR"]``.

All of the technology names are listed by building sector (residential or commercial) and technology type (supply or demand) in the :ref:`relevant section <ecm-baseline_technology>` of the :ref:`ecm-def-reference`. In general, the residential__ and commercial__ thermal load components are the technology names for demand-side energy use, and are relevant for ECMs that apply to the building envelope or windows. Technology names for supply-side energy use generally correspond to major equipment types used in the AEO_ [#]_ and are relevant for ECMs that are describing those types of equipment within a building.

For this example, LED troffers are likely to replace linear fluorescent bulbs, the typical bulb type in troffers. There are many lighting types for commercial buildings, but we will include all of the lighting types that are specified as T\_\_F\_\_, which correspond to linear fluorescent bulb types, including those with additional modifying text. ::

   {...
    "technology": ["T5 F28", "T8 F28 High-efficiency/High-Output", "T8 F32 Commodity", "T8 F59 High Efficiency", "T8 F59 Typical Efficiency", "T8 F96 High Output"],
    ...}

.. __: https://github.com/scout-bto/scout/blob/master/scout/supporting_data/thermal_loads_data/1999%20Residential%20heating%20and%20cooling%20loads%20component%20analysis.pdf
.. __: https://github.com/scout-bto/scout/blob/master/scout/supporting_data/thermal_loads_data/1999%20Commercial%20heating%20and%20cooling%20loads%20component%20analysis.pdf
.. _AEO: https://www.eia.gov/analysis/studies/buildings/equipcosts/pdf/full.pdf


Market entry and exit year
**************************

The market entry year represents the year the technology is or will be available for purchase and installation. Some ECMs might be prospective, representing technologies not currently available. Others might represent technologies currently commercially available. The market entry year should reflect the current status of the technology described in the ECM. Similarly, the market exit year represents the year the technology is expected to be withdrawn from the market. If the technology described by an ECM will have a lower installed cost or improved energy efficiency after its initial market entry, another ECM should be created that reflects the improved version of the product, and the market exit year should not (in general) be used to force an older technology out of the market.

The market entry year and exit year both require source information. As much as is practicable, a :ref:`high quality<ecm-sources>` reference should be used for both values. If no source is available, such as for a technology that is still quite far from commercialization, a brief explanatory note should be provided for the market entry year source, and the :ref:`json-source_data` fields themselves can be given as ``null`` or with empty strings. If it is anticipated that the product will not be withdrawn from the market prior to the end of the model :ref:`time horizon <modeling time horizon>`, the exit year and source should be given as ``null``.

LED troffers are currently commercially available with a range of efficiency, cost, and lifetime ratings. It is likely that while LED troffers will not, in general, exit the market within the model :ref:`time horizon <modeling time horizon>`, LED troffers with cost and efficiency similar to this ECM are not likely to remain competitive through 2040. It will, however, be left to the analysis to determine whether more advanced lighting products enter the market and supplant this ECM, rather than specifying a market exit year. ::

   {...
    "market_entry_year": 2015,
    "market_entry_year_source": {
      "notes": "The source suggests that technologies described in the document are available on the market by its release date.",
      "source_data": [{
         "title": "High Efficiency Troffer Performance Specification, Version 5.0",
         "author": "",
         "organization": "U.S. Department of Energy",
         "year": 2015,
         "pages": null,
         "URL": "https://betterbuildingssolutioncenter.energy.gov/sites/default/files/attachments/High%20Efficiency%20Troffer%20Performance%20Specification.pdf"}]},
    "market_exit_year": null,
    "market_exit_year_source": null,
    ...}

.. _efficiency:

Energy efficiency
*****************

The energy efficiency of the ECM must be specified in three parts: the quantitative efficiency (only the value(s)), the units of the efficiency value(s) provided, and source(s) that support the indicated efficiency information. Each of these parameters is specified in a separate field.

The units specified are expected to be consistent with the units for each end use outlined in the :ref:`ECM Definition Reference <ecm-performance-units>` section.

The source(s) for the efficiency data should be credible sources, such as :ref:`those outlined <ecm-sources>` in the :ref:`analysis-approach` section. The source information should be provided using only the fields shown in the example and should include sufficient information so that the value(s) can be quickly identified from the sources listed. Additional detail regarding the acceptable form for entries in the source are linked to from the :ref:`json-source_data` entry in the ECM JSON schema.

For the example of LED troffers, all lighting data should be provided in the units of lumens per Watt (denoted "lm/W"). LED troffers efficiency information is based on the `High Efficiency Troffer Performance Specification`_. ::

   {...
    "energy_efficiency": 120,
    "energy_efficiency_units": "lm/W",
    "energy_efficiency_source": {
      "notes": "Initial efficiency value taken from source section II.a.2.a. Efficiency value increased slightly based on efficacy values for fixtures categorized as '2x4 Luminaires for Ambient Lighting of Interior Commercial Spaces' in the DesignLights Consortium Qualified Products List (https://www.designlights.org/qpl).",
      "source_data": [{
         "title": "High Efficiency Troffer Performance Specification, Version 5.0",
         "author": "",
         "organization": "U.S. Department of Energy",
         "year": 2015,
         "pages": 5,
         "URL": "https://betterbuildingssolutioncenter.energy.gov/sites/default/files/attachments/High%20Efficiency%20Troffer%20Performance%20Specification.pdf"}]},
    ...}

.. Many additional options exist that enable more complex definitions of energy efficiency, such as incorporating :ref:`probability distributions <ecm-features-distributions>`, providing a :ref:`detailed efficiency breakdown <ecm-features-detailed-input>` by elements of the applicable baseline market, using :ref:`EnergyPlus simulation data <ecm-features-energyplus>`, and using :ref:`relative instead of absolute units <ecm-features-relative-savings>`. Detailed examples for all of the options are in the :ref:`ecm-features` section.

Many additional options exist that enable more complex definitions of energy efficiency, such as incorporating :ref:`probability distributions <ecm-features-distributions>`, providing a :ref:`detailed efficiency breakdown <ecm-features-detailed-input>` by elements of the applicable baseline market, and using :ref:`relative instead of absolute units <ecm-features-relative-savings>`. Detailed examples for all of the options are in the :ref:`ecm-features` section.


.. _first-ecm-installed-cost:

Installed cost
**************

The absolute installed cost must be specified for the ECM, including the cost value, units, and reference source. The cost units should be specified according to :ref:`the relevant section <ecm-installed-cost-units>` of the :ref:`ecm-def-reference`, noting that residential and commercial equipment have different units, and that sensors and controls ECMs also have different units from other equipment types. The source information should be provided using the same keys and structure as the energy efficiency source. For ECMs that describe technologies not yet commercialized, assumptions incorporated into the installed cost estimate should be described in the :ref:`json-notes` section of the source.

If applicable to the ECM, separate cost values can be provided by building type and structure type, as described in the :ref:`ecm-features-detailed-input` section. Probability distributions can also be used instead of point values for the cost, using the format outlined in the :ref:`ecm-features-distributions` section.

For LED troffers, costs are estimated based on an assumption of a single fixture providing 4800 lm, with installation requiring two hours and two people at a fully-burdened cost of $100/person/hr. The assumptions are articulated using the :ref:`json-notes` key under the :ref:`json-installed_cost_source` key.::

   {...
    "installed_cost": 233.33,
    "cost_units": "$/1000 lm",
    "installed_cost_source": {
      "notes": "Assumes single fixture provides 4800 lm; requires 2 hour install with 2 people at a fully-burdened cost of $100/person/hr. Luminaire cost based on a range of retail prices found for luminaires with similar specifications found online in October 2016.",
      "source_data": [{
         "title": "",
         "author": "",
         "organization": "",
         "year": null,
         "pages": null,
         "URL": ""}]},
    ...}


Lifetime
********

The lifetime of the ECM, or the expected amount of time that the ECM technology will last before requiring replacement, is specified using a structure identical to the installed cost. Again, the lifetime value, units, and source information must be specified for the corresponding keys. The product lifetime can also be specified with a :ref:`probability distribution <ecm-features-distributions>` and/or :ref:`different values by building type <ecm-features-detailed-input>`. The units should always be in years, ideally as integer values greater than 0. The source information follows the same format as for the energy efficiency and installed cost. For ECMs that describe technologies not yet commercialized, assumptions in the lifetime estimate should be explained in the :ref:`json-notes` section of the source.

LED troffers have rated lifetimes on the order of 50,000 hours, though the `High Efficiency Troffer Performance Specification`_ requires a minimum lifetime of 68,000 hours. The values for lighting lifetimes should be based on assumptions regarding actual use conditions (i.e., number of hours per day), and the :ref:`json-notes` value in the source specification should include that assumption. The LED troffers in this example are assumed to operate 12 hours per day. ::

   {...
    "product_lifetime": 15,
    "product_lifetime_units": "years",
    "product_lifetime_source": {
      "notes": "Calculated from 68,000 hrs, stated as item II.c.i, assuming 12 hr/day operation.",
      "source_data": [{
         "title": "High Efficiency Troffer Performance Specification, Version 5.0",
         "author": "",
         "organization": "U.S. Department of Energy",
         "year": 2015,
         "pages": 5,
         "URL": "https://betterbuildingssolutioncenter.energy.gov/sites/default/files/attachments/High%20Efficiency%20Troffer%20Performance%20Specification.pdf"}]},
    ...}

.. _High Efficiency Troffer Performance Specification: https://betterbuildingssolutioncenter.energy.gov/sites/default/files/attachments/High%20Efficiency%20Troffer%20Performance%20Specification.pdf

.. _first-ecm-other-fields:

Other fields
************

The :ref:`json-measure_type` field indicates whether an ECM directly replaces the service of an existing device or building component or improves the efficiency of an existing technology. Examples include a cold-climate heat pump replacing existing electric heating and cooling systems and a window film that decreases solar heat gain, respectively. Further discussion of how to use the :ref:`json-measure_type` field and illustrative examples are in the :ref:`ecm-features-measure-type` section.

LED troffers would replace existing troffers that use linear fluorescent bulbs, providing an equivalent building service (lighting) using less energy. The LED troffers ECM is thus denoted as "full service." ::

   {...
    "measure_type": "full service",
    ...}

If the ECM is intended to replace baseline technologies of a different technology and/or fuel type, the technologies and fuel types that it switches away from are specified in the :ref:`json-technology` and :ref:`json-fuel_type` fields, respectively, and the technology and fuel type that the ECM switches to are specified in the :ref:`json-tech_switch_to` and :ref:`json-fuel_switch_to` fields, respectively. These fields are explained further, with illustrative examples in the :ref:`ecm-features-multiple-fuel-types` section. When not applicable, the :ref:`json-tech_switch_to` and :ref:`json-fuel_switch_to` fields should be given the value ``null``.

The LED troffers ECM switches away from linear fluorescent bulbs but does not switch fuels. ::

   {...
    "fuel_switch_to": null,
    "tech_switch_to": "LED",
     ...}

If the ECM applies to only a portion of the energy use in an applicable baseline market, even after specifying the particular end use, fuel type, and technologies that are relevant, a scaling value can be added to the ECM definition to specify what fraction of the applicable baseline market is truly applicable to that ECM.

When creating a new ECM, it is important to carefully specify the applicable baseline market to avoid the use of the market scaling fraction parameter, if at all possible. If the scaling fraction is not used, the value and the source should be set to ``null``. Details regarding the use of the market scaling fraction can be found in the :ref:`ecm-features-market-scaling-fractions` section.

No market scaling fraction is required for the LED troffers ECM. ::

   {...
    "market_scaling_fractions": null,
    "market_scaling_fractions_source": null,
    ...}

Two keys are provided for ECM authors to provide additional details about the technology specified. The :ref:`json-_description` field should include a one to two sentence description of the ECM, including additional references for further details regarding the technology if it is especially novel or unusual. The :ref:`json-_notes` field can be used for explanatory notes regarding the technologies that are expected to be replaced by the ECM and any notable assumptions made in the specification of the ECM not captured in another field. ::

   {...
    "_description": "LED troffers for commercial modular dropped ceiling grids that are a replacement for the entire troffer luminaire for linear fluorescent bulbs, not a retrofit kit or linear LED bulbs that slot into existing troffers.",
    "_notes": "Energy efficiency is specified for the luminaire, not the base lamp.",
    ...}

Basic contact information regarding the author of a new ECM should be added to the fields under the :ref:`json-_added_by` key. ::

   {...
    "_added_by": {
      "name": "Carmen Sandiego",
      "organization": "Super Appliances, Inc.",
      "email": "carmen.sandiego@superappliances.com",
      "timestamp": "2015-07-14 11:49:57 UTC"},
    ...}

.. Date and time of New Horizons flyby of Pluto

When updating an existing ECM, the identifying information for the contributor should be provided in the :ref:`json-_updated_by` field instead of the "_added_by" field. If the ECM is new, the child keys in the "_updated_by" section should be given ``null`` values. ::

   {...
    "_updated_by": {
      "name": null,
      "organization": null,
      "email": null,
      "timestamp": null},
    ...}

The LED troffers ECM that you've now written can be simulated with Scout by following the steps in subsequent tutorials. Many technologies will have ECM definitions like the one you just created, but some technologies, like sensors and controls and windows and opaque envelope products, will have definitions that are subtly different. Sensors and controls ECMs augment the efficiency of existing equipment in the stock, rather than replacing existing and supplanting new equipment. To get a feel for what these types of add-on technologies look like as an ECM, you can :download:`download <examples/AFDD (Prospective).json>` and review an Automated Fault Detection and Diagnosis (AFDD) ECM. Additional information about sensors and controls ECMs can be found in the :ref:`ecm-features-measure-type` section. Windows and opaque envelope technologies reduce demand for heating and cooling instead of increasing the efficiency of the supply of heating and cooling. An ECM for the ENERGY STAR windows version 6 specification is available to :download:`download <examples/ENERGY STAR Windows v. 6.0.json>` to illustrate demand-reducing ECMs.


.. _ecm-features:

Additional ECM features
~~~~~~~~~~~~~~~~~~~~~~~

There are many ways in which an ECM definition can be augmented, beyond the basic example already presented, to more fully characterize a technology. The subsequent sections explain how to implement the myriad options available to add more detail and complexity to your ECMs. Links to download example ECMs that illustrate the feature described are included in each section.

.. _ecm-features-multiple-fuel-types:

Technology and/or fuel switching
********************************

.. _ecm-download-multiple-fuel-types:

:download:`Example <examples/Residential Thermoelectric HPWH (Prospective).json>` -- Heat Pump Water Heater (:ref:`Details <ecm-example-multiple-fuel-types>`)

Some ECMs switch a comparable baseline technology to a different technology and/or fuel type. Air or ground source heat pumps, for example, can replace the service of fossil-fired heating systems (different fuel, different technology), or these heat pumps can replace the service of electric resistance baseboard heaters or furnaces (same fuel, different technology). The same goes for heat pump water heaters and for electric ranges and dryers. The :ref:`json-tech_switch_to` field, used in conjunction with the :ref:`json-technology` field and the :ref:`json-fuel_type` and :ref:`json-fuel_switch_to` fields in the baseline market, enables an ECM to replace the service of a different baseline technology and/or fuel type.

To configure such ECMs, the :ref:`json-technology` and :ref:`json-fuel_type` fields should be populated with a list of the technologies and fuel types that, for the applicable end uses, are replaced by the ECM technology. If the ECM is able to replace all technologies for a given fuel type and end use, the :ref:`json-technology` field can be specified using the ``"all"`` :ref:`shorthand value <ecm-features-shorthand>`. The :ref:`json-tech_switch_to` field should be set to the most appropriate value for the ECM from :numref:`tech-switch-tab`, while the :ref:`json-fuel_switch_to` field should be set to ECM fuel type being switched to.

.. _tech-switch-tab:
.. table:: Technology switch to values for various ECM types.

   +----------------------------+------------------------+
   | ECM Technology Switched To | JSON Value             |
   +============================+========================+
   | Air source heat pump       | ``"ASHP"``             |
   +----------------------------+------------------------+
   | Ground source heat pump    | ``"GSHP"``             |
   +----------------------------+------------------------+
   | Heat pump water heater     | ``"HPWH"``             |
   +----------------------------+------------------------+
   | Electric cooking           | ``"Electric cooking"`` |
   +----------------------------+------------------------+
   | Electric drying            | ``"Electric drying"``  |
   +----------------------------+------------------------+
   | LED                        | ``"LED"``              |
   +----------------------------+------------------------+

For example, an air source heat pump ECM could replace the service of fossil-fired furnaces paired with central air conditioners. ::

   {...
    "fuel_type": ["natural gas", "distillate", "electricity"],
    ...
    "technology": ["furnace (NG)", "furnace (distillate)", "central AC"],
    ...
    "fuel_switch_to": "electricity",
    "tech_switch_to": "ASHP",
    ...}

Alternatively, an air source heat pump ECM could replace the service of electric resistance furnaces paired with central air conditioning. ::

   {...
    "fuel_type": ["electricity"],
    ...
    "technology": ["resistance heat", "central AC"],
    ...
    "fuel_switch_to": null,
    "tech_switch_to": "ASHP",
    ...}

.. note::
   The |html-filepath| ecm_prep.py\ |html-fp-end| module checks for and expects :ref:`json-tech_switch_to` information for all fuel switching and LED measures ("LED", "solid state", "Solid State", or "SSL" in name), as well as for heat pump measures ("HP", "heat pump", or "Heat Pump" in name) that apply to electric resistance heating or water heating technologies in the baseline. The |html-filepath| ecm_prep.py\ |html-fp-end| execution will error if this expected information is missing. If a measure meeting those criteria is not intended to represent technology switching, the user can suppress this check by setting the measure's :ref:`json-tech_switch_to` to value ``null``.


.. _ecm-example-multiple-fuel-types:

A residential heat pump water heater is :ref:`available to download <ecm-download-multiple-fuel-types>` to illustrate the setup of the :ref:`json-tech_switch_to`, :ref:`json-fuel_switch_to`, :ref:`json-technology`, and :ref:`json-fuel_type` fields to denote, for this particular example, an electric water heater that can replace water heaters of fossil-fired fuel types.

.. _ecm-features-tsv:

Time sensitive valuation
************************

In certain cases, ECMs might affect baseline energy loads differently depending on the time of day or season, necessitating time sensitive valuation of ECM impacts. The baseline hourly load shapes that support these calculations are described in :ref:`data-load-shapes`. :numref:`tsv-ecm-diagram` demonstrates three possible types of time sensitive ECM features.

.. _tsv-ecm-diagram:
.. figure:: images/Shed_Shift_Shape_Diag.*

   Time sensitive ECM features include (from left): load shedding, where an ECM reduces load during a certain daily hour range; load shifting, where load is reduced during one daily hour range and increased during another daily hour range; and load shaping, where load may be increased or decreased for any hour of the day/year in accordance with a custom hourly load savings shape.

Such time sensitive ECM features are specified using the :ref:`json-tsv_features` parameter, which adheres to the following general format: ::

   {...
    "tsv_features": {
      <time sensitive feature>: {<feature details>}},
    ...}

The :ref:`json-tsv_features` parameter may be broken out by an ECM's :ref:`json-climate_zone`, :ref:`json-bldg_type`, and/or :ref:`json-end_use`: ::

    {...
     "tsv_features": {
       <region 1> : {
         <building type 1> : {
           <end use 1>: {
             <time sensitive feature>: {<feature details>}}}}, ...
       <region N> : {
         <building type N> : {
           <end use N>: {
             <time sensitive feature>: {<feature details>}}}}},
     ...}

Source information for time sensitive ECM features is specified using the :ref:`json-tsv_source` parameter: ::

   {...
    "tsv_source": {
      "notes": <notes>,
      "source_data": [{
        "title": <title>,
        "author": <author>,
        "organization": <organization>,
        "year": <year>,
        "pages":[<start page>, <end page>],
        "URL": <URL>}]},
    ...}

The :ref:`json-tsv_source` parameter may be broken out by an ECM's :ref:`json-climate_zone`, :ref:`json-bldg_type`, and/or :ref:`json-end_use`, and by the ECM's time sensitive valuation features: ::

    {...
     "tsv_source": {
       <region 1> : {
           <building type 1> : {
             <end use 1>: {
               <time sensitive feature>: {
                 "notes": <notes>,
                 "source_data": [{
                   "title": <title>,
                   "author": <author>,
                   "organization": <organization>,
                   "year": <year>,
                   "pages":[<start page>, <end page>],
                   "URL": <URL>}]}}}}, ...
       <region N> : {
           <building type N> : {
             <end use N>: {
               <time sensitive feature>: {
                 "notes": <notes>,
                 "source_data": [{
                   "title": <title>,
                   "author": <author>,
                   "organization": <organization>,
                   "year": <year>,
                   "pages":[<start page>, <end page>],
                   "URL": <URL>}]}}}},
     ...}

Each time sensitive ECM feature is further described below with illustrative example ECMs.

.. note::
   Time sensitive ECM features are currently only supported for ECMs that affect the electric fuel type across the `2019 EIA Electricity Market Module (EMM) regions`_, and may not be defined as fuel switching measures.

   Accordingly, when preparing an ECM with time sensitive features, the user should ensure that:

   1) the ECM's :ref:`json-fuel_type` parameter is set to ``"electricity"``, and the ECM's :ref:`json-fuel_switch_to` parameter is set to ``null``;
   2) |html-filepath| ecm_prep.py\ |html-fp-end| is executed with the ``--alt_regions`` :ref:`option specified <tuts-3-cmd-opts>`; and
   3) EMM is subsequently selected as the alternate regional breakout.

   Users are also encouraged to use the ``--site_energy`` option when executing |html-filepath| ecm_prep.py\ |html-fp-end| for ECMs with time sensitive features, as utility planners are often most interested in the change in the electricity *demand* (rather than generation) that may result from ECM deployment.

.. note::
   The effects of an ECM's time sensitive features are applied *on top of* the ECM's static energy efficiency impact on baseline loads, as defined in the ECM's :ref:`json-energy_efficiency` parameter.

.. _ecm-download-com-shed:

:download:`Example <examples/Commercial AC (Shed).json>` -- Commercial AC (Shed) ECM (:ref:`Details <ecm-example-com-shed>`)

The first type of time sensitive ECM feature sheds (reduces) a certain percentage of baseline electricity demand (defined by the parameter :ref:`json-rel_energy_frac`) during certain days of a `reference year`_ (defined by the parameters :ref:`json-start_day` and :ref:`json-stop_day`) and hours of the day (defined by the parameters :ref:`json-start` and :ref:`json-stop`.) ::

   {...
    "tsv_features": {
      "shed": {
        "relative energy change fraction": 0.1,
        "start_day": 152, "stop_day": 174,
        "start_hour": 12, "stop_hour": 20}},
    ...}

In this example, the ECM sheds 10% of electricity demand between the hours of 12--8 PM on all summer days (Jun--Sep, days 152--173 in the `reference year`_).

.. tip::
   Two day ranges may be provided by specifying the parameters :ref:`json-start_day` and :ref:`json-stop_day` as lists with two elements: ::

       {...
       "start_day": [1, 335],
       "stop_day": [91, 365],
       ...}

   In this example, the ECM features will be applied to all winter months (Dec, days 335--365; and Jan--Mar, days 1--90 in the `reference year`_).

   Moreover, if an ECM feature applies to *all* days of the year, the parameters :ref:`json-start_day` and :ref:`json-stop_day` need not be provided.

.. _ecm-example-com-shed:

A commercial load shedding ECM is :ref:`available for download <ecm-download-com-shed>`.

.. _ecm-download-com-shift:

:download:`Example <examples/Commercial AC (Shift).json>` -- Commercial AC (Load Shift) ECM (:ref:`Details <ecm-example-com-shift>`)

The second type of time sensitive ECM feature shifts baseline energy loads from one time of day to another by redistributing loads reduced during a certain hour range to earlier times of day.

As with the shed feature, the :ref:`json-start_day` and :ref:`json-stop_day` and :ref:`json-start` and :ref:`json-stop` parameters are used to determine the day and hour ranges from which to shift the load reductions, respectively. The magnitude of the load reduction is again defined by the :ref:`json-rel_energy_frac` parameter. The :ref:`json-offset_hrs_earlier` parameter is used to determine which hour range to redistribute the load reductions to. ::

   {...
    "tsv_features": {
      "shift": {
        "offset_hrs_earlier": 12,
        "relative energy change fraction": 0.1,
        "start_day": 152, "stop_day": 174,
        "start_hour": 12, "stop_hour": 20},
    ...}

In this example, the ECM shifts 10% of electricity demand between the hours of 12--8 PM to 12 hours earlier (e.g., to 12--8 AM) on all summer days (Jun--Sep, days 152--173 in the `reference year`_).

.. _ecm-example-com-shift:

A commercial load shifting ECM is :ref:`available for download <ecm-download-com-shift>`.

.. _ecm-download-com-shape-day:

:download:`Example <examples/Commercial AC (Shape - Daily Savings).json>` -- Commercial AC (Shape - Custom Daily) ECM (:ref:`Details <ecm-example-com-shape-day>`)

.. _ecm-download-com-shape-yr:

:download:`Example <examples/Commercial AC (Shape - 8760 Savings).json>` -- Commercial AC (Shape - Custom 8760) ECM (:ref:`Details <ecm-example-com-shape-yr>`)

.. _ecm-download-com-8760_csv:

:download:`Example <examples/sample_8760.csv>` -- Sample 8760 CSV (:ref:`Details <sample-8760>`)

The final type of time sensitive ECM feature applies hourly savings fractions to baseline loads in accordance with a custom savings shape that represents either a typical day or all 8760 hours of the year.

In the first case, custom hourly savings for a typical day are defined in the :ref:`json-custom-save-day` parameter; the hourly savings are specified as a list with 24 elements, with each element representing the fraction of hourly baseline load that an ECM saves. These hourly savings are applied for each day of the year in the range defined by the :ref:`json-start_day` and :ref:`json-stop_day` parameters, as for the shed and shift features. ::

   {...
    "tsv_features": {
      "shape": {
        "start_day": 152, "stop_day": 174,
        "custom_daily_savings": [
          0.5, 0.5, 0.5, 0.5, 0.5, 0.6, 1, 1.3, 1.4, 1.5, 1.6, 1.8,
          1.9, 2, 1, 0.5, 0.75, 0.75, 0.75, 0.75, 0.5, 0.5, 0.5, 0.5]}},
    ...}

In this example, the ECM reduces hourly loads between 50--200% on all summer days (days 152--174 in the `reference year`_). Note that savings fractions may be specified as greater than 1 to represent the effects of on-site energy generation on a building's overall load profile.

.. _ecm-example-com-shape-day:

A commercial daily load shaping ECM is :ref:`available for download <ecm-download-com-shape-day>`.

In the second case, the custom savings shape represents hourly load impacts for all 8760 hours in the `reference year`_. Here, the measure definition links to a supporting CSV file via the :ref:`json-custom-save-ann` parameter. The CSV is expected to be present in the |html-filepath| ./ecm_definitions/energyplus_data/savings_shapes |html-fp-end| folder, with one CSV per measure JSON in |html-filepath| ./ecm_definitions |html-fp-end| that uses this feature. ::

   {...
    "tsv_features": {
      "shape": {
        "custom_annual_savings": "sample_8760.csv"}},
    ...}

In this example, the supporting CSV file path is |html-filepath| ./ecm_definitions/energyplus_data/savings_shapes/sample_8760.csv. |html-fp-end| The CSV file must include the following data (by column name):

* *Hour of Year*. Hour of the simulated year, spanning 1 to 8760. The simulated year must match the `reference year`_ in terms of starting day of the week (Sunday) and total number of days (365).
* *Climate Zone*. Applicable ASHRAE 90.1-2016 climate zone; currently, only the 14 contiguous U.S. climate zones (2A through 7) are supported.
* *Net Load Version*. This column indicates the one or two representative `EIA Electricity Market Module (EMM)`_ net utility system load `profiles`_ for the given climate zone that determine energy flexibility measure characteristics (e.g., targeted shed/shift periods) for that climate zone; this distinction is only relevant to flexibility measures. :numref:`tsv-nl-tab` summarizes default periods of net peak and low system demand under the `AEO Low Oil and Gas Supply` side case for each ASHRAE climate zone in the summer (S) and winter (W); the "Version" column of :numref:`tsv-nl-tab` indicates cases where two system load profiles are used to define these peak/low demand periods for a given climate zone.

.. _tsv-nl-tab:
.. table:: Net peak and low system demand periods by ASHRAE climate zone in winter (W) and summer (S), using data from the `AEO 2026 Low Oil and Gas Supply` side case for the year 2050.

   +---------+---------+----------+----------+---------+---------------+----------------+
   | Climate | Version | EMM Reg. | Peak (W) | Peak (S)| Low (W)       | Low (S)        |
   +=========+=========+==========+==========+=========+===============+================+
   | 2A      | 1       | FRCC     | 5-9PM    | 5-9PM   | 10AM-2PM      | 9AM-1PM        |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 2A      | 2       | MISS     | 6-10PM   | 5-9PM   | 12-4PM        | 7-11AM         |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 2B      | 1       | SRSG     | 5-9PM    | 5-9PM   | 10AM-2PM      | 3-7AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 3A      | 1       | SRSE     | 5-9AM    | 5-9PM   | 11AM-3PM      | 8AM-12PM       |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 3A      | 2       | TRE      | 5-9PM    | 5-9PM   | 1-5PM         | 8AM-12PM       |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 3B      | 1       | CASO     | 5-9PM    | 5-9PM   | 9AM-1PM       | 8AM-12PM       |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 3B      | 2       | BASN     | 5-9PM    | 5-9PM   | 11AM-3PM      | 8AM-12PM       |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 3C      | 1       | CANO     | 5-9PM    | 5-9PM   | 9AM-1PM       | 9AM-1PM        |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 4A      | 1       | PJME     | 5-9PM    | 5-9PM   | 1-5PM         | 3-7AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 4A      | 2       | SRCE     | 5-9AM    | 5-9PM   | 11AM-3PM      | 8AM-12PM       |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 4B      | 1       | SRSG     | 5-9PM    | 5-9PM   | 10AM-2PM      | 3AM-7AM        |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 4B      | 2       | CANO     | 5-9PM    | 5-9PM   | 9AM-1PM       | 9AM-1PM        |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 4C      | 1       | NWPP     | 5-9PM    | 5-9PM   | 2-6PM         | 3-7AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 4C      | 2       | CANO     | 5-9PM    | 5-9PM   | 9AM-1PM       | 9AM-1PM        |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 5A      | 1       | PJMW     | 6-10PM   | 5-9PM   | 1-5PM         | 3-7AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 5A      | 2       | MISE     | 5-9PM    | 5-9PM   | 1-5PM         | 10AM-2PM       |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 5B      | 1       | RMRG     | 5-9PM    | 5-9PM   | 2-6AM         | 3-7AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 5B      | 2       | CANO     | 5-9PM    | 5-9PM   | 9AM-1PM       | 9AM-1PM        |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 5C      | 1       | NWPP     | 5-9PM    | 5-9PM   | 2-6PM         | 3-7AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 6A      | 1       | MISW     | 1-5AM    | 5-9PM   | 12-4PM        | 2-6AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 6A      | 2       | ISNE     | 11AM-3PM | 12-4PM  | 12-4AM        | 2-6AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 6B      | 1       | NWPP     | 5-9PM    | 5-9PM   | 2PM-6PM       | 3-7AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 6B      | 2       | CASO     | 5-9PM    | 5-9PM   | 9AM-1PM       | 8AM-12PM       |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 7       | 1       | MISW     | 1-5AM    | 5-9PM   | 12-4PM        | 2-6AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+
   | 7       | 2       | RMRG     | 5-9PM    | 5-9PM   | 2-6AM         | 3-7AM          |
   +---------+---------+----------+----------+---------+---------------+----------------+


* *Building Type*. Applicable EnergyPlus building type; currently supported representative building types are:

    * SF (`ResStock`_ single family prototype)
    * MF (`ResStock`_ multi family prototype)
    * MH (`ResStock`_ mobile home prototype)
    * MediumOfficeDetailed or MediumOffice (`DOE Commercial Prototypes`_)
    * LargeOfficeDetailed or LargeOffice (`DOE Commercial Prototypes`_)
    * LargeHotel (`DOE Commercial Prototypes`_)
    * RetailStandalone (`DOE Commercial Prototypes`_)
    * Warehouse (`DOE Commercial Prototypes`_)

* *End Use*. Electric end use; currently supported options are:

    * heating
    * cooling
    * lighting
    * water heating
    * refrigeration
    * ventilation
    * drying
    * cooking
    * plug loads
    * dishwasher
    * clothes washing
    * drying
    * pool heaters and pumps
    * fans and pumps
    * other

* *Baseline Load*. Load (for residential, average hourly kW per home across all homes sampled in the representative city for the climate zone; for commercial, hourly kW per prototypical building) for given hour of year, climate zone, net load version, building type, and end use under the baseline case.
* *Measure Load*. Load (for residential, average hourly kW per home across all homes sampled in the representative city for the climate zone; for commercial, hourly kW per prototypical building) for given hour of year, climate zone, net load version, building type, and end use after measure application.
* *Relative Savings*. Calculated as: (Hourly Measure Load - Hourly Baseline Load) / (Total Annual Baseline Load).




.. _ecm-example-com-shape-yr:
.. _sample-8760:

A commercial 8760 load shaping ECM is :ref:`available for download <ecm-download-com-shape-yr>`; this example ECM is set up to draw from an example 8760 CSV, which is also :ref:`available for download <ecm-download-com-8760_csv>`. Note that to effectively run the :ref:`commercial 8760 load shaping ECM <ecm-download-com-shape-yr>`, the :ref:`example 8760 CSV <ecm-download-com-8760_csv>` must be moved to the |html-filepath| ./ecm_definitions/energyplus_data/savings_shapes |html-fp-end| folder.

.. _ecm-download-com-multiple:

:download:`Example <examples/Commercial AC (Multiple TSV).json>` -- Commercial AC (Multiple TSV) ECM (:ref:`Details <ecm-example-com-multiple>`)

Finally, it is possible to define ECMs that combine multiple time sensitive features at once |---| e.g., an ECM that turns down the thermostat temperature during early evening hours on winter days (shed) and pre-cools through the mid-day hours while setting up the thermostat temperature during early evening hours on summer days (shift). Such measures are handled by nesting multiple feature types under the :ref:`json-tsv_features` parameter in the ECM definition. ::

   {...
    "tsv_features": {
      "shed": {
        "relative energy change fraction": 0.1,
        "start_day": [1, 335], "stop_day": [91, 365],
        "start_hour": 16, "stop_hour": 20},
      "shift": {
        "offset_hrs_earlier": 4,
        "relative energy change fraction": 0.1,
        "start_day": 152, "stop_day": 174,
        "start_hour": 16, "stop_hour": 20}
    ...}

In this example, the first feature will represent baseline load shedding between the hours of 4--8 PM on all winter days, while the second feature will shift baseline loads occurring between 4--8 PM to the hours of 12--4 PM on all summer days.

.. _ecm-example-com-multiple:

A commercial load shedding and shifting ECM is :ref:`available for download <ecm-download-com-multiple>`.

.. _2019 EIA Electricity Market Module (EMM) regions: https://www.eia.gov/outlooks/aeo/pdf/f2.pdf
.. _Standard Scenarios Mid Case: https://www.osti.gov/biblio/2222382
.. _reference year: https://asd.gsfc.nasa.gov/Craig.Markwardt/doy2006.html
.. _EIA Electricity Market Module (EMM): https://www.eia.gov/outlooks/aeo/nems/documentation/archive/pdf/m068(2018).pdf
.. _ResStock: https://resstock.readthedocs.io/en/latest/
.. _DOE Commercial Prototypes: https://www.energycodes.gov/prototype-building-models#Commercial
.. _profiles: https://drive.google.com/file/d/1gUQqqgV7F3_1wIoU0d_qRdsE3ExfFwpn/view?usp=sharing

.. _ecm-features-shorthand:

Baseline market shorthand values
********************************

.. _ecm-download-shorthand:

:download:`Example <examples/Whole Building Submetering (Prospective).json>` -- Whole Building Sub-metering ECM (:ref:`Details <ecm-example-shorthand>`)

If an ECM applies to multiple building types, end uses, or other applicable baseline market categories [#]_, the specification of the baseline market and, in some cases, other fields, can be greatly simplified by using shorthand strings. When specifying the applicable baseline market, for example, an ECM might represent a technology that can be installed in any residential building, indicated with the "all residential" string for the building type key. ::

   {...
    "bldg_type": "all residential",
    ...}

Similarly, an ECM that applies to any climate zone can use "all" as the value for the climate zone key. ::

   {...
    "climate_zone": "all",
    ...}

These shorthand terms, when they encompass only a subset of the valid entries for a given field (e.g., "all commercial," which does not include any residential building types), can also be mixed in a list with other valid entries for that field. ::

   {...
    "bldg_type": ["all residential", "small office", "lodging"],
    ...}

The :ref:`ECM definition reference <ecm-applicable-baseline-market>` specifies whether these shorthand terms are available for each of the applicable baseline market fields and what shorthand strings are valid for each field.

If these shorthand terms are used to specify the applicable baseline market fields, the energy efficiency, installed cost, and lifetime may be specified with a single value. For example, if an ECM applies to "all residential," "small office," and "lodging" building types, they could all share the same installed cost. ::

   {...
    "bldg_type": ["all residential", "small office", "lodging"],
    ...
    "installed cost": 5825,
    ...}

.. _shorthand-detailed-input-specification:

Alternately, a :ref:`detailed input specification <ecm-features-detailed-input>` for energy efficiency, installed cost, or lifetime can be used. Using the same building types example, if a detailed input specification is used for the installed cost, a cost value must be given for *all* of the specified building types. ::

   {...
    "installed_cost": {
      "all residential": 5530,
      "small office": 6190,
      "lodging": 6015},
    ...}

Again using the same example, separate installed costs can also be specified for each of the residential building types, even if they are indicated as a group in the building type field using the "all residential" shorthand. ::

   {...
    "installed_cost": {
      "single family home": 5775,
      "multi family home": 5693,
      "mobile home": 5288,
      "small office": 6190,
      "lodging": 6015},
    ...}

.. _ecm-example-shorthand:

A whole building sub-metering ECM is :ref:`available for download <ecm-download-shorthand>` that illustrates the use of shorthand terms by employing the "all" shorthand term for most of the applicable baseline market fields (|baseline-market|) and the "all commercial" shorthand term as one of the building types and to define separate installed costs for the various building types that apply to the ECM. If you would like to see additional examples, many of the other examples available to download in this section use shorthand terms for one or more of their applicable baseline market fields.


.. _ecm-features-detailed-input:

Detailed input specification
****************************

.. _ecm-download-detailed-input:

:download:`Example <examples/Thermoelastic HP (Prospective).json>` -- Thermoelastic Heat Pump ECM (:ref:`Details <ecm-example-detailed-input>`)

The energy efficiency, installed cost, and lifetime values in an ECM definition can be specified as a point value or with separate values for one or more of the following applicable baseline market keys: :ref:`json-climate_zone`, :ref:`json-bldg_type`, :ref:`json-end_use` and :ref:`json-structure_type`. As shown in :numref:`table-detailed-input-options`, the allowable baseline market keys are different for the energy efficiency, installed cost, and lifetime values.

.. table:: The baseline market keys that can be used to provide a detailed specification of the energy efficiency, installed cost, or lifetime input fields in an ECM definition depend on which field is being specified.
   :name: table-detailed-input-options

   +----------------------------+-------------------------------+----------------------------+------------------------------+
   | Baseline Market Key        |       Energy Efficiency       |       Installed Cost       |       Product Lifetime       |
   +============================+===============================+============================+==============================+
   | :ref:`json-climate_zone`   |               X               |              X             |                              |
   +----------------------------+-------------------------------+----------------------------+------------------------------+
   | :ref:`json-bldg_type`      |               X               |              X             |               X              |
   +----------------------------+-------------------------------+----------------------------+------------------------------+
   | :ref:`json-end_use`        |               X               |                            |                              |
   +----------------------------+-------------------------------+----------------------------+------------------------------+
   | :ref:`json-structure_type` |               X               |              X             |                              |
   +----------------------------+-------------------------------+----------------------------+------------------------------+


A detailed input specification for any of the fields should consist of a dict with keys from the desired baseline market field(s) and the appropriate values given for each key. For example, an HVAC-related ECM, such as a central AC unit, will generally have efficiency that varies by :ref:`climate zone <json-climate_zone>`, which can be captured in the energy efficiency input specification. ::

   {...
    "energy_efficiency": {
      "AIA_CZ1": 1.6,
      "AIA_CZ2": 1.54,
      "AIA_CZ3": 1.47,
      "AIA_CZ4": 1.4,
      "AIA_CZ5": 1.28},
    ...}

.. tip::

   Detailed input specifications for ECM energy efficiency and installed cost may follow a different regional breakout than what is reflected in the ECM's :ref:`climate zone <json-climate_zone>` attribute so long as the breakouts conform to one of either the `AIA`_ or `IECC climate regions`_. If IECC climate zones are used for the breakouts, breakout keys should use the following format: ``IECC_CZ1``, ``IECC_CZ2``, ... ``IECC_CZ8``.


.. note::
   If a detailed input specification is used, all of the applicable baseline market keys *must* be given and have a corresponding value. For example, an ECM that applies to three building types and has a detailed input specification for installed cost must have a cost value for all three building types. (Exceptions may apply if alternate regional breakouts of performance or cost are used, as described in the previous tip, or if the partial shortcuts "all residential" and "all commercial" are used -- see the :ref:`baseline market shorthand values <shorthand-detailed-input-specification>` documentation.)

ECMs that describe technologies that perform functions across multiple end uses will necessarily require an energy efficiency definition that is specified by fuel type. Air-source heat pumps, which provide both heating and cooling, are an example of such a technology. ::

   {...
    "energy_efficiency": {
      "heating": 1.2,
      "cooling": 1.4},
    ...}

For an ECM that applies to both new and existing buildings, the installed cost might vary for those :ref:`structure types <json-structure_type>` due to differences in the number of labor hours required to install the technology as a building is being constructed versus an installation that begins with teardown and requires more careful cleanup and management of dust and noise. ::

   {...
    "installed_cost": {
      "new": 26,
      "existing": 29},
    ...}

If a detailed input specification includes two or more baseline market keys, the keys should be placed in a nested dict structure adhering to the following key hierarchy: :ref:`json-climate_zone`, :ref:`json-bldg_type`, :ref:`json-end_use` and :ref:`json-structure_type`. Multi-function heat pumps, which provide heating, cooling, and water heating services, are an example of a case where a detailed energy efficiency specification by climate zone and end use might be appropriate. ::

   {...
    "energy_efficiency": {
      "AIA_CZ1": {
         "heating": 1.05,
         "cooling": 1.3,
         "water heating": 1.25},
      "AIA_CZ2": {
         "heating": 1.15,
         "cooling": 1.26,
         "water heating": 1.31},
      "AIA_CZ3": {
         "heating": 1.3,
         "cooling": 1.21,
         "water heating": 1.4},
      "AIA_CZ4": {
         "heating": 1.4,
         "cooling": 1.16,
         "water heating": 1.57},
      "AIA_CZ5": {
         "heating": 1.4,
         "cooling": 1.07,
         "water heating": 1.7}},
    ...}

If an input has a detailed specification, the units need not be given in an identical dict structure. The units can be specified using the simplest required structure, including as a single string, while matching the required units specified for :ref:`energy efficiency <ecm-energy-efficiency-units>` and :ref:`installed cost <ecm-installed-cost-units>`. Product lifetime units can always be given as a single string since all lifetime values should be in years. For the first example, energy efficiency units will not vary across climate zones. ::

   {...
    "energy_efficiency_units": "COP",
    ...}

Similarly, in the third example, installed cost units for a given technology will not vary by building structure type. ::

   {...
    "installed_cost_units": "$/ft^2 wall",
    ...}

In the second example, while the energy efficiency units are generally different for each end use, the :ref:`energy efficiency units reference <ecm-energy-efficiency-units>` shows that heating (from a heat pump) and cooling have the same units, thus the units do not need to be specified by end use for this particular case. ::

   {...
    "energy_efficiency_units": "COP",
    ...}

In the fourth example, where the energy efficiency is specified by climate zone and end use, the units will only vary by end use, thus the units dict does not need to be identical in structure to the energy efficiency dict, and can be specified using only the end uses. ::

   {...
    "energy_efficiency_units": {
      "heating": "COP",
      "cooling": "COP",
      "water heating": "UEF"},
    ...}

.. While all of the examples shown use absolute units, :ref:`relative savings values <ecm-features-relative-savings>`, :ref:`EnergyPlus energy efficiency data <ecm-features-energyplus>` (for commercial buildings), and :ref:`probability distributions <ecm-features-distributions>` can also be used with detailed input specifications. If an ECM can be described using one or more :ref:`shorthand terms <ecm-features-shorthand>`, these strings can be used as keys for a detailed input specification; this ability is particularly helpful when using the "all residential" and/or "all commercial" building type shorthand strings.

While all of the examples shown use absolute units, :ref:`relative savings values <ecm-features-relative-savings>` and :ref:`probability distributions <ecm-features-distributions>` can also be used with detailed input specifications. If an ECM can be described using one or more :ref:`shorthand terms <ecm-features-shorthand>`, these strings can be used as keys for a detailed input specification; this ability is particularly helpful when using the "all residential" and/or "all commercial" building type shorthand strings.

When a detailed input specification is given, the corresponding source information need not be specified in the same type of nested dict format, particularly if all of the data are drawn from a single source. Even if multiple sources are required, all of the sources may be given with separate dicts in a single list under the :ref:`json-source_data` key, along with an explanation of what data are drawn from each source given in the :ref:`json-notes` field.

Finally, any ECM that includes one or more detailed input specifications should have some discussion of the detailed specification and any underlying assumptions included in either the :ref:`json-_notes` field in the JSON or the :ref:`json-notes` field for the source information for each detailed input specification. As the complexity of the specification increases, the detail of the explanation should similarly increase.

.. _ecm-example-detailed-input:

A thermoelastic heat pump ECM is :ref:`available for download <ecm-download-detailed-input>` to illustrate the use of the detailed input specification approach for the installed cost data and units, as well as the page information for the installed cost source.


.. _ecm-features-relative-savings:

Relative energy efficiency units
********************************

.. _ecm-download-relative-savings:

:download:`Example <examples/Occupant-Centered Controls (Prospective).json>` -- Occupant-centered Controls ECM (:ref:`Details <ecm-example-relative-savings>`)

In addition to the absolute units used in the :ref:`initial example <example-ecm-1>`, any ECM can have energy efficiency specified with the units "relative savings (constant)" or "relative savings (dynamic)". In either case, the energy efficiency value should be given as a decimal value between 0 and 1, corresponding to the percentage improvement from the baseline (i.e., the existing stock) -- a value of 0.2 corresponds to a 20% energy savings relative to the baseline.

.. note::
   Absolute efficiency units are preferred (except for sensors and controls ECMs). Absolute units are more commonly reported in test results and product specifications. In addition, using relative savings leaves some uncertainty regarding whether there are discrepancies between the baseline used to calculate the savings percentage and the baseline in Scout.

.. note
   Absolute efficiency units are preferred (except for sensors and controls ECMs and when :ref:`using EnergyPlus data <ecm-features-energyplus>`). Absolute units are more commonly reported in test results and product specifications. In addition, using relative savings leaves some uncertainty regarding whether there are discrepancies between the baseline used to calculate the savings percentage and the baseline in Scout.

When the units are "relative savings (constant)," the value that is given is assumed to be the same in every year, independent of improvement in the efficiency of technologies comprising the baseline. That is, an "energy_efficiency" value of 0.3 with the units "relative savings (constant)" means that the ECM will achieve a 30% reduction in energy use compared to the baseline in the current year and a 30% reduction in energy use compared to the baseline in all future years.

If "relative savings (dynamic)" is used, the percentage savings are reduced in future years to account for efficiency improvements in the baseline. These reductions are calculated relative to an anchor year, which is the year for which the specified savings percentage was calculated. The anchor year is specified as an integer along with the units string in a list. (In the example shown, 2014 is the anchor year.) ::

   {...
    "energy_efficiency_units": ["relative savings (dynamic)", 2014],
    ...}

Relative units can be combined with :ref:`detailed input specifications <ecm-features-detailed-input>`. ::

   {...
    "energy_efficiency": {
      "AIA_CZ1": 0.13,
      "AIA_CZ2": 0.127,
      "AIA_CZ3": 0.123,
      "AIA_CZ4": 0.118,
      "AIA_CZ5": 0.11},
    "energy_efficiency_units": "relative savings (constant)",
    ...}

If appropriate for a given ECM, absolute and relative units can also be mixed in a :ref:`detailed input specification <ecm-features-detailed-input>`. ::

   {...
    "energy_efficiency": {
      "heating": 1.2,
      "cooling": 0.25},
    "energy_efficiency_units": {
      "heating": "COP",
      "cooling": ["relative savings (dynamic)", 2016]},
    ...}

.. _ecm-example-relative-savings:

An occupant-centered controls ECM :ref:`available for download <ecm-download-relative-savings>`, like all controls ECMs, uses relative savings units. It also illustrates several other features discussed in this section, including :ref:`detailed input specification <ecm-features-detailed-input>`, and the :ref:`add-on measure type <ecm-features-measure-type>`.


.. ecm-features-energyplus: (CONVERT BACK TO SECTION REFERENCE TAG)

.. EnergyPlus efficiency data
  **************************

.. For commercial building types, energy efficiency values can be specified using data from an :ref:`EnergyPlus simulation <analysis-step-2-energyplus>`. EnergyPlus simulation data include results for all of the energy uses that are affected by the ECM, including end uses that are not in the applicable baseline market for the ECM. These effects on other end uses are automatically incorporated into the final results for the ECM. EnergyPlus simulation data cannot be combined with :ref:`probability distributions <ecm-features-distributions>` on energy efficiency.

.. Results from EnergyPlus that can be used for energy efficiency inputs in ECMs are stored in CSV files. Each EnergyPlus CSV file is specific to a single building type and can include energy efficiency data for many simulated ECMs. These files should be placed in the \html-filepath| ./ecm_definitions/energyplus_data |html-fp-end| directory. To import energy efficiency data from these files, the user sets the "energy_efficiency" attribute for an ECM to a dict in a specific form: ``"energy_efficiency": {"EnergyPlus file": "ECM_name"}``. Here, "ECM_name" will determine which rows will be read in the EnergyPlus files. The "ECM_name" string should match exactly with the text in the "measure" column in the EnergyPlus CSV files corresponding to the relevant data. Only the EnergyPlus file(s) that correspond to an ECM's building type(s) will be read. When EnergyPlus data are being used, ECM energy efficiency units should always be "relative savings (constant)."

.. The source(s) for the energy efficiency data that were used as inputs to the EnergyPlus simulations should be indicated in the :ref:`json-energy_efficiency_source` field. The data should be drawn from credible sources, such as :ref:`those outlined <ecm-sources>` in the :ref:`analysis-approach` section. Information about the source(s) should be included in the ECM definition in the same format as when EnergyPlus data are not used.

.. An LED troffers ECM is used to illustrate the format for specifying EnergyPlus simulation data for the energy efficiency. LED troffers are an ideal technology to simulate using EnergyPlus, as the significant reduction in waste heat generated by LED lamps compared to fluorescent and incandescent lamps can have an effect on the HVAC energy use in a building, an effect captured by the EnergyPlus simulation. ::
   {...
    "energy_efficiency": {"EnergyPlus file": "LED_troffers"},
    "energy_efficiency_units": "relative savings (constant)",
    "energy_efficiency_source": {
      "notes": "Initial efficiency value taken from source section II.a.2.a. Efficiency value increased slightly based on efficacy values for fixtures categorized as "2x4 Luminaires for Ambient Lighting of Interior Commercial Spaces" in the DesignLights Consortium Qualified Products List (https://www.designlights.org/qpl).",
      "source_data": [{
         "title": "High Efficiency Troffer Performance Specification, Version 5.0",
         "author": "",
         "organization": "U.S. Department of Energy",
         "year": 2015,
         "pages": 5,
         "URL": "https://betterbuildingssolutioncenter.energy.gov/sites/default/files/attachments/High%20Efficiency%20Troffer%20Performance%20Specification.pdf"}]},
    ...}

.. Window and opaque envelope (i.e., insulation and air sealing) ECMs are also ideal for EnergyPlus simulation, as they similarly will have an effect on HVAC operation by reducing the heading and cooling load in a building and the potential energy savings are affected by whether or not equipment is resized to correspond to the reduced loads.

.. In both of these cases, solid state lighting and window and envelope technologies, without EnergyPlus simulation data Scout will automatically account for the energy use effects from changes in heating and cooling loads. Using results from EnergyPlus can only improve the accuracy of this accounting.

.. In some cases, an ECM could apply to both residential and commercial buildings. Since EnergyPlus data can only be used to specify energy efficiency for commercial buildings, the energy efficiency values can be specified separately for residential and commercial buildings using the :ref:`detailed input specification <ecm-features-detailed-input>` approach. For example, a thermoelastic heat pump might apply to all building types, with some differences in efficiency. EnergyPlus simulation data can be used to specify the efficiency for commercial buildings, while residential unit efficiency can be specified with absolute or relative values or a probability distribution. For the purposes of this example, energy efficiency is assumed to be uniform across residential building types and the EnergyPlus simulation results address commercial buildings, thus the efficiency can be specified under the :ref:`simplified building type keys <ecm-features-shorthand>` "all residential" and "all commercial." Because heat pumps provide both heating and cooling service but generally with different efficiencies, separate values are given for the heating and cooling end use for residential buildings. ::
   {...
    "energy_efficiency": {
      "all residential": {
         "heating": 6,
         "cooling": 5.3},
      "all commercial": {"EnergyPlus file": "thermoelastic_heat_pumps"}},
    "energy_efficiency_units": {
      "all residential": "COP",
      "all commercial": "relative savings (constant)"},
    "energy_efficiency_source": {
      "notes": "Estimate for heating COP from Takeuchi. Estimate for cooling COP reduced relative to heating with the unproven assumption that more waste thermal energy will need to be rejected in cooling mode operation (this assumption was made primarily for the purpose of illustrating an ECM definition with mixed EnergyPlus efficiency data).",
      "source_data":[{
         "title": "Energy Savings Potential and RD&D Opportunities for Non-Vapor Compression HVAC Technologies",
         "author": "Navigant Consulting",
         "organization": "U.S. Department of Energy",
         "year": 2014,
         "pages": 107,
         "URL": "http://energy.gov/sites/prod/files/2014/03/f12/Non-Vapor%20Compression%20HVAC%20Report.pdf"}]},
    ...}

.. <<< DOWNLOADABLE EXAMPLE >>>


.. _ecm-features-market-scaling-fractions:

Market scaling fractions
************************

.. _ecm-download-market-scaling-fractions:

:download:`Example <examples/AFDD (Prospective).json>` -- Automated Fault Detection and Diagnosis ECM (:ref:`Details <ecm-example-market-scaling-fractions>`)

If an ECM applies to only a portion of the energy use in an applicable baseline market, even after specifying the particular building type, end use, fuel type, and technologies that are relevant, the market scaling fraction can be used to specify the fraction of the applicable baseline market that is truly applicable to that ECM. The market scaling fraction thus reduces the size of all or a portion of the applicable baseline market beyond what is achievable using only the baseline market fields. All scaling fraction values should be between greater than 0 and less than 1, where a value of 0.4, for example, indicates that 40% of the baseline market selected applies to that ECM.

.. note::
   When creating a new ECM, it is important to carefully specify the applicable baseline market to avoid the use of the market scaling fraction parameter, if at all possible.

Since the scaling fraction is not derived from the EIA data used to provide a common baseline across all ECMs in Scout, source information must be provided, and it is especially important that the source information be correct and complete. The market scaling fraction source information should be supplied as a dict corresponding to a single source. If multiple values derived from multiple sources are reported, source information can be provided using the same nested dict structure as the scaling fractions themselves. The source field for the market scaling fraction has keys similar to those under the "source_data" key associated with other ECM data, but with an additional :ref:`json-fraction_derivation` key. The fraction derivation is a string that should include an explanation of how the scaling value(s) are calculated from the source(s) given.

When :ref:`preparing the ECM for analysis <tuts-3>`, if a scaling fraction is specified, the source fields are automatically reviewed to ensure that either a) a "title," "author," "organization," and "year" are specified or b) a URL from an acceptable source [#]_ is provided. While these are the minimum requirements, the source information fields should be filled out as completely as possible. Additionally, the "fraction_derivation" field is checked for the presence of some explanatory text. If any of these required fields are missing, the ECM will not be included in the :ref:`prepared ECMs <tuts-3>`.

As an example, for a multi-function fuel-fired heat pump ECM for commercial building applications, if the system is to provide space heating and cooling and water heating services, it is most readily installed in a building that already has some non-electric energy supply. If it is assumed that any building with a non-electric heating system would be a viable installation target for this technology, market scaling fractions can be applied to restrict the baseline market to correspond with that assumption. ::

   {...
    "market_scaling_fractions": {
      "cooling": 0.53,
      "water heating": 0.53},
    "market_scaling_fractions_source": {
      "title": "2012 Commercial Buildings Energy Consumption Survey (CBECS) Public Use Microdata",
      "author": "U.S. Energy Information Administration (EIA)",
      "organization": "",
      "year": "2016",
      "URL": "http://www.eia.gov/consumption/commercial/data/2012/index.php?view=microdata",
      "fraction_derivation": "Assuming that only buildings with natural gas or propane heating can be retrofitted with a multi-function fuel-fired heat pump, 53.1% of commercial building floor space in CBECS is from buildings with natural gas or propane primary heating systems."},
    ...}

As shown in the example, if the ECM applies to multiple building types, climate zones, or technologies, for example, different scaling fraction values can be supplied for some or all of the baseline market. The method for specifying multiple scaling fraction values is similar to that outlined in the :ref:`ecm-features-detailed-input` sub-section. This detailed breakdown of the market scaling fraction can only include keys that are included in the applicable baseline market. For example, if the applicable baseline market includes only residential buildings, no commercial building types should appear in the market scaling fraction breakdown. If all residential buildings are in the applicable baseline market, however, the market scaling fractions can be separately specified for each residential building type.

.. _ecm-example-market-scaling-fractions:

The automated fault detection and diagnosis (AFDD) ECM :ref:`available for download <ecm-download-market-scaling-fractions>` illustrates the use of the market scaling fraction to limit the applicability of the ECM to only buildings with building automation systems (BAS), since that is a prerequisite for the implementation of the AFDD technology described in the ECM.


.. _ecm-features-measure-type:

Add-on type ECMs
****************

.. _ecm-download-measure-type:

:download:`Example <examples/Plug-and-Play Sensors (Prospective).json>` -- Plug-and-Play Sensors ECM (:ref:`Details <ecm-example-measure-type>`)

Technologies that affect the operation of or augment the efficiency of the existing components of a building must be defined differently in an ECM than technologies that replace a building component. Examples include sensors and control systems, window films, and daylighting systems. These technologies improve or affect the operation of another building system -- HVAC or other building equipment, windows, and lighting, respectively -- but do not replace those building systems.

For these technologies, several of the fields of the ECM must be configured slightly differently. First, the applicable baseline market should be set for the end uses and technologies that are affected by the technology, not those that describe the technology. For example, an automated fault detection and diagnosis (AFDD) system that affects heating and cooling systems should have the end uses "heating" and "cooling," not some type of electronics or miscellaneous electric load (MEL) end use. Second, the energy efficiency values should have :ref:`relative savings <ecm-features-relative-savings>`  units and the installed cost units should match those specified in the :ref:`ECM Definition Reference <ecm-installed-cost-units>`, noting that they are different for sensors and controls ECMs. Finally, the :ref:`json-measure_type` field should have the value ``"add-on"`` instead of ``"full service"``.

.. _ecm-example-measure-type:

A plug-and-play sensors ECM is :ref:`available to download <ecm-download-measure-type>` to illustrate the use of the "add-on" ECM type.

.. <<< DOWNLOADABLE EXAMPLE >>> ADD A DAYLIGHTING ECM? (Daylighting needs market scaling fraction to reduce to lighting in the perimeter zone of buildings?)

.. _ecm-features-retro-rate:

ECM-specific retrofit rate
**************************

.. _ecm-download-retro-rate:

:download:`Example <examples/led_troffers_high_retrofit.json>` -- LED Troffers (High Retrofit Rate) (:ref:`Details <ecm-example-retro-rate>`)

Certain ECMs may be targeted towards accelerating typical equipment retrofit rates - e.g., a persistent information campaign that improves consumer awareness of available incentives for replacing older appliances with ENERGY STAR alternatives. Alternatively, a user may simply wish to explore the sensitivity of ECM outcomes to variations in Scout's default equipment retrofit rate. [#]_

To configure such ECMs, the optional :ref:`json-retro_rate` field should be populated with a point value between 0 and 1 that represents the assumed retrofit rate for the ECM. For example, if an ECM is assumed to increase the rate of existing technology stock retrofits to 10% of the existing stock, this effect would be represented as follows. ::

   {...
    "retro_rate": 0.1,
    ...}

Alternatively, the user may place a probability distribution on this rate - see :ref:`ecm-features-distributions` for more details.

Supporting source information for the ECM-specific retrofit rate should be included in the ECM definition using the :ref:`json-retro_rate_source` field.

.. _ecm-example-retro-rate:

A second version of the :ref:`LED troffer example <example-ecm-1>` that assumes a higher retrofit rate (10%) is :ref:`available to download <ecm-download-retro-rate>`.

.. _ecm-features-distributions:

Probability distributions
*************************

.. _ecm-download-distributions:

:download:`Example <examples/ENERGY STAR LED Bulbs v. 1.2 c. 2012.json>` -- LED Bulbs ECM (:ref:`Details <ecm-example-distributions>`)

Probability distributions can be added to the installed cost, energy efficiency, and lifetime specified for ECMs to represent uncertainty or known, quantified variability in one or more of those values. In a single ECM, a probability distribution can be applied to any one or more of these parameters. Probability distributions cannot be specified for any other parameters in an ECM, such as the market entry or exit years, market scaling fractions, or to either the energy savings increase or cost reduction parameters in :ref:`package ECMs <package-ecms>`.

Where permitted, probability distributions are specified using a list. The first entry in the list identifies the desired distribution. Subsequent entries in the list correspond to the required and optional parameters that define that distribution type, according to the `numpy.random module documentation`_, excluding the optional "size" parameter. [#]_ The |supported-distributions| distributions are currently supported. (Note that the normal and log-normal distributions' scale parameter is standard deviation, not variance.)

.. _numpy.random module documentation: https://numpy.org/doc/stable/reference/random/index.html

For a given ECM, if the installed cost is known to vary uniformly between 1585 and 2230 $/unit, that range can be specified with a probability distribution. ::

   {...
    "installed_cost": ["uniform", 1585, 2230],
    ...}

Probability distributions can be specified in any location in the energy efficiency, installed cost, or product lifetime specification where a point value would otherwise be used. Distributions do not have to be provided for every value in a detailed specification if it is not relevant or there are insufficient supporting data. Different distributions can be used for each value if so desired. ::

   {...
    "energy_efficiency": {
      "heating": ["normal", 2.3, 0.4],
      "cooling": ["lognormal", 0.9, 0.2],
      "water heating": 1.15},
    ...}

.. _ecm-example-distributions:

An ENERGY STAR LED bulbs ECM is :ref:`available for download <ecm-download-distributions>` to illustrate the use of probability distributions, in that case, on installed cost and product lifetime.

.. _ecm-features-diffusion:

Technology diffusion
********************

.. _ecm-download-diffusion:

:download:`Example <examples/Best Commercial Electric HPWH.json>` -- Commercial Heat Pump Water Heater ECM (:ref:`Details <ecm-example-diffusion>`)

Technology diffusion models describe how a given technology spreads into the market. Between its market entry and exit year, a technology can have a changing adoption rate to reflect changes in market conditions or consumer awareness. This adoption rate can be modeled in one of two ways.

For a given ECM, the diffusion model can be expressed as a series of fractions (between 0 and 1) for one or more years: ::

   {...
    "diffusion": {
       "fraction_2020": '0.3',
       "fraction_2030": '0.5',
       "fraction_2040": '1'},
    ...}

These diffusion fractions can be defined for any year between the market entry and exit year. For years without a specified fraction, a diffusion fraction will be derived through linear interpolation. The number of diffusion fractions specified can range from one to the number of years between the market entry and exit year.

Alternatively, the diffusion curve can be expressed through the parameters `p` and `q` of the Bass model: ::

   {...
    "diffusion": {
      "bass_model_p": '0.001645368',
      "bass_model_q": '1.455182'},
    ...}

If no diffusion parameter is provided, or if it is provided in a format different than the two formats listed above, the diffusion value will default to 1 for all years between the market entry and exit year.

.. _ecm-example-diffusion:

A commercial heat pump water heater ECM is :ref:`available for download <ecm-download-diffusion>` to illustrate the use of the technology diffusion parameters.


.. _editing-ecms:

Editing existing ECMs
~~~~~~~~~~~~~~~~~~~~~

All of the ECM definitions are stored in the |html-filepath| ./ecm_definitions |html-fp-end| folder. To edit any of the existing ECMs, open that folder and then open the JSON file for the ECM of interest. Make any desired changes, save, and close the edited file. Like new ECMs, all edited ECMs must be prepared following the steps in :ref:`Tutorial 3 <tuts-3>`.

Making changes to the existing ECMs will necessarily overwrite previous versions of those ECMs. If both the original and revised version of an ECM are desired for subsequent analysis, make a copy of the original JSON file (copy and paste the file in the same directory) and rename the copied JSON file with an informative differentiating name. When revising the copied JSON file with the new desired parameters, take care to ensure that the ECM name is updated as well.

.. tip::
   No two ECMs can share the same file name *or* name given in the JSON.


.. _package-ecms:

Creating and editing package ECMs
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Package ECMs are not actually unique ECMs, rather, they are combinations of existing (single technology) ECMs specified by the user. Existing ECMs can be included in multiple different packages; there is no limit to the number of packages to which a single ECM may be added. There is also no limit on the number of ECMs included in a package.

Currently, the ECM packaging capability is oriented around combinations of HVAC equipment, windows and envelope, and/or controls ECMs, as well as around combinations of lighting equipment and controls ECMs. Users attempting to package unsupported types of ECMs will receive an error message that informs them of the types of ECMs that the packaging capability is meant to support.

.. note::
   When HVAC equipment and windows and envelope (W/E) ECMs are included together in a package, the W/E costs will be excluded from the overall package costs by default. This is necessary to match the nature of the packaged HVAC + W/E measure's installed costs with that of Scout's underlying technology competition model, which is developed around HVAC equipment costs. Nevertheless, W/E costs can be included for such packages by specifying the ``--pkg_env_costs`` command line option described in :ref:`tuts-3-cmd-opts`.

.. A package ECM might make sense, for example, in a case where a particular grouping of ECMs could reduce installation labor requirements, or where a combination of ECMs would yield better overall efficiency than if the ECMs were implemented separately. More specifically, a package ECM could be created from an air barrier ECM and an insulation ECM to represent performing an air barrier *and* insulation retrofit at `tenant fit-out`_ in a commercial building, which could reduce the labor cost and thus the combined total installed cost by installing both systems at the same time. If one or more building type-appropriate HVAC equipment ECMs are added to the air barrier and insulation package ECM, downsizing of the HVAC equipment could further reduce the combined total installed cost. The definition for each package includes fields to specify any improvements in cost and/or efficiency, if they apply. (Package ECMs could also include reductions in efficiency and/or increases in installed cost, but it is expected that those packages would not be of interest.)

.. _tenant fit-out: https://www.designingbuildings.co.uk/wiki/Fit_out_of_buildings

Package ECMs are specified in the |html-filepath| package_ecms.json |html-fp-end| file, located in the |html-filepath| ./ecm_definitions |html-fp-end| folder. A version of the |html-filepath| package_ecms.json |html-fp-end| file with a single blank ECM package definition is available for :download:`download <examples/blank_package_ecms.json>`.

In the package ECMs JSON definition file, each ECM package is specified in a separate dict with three keys: ``name``, ``contributing_ECMs``, and ``benefits``. The package ``name`` should be a unique name (from other packages and other individual ECMs). The ``contributing_ECMs`` should be a list of the ECM names to include in the package, separated by commas. The individual ECM names should match exactly with the ``name`` field in each of the ECM's JSON definition files.

Packaging ECMs may result in integrative improvements in energy use and/or reductions in total installed cost that may be considered via the packaged ECM's ``benefits`` attribute. Information under this attribute is specified in a dict with three keys, ``energy savings increase``, ``cost reduction`` and ``source``. The ``energy savings increase`` and ``cost reduction`` values should be fractions between 0 and 1 (in general) representing the percentage savings or cost changes. The energy savings increase can be assigned a value greater than 1, indicating an increase in energy savings of greater than 100%, but robust justification of such a significant improvement should be provided in the source information. If no benefits are relevant for one or both keys, the values can be given as ``null`` or ``0``. The source information for the efficiency or cost improvements are provided in a nested dict structure under the ``source`` key. The source information should have the same structure as in individual ECM definitions. This structure for a single package ECM that incorporates three ECMs and yields a cost reduction of 15% over the total for those three ECMs is then: ::

   {"name": "First package name",
    "contributing_ECMs": ["ECM 1 name", "ECM 2 name", "ECM 3 name"],
    "benefits": {"energy savings increase": 0, "cost reduction": 0.15, "source": {
      "notes": "Information about how the indicated benefits value(s) were derived.",
      "source_data": [{
         "title": "The Title",
         "author": "Source Author",
         "organization": "Organization Name",
         "year": "2016",
         "pages": "15-17"}]
    }}}

All of the intended packages should be specified in the |html-filepath| package_ecms.json |html-fp-end| file. For example, the contents of the file should take the following form if there are three desired packages, with three, two, and four ECMs, respectively. ::

   [{"name": "First package name",
     "contributing_ECMs": ["ECM 1 name", "ECM 2 name", "ECM 3 name"],
     "benefits": {"energy savings increase": 0, "cost reduction": 0.15, "source": {
        "notes": "Explanatory text related to source data and/or values given.",
        "source_data": [{
           "title": "Reference Title",
           "author": "Author Name(s)",
           "organization": "Organization Name",
           "year": "2016",
           "pages": null,
           "URL": "http://buildings.energy.gov/"}]}}},
    {"name": "Second package name",
     "contributing_ECMs": ["ECM 4 name", "ECM 1 name"],
     "benefits": {"energy savings increase": 0.03, "cost reduction": 0.18, "source": {
        "notes": "Explanatory text regarding both energy savings and cost reduction values given.",
        "source_data": [{
           "title": "Reference Title",
           "author": "Author Name(s)",
           "organization": "Organization Name",
           "year": "2016",
           "pages": "238-239",
           "URL": "http://buildings.energy.gov/"}]}}},
    {"name": "Third package name",
     "contributing_ECMs": ["ECM 5 name", "ECM 3 name", "ECM 6 name", "ECM 2 name"],
     "benefits": {"energy savings increase": 0.2, "cost reduction": 0, "source": {
        "notes": "Explanatory text related to source data and/or values given.",
        "source_data": [{
           "title": "Reference Title",
           "author": "Author Name(s)",
           "organization": "Organization Name",
           "year": "2016",
           "pages": "82",
           "URL": "http://buildings.energy.gov/"}]}}}]


.. _ecm-spreadsheet:

Creating ECMs from a spreadsheet
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When many ECMs are created or updated at once, it can be easier to describe them in a spreadsheet than to edit each JSON file by hand. Each row of the spreadsheet describes one ECM, and the |html-filepath| meas_pkg_gen.py\ |html-fp-end| script in the repository root converts the rows into ECM definition JSON files. Package ECMs can be described in the same way.

The spreadsheets that the script reads are in the |html-filepath| ./ecm_definitions/meas_pkg_gen_io/inputs |html-fp-end| folder: |html-filepath| meas_in.csv\ |html-fp-end| (:repo_file:`view on GitHub <ecm_definitions/meas_pkg_gen_io/inputs/meas_in.csv>`), with one row per ECM, and |html-filepath| pkg_in.csv\ |html-fp-end| (:repo_file:`view on GitHub <ecm_definitions/meas_pkg_gen_io/inputs/pkg_in.csv>`), with one row per package. They hold Scout's current ECMs and packages, so their rows also serve as examples to copy from; for instance, the ``(R) ESTAR HP FS (NG Furnace)`` row describes an air source heat pump that replaces a gas furnace, and the ``(R) ENERGY STAR Windows`` row describes a window ECM.

The steps to create ECMs from a spreadsheet are:

1. Open |html-filepath| meas_in.csv\ |html-fp-end| in Excel (or another spreadsheet program) and add or edit rows, one per ECM, following the column and value rules below. Edit |html-filepath| pkg_in.csv\ |html-fp-end| in the same way for packages.
2. Save each file as "CSV UTF-8 (Comma delimited)", keeping its name and location. If you work in a separate workbook, save its ECM and package sheets to these two files. Save from the spreadsheet program rather than with a script, so that cells holding formulas (for example, ``=1-(397/510)``) are written as their values. The package file is optional.
3. From the repository root, run ::

      python meas_pkg_gen.py

   The script writes one JSON file for every ECM in |html-filepath| meas_in.csv\ |html-fp-end|, named after the ECM's ``Name``, and a |html-filepath| package_ecms.json\ |html-fp-end| file with all of the packages to |html-filepath| ./ecm_definitions/meas_pkg_gen_io/outputs\ |html-fp-end|.
4. Review the generated files, then copy them into |html-filepath| ./ecm_definitions |html-fp-end| (or the :ref:`directory specified by the user <opts_specify_ecm>`). If an ECM was renamed, delete the JSON file with its old name. Like all new and edited ECMs, the generated ECMs must then be prepared following the steps in :ref:`Tutorial 3 <tuts-3>`.

.. tip::
   The generator stops at the first value it cannot read and reports the column and the ECM, for example ``Error parsing 'Cost Source Details' for '(R) ENERGY STAR Windows'``. Running ``pytest tests/ecm_schema_test.py`` after copying the files into |html-filepath| ./ecm_definitions |html-fp-end| checks the generated ECMs against the ECM definition schema.

.. _ecm-spreadsheet-columns:

ECM spreadsheet columns
***********************

The first row of |html-filepath| meas_in.csv\ |html-fp-end| gives the column names, which must be spelled exactly as below. Columns can be in any order. Columns whose names are not listed are ignored, so they can be used for bookkeeping; the ``Category`` and ``Scenario(s)`` columns are examples. An empty cell, or a cell holding ``NA`` or ``null``, gives a ``null`` value in the JSON.

.. list-table::
   :header-rows: 1
   :widths: 28 26 46

   * - Column
     - ECM field
     - Value
   * - Name
     - :ref:`json-name`
     - Unique ECM name; also used as the JSON file name.
   * - Description
     - :ref:`json-_description`
     - Free text.
   * - Measure Type
     - :ref:`json-measure_type`
     - ``full service`` or ``add-on``.
   * - Market Entry Year, Market Exit Year
     - :ref:`json-market_entry_year`, :ref:`json-market_exit_year`
     - Whole number (e.g., ``2026``), or empty.
   * - Ref. Case Flag
     - :ref:`json-ref_case_flag`
     - ``yes`` if the ECM represents the reference case technology, otherwise empty (not ``no``).
   * - Minimum Efficiency Electric Flag
     - :ref:`json-min_eff_elec_flag`
     - ``yes`` if the ECM represents a minimum efficiency electric technology, otherwise empty (not ``no``).
   * - Region
     - :ref:`json-climate_zone`
     - One or more regions, e.g., ``all``.
   * - Building Type
     - :ref:`json-bldg_type`
     - One or more building types, e.g., ``all residential``.
   * - Building Vintage
     - :ref:`json-structure_type`
     - ``new``, ``existing``, or ``all``.
   * - End Use
     - :ref:`json-end_use`
     - One or more end uses, e.g., ``heating; cooling``.
   * - Baseline Fuel Type
     - :ref:`json-fuel_type`
     - One or more fuel types.
   * - Switched to Fuel Type
     - :ref:`json-fuel_switch_to`
     - Fuel switched to, or empty if the ECM does not switch fuels.
   * - Backup Fuel Fraction
     - :ref:`json-backup_fuel_fraction`
     - For dual-fuel heat pumps, the name of the backup fuel data file (e.g., ``furnace_gas.csv``); otherwise empty.
   * - Baseline Technology
     - :ref:`json-technology`
     - One or more technologies.
   * - Baseline Heating and Cooling Technology Pair
     - :ref:`json-htcl_tech_link`
     - For HVAC ECMs, the baseline heating and cooling pair in the form ``heating+cooling``, e.g., ``ng furnace+cac&rac``; otherwise empty.
   * - Switched to Technology
     - :ref:`json-tech_switch_to`
     - Technology switched to, or empty.
   * - Energy Performance, Performance Units
     - :ref:`json-energy_efficiency`, :ref:`json-energy_efficiency_units`
     - A value, or values broken out by region, end use, technology, etc. (see :ref:`ecm-spreadsheet-values`).
   * - Installed Cost, Cost Units
     - :ref:`json-installed_cost`, :ref:`json-cost_units`
     - As above, e.g., ``new: 14055; existing: 14247`` and ``2023$/unit``.
   * - Electrical Upgrade Costs
     - :ref:`json-add_elec_infr_cost`
     - For electric ECMs, whether a panel upgrade and a 240V circuit are needed, e.g., ``panel: true; 240V circuit: false``; otherwise empty.
   * - Lifetime, Lifetime Units
     - :ref:`json-product_lifetime`, :ref:`json-product_lifetime_units`
     - As above, e.g., ``15`` and ``years``.
   * - Market Scaling Fraction
     - :ref:`json-market_scaling_fractions`
     - Fractions broken out by region and end use, or empty.
   * - Performance / Cost / Lifetime / Market Scaling Source Notes
     - :ref:`json-notes` under each ``..._source`` field
     - Free text describing how the values were derived.
   * - Performance / Cost / Lifetime / Market Scaling Source Details
     - :ref:`json-source_data` under each ``..._source`` field
     - Source citations (see :ref:`ecm-spreadsheet-sources`).
   * - Author Details
     - :ref:`json-_updated_by`
     - ``name; organization; email``. The generator adds the time the file was written.

The allowed regions, building types, fuel types, end uses, technologies, and units are the same as for ECMs written by hand; see :ref:`ecm-def-reference`.

.. _ecm-spreadsheet-values:

Entering values
***************

Cell values use semicolons (``;``) to separate items and colons (``:``) to nest values under keys.

* **Single value**: a number or text, e.g., ``15`` or ``years``.
* **List**: items separated by semicolons. ``heating; cooling; secondary heating`` becomes ``["heating", "cooling", "secondary heating"]``.
* **Values broken out by key**: each entry is written as a key, a colon, and a value, and entries are separated by semicolons. Additional colons add further levels. For example, ``new: 14055; existing: 14247`` becomes ``{"new": 14055, "existing": 14247}``, and ::

     cold climates:heating:2.79; cold climates:cooling:4.69; warm climates:heating:2.69; warm climates:cooling:4.69

  becomes ::

     {"cold climates": {"heating": 2.79, "cooling": 4.69},
      "warm climates": {"heating": 2.69, "cooling": 4.69}}

  Line breaks between entries are allowed, which keeps long values readable. Numbers are stored as numbers, ``true`` and ``false`` as booleans, and other text as text.

.. note::
   Because colons and semicolons have these meanings, do not use them inside a key or value in the value columns. In the Name, Description, and Source Notes columns, a semicolon splits the text into a list, so use commas instead unless a list is intended.

.. _ecm-spreadsheet-sources:

Sources and author
******************

Each Source Details cell gives a citation as five fields separated by semicolons, in the order title; author; year; pages; URL. Use ``NA`` for a field that does not apply. The year must be a whole number; pages can be a single page number or several separated by commas. For example: ::

   Updated Buildings Sector Appliance and Equipment Costs and Efficiencies; U.S. Energy Information Administration; 2023; 39; https://www.eia.gov/analysis/studies/buildings/equipcosts/pdf/full.pdf

To cite several sources, put each one on its own line in the cell (:kbd:`Alt+Enter` in Excel on Windows, :kbd:`Option+Return` on a Mac). A cell without semicolons is kept as plain text.

The Author Details cell gives three fields separated by semicolons: name; organization; email.

.. _ecm-spreadsheet-packages:

Package spreadsheet columns
***************************

Each row of |html-filepath| pkg_in.csv\ |html-fp-end| describes one :ref:`package ECM <package-ecms>`:

* **Name**: unique package name.
* **Measures in Package**: the names of the ECMs in the package, each on its own line in the cell. The names must match the ECMs' ``Name`` values exactly.
* **Additional Energy Savings** and **Additional Cost Reductions**: the package's ``energy savings increase`` and ``cost reduction`` benefits, as fractions, or empty if none.
* **Energy Savings Source Notes / Details** and **Cost Reductions Source Notes / Details**: the sources of those benefits, entered as described above.


.. _tuts-2:

Tutorial 2: Running with project configuration files
----------------------------------------------------
Arguments to the ecm_prep.py and run.py scripts can be defined using a .yml configuration file. Arguments in a project definition configuration file map to the command-line arguments described in the "Additional options" sections in :ref:`Tutorial 3 <tuts-3-cmd-opts>` (ecm_prep.py) and :ref:`Tutorial 5 <tuts-5-cmd-opts>` (run.py), but enable a consistent and reusable approach to running Scout.

Writing configuration files
~~~~~~~~~~~~~~~~~~~~~~~~~~~
To get started writing a configuration file, users can reference the `sample configuration file`_ found on the Scout repository, which serves as a valid configuration file pre-filled with default values. Update any relevant fields required to configure a custom scenario; any unchanged arguments can be left as is or deleted. Shown below is an easily readable version of the Scout yaml schema; this reflects information shown when running ecm_prep.py and run.py with ``--help``, but also shows the expected structure of an input yaml file.

.. literalinclude:: config_readable.yml
  :language: YAML

Running with a single configuration file
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
To run ecm_prep.py or run.py with a yaml configuration file you can run one or both of the following:
::

   python scout/ecm_prep.py -y <my_project.yml>
   python scout/run.py -y <my_project.yml>

Scout will parse the .yml file and write arguments for each script, provided there is a corresponding ``ecm_prep`` and/or ``run`` key specifying ecm_prep.py or run.py arguments, respectively.  

.. Note::
   If other command-line arguments are included (i.e., those other than ``-y``), then they will take precedence over the yaml file if there is overlap between the two.

.. _tuts-2-batch:

Running with multiple configuration files
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Batches of configuration files can also be run using the run_batch.py module. This automatically runs both ecm_prep.py and run.py for a set of configuration files stored in a common directory. To utilize this feature, first generate any number of configuration files (i.e., scenarios) and store them in a common directory of any name. To run the scenarios, enter the following command line argument, where <config_directory> refers to the directory containing the set configuration files:

**Windows** ::

   python scout\run_batch.py --batch <config_directory>

**Mac** ::

   python3 scout/run_batch.py --batch <config_directory>

To minimize redundant data processing, configuration files sharing identical ecm_prep arguments are consolidated into groups. Artifacts produced by ecm_prep.py are then stored in directories labeled as |html-filepath| generated/batch_run<n> |html-fp-end|, where <n> increments with each group. Additionally, each configuration file is copied into its respective group directory.

Final results for each scenario are written to the directory specified in the run.py ``--results_directory`` argument (see :ref:`Tutorial 5 <tuts-5-cmd-opts>`), or are defaulted to a directory matching the configuration file name within the |html-filepath| ./results |html-fp-end| folder. Because this module runs both core Scout modules (ecm_prep.py and run.py), Tutorials 3-6 are not relevant if running with run_batch.py.

.. _tuts-3:

Tutorial 3: Preparing ECMs for analysis
---------------------------------------

.. ADD LINKS TO INDICATED JSON INPUT FILES

The Scout analysis is divided into two steps, each with corresponding Python modules. In the first of these steps, discussed in this tutorial, the ECMs are pre-processed by retrieving the applicable baseline energy, |CO2|, and cost data from the input files (located in the |html-filepath| ./scout/supporting_data/stock_energy_tech_data |html-fp-end| directory) and calculating the uncompeted efficient energy, |CO2|, and cost values. This pre-processing step ensures that the computationally intensive process of parsing the input files to retrieve and calculate the relevant data is only performed once for each new or edited ECM.

Each new ECM that is written following the formatting and structure guidelines covered in :ref:`Tutorial 1 <tuts-1>` should be saved in a separate JSON file with a brief but descriptive file name and placed in a common directory. This directory can be specified with the ecm_directory argument described in :ref:`Specify ECM files and packages <opts_specify_ecm>`, or it will be defaulted to |html-filepath| ./ecm_definitions |html-fp-end|. If any changes to the package ECMs are desired, incorporating either or both new and existing ECMs, follow the instructions in the :ref:`package ECMs <package-ecms>` section to specify these packages. The pre-processing script can be run once these updates are complete.

To run the pre-processing script |html-filepath| ecm_prep.py\ |html-fp-end|, open a Terminal window (Mac) or command prompt (Windows), navigate to the Scout project directory (shown with the example location |html-filepath| ./Documents/projects/scout-run_scheme\ |html-fp-end|), and run the script.

**Windows** ::

   cd Documents\projects\scout-run_scheme
   python scout\ecm_prep.py

**Mac** ::

   cd Documents/projects/scout-run_scheme
   python3 scout/ecm_prep.py

As each ECM is processed by |html-filepath| ecm_prep.py\ |html-fp-end|, the text "Updating ECM" and the ECM name are printed to the command window, followed by text indicating whether the ECM has been updated successfully. There may be some additional text printed to indicate whether the installed cost units in the ECM definition were converted to match the desired cost units for the analysis. If any exceptions (errors) occur, the module will stop running and the exception will be printed to the command window with some additional information to indicate where the exception occurred within |html-filepath| ecm_prep.py\ |html-fp-end|. The error message printed should provide some indication of where the error occurred and in what ECM. This information can be used to narrow the troubleshooting effort.

If |html-filepath| ecm_prep.py |html-fp-end| runs successfully, a message with the total runtime will be printed to the console window. The names of the ECMs updated will be added to |html-filepath| ./generated/run_setup.json\ |html-fp-end|, a file that indicates which ECMs should be included in :ref:`the analysis <tuts-analysis>`. The total baseline and efficient energy, |CO2|, and cost data for those ECMs that were just added or revised are added to the |html-filepath| ./generated/ecm_competition_data |html-fp-end| folder, where there appear separate compressed files for each ECM. High-level summary data for all prepared ECMs are added to the |html-filepath| ecm_prep.json |html-fp-end| file in the |html-filepath| ./generated |html-fp-end| folder. These files are then used by the ECM competition routine, outlined in :ref:`Tutorial 5 <tuts-analysis>`.

.. tip::
   The format of |html-filepath| ecm_prep.json |html-fp-end| is a list of dictionaries, with each dictionary including one ECM's high-level summary data. Use the ``name`` key in these ECM summary data dictionaries to find information for a particular ECM of interest in this file.

If exceptions are generated, the text that appears in the command window should indicate the general location or nature of the error. Common causes of errors include extraneous commas at the end of lists, typos in or completely missing keys within an ECM definition, invalid values (for valid keys) in the specification of the applicable baseline market, and units for the installed cost or energy efficiency that do not match the baseline cost and efficiency data in the ECM.

.. _tuts-3-cmd-opts:

Additional preparation options
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Users may include a range of additional options alongside the |html-filepath| ecm_prep.py\ |html-fp-end| command that modify default ECM preparation settings.

**Windows** ::

   python scout\ecm_prep.py <additional option 1> <additional option 2> ... <additional option N>

**Mac** ::

   python3 scout/ecm_prep.py <additional option 1> <additional option 2> ... <additional option N>

The additional ECM preparation options are described further here.


Configuration file
******************
``--yaml`` (or ``-y``) specifies the filepath to a yaml configuration file, as described in :ref:`Tutorial 2 <tuts-2>`. This file provides an alternative way of defining the command line arguments below. Additional arguments passed via the command line will take precedence over those defined in the yaml file.

.. _opts_specify_ecm:

Specify ECM files and packages
******************************
``--ecm_directory`` defines the directory that stores all ECM definition files, savings shapes, and the |html-filepath| package_ecms.json |html-fp-end| file. The path can be absolute or relative to the configuration file or current working directory. If not provided, |html-filepath| ./ecm_definitions |html-fp-end| will be used.

.. note::
   The default path, |html-filepath| ./ecm_definitions |html-fp-end|, is referenced throughout the documentation, but this path can be changed with the use of this argument.

``--ecm_files`` selects a subset of ECM definitions within the ECM directory. Values must contain exact matches to the ECM definition file names in ``--ecm_directory``, excluding the file extension. If omitted, all files within ``--ecm_directory`` will be prepared (subject to ``--ecm_files_regex``, if provided).

``--ecm_files_regex`` selects a subset of ECM definitions within the ECM directory using a list of regular expressions. Each value will be matched to file names in ``--ecm_directory``.

``--ecm_packages`` selects ECM packages; values must correspond with |html-filepath| package_ecms.json |html-fp-end| package names in the ECM directory. If no list or an empty list is provided, no packages will be used. Include an asterisk (``"*"``) in the list to prepare all packages present in |html-filepath| package_ecms.json\ |html-fp-end|. Contributing ECMs for specified packages will automatically be prepared regardless of their presence in ``--ecm_directory``, ``--ecm_files``, and/or ``--ecm_files_regex``.

.. _alt-regions-opt:

Alternate regions
*****************

``--alt_regions`` allows the user to set the regional breakout of baseline data and ECM results (see :ref:`ecm-baseline_climate-zone`). Valid options include one of "EMM" (default), "State", or "AIA".

.. note::
   Currently, three regional breakouts are supported: the U.S. Energy Information Administration (EIA) Electricity Market Module (EMM) regions, AIA climate regions, and the contiguous U.S. states. See the :ref:`ecm-baseline_climate-zone` section for additional details, and :ref:`data-disagg` for how EMM- and state-level baseline data are derived.

Site energy
***********

``--site_energy`` prepares ECM markets and impacts in terms of site energy use, rather than in terms of primary (or source) energy use as in the default ECM preparation.

Restricted adoption scenarios
******************************
``--adopt_scn_restrict`` limits ECM preparation and analysis to one of the two default adoption scenarios (see :ref:`overview-adoption`). Valid options include either "Max adoption potential" or "Technical potential".

Detailed results breakouts
**************************
``--detail_brkout`` reports regional, building type, and/or fuel type breakouts of results at higher resolution. Valid options include one or more of "regions", "buildings", "codes/bps", "fuel types", and "all". The "codes/bps" option sets the minimum building type/vintage breakouts needed to assess building codes and performance standards, and cannot be combined with "buildings" (combining them falls back to the default breakouts without a warning). The "all" option selects all three breakout categories ("regions", "buildings", and "fuel types"). If "regions" is included, ``--alt_regions`` must be set to "EMM" or "State". If "fuel types" is included, ``--split_fuel`` must also be enabled.

.. note::
   Default regional breakouts depend on the :ref:`region selection <ecm-baseline_climate-zone>` for the current run. An :ref:`AIA <cz-reg>` region selection does not have a more detailed breakout option. An :ref:`EMM <emm-reg>` region selection defaults to reporting breakouts for a higher-level aggregation of those 25 regions into 11 broader regions that are similar to the `2019 EPA AVERT regions`_ but separate the Great Basin from the Northwest region; the detailed breakout option resolves results by all 25 EMM regions. Finally, a :ref:`U.S. state <state-reg>` region selection defaults to reporting breakouts by the 9 `U.S. Census Divisions`_; the detailed breakout option resolves results by all contiguous U.S. states plus the District of Columbia.

   Default building type breakouts are resolved by residential vs. commercial and by vintage (new --- constructed at or after the start of the modeling time horizon --- vs. existing). Detailed building type breakouts further resolve the building types into 2 residential and 8 commercial types, while dropping the split by vintage (single family/mobile homes and multi family homes for residential; hospitals, large offices, small/medium offices, retail, hospitality, education, assembly/other, and warehouses for commercial).

High electric grid decarbonization
**********************************

``--grid_decarb_level`` selects versions of annual and hourly electricity emissions and price inputs that are consistent with a more aggressive decarbonization pathway for the electric grid than is assumed in the default `AEO Reference Case`_. When this argument is passed, the user must specify either "95by2050", "100by2035", "DECARB-mid", or "DECARB-high" to define the additional grid decarbonization scenario. "95by2050" represents a 95 percent reduction in grid emissions from 2005 levels by 2050 and "100by2035" represents 100 percent grid decarbonization by 2035. 'DECARB' options were produced as part of EERE's DECARB initiative; "DECARB-mid" represents 97 percent grid decarbonization by 2050, and "DECARB-high" represents 100 percent grid decarbonization by 2035. This argument is only applicable if ``--grid_assessment_timing`` is also provided.

``--grid_assessment_timing`` selects whether avoided emissions and costs from non-fuel switching measures should be assessed *before* or *after* accounting for additional grid decarbonization beyond the Reference Case, by specifying either "before" or "after" with this argument. Avoided emissions and costs for fuel switching measures will always be assessed *after* accounting for additional grid decarbonization beyond the Reference Case. This argument is only applicable if ``--grid_decarb_level`` is also provided.

.. note::
   Annual emissions intensities for the more aggressive grid decarbonization scenarios are drawn from the `NLR Cambium scenarios`_ and the `Scout DECARB scenarios`_ and are found in |html-filepath| ./scout/supporting_data/convert_data |html-fp-end| . Annual electricity price data (also found in |html-filepath| ./scout/supporting_data/convert_data |html-fp-end| ) and hourly electricity emissions and price data for the more aggressive grid decarbonization scenarios (found in |html-filepath| ./scout/supporting_data/tsv_data |html-fp-end| ) are drawn from different sources --- the `EIA Annual Energy Outlook Low Zero-carbon Technology Cost`_ for the annual electricity price data, and the `NLR Cambium Low Renewable Energy Cost Scenario`_ for the hourly data.

.. note::
   Currently the ``--grid_decarb_level`` option is not supported for AIA climate regions; if AIA regions are selected alongside ``--grid_decarb_level``, the code will automatically switch the run to EMM regions while warning the user.

Fuel price sensitivity
**********************

``--price_sensitivity`` selects supply-side fuel price scenarios with relatively high electricity prices and low natural gas prices ("highelec_lowfossil"), or relatively low electricity prices and high natural gas prices ("lowelec_highfossil"). This option is ignored if ``--grid_decarb_level`` is also specified.

Exogenous heat pump switching rates
***********************************
``--exog_hp_rate_scenario`` imposes externally determined rates of technology and/or fuel switching from fossil- or resistance-based equipment to heat pump/electric technologies, with the default rates available in |html-filepath| ./scout/supporting_data/convert_data/hp_convert_rates.json\ |html-fp-end|. Valid options include legacy Guidehouse scenarios developed as benchmarks for the U.S. Department of Energy's E3HP Initiative ("gh-conservative", "gh-optimistic", "gh-aggressive", "gh-most aggressive") or scenarios produced by endogenously running measure competition and extracting conversion rates from results, such as the "Breakthrough" scenario from the `Buildings Sector Scenarios`_ paper ("bss-brk").

.. note::
   In the absence of the ``--exog_hp_rate_scenario`` option, rates of switching to heat pump measures are determined based on a tradeoff of the capital and operating costs of the candidate heat pump measures against those of competing measures in the analysis, as described in :ref:`ECM-competition`.

.. note::
   Currently the ``--exog_hp_rate_scenario`` option is not supported for AIA climate regions; if AIA climate regions are selected alongside the ``--exog_hp_rate_scenario`` option, the code will automatically switch the run to EMM regions while warning the user.

``--switch_all_retrofit_hp`` (only relevant to Guidehouse ``gh-*`` scenarios) selects whether early retrofit decisions should all be assumed to convert to the candidate heat pump/electric technology (when enabled) or be subject to the same exogenous conversion rates as regular replacements and new construction. Note that while the exogenous rates were developed to describe rates of switching of heating and water heating technologies to heat pumps, rates of natural gas heating conversions are also applied to the cooking end use. This argument is only applicable if both ``--exog_hp_rate_scenario`` and ``--retrofit_type`` are specified.


Assessment of fugitive emissions
********************************

``--fugitive_emissions`` enables assessment of |CO2|-equivalent emissions from two fugitive sources: 1) increased emissions from leakage of equipment refrigerants (e.g., for HVAC and refrigeration equipment), and 2) avoided emissions from reducing natural gas consumption and its fugitive emissions from leakage throughout the natural gas supply chain. Supplementary data and reference information for both of these sources are available in |html-filepath| ./scout/supporting_data/convert_data/fugitive_emissions_convert.json\ |html-fp-end|. When this option is selected, the user must provide at least one of "methane-low", "methane-mid", "methane-high", "low-gwp refrigerant", "typical refrigerant", and "typical refrigerant no phaseout". Valid options include one option, or a combination of one of the three "methane\*" and one of the three "\*refrigerant\*" options. When including more than one, Scout will assess fugitive emissions for the sources together. For fugitive emissions from methane leakage, the user must specify whether lower bound methane leakage rates ("methane-low"), mid-range methane leakage rates ("methane-mid"), or upper bound methane leakage rates ("methane-high") are desired. For fugitive emissions from equipment refrigerant leakage, the user will specify whether to assume that measures use market-available refrigerants and that those refrigerants phase out according to U.S. EPA's phase-out rules under the `Significant New Alternatives Policy (SNAP)`_ ("typical refrigerant"), that measures use market-available refrigerants with no phase-out requirements ("typical refrigerant no phaseout"), or to assume that measures use low-GWP refrigerants ("low-gwp refrigerant").

.. note::
   Currently the ``--fugitive_emissions`` option is not supported for AIA climate regions; if AIA climate regions are selected alongside the ``--fugitive_emissions`` option, the code will automatically switch the run to EMM regions while warning the user.

Persistent relative performance
*******************************

``--rp_persist`` calculates the market entry energy performance and installed cost of each ECM being prepared relative to its comparable baseline technology, and maintains this relative energy performance and cost across the full modeling time horizon. For example, if ECMs are 10% more efficient and 10% higher cost than comparable baseline technologies at market entry, they will still be 10% more efficient and higher cost than comparable baseline technologies by the end of the modeling time horizon.

Fuel splits
***********

``--split_fuel`` prepares fuel type breakouts for measure results that are reported to the file |html-filepath| ./generated/ecm_prep.json |html-fp-end| under the ``mseg_out_break`` dict key and carried through to the measure results file |html-filepath| ./results/ecm_results.json |html-fp-end| that is generated by |html-filepath| run.py\ |html-fp-end|. Fuel type breakouts will be reported under ``Electric`` and ``Non-Electric`` dict keys; the splits are nested under higher-level breakouts of the results by region, building type/vintage, and end use. Fuel splits are only reported out for the heating, water heating, and cooking end uses.

Add Reference Case measures
***************************

``--add_typ_eff`` automatically prepares `AEO Reference Case`_ copies of any measures that the user has flagged as requiring a competing reference case analogue (via the :ref:`json-ref-analogue` attribute). The Reference Case measures feature no incremental cost, performance, or lifetime differences from the baseline technologies they apply to (determined via the measures' :ref:`json-technology` attribute). They are otherwise identical to the original measure in their baseline market characteristics. Data for these measures are prepared and reported just like any other measure, such that they will factor into any measure competition simulated down the line in the |html-filepath| run.py |html-fp-end| routine.

.. note::
   All Reference Case analogue measures will include the string "(Ref. Analogue)" in their reported name, so that these measures are readily flagged in data post-processing.


Raise technology performance floor
**********************************

``--floor_start [year]`` sets a year by which any measures at the ENERGY STAR, IECC, and/or 90.1 performance levels in the analysis (as identified by those measures' :ref:`json-name` attribute) represent the minimum performance level for market-available technologies. Beginning in that year, any Reference Case technologies in the analysis (specified via the ``--add_typ_eff`` option above) will exit the market and will no longer factor into measure competition. If a user has not represented any Reference Case technologies in the measure set (e.g., they have not specified the ``--add_typ_eff`` option), the year specified alongside ``--floor_start`` will override the :ref:`json-market_entry_year` attribute for all measures in the analysis and no measure will enter the market before that year.

.. note::
   The lowest-performing measures in a Scout analysis act as a performance "floor" for the building technology options that are market-available in a given year and thus operate akin to a minimum energy performance code or standard. The ``--floor_start`` option may be useful in exploring the effects of implementing a global minimum performance level that is consistent with current ENERGY STAR/IECC/90.1 specifications by different years in the modeling time horizon.


Specify early retrofit rates
****************************

``--retrofit_type`` assumes that a certain portion of technologies are replaced before the end of their useful life each year at a component-specific rate, on top of the portion that is regularly replaced at end-of-life. When this option is passed, the user must specify one of "constant" or "increasing", which defines whether the early retrofit rates should remain constant over time or escalated to achieve a certain multiplier by a certain year (e.g., 4X the starting rates by 2035), respectively. If applying a multiplier ("increasing"), then ``--retrofit_multiplier`` and ``--retrofit_mult_year`` must also be specified. Component-specific rate assumptions are reported in :numref:`retro-tab`.

``--retrofit_multiplier`` designates the factor by which early retrofit rates are multiplied. Only applicable if ``--retrofit_type`` is set to "increasing".

``--retrofit_mult_year`` designates the year by which the retrofit multiplier is achieved. Only applicable if ``--retrofit_type`` is set to "increasing".

.. _retro-tab:
.. table:: Assumed values and sources for component-specific early retrofit rates. [#]_

   +---------------+----------------+---------------------------+----------------+
   | Building Type | Data Source    | Component Retrofitted |br|| Annual Rate (%)|
   |               |                | (Year Range)              |                |
   +===============+================+===========================+================+
   | Commercial    | `CBECS 2012`_  | Lighting (2000-2008)      | 1.5            |
   +               +                +---------------------------+----------------+
   |               |                | HVAC (1990-2008)          | 0.9            |
   +               +                +---------------------------+----------------+
   |               |                | Roof (1990-2008)          | 0.6            |
   +               +                +---------------------------+----------------+
   |               |                | Windows (1990-2008)       | 0.3            |
   +               +                +---------------------------+----------------+
   |               |                | Insulation (1990-2008)    | 0.3            |
   +               +----------------+---------------------------+----------------+
   |               | Use com. HVAC  | Water Heating             | 0.9            |
   +               +----------------+---------------------------+----------------+
   |               | N/A            | All Other                 | 0              |
   +---------------+----------------+---------------------------+----------------+
   | Residential   | `AHS 2019`_    | HVAC (1990-2008)          | 0.5            |
   +               +                +---------------------------+----------------+
   |               |                | Roof (1990-2008)          | 0.27           |
   +               +                +---------------------------+----------------+
   |               |                | Windows (1990-2008)       | 0.23           |
   +               +                +---------------------------+----------------+
   |               |                | Insulation (1990-2008)    | 0.06           |
   +               +----------------+---------------------------+----------------+
   |               | Use res. HVAC  | Water Heating             | 0.5            |
   +               +----------------+---------------------------+----------------+
   |               | Use com. lgt.  | Lighting                  | 1.5            |
   +               +----------------+---------------------------+----------------+
   |               | N/A            | All Other                 | 0              |
   +---------------+----------------+---------------------------+----------------+

Isolate W/E impacts in ECM packages
***********************************

``--pkg_env_sep`` automatically generates and reports data for windows and envelope (W/E)-only versions of any :ref:`ECM packages <package-ecms>` in the analysis that couple HVAC equipment improvements with W/E upgrades (HVAC + W/E). Data for these W/E-only counterfactual packages are reported to a separate |html-filepath| ecm_prep |html-fp-end| file, |html-filepath| ./generated/ecm_prep_env_cf.json |html-fp-end|.

.. note::
   All counterfactual packages in |html-filepath| ecm_prep_env_cf.json |html-fp-end| will share the names of the original packages that they are derived from, but with the string "(CF)" appended.

.. tip::
   W/E-only counterfactual package data in |html-filepath| ecm_prep_env_cf.json |html-fp-end| may be compared with data for the parallel HVAC + W/E package in |html-filepath| ecm_prep.json |html-fp-end| to isolate the impacts of the W/E portion of the package on overall package results.

Reflect W/E costs in ECM packages
*********************************
``--pkg_env_costs`` reflects the installed cost of W/E technologies that are included in HVAC + W/E :ref:`ECM packages <package-ecms>` in the overall installed costs for the package, and controls whether HVAC-only versions of those packages are also included in measure competition. The user must specify either "include HVAC" (prepare HVAC-only versions of all HVAC/envelope packages for measure competition) or "exclude HVAC" (exclude HVAC-only versions from measure competition).

.. note::
   By default, W/E costs are excluded from the overall costs of an HVAC + W/E package to harmonize the handling of costs in such packages with the approach of Scout's technology choice models, which are drawn from EIA National Energy Modeling System (NEMS) data on HVAC equipment costs and sales only.

Linked end-use cost handling
****************************
``--no_lnkd_stk_costs`` controls whether measures that span heating or cooling and other end uses count stock capital costs for only the anchor end use (default anchor is heating) rather than all spanned end uses when representing competition with other measures. Valid options include "in_adopt_and_report" (apply to both adoption competition and reported results) or "in_adopt_only" (apply to adoption competition only).

``--no_lnkd_op_costs`` counts operating costs for only the anchor end use (rather than all spanned end uses) when representing competition with other measures for measures that span heating or cooling and other end uses. (Note that by convention, linked operating costs are always included in reported results to avoid confusion vs. historical aggregations of operating costs.)

Electrical infrastructure upgrade costs
***************************************
``--elec_upgrade_costs`` determines how to assign electrical infrastructure upgrade costs (e.g., panel or service upgrades) for existing residential buildings under measures that switch to electricity or switch technology. Valid options include "shares" (default, assign costs using state-level panel-upgrade shares when ``--alt_regions State`` is set; for EMM or AIA regions, no shares are loaded and full panel costs apply as with "all"), "all" (assign full upgrade costs to all qualifying existing residential homes, assuming none can avoid or reduce a triggered panel upgrade), or "ignore" (do not assign upgrade costs).

Sub-federal policies
********************
The following options enable state and local policy drivers in ECM preparation (configured under the ``sub_fed_policy`` key in YAML files). These policy drivers only take effect when ``--alt_regions State`` is set; for EMM (the default) and AIA regions, the policy data are not loaded and these options have no effect:

``--low_volume_rate`` reduces volumetric electric rates, potentially with a concurrent increase in fixed charges. Valid options include "reference" (currently enacted rates of this type), "optimistic", or "aggressive". Omitting this option (or setting it to ``null``) removes this driver.

``--state_appl_regs`` applies state or local emissions-related regulations that remove certain appliance choices from the market. Valid options include "reference", "optimistic", or "aggressive". Omitting this option (or setting it to ``null``) removes this driver.

``--bps`` applies state or local Building Performance Standards (BPS) to existing buildings, including energy use index targets and/or on-site emissions reduction requirements. Valid options include "reference", "optimistic", or "aggressive". Omitting this option (or setting it to ``null``) removes this driver.

``--bps_comply_res`` sets the residential compliance fraction (default ``1``) to assume for BPS scenario implementation.

``--bps_comply_com`` sets the commercial compliance fraction (default ``1``) to assume for BPS scenario implementation.

``--codes`` applies state or local new building codes with additional energy index improvements over model codes and/or on-site emissions reduction requirements or incentives. Valid options include "reference", "optimistic", or "aggressive". Omitting this option (or setting it to ``null``) removes this driver.

``--code_comply_res`` sets the residential compliance fraction (default ``1``) to assume for new building code scenario implementation.

``--code_comply_com`` sets the commercial compliance fraction (default ``1``) to assume for new building code scenario implementation.

.. note::
   Enabling ``--bps`` or ``--codes`` requires detailed regional and building breakouts (``"regions"`` plus either ``"buildings"`` or ``"codes/bps"`` in ``--detail_brkout``) and fuel splits (``--split_fuel``). If these are not set, Scout will automatically enable them while warning the user.

Federal and state incentives
****************************
``--incentive_levels`` sets the level of federal and state incentives (e.g., tax credits, rebates) for measure adoption. Valid options include "aeo" (default, reverts to incentive levels in the AEO Reference Case forecast), "reference", "optimistic", "aggressive", or "aggressive state". Note that non-"aeo" incentive scenarios only take effect with ``--alt_regions State``; for EMM and AIA regions, sub-federal/scenario incentive data are not loaded and this option has no effect.

``--incentive_restrictions`` applies restrictions to the evaluation of incentives. Valid options include "all" (removes all incentives, including those in the reference case), "no ira", "no electric", "no fossil", "no federal", "no sub-federal", "no federal electric", "no federal fossil", "no sub-federal electric", or "no sub-fed fossil". Omitting this option (or setting it to ``null``) imposes no additional restrictions.

High data center load growth baseline
*************************************
``--high_data_ctr`` selects the EIA AEO High Electricity Demand side case forecast as the baseline instead of the Reference Case, reflecting higher commercial data center load growth.

Alternative emissions intensities
*********************************
``--alt_ref_carb`` sets an alternate reference grid scenario for baseline electricity emissions intensities (rather than AEO). Valid options include "MidCase" (the `Standard Scenarios Mid Case`_) or "DECARB-bau" (the ReEDS DECARB business-as-usual scenario).

.. _tsv-metrics-opt:

Time sensitive valuation metrics
********************************

The following time sensitive valuation metrics are used to assess and report out ECM impacts on electric load during pre-defined sub-annual time slices, rather than impacts on annual energy use as in the default ECM preparation. Time slice settings are based on 2006 as the `reference year`_ for the purpose of defining the days of the week and number of days in the year. 

See :ref:`data-peak-periods` for how peak days and peak and low demand hours are defined.

``--tsv_type`` selects the reported metric to represent either change in energy use across multiple hours (e.g., kWh, GWh, TWh) or change in power per hour (e.g., kW, GW, TW). Valid options include "energy" or "power".

``--tsv_daily_hr_restrict`` specifies the daily hour range to restrict tsv metrics to. The time slice can include all 24 hours of a day or be set to specific a daily period of peak demand on the electric grid (e.g., 4--8 PM) or low demand on the electric grid (e.g., 12--4 AM). Valid options include "all", "peak", or "low".

``--tsv_sys_shape_case`` specifies the basis for determining hour range. Periods of peak and low demand are determined using system-level load profiles for a representative set of `EMM regions`_. These profiles and associated periods may be based on *total* system demand, or total system demand *net* renewable energy generation. Furthermore, the system profiles may be based on either the `AEO Reference Case`_ or the `AEO Low Oil and Gas Supply`_ (e.g., higher renewable penetration) side case assumptions. Valid options include "total reference", "total high renewables", "net renewable reference", or "net renewable high renewables". This argument is only applicable if ``--tsv_daily_hr_restrict`` is set to "peak" or "low". [#]_

``--tsv_season`` limits the analysis to one of three seasons: summer (Jun--Sep), winter (Dec--Mar), or intermediate (Oct--Nov, Apr--May). Valid options include "summer", "winter", or "intermediate".

``--tsv_energy_agg`` defines how metrics are aggregated when ``--tsv_type``  is set to "energy". This argument will specify a sum or average across the hours specified in ``--tsv_daily_hr_restrict``. Valid options include "sum" or "average".

``--tsv_power_agg`` defines how metrics are aggregated when ``--tsv_type``  is set to "power". This argument will specify a maximum or average across the hours specified in ``--tsv_daily_hr_restrict``. Valid options include "peak" or "average".

``--tsv_average_days`` defines the day type to average over. Valid options include "all", "weekdays", or "weekends". This argument is only applicable if ``--tsv_type`` is "energy" or ``--tsv_power_agg`` is "average".

.. _EMM regions: https://www.eia.gov/outlooks/aeo/pdf/f2.pdf

.. note::
   When TSV metric options (``--tsv_type`` and ``--tsv_daily_hr_restrict``) are used, all data prepared for the ECM and written out to |html-filepath| ./generated/ecm_competition_data |html-fp-end| and |html-filepath| ./generated/ecm_prep.json |html-fp-end| will reflect the specific time slice of interest, rather than the default annual outcomes.

.. note::
   TSV metric evaluation is supported for EMM and State regional breakouts; if AIA regions are selected when running |html-filepath| ecm_prep.py |html-fp-end| with TSV options, the code will automatically switch to EMM regions while warning the user.

.. _sect-shapes-opt:

Sector-level hourly energy loads
********************************

``--sect_shapes`` modifies the results output to |html-filepath| ./generated/ecm_prep.json |html-fp-end| to include, for each ECM, the hourly energy use (in MMBtu) attributable to the portion of the building stock the ECM applies to in a given adoption scenario, EMM region, and projection year, both with and without the measure applied. These hourly energy loads are reported for all 8760 hours of a year that corresponds to a `reference year`_.

.. note::
   Sector-level 8760 load data for an ECM are written to the "sector_shapes" key within the given ECM's dictionary of summary data in |html-filepath| ./generated/ecm_prep.json |html-fp-end|. The 8760 load data are nested in another dictionary under the "sector_shapes" key according to the following key hierarchy: adoption scenario ("Technical potential" or "Max adoption potential") -> EMM region (see :ref:`emm-reg` for names) -> summary projection year ("2020", "2030", "2040" or "2050") -> efficiency scenario ("baseline" or "efficient"). The terminal values at the end of each key chain will be a list with 8760 values.

Public health benefits
**********************

``--health_costs`` adds low and high estimates of the public health cost benefits of avoided fossil electricity generation from the deployment of each ECM being prepared. The low and high public health cost benefits estimates are drawn from the "Uniform EE - low estimate, 7% discount" and "Uniform EE - high estimate, 3% discount" cases in the `U.S. Environmental Protection Agency (EPA) report`_ "Public Health Benefits per kWh of Energy Efficiency and Renewable Energy in the United States: a Technical Report". [#]_ [#]_

.. note::
   Public health cost adders are broken out by EMM region; when using the ``--health_costs`` option, EMM should be selected as regional breakout when running |html-filepath| ecm_prep.py\ |html-fp-end|. If regions are not set to EMM in this case, the code will do so automatically while warning the user.

.. note::
   When ECMs are prepared with the public health cost adder, three versions of the ECM will be produced: 1) the ECM prepared according to defaults, *without* health cost adders, 2) a version of the the ECM with a low public health cost adder ``<ECM Name> - PHC-EE (low)``, and 3) a version of the ECM with a high public health cost adder ``<ECM Name - PHC-EE (high)``. Since the EPA `report`_ estimates public health benefits based on the current fossil fuel generation mix, **users are advised against retaining any results for ECMs prepared with public health cost adders beyond the year 2025**.

   Public health cost adders only apply to the ``electricity`` :ref:`json-fuel_type`. If ECMs that do not apply to the ``electricity`` :ref:`json-fuel_type` or switch to ``electricity`` (via :ref:`json-fuel_switch_to`) are present alongside the ``--health_costs`` option, only the default version of such ECMs will be prepared and the user will be warned accordingly.

Suppress secondary lighting calculations
****************************************
``--no_scnd_lgt`` suppresses the calculation of the secondary impacts from lighting measures on heating and cooling in commercial buildings, as described in the :ref:`base_mkt` section.

Captured energy
***************

``--captured_energy`` prepares ECM markets and impacts with site-source energy conversion factors calculated using the `captured energy method`_, rather than with the fossil fuel equivalence method as in the default ECM preparation.

Suppress output of ECM-captured energy use
******************************************

``--no_eff_capt`` suppresses the inclusion in the results of the portion of the efficient energy use associated with each ECM that is specifically captured by the ECM (versus remaining with the baseline technology).

Update fields across all ECMs
*****************************

``--ecm_field_updates`` updates fields of all ECMs selected for preparation or included in packages to be prepared. ECM fields are updated using key-value pairs (passed as a JSON object string on the command line, or as a YAML mapping in a configuration file). Any number of ECM fields can be updated with additional keys; keys should correspond to ECM definition fields.

Stock and capital investment reporting
**************************************

The following options (grouped under ``report_stk`` in YAML configuration files) enable reporting of baseline and measure stock counts and capital costs in |html-filepath| ./results/ecm_results.json\ |html-fp-end|:

``--num_units`` reports the number of baseline and measure stock units, including summaries across segments and full breakouts.

``--cap_invest`` reports baseline and measure unit capital costs, including summaries across segments and full breakouts.

Verbose mode
************

``--verbose`` prints all warning messages triggered during ECM preparation to the console.

.. _captured energy method: https://www.energy.gov/sites/prod/files/2016/10/f33/Source%20Energy%20Report%20-%20Final%20-%2010.21.16.pdf
.. _U.S. Environmental Protection Agency (EPA) report: https://www.epa.gov/sites/production/files/2019-07/documents/bpk-report-final-508.pdf
.. _report: https://www.epa.gov/sites/production/files/2019-07/documents/bpk-report-final-508.pdf

.. _tuts-ecm-list-setup:

Tutorial 4: Modifying the active ECMs list
------------------------------------------

Prior to running an analysis, the list of ECMs that will be included in that analysis can be revised to suit your interests. For example, if your primary interest is in ECMs that are applicable to commercial buildings, you could choose to include only those ECMs in your analysis.

The "active" (i.e., included in the analysis) and "inactive" (i.e., excluded from the analysis) ECMs are specified in the |html-filepath| run_setup.json |html-fp-end| file. There are two ways to modify the lists of ECMs: by :ref:`manually editing them <ecm-list-setup-manual>` or :ref:`using the automatic configuration module <ecm-list-setup-automatic>`.

If you would like to run your analysis with all of the ECMs and have not previously edited the lists of active and inactive ECMs, you can skip these steps and go straight to :ref:`Tutorial 5 <tuts-analysis>`, as all ECMs are included by default.

.. tip::
   As new ECMs are added and pre-processed (by running |html-filepath| ecm_prep.py\ |html-fp-end|), their names are added to the "active" list. Any ECMs that were edited after being moved to the inactive list will be automatically moved back to the active list by |html-filepath| ecm_prep.py\ |html-fp-end|.

.. note::
   When an ECM package is included in the analysis (see :ref:`package-ecms`), only the package ECM's name will be added to the "active" list; by default, the names of ECMs that contribute to the package will be added to the "inactive" list to prevent the competition of these contributing ECMs with the package ECM.


.. _ecm-list-setup-automatic:

Automatic configuration
~~~~~~~~~~~~~~~~~~~~~~~

The automatic configuration module |html-filepath| run_setup.py |html-fp-end| can perform a limited set of adjustments to the active and inactive ECM lists in |html-filepath| run_setup.json\ |html-fp-end|.

1. Move ECMs from the active to the inactive list, and vice versa, based on searching the ECM names for matches with user-provided keywords
2. Move ECMs from the active to the inactive list if they do not apply to the climate zone(s), building type, and/or structure type of interest

For each of the changes supported by the module, messages will be printed to the command window that will explain what information should be input by the user. When entering multiple values, all entries should be separated by commas. Any question can be skipped to ignore the filtering option by pressing the "enter" or "return" key.

For the first set of changes, moving ECMs by searching their names for matches with user-provided keywords, the user will be prompted to enter their desired keywords for each move separately, first for moving ECMs from the active to the inactive list, and then for the opposite move. Keyword matching is not case-sensitive and multiple keywords should be separated by commas. Potential inputs from the user might be, for example: ::

   ENERGY STAR, prospective, 20%

or ::

   iecc

The user may invert the search for any keyword by adding a "!" character before the search term, for example: ::

   iecc, !ENERGY STAR

In this case, all ECM names that include "iecc" or do *not* include "ENERGY STAR" will be matched.

To restore all ECMs to the active list from the inactive list, when prompted for the inactive to active move, enter: ::

   \s

If the user provides keywords for both moves (active to inactive and vice versa) and there are any ECMs that would be picked up by one or more keywords for the moves in each direction, the result would be an ECM being moved from active to inactive and then immediately back to active (or vice versa). For example, if the keyword "prospective" was provided for the move from active to inactive and "heat pump" for the move from inactive to active, an ECM with the name "Integrated Heat Pump (Prospective)" in either list would be matched by both keywords. To resolve these conflicts, the user would be prompted to decide whether each of these ECMs should end up in the active or inactive lists.

Following these changes, the user will be asked whether additional ECMs should be moved to the inactive list if they are not applicable to the user's climate zone(s), building type, and/or structure type of interest. For example, a user will be prompted to select the building type (limited to only all residential or all commercial buildings) by number. ::

   1 - Residential
   2 - Commercial

If the user is only interested in residential buildings, they would input ::

   1

Before running the ECM active and inactive configuration module, it might be helpful to open |html-filepath| run_setup.json |html-fp-end| and review the existing list of active and inactive ECMs.

To run the module, open a Terminal window (Mac) or command prompt (Windows) if one is not already open. If you're working in a new command window, navigate to the Scout project directory (shown with the example location |html-filepath| ./Documents/projects/scout-run_scheme\ |html-fp-end|). If your command window is already set to that folder/directory, the first line of the commands are not needed. Run the module by starting Python with the module file name |html-filepath| run_setup.py\ |html-fp-end|.

**Windows** ::

   cd Documents\projects\scout-run_scheme
   python run_setup.py

**Mac** ::

   cd Documents/projects/scout-run_scheme
   python3 run_setup.py

If desired, the :ref:`manual editing <ecm-list-setup-manual>` instructions can be used to perform any further fine tuning of the active and inactive ECM lists.


.. _ecm-list-setup-manual:

Manual configuration
~~~~~~~~~~~~~~~~~~~~

The |html-filepath| run_setup.json |html-fp-end| file specifies whether each ECM will be included in or excluded from an analysis. Like the ECM definition JSON files, this file can be opened in your text editor of choice and modified to change which ECMs are active and inactive.

All of the ECM names should appear in this file under *exactly* one of two keys, "active" or "inactive." Each of these keys should be followed by a list (enclosed by square brackets) with the desired ECM names. If all ECMs are in the active list, the "inactive" value should be an empty list.

To exclude one or more ECMs from the analysis, copy and paste their names from the "active" to the "inactive" list, and reverse the process to restore ECMs that have been excluded. Each ECM name in the list should be separated from the next by a comma.

.. tip::

   When manually editing the |html-filepath| run_setup.json |html-fp-end| file, be especially careful that there are commas separating each of the ECMs in the "active" and "inactive" lists, and that there is no comma after the last ECM in either list.


.. _tuts-analysis:

Tutorial 5: Running an analysis
-------------------------------

Once the ECMs have been pre-processed following the steps in :ref:`Tutorial 3 <tuts-3>`, the uncompeted and competed financial metrics and energy, |CO2|, and cost savings can be calculated for each ECM. Competition determines the portion of the applicable baseline market affected by ECMs that have identical or partially overlapping applicable baseline markets. The calculations and ECM competition are performed by |html-filepath| run.py |html-fp-end| following the outline in :ref:`Step 3 <analysis-step-3>` of the analysis approach section.

.. note::
   ECMs prepared via |html-filepath| ecm_prep.py\ |html-fp-end| with :ref:`additional options <tuts-3-cmd-opts>` may only be simulated in  |html-filepath| run.py |html-fp-end| alongside other ECMs that were prepared with the same options and option settings. If discrepancies are found in ECM preparation settings across ECMs in the active list, |html-filepath| run.py |html-fp-end| execution will be halted and the user will see an error message.

To run the uncompeted and competed ECM calculations, open a Terminal window (Mac) or command prompt (Windows) if one is not already open. If you're working in a new command window, navigate to the Scout project directory (shown with the example location |html-filepath| ./Documents/projects/scout-run_scheme\ |html-fp-end|). If your command window is already set to that folder/directory, the first line of the commands are not needed. Finally, run |html-filepath| run.py |html-fp-end| as a Python script.

**Windows** ::

   cd Documents\projects\scout-run_scheme
   python run.py

**Mac** ::

   cd Documents/projects/scout-run_scheme
   python3 run.py

While executing, |html-filepath| run.py |html-fp-end| will print updates to the command window indicating the current activity -- loading data, performing calculations for a particular adoption scenario with or without competition, executing ECM competition, writing results to an output file, and plotting results. This text is principally to assure users that the analysis is proceeding apace. Upon completion, the total runtime will be printed to the command window, followed by an open prompt awaiting another command. The complete competed and uncompeted ECM data are stored in the |html-filepath| ecm_results.json |html-fp-end| file located in the |html-filepath| ./results |html-fp-end| folder.

.. note::
   On-site electricity generation (from solar PV, fuel cells, and small wind turbines) is now separately reported in |html-filepath| ecm_results.json |html-fp-end| under the ``On-site Generation`` key. These data encompass on-site electricity generation energy, emissions, and cost projections to 2050 based on the EIA Annual Energy Outlook Reference Case. The reported on-site generation data are limited to the regions and building types covered by the active ECM set in the analysis, and results are reported both overall (under the ``Overall`` key) and broken out by region and building type (under the ``By Category`` key).

.. tip::
   The on-site generation results are reported as negative values to facilitate their subtraction from the baseline- and efficient-case measure energy, emissions, and cost results reported in the rest of the |html-filepath| ecm_results.json |html-fp-end| file. To correctly offset these data from the measure results: 1) add the total ``On-site Generation`` value for a given year to the total baseline-case energy, emissions, or cost value across all measures for the same year to get an adjusted baseline-case value; 2) find the ratio of the adjusted to unadjusted baseline-case values, and; 3) apply the ratio from #2 to the total efficient-case energy, emissions, or cost value across all measures for the same year to get an adjusted efficient-case value.

Uncompeted and competed ECM results are automatically converted into graphical form by |html-filepath| run.py |html-fp-end| (calling |html-filepath| plots.py |html-fp-end|). Output plots are organized in folders by :ref:`adoption scenario <overview-adoption>` and :ref:`plotted metric of interest <overview-results>` (i.e., |html-filepath| ./results/plots/(adoption scenario)/(metric of interest)\ |html-fp-end|). Raw data for each adoption scenario's plots are stored in the XLSX files beginning with "Summary_Data."

.. note::
   On-site generation results are currently not reflected in the graphical results summaries and XLSX write-out.

.. _tuts-5-cmd-opts:

Additional run options
~~~~~~~~~~~~~~~~~~~~~~

Users may include additional options alongside the |html-filepath| run.py |html-fp-end| command that modify default analysis run settings.

**Windows** ::

   python scout\run.py <additional option 1> <additional option 2> ... <additional option N>

**Mac** ::

   python3 scout/run.py <additional option 1> <additional option 2> ... <additional option N>

The additional run options are described further here.

Configuration file
******************
``--yaml`` (or ``-y``) specifies the filepath to a yaml configuration file, as described in :ref:`Tutorial 2 <tuts-2>`. Additional arguments passed via the command line will take precedence over those defined in the yaml file.

Results directory
*****************
``--results_directory`` specifies the directory in which to output results, which includes both raw results and figures. The path can be absolute or relative to the configuration file or current working directory. If no directory is provided, results will be written to the |html-filepath| ./results |html-fp-end| folder by default.

Market penetration fractions
****************************

``--mkt_fracs`` reports annual market penetration percentages (relative to the total baseline stock an ECM could possibly replace). ECM market penetration data are reported by year in |html-filepath| ./results/ecm_results.json\ |html-fp-end| under the ``Stock Penetration (%)`` key.

Custom reporting years
**********************

``--report_custom_yrs`` accepts a custom list of integer years to use for reporting results. When omitted or left blank, all years in the modeling time horizon are reported. Note that using this option skips plot generation.

Trimmed results variables
*************************

``--trim_vars`` limits the results reported in |html-filepath| ./results/ecm_results.json |html-fp-end| to a reduced set of essential variables. Note that using this option skips plot generation.

Competition adjustment fractions
********************************

``--report_cfs`` writes competition adjustment fractions (``competed / uncompeted`` ratios) to |html-filepath| ./results/comp_fracs.json |html-fp-end| (within the configured ``--results_directory``). For energy, |CO2| emissions, and energy cost, fractions are reported by ECM, metric, result case (``baseline``, ``efficient``, ``savings``), region, and year—following the run's regional resolution (``--alt_regions`` and whether ``"regions"`` or ``"all"`` is included in ``--detail_brkout``), while summing across building types, end uses, and fuel types. For measure stock, fractions are reported at the national total level by ECM and year. Note that |html-filepath| comp_fracs.json |html-fp-end| is not separated by adoption scenario: when both adoption scenarios are run (the default), the second scenario's fractions overwrite the first's. Use ``--adopt_scn_restrict`` in ``ecm_prep.py`` to restrict the run to a single adoption scenario when exporting competition fractions.

Suppress measure competition
****************************

``--no_comp`` suppresses competition among overlapping ECMs during the analysis run.

High-resolution measure competition
***********************************

``--high_res_comp`` resolves competition cost data to each market microsegment, rather than averaging cost data across all applicable markets.

Electric conversion fractions
*****************************

``--write_elec_conv_fracs`` writes out rates of fuel or technology switching to electric equipment by adding a scenario entry to |html-filepath| ./scout/supporting_data/convert_data/hp_convert_rates.json |html-fp-end| (the tracked file read by ``--exog_hp_rate_scenario``; it does not write to ``results/``). The new scenario is named ``bss-<yaml name>`` based on the YAML configuration file passed to ``ecm_prep.py`` (requiring ``ecm_prep.py`` to have been run with ``--yaml``) and overwrites any existing scenario with the same name. Rates are derived from Max adoption potential results only, and nothing is written if ``--exog_hp_rate_scenario`` was set during preparation. To use the newly written scenario with ``--exog_hp_rate_scenario``, its name must first be added to |html-filepath| ./scout/supporting_data/config_schema.yml\ |html-fp-end|.

Lowest first-cost technology choice
***********************************

``--first_cost_choice`` assumes consumers always select the technology with the lowest first cost from among competing options. First cost is the unit upfront cost in residential cases and in commercial cases when ``--high_res_comp`` is enabled; for commercial cases without ``--high_res_comp``, it is approximated by the stock cost under the highest hurdle rate (rate 1), which effectively resolves to the unit upfront cost but may differ somewhat from that cost.

Verbose mode
************

``--verbose`` prints all warning messages triggered during an analysis run to the console.

.. _tuts-results:

Tutorial 6: Viewing and understanding outputs
---------------------------------------------

Interpreting results figures
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The plot generation script |html-filepath| plots.py |html-fp-end| runs automatically at the end of |html-filepath| run.py |html-fp-end| and writes its figures to the |html-filepath| ./results/plots |html-fp-end| folder. The figures are generated for each :ref:`adoption scenario <overview-adoption>` and for each of three "metrics of interest": energy use, |CO2| emissions, and energy operating cost. The folder hierarchy reflects these six cases: |html-filepath| ./results/plots/(adoption scenario)/(metric of interest)\ |html-fp-end|, where the adoption scenario folder is |html-filepath| max_adopt_potential |html-fp-end| or |html-filepath| tech_potential |html-fp-end| and the metric of interest folder is |html-filepath| energy |html-fp-end|, |html-filepath| co2 |html-fp-end|, or |html-filepath| cost |html-fp-end|. Each metric of interest folder contains three PDF files, one for each set of figures.

.. Note that the extremely inelegant link substitution here is to get around the problem that reStructuredText does not support nested inline markup, thus preventing the use of the |CO2| substitution within a standard :ref:`text <pointer>` internal hyperlink; see the emphasized hyperlink example here: http://docutils.sourceforge.net/FAQ.html#is-nested-inline-markup-possible; see also http://stackoverflow.com/questions/4743845/format-text-in-a-link-in-restructuredtext

1. :ref:`ECM-specific figures: <results-by-ecm>` Both uncompeted and competed results for a metric of interest presented separately for each ECM.
2. :ref:`Baseline market-aggregated figures: <results-aggregated>` A metric of interest aggregated by region, building class, and end use.
3. :ref:`Cost-effectiveness figures: <results-cost-effectiveness>` Internal rate of return, simple payback, cost of conserved energy, and cost of conserved carbon plotted against a metric of interest.

In all file names, the adoption scenario is coded as "MAP" for maximum adoption potential or "TP" for technical potential. The table below lists the files in each metric of interest folder.

==================  ====================================  ==============================================  ==============================================
Metric of interest  ECM-specific figures                  Baseline market-aggregated figures              Cost-effectiveness figures
==================  ====================================  ==============================================  ==============================================
Energy              Total Energy-(MAP or TP)-byECM.pdf    Total Energy Savings-(MAP or TP)-Aggregate.pdf  Cost Effective Energy Savings-(MAP or TP).pdf
|CO2|               Total CO2-(MAP or TP)-byECM.pdf       Total Avoided CO2-(MAP or TP)-Aggregate.pdf     Cost Effective Avoided CO2-(MAP or TP).pdf
Energy cost         Total Cost-(MAP or TP)-byECM.pdf      Total Cost Savings-(MAP or TP)-Aggregate.pdf    Cost Effective Operation Cost Savings-(MAP or
                                                                                                          TP).pdf
==================  ====================================  ==============================================  ==============================================

Several :ref:`ECM preparation options <tuts-3-cmd-opts>` change the units and axis labels in the figures, though not their layout:

* The region setting (``alt_regions``) sets the energy units: TWh for EMM regions (the default), TBtu for states, and quads for AIA climate zones. It also determines the region names in the aggregated figures.
* By default, energy is reported as primary energy using the fossil fuel equivalent site-source conversion method ("FF S-S" in axis labels). The ``site_energy`` option reports site energy instead, and the ``captured_energy`` option reports primary energy using the captured energy method ("CE S-S").
* The ``health_costs`` option reports energy in quads and uses 2020 as the snapshot year in the cost-effectiveness figures.
* The ``tsv_metrics`` option reports energy in GW or GWh, |CO2| emissions in thousand metric tons (Tt), and energy cost in million $. A suffix describing the time-sensitive valuation settings, for example ", Pk. Hr. Max. (S)", is added to the axis labels.
* The ``adopt_scn_restrict`` option limits the figures to a single adoption scenario.

.. note::
   No figures are generated when |html-filepath| run.py |html-fp-end| is run with the ``trim_vars`` or ``report_custom_yrs`` options, as some of the data needed for the figures are not reported in those cases.

.. tip::
   The structure of the figures is described in the JSON schema :repo_file:`docs/results_schema.json <docs/results_schema.json>`, which lists the expected files, panels, titles, and axis labels for any run configuration.

.. _results-by-ecm:

ECM-specific figures
********************

.. _max-adopt-potential-energy-plot-example:
.. figure:: images/Total_Energy-MAP-byECM.*

   An example of the ECM-specific figures for the maximum adoption potential scenario, in which ECMs capture their applicable markets gradually as the baseline stock turns over. The figures in this section were generated with the integration test ECM set for all states, using site energy.

The ECM-specific figures show the results for the metric of interest for each ECM included in the analysis. Each PDF file contains a grid of plots, four plots per row. The first plot, "All ECMs," shows the combined effect of all of the ECMs included in the analysis; it is followed by one plot for each ECM, titled with the ECM name and ordered alphabetically by name, so that commercial ECMs ("(C)") precede residential ECMs ("(R)"). Codes and standards measures, if any, are plotted after the other ECMs.

Each plot has the modeling time horizon (from the first modeled year through 2050) on the x-axis and the metric of interest indicated in the PDF file name -- energy use, |CO2| emissions, or energy cost -- on the y-axis. The y-axis scale for each plot is adjusted automatically to be appropriate for the data shown.

Each ECM plot shows four data series, which are identified by the legend in the "All ECMs" plot:

* **Ref. Case (Uncompeted)** -- thick, dark gray line: the baseline energy use (or |CO2| emissions or operating cost) without ECM competition effects, representing the portion of all U.S. buildings' energy use that could be affected by the introduction of the ECM shown in that plot
* **w/ Measure(s) (Uncompeted)** -- light gray line: the "efficient" results with the ECM applied, without ECM competition effects
* **Ref. Case (Competed)** -- the baseline with ECM competition effects (navy for technical potential; red for maximum adoption potential)
* **w/ Measure(s) (Competed)** -- the "efficient" results with ECM competition effects (light blue for technical potential; pink for maximum adoption potential)

The end uses that the ECM applies to are listed in the top left corner of each ECM plot ("Multiple" for three or more end uses) to help determine which ECMs might be competing with each other. In the "All ECMs" plot, only the competed results are meaningful, since only competed results can be summed across ECMs without double counting; green dotted markers indicate the total competed savings in 2030 and 2050 (2020 when the ``health_costs`` option is used).

These figures are most readily interpreted by comparing relevant pairs of lines.

* **Uncompeted baseline and competed baseline** -- the direct or indirect [#indirect-competition]_ effects of ECM competition on the total baseline market and associated energy, |CO2|, or cost that can be affected by each ECM
* **Uncompeted baseline and uncompeted "efficient"** -- the potential for energy savings, cost savings, and avoided |CO2| emissions from the ECM in the absence of alternative technologies that provide the same services
* **Competed baseline and competed "efficient"** -- the potential for energy savings, cost savings, and avoided |CO2| emissions from the ECM when other ECMs could provide equivalent service but with different energy/|CO2|/cost tradeoffs

When comparing the uncompeted or competed results in plots like those shown in :numref:`max-adopt-potential-energy-plot-example`, a difference between the baseline and efficient cases indicates a potential reduction in the metric of interest plotted. In the absence of competition, the efficient case in the technical potential scenario shows the immediate realization of the entire savings potential upon market entry.

While for many categories, the uncompeted baseline will decline into the future as technology improvements and new standards improve the efficiency of the building and equipment stock, there may be cases where the baseline increases over time. In general, this trend arises due to increases in the size of the stock, increases in home square footage (for residential ECMs), increases in service demand (e.g., more cooling as more buildings install air conditioning and the climate warms), or increases in the capacity or size of the equipment (e.g., increases in the interior volume of refrigerators) that outpace improvements in the performance of the applicable equipment or building envelope component. Results for some ECMs show large variations in the baseline for years prior to the current year. These variations are an artifact of the configuration of the National Energy Modeling System (NEMS), which is used to generate the AEO__ projections.

.. __: http://www.eia.gov/forecasts/aeo/

When ECM competition is introduced, the baseline reflects the year of market entry of each ECM and its competitiveness relative to the other ECMs included in the analysis. Prior to the market availability of an ECM, its competed baseline is zero wherever a competing ECM is already available, since the available ECMs capture that market; only in years before any of the competing ECMs is available is the market split evenly among them. Once the ECM is available, it can begin to recapture some of the market, depending on its competitiveness. If the ECM is more competitive, then it will capture a greater portion of the total available market. If the competed baseline appears to follow the same trend as the uncompeted baseline, the ECM is not capturing any (or any more) of the available market. An ECM's potential market can also shrink when competing ECMs with better cost and performance enter the market.

.. _results-aggregated:

Baseline market-aggregated figures
**********************************

.. _aggregate-by-end-use-plot-example:
.. figure:: images/Total_Energy_Savings-MAP-Aggregate.*

   An example baseline market-aggregated figure, in which site energy use reductions are summarized by region, building class, and :ref:`end use <json-end_use>` for the maximum adoption potential scenario, including ECM competition. Data are presented for each year in the modeling time horizon. This example was generated for all states with ``alt_regions: State``, so the regional plot shows individual states; with the default EMM regions, it shows groups of EMM regions.

The baseline market-aggregated figures summarize the reductions in the metric of interest across all of the ECMs in the analysis, grouped by the baseline market parameters :ref:`region <json-climate_zone>`, building class [#bldg-class]_, and :ref:`end use <json-end_use>`.

Each PDF contains three plots stacked vertically, titled by the metric and the parameter used to group the results, for example, "Energy Savings by Region," "Energy Savings by Building Class," and "Energy Savings by End Use." The x-axis corresponds to the modeling time horizon (from the first modeled year through 2050), and the left y-axis corresponds to the annual reductions in the metric of interest -- energy savings, avoided |CO2| emissions, or energy cost savings -- indicated in the file name. These plots summarize only the results that account for :ref:`ECM competition <ECM-competition>`.

Each plot includes one line for each category with non-zero savings, as well as two lines that show results for all of the ECMs in the analysis: the total annual savings (solid dark gray line, on the left y-axis) and the cumulative savings since the first modeled year (dotted gray line, on the right y-axis). The total lines are the same for all three plots within a single PDF. The legend in the upper left corner of each plot lists the two total lines followed by the categories, ranked by their savings in the final modeled year. A plot is left blank if there are no savings. For these figures, while the data are shown as lines instead of points, the data exist as point values for each year in the modeling time horizon and line segments between each year are interpolated and do not represent actual model data.

The categories in each plot depend on the run settings. With the default ``alt_regions: EMM`` setting, regions are 11 groups of EMM regions (e.g., "Northwest," "Texas," "Lakes/Mid-Atl."); with ``alt_regions: AIA``, regions are the AIA climate zones, and with ``alt_regions: State``, regions are individual states. By default, building classes are residential and commercial buildings, each split into new and existing buildings, and end uses include, for example, "Heating (Equip.)," "Cooling (Env.)," "Lighting," and "Water Heating." Additional breakouts are available with the ``detail_brkout`` option.

In general, figures like :numref:`aggregate-by-end-use-plot-example` can be used to see at a glance the contributions from various end uses to overall results, as well as the distribution of results among building types and regions. While some end uses might appear to contribute more to the total annual or cumulative energy savings (or avoided |CO2| emissions or cost savings), the baseline energy use is different for each end use, and some end uses might appear to contribute more to the savings in part because their baseline energy use is greater. Similarly, while some building types or regions might show greater energy savings (or improvement in other metrics) than others, they may also have significantly different baseline energy use.

These results are highly sensitive to the ECMs that are included in the analysis. While an introductory set of ECMs are provided with Scout, if ECMs added by a user are limited to a single end use, for example, it is reasonable to expect that greater reductions in energy use will come from that end use than other end uses.

In the building class plot, differences in the potential savings from new and existing buildings are a result of the building stock being dominated by existing buildings, thus yielding much larger savings in early years of the modeling time horizon than from new buildings. Annual savings generally increase over time for new buildings, as more new construction accumulates.

For most end uses, ECMs and the baseline technologies have similar lifetimes. As the ECMs in that end use diffuse into the equipment and building stock and comparable baseline technology efficiencies improve, the total savings will gradually reach a ceiling or decline year after year, only yielding further increases if more efficient prospective ECMs become available in subsequent years.

In the technical potential version of these figures, there may be sharp increases in the savings in some end uses. These increases come from ECMs that have enough of a disparity in energy efficiency from the baseline technologies to yield dramatic overnight savings. Such increases are a result of the ECM adoption assumptions in the technical potential scenario, and should be viewed as an extreme upper bound on the potential for reductions in the metric of interest in the end uses, regions, and building classes shown.


.. _results-cost-effectiveness:

Cost-effectiveness figures
**************************

.. _financial-metrics-plot-example:
.. figure:: images/Cost_Effective_Energy_Savings-MAP.*

   An example cost-effectiveness figure for energy savings in the maximum adoption potential scenario, with savings that include the effects of ECM competition. Each point corresponds to a single ECM, and the cost-effective ECMs with the greatest savings are numbered and listed in the top right corner of each plot.

Each cost-effectiveness PDF file contains four plots in a two-by-two grid, one for each of the four financial metrics used to assess ECM cost-effectiveness: internal rate of return (IRR), simple payback, cost of conserved energy (CCE), and cost of conserved |CO2| (CCC). For each plot, the applicable financial metric is on the y-axis, and the reductions in the metric of interest -- energy savings, avoided |CO2| emissions, or energy cost savings -- are plotted on the x-axis. Each point corresponds to a single ECM.

All of the data shown are drawn from a single "snapshot" year, which is indicated in the x-axis label (e.g., "2050 Site Energy Savings (Competed, TBtu)" in the example figure). The snapshot year is 2050 by default, or 2020 when the ``health_costs`` option is used, since the public health cost adders reflect current or near-term utility conditions. To use a different snapshot year, such as 2030, change the value of ``snap_yr`` in the ``run_plot`` function of |html-filepath| ./scout/plots.py |html-fp-end|. The snapshot year applies to both axes:

* The x-axis shows each ECM's total savings in the snapshot year alone; these savings are not cumulative. They include the effects of :ref:`ECM competition <ECM-competition>` and of the figure's adoption scenario, which scale the size of an ECM's savings but do not change their sign. Savings are negative when the ECM performs worse than the baseline technology it replaces for the metric shown, for example when a fuel-switching ECM increases site electricity use or energy costs.
* The y-axis shows the financial metric for one unit of the ECM installed in the snapshot year, using that year's capital costs. Unlike the x-axis, the financial metrics are calculated from the ECM's per-unit savings without ECM competition, so they do not depend on competition or on the adoption scenario. The metric is calculated over the ECM's lifetime, assuming that the unit achieves the snapshot year's energy cost savings in every year of its life. IRR and simple payback are based on the ECM's incremental capital cost and its energy cost savings; CCE and CCC divide the incremental capital cost by the discounted lifetime energy savings and avoided |CO2| emissions, respectively.

.. note::
   Because each ECM's metrics are calculated over its own lifetime, the time period differs between ECMs. A longer lifetime raises IRR and lowers CCE and CCC, since it adds years of savings. Simple payback is not limited to the ECM's lifetime: it can exceed the lifetime, so compare payback with the lifetime when judging cost-effectiveness. The calculation also assumes that the ECM and the baseline technology have the same lifetime, except for lighting ECMs that outlast the baseline technology, which are credited with the avoided baseline replacements.

The four financial metrics are calculated as follows for one unit of the ECM installed in the snapshot year, where :math:`\Delta C` is the incremental capital cost of the ECM (its installed cost minus the installed cost of the comparable baseline technology), :math:`S`, :math:`E`, and :math:`G` are the annual energy cost savings, energy savings, and avoided |CO2| emissions of the unit, :math:`L` is the ECM lifetime in years (rounded to a whole number), and :math:`d` is the 7% discount rate:

* **Internal rate of return (IRR)** -- the discount rate :math:`r` at which the ECM's lifetime energy cost savings exactly repay its incremental capital cost, reported as a percentage: :math:`-\Delta C + \sum_{t=1}^{L} \frac{S}{(1+r)^t} = 0`. A higher IRR is more favorable.
* **Simple payback** -- the number of years until the undiscounted energy cost savings repay the incremental capital cost, :math:`\Delta C / S`. Simple payback is zero if the ECM costs no more than the baseline technology. A shorter payback is more favorable.
* **Cost of conserved energy (CCE)** -- the incremental capital cost divided by the discounted lifetime energy savings, in $/MMBtu saved: :math:`\Delta C \big/ \sum_{t=1}^{L} \frac{E}{(1+d)^t}`. A lower CCE is more favorable.
* **Cost of conserved** |CO2| **(CCC)** -- the incremental capital cost divided by the discounted lifetime avoided |CO2| emissions, in $/metric ton |CO2| avoided: :math:`\Delta C \big/ \sum_{t=1}^{L} \frac{G}{(1+d)^t}`. A lower CCC is more favorable.

For full-service lighting equipment ECMs (not, for example, lighting controls) whose lifetime is longer than that of the baseline lighting technology, the baseline's capital cost is counted as a saving in each year the baseline would have been replaced. For example, an LED with a 30-year lifetime that replaces a baseline bulb with a 10-year lifetime is credited with two avoided baseline purchases, in years 10 and 20. When a metric cannot be calculated -- an IRR that cannot be solved, a payback longer than 100 years, or a CCE or CCC for an ECM whose per-unit energy savings or avoided |CO2| emissions are zero or negative -- it is reported as 999. Because these per-unit savings do not include ECM competition, an ECM can have a valid CCE or CCC even when competition leaves it with zero savings on the x-axis.

ECMs are omitted from a plot when their competed savings in the snapshot year are exactly zero, or when the financial metric is at or beyond ±500 on the y-axis. This includes metrics that cannot be calculated, which are reported as 999 (e.g., simple payback for an ECM that never pays back its incremental capital cost), and ECMs with zero or near-zero incremental cost, whose internal rate of return either cannot be calculated or falls far above the plot region. Similarly, an ECM can appear in the IRR and simple payback plots but be missing from the CCE and CCC plots, because the denominators of the latter two metrics -- the ECM's per-unit energy savings and avoided |CO2| emissions -- are zero or negative. Codes and standards measures are not shown, as no financial metrics are calculated for them. The various financial metrics can be used to evaluate the potential cost-effectiveness of the ECMs included in an analysis; the relevance of each metric will depend on the various economic and non-economic (e.g., policy) factors that might impact the particular individual or organization using these results.

On each plot, a dotted horizontal line represents a target threshold for the given financial metric, and the cost-effective region above or below the threshold is shaded in gray. The thresholds are:

=================================  ==============================  =====================
Financial metric                   Cost-effective threshold        Cost-effective region
=================================  ==============================  =====================
Internal rate of return (IRR)      0%                              Above the line
Simple payback                     10 years                        Below the line
Cost of conserved energy (CCE)     $13/MMBtu saved                 Below the line
Cost of conserved |CO2| (CCC)      $100/metric ton |CO2| avoided   Below the line
=================================  ==============================  =====================

An ECM that falls in the shaded cost-effective region of a plot meets that metric's threshold: one unit of the ECM, installed in the snapshot year, is expected to be a worthwhile investment by that measure. For each metric, this means:

* **IRR above 0%** -- over the ECM's lifetime, its energy cost savings more than repay its incremental capital cost, so the investment earns a positive return.
* **Simple payback below 10 years** -- the incremental capital cost is recovered from energy cost savings within 10 years. Payback is not limited to the ECM's lifetime, so an ECM with a payback near or beyond its lifetime may not recover its cost in practice.
* **CCE below $13/MMBtu** -- saving energy with the ECM costs less than $13 per MMBtu saved. If this is less than the price paid for the energy that the ECM saves, saving that energy is cheaper than buying it.
* **CCC below $100/metric ton** |CO2| -- avoiding |CO2| emissions with the ECM costs less than $100 per metric ton avoided. Because CCC counts only the incremental capital cost, and not the energy cost savings, it overstates the net cost of avoiding |CO2| for ECMs that also save money.

Each metric is judged separately, so an ECM can be in the cost-effective region of one plot but not another. The ECMs in the cost-effective region of each plot are the ones counted in its "Cost effective impact" total and ranked in its top five list. Being in the cost-effective region does not mean that an ECM will be widely adopted: the financial metrics are calculated per unit and without ECM competition, while the savings on the x-axis show how much of the market the ECM captures after competition.

The total savings from all of the cost-effective ECMs are reported in the top left corner of each plot as "Cost effective impact," and the five cost-effective ECMs with the greatest savings are numbered on the plot and listed by rank in the top right corner. Cost-effectiveness thresholds used in the plots should not be considered "official guidance" or canonical, but rather are provided as a starting point for further investigation of the results. Acceptable thresholds for each financial metric vary by building owner and type, thus each threshold shown is an indication of the range around which an ECM might not be cost-effective.

The shape and fill color of each point indicate the building type and end use of the ECM, according to the "Building Type" and "End Use" legends to the right of the plots. Residential ECMs are shown as circles, commercial ECMs as squares, and ECMs that apply to both as triangles ("Multiple"). The fill color shows the end use: HVAC, envelope, lighting, water heating, refrigeration, cooking, electronics, or other; ECMs that apply to more than one of these end use groups are shown in gray ("Multiple"). Comparing the relative locations of the points might suggest building types or end uses that are more generally cost-effective than others. As with the :ref:`baseline market-aggregated figures <results-aggregated>`, outcomes must be interpreted in light of the particular set of ECMs included in the underlying analysis. Generally speaking, ECMs with a high energy performance to cost ratio are most likely to appear in the top five list.


Viewing tabular outputs
~~~~~~~~~~~~~~~~~~~~~~~

The plot generation script |html-filepath| plots.py |html-fp-end| also produces Excel-formatted files containing summaries of the results. The summary results for each adoption scenario are stored in the corresponding scenario folder within the |html-filepath| ./results/plots/(adoption scenario) |html-fp-end| directory, in |html-filepath| Summary_Data-MAP.xlsx |html-fp-end| and |html-filepath| Summary_Data-TP.xlsx |html-fp-end|. The structure of the results in the files corresponding to each scenario is identical. Each file has three tabs, "Total Energy," "Total CO2," and "Total Cost," corresponding to energy use, |CO2| emissions, and energy cost results. These results correspond to the data that are shown in the figures, and the tabular results can be used to create custom visualizations different from those automatically generated with |html-filepath| plots.py\ |html-fp-end|.

.. tip::
   If you are experienced with matplotlib, you can also modify |html-filepath| plots.py |html-fp-end| to tailor the figures to your preferences.

Each tab has the same columns, listed in order in the table below. The financial metric columns are labeled with the snapshot year (2050 in the examples below), and the units in the yearly result columns depend on the tab and the run settings.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Variable
     - Definition
   * - ECM Name
     - The name of the ECM for the data in the row, or "All ECMs" for results summed across the entire ECM portfolio.
   * - Results Scenario
     - The type of data in the row: "Baseline uncompeted," "Efficient uncompeted," "Baseline competed," "Efficient competed," or "Baseline competed - efficient competed" (savings).
   * - Climate Zones
     - The regions that apply to the ECM.
   * - Building Classes
     - The building classes that apply to the ECM.
   * - End Uses
     - The end uses that apply to the ECM.
   * - IRR (%),2050
     - Internal rate of return in the snapshot year.
   * - Payback (years),2050
     - Simple payback in the snapshot year.
   * - CCE ($/MMBtu saved),2050
     - Cost of conserved energy in the snapshot year.
   * - CCC ($/tCO2 avoided),2050
     - Cost of conserved |CO2| in the snapshot year.
   * - (year) (units), e.g., 2030 (TBtu)
     - The result for the metric of interest indicated by the tab name -- energy use, |CO2| emissions, or energy cost -- in that year. There is one column for each year in the modeling time horizon.

When any of the financial metrics cannot be calculated (e.g., simple payback for an ECM that does not pay back its incremental capital cost, or cost of conserved energy for an ECM with no energy savings), the metric is reported as the value 999.

The first rows of each tab include results summed across the entire ECM portfolio (rows with "All ECMs" listed under the "ECM Name" column), and do not include financial metrics. Rows 2-3 show the competed baseline and efficient results summed across the entire ECM portfolio; these rows correspond to the two competed lines in the "All ECMs" plot in the ECM-specific results figures. Row 4 shows the difference between the competed baseline and efficient results ("Baseline competed - efficient competed"), with "All" in the filter columns. The rows that follow break down the result in row 4 by region, then by building class, then by end use, corresponding to the lines in the :ref:`baseline market-aggregated figures <results-aggregated>`; the number of these rows depends on the region and breakout settings of the run.

The remaining rows contain the results for each ECM included in the simulation, which appears in four rows that are distinguished by the ECM's name (listed under the "ECM Name" column). These four rows correspond to the uncompeted and competed baseline results, as well as the ("efficient") results with the ECM applied, again with and without competition, and to the four lines that appear in the ECM-specific results figures, as in :numref:`max-adopt-potential-energy-plot-example`.

.. note::
   For each ECM in the results, in addition to the total energy use, |CO2| emissions, and energy cost results contained in the Excel files, the |html-filepath| ecm_results.json |html-fp-end| file includes those results broken out by each of the applicable baseline market parameters -- |baseline-market| -- that apply to each ECM. These results breakdowns are provided for both the baseline and efficient cases (without and with the ECM applied, respectively). The |html-filepath| ecm_results.json |html-fp-end| file also includes the financial metrics for every modeled year, rather than only the snapshot year.

.. _results-raw:

Viewing raw results files
~~~~~~~~~~~~~~~~~~~~~~~~~

The figures and Excel files are generated from two JSON files that |html-filepath| run.py |html-fp-end| writes to the |html-filepath| ./results |html-fp-end| folder, which contain the complete results of the analysis:

* |html-filepath| ecm_results.json |html-fp-end| -- results for each ECM, keyed by ECM name: the regions, building classes, and end uses that apply to the ECM (``Filter Variables``); annual baseline and efficient energy use, |CO2| emissions, energy cost, and |CO2| cost, and the savings, for each adoption scenario, both in total (``Markets and Savings (Overall)``) and broken out by region, building class, end use, and fuel type (``Markets and Savings (by Category)``); and annual financial metrics (``Financial Metrics``). The file also includes baseline on-site electricity generation (``On-site Generation``).
* |html-filepath| agg_results.json |html-fp-end| -- the same annual markets and savings summed across all of the ECMs (``All ECMs``), and the run settings that determine how to read both files: the energy basis and time-sensitive valuation settings (``Energy Output Type``) and the breakout used for the results by category (``Output Resolution``).

The meaning, units, and possible values of every variable in these files, and the run options that add or remove variables, are described in the JSON schemas :repo_file:`docs/ecm_results_schema.json <docs/ecm_results_schema.json>` and :repo_file:`docs/agg_results_schema.json <docs/agg_results_schema.json>`. These schemas can also be used to check the structure of results files with a JSON schema validator.

A few aspects of these files differ from the figures and Excel files:

* Energy keys are always labeled "(MMBtu)", whether the values are site or source energy; the first element of ``Energy Output Type`` gives the energy basis (``site``, ``fossil_equivalent``, or ``captured``).
* Markets and savings include the effects of ECM competition, and cover each ECM's full applicable market, including the remaining baseline stock that the ECM has not captured.
* ``IRR (%)`` is stored as a fraction (e.g., 0.12 for 12%), and financial metrics that cannot be calculated are reported as 999.
* The ``Capital Investment`` values reported with the ``report_stk`` option are totals across all of the stock units captured by the ECM, not per-unit costs.

.. _associative arrays: https://en.wikipedia.org/wiki/Associative_array
.. _Python dictionaries: https://docs.python.org/3/tutorial/datastructures.html#dictionaries
.. __: https://www.eia.gov/forecasts/aeo/data/browser/#/?id=4-AEO2016&cases=ref2016~ref_no_cpp&sourcekey=0
.. __: https://www.eia.gov/forecasts/aeo/data/browser/#/?id=5-AEO2016&cases=ref2016~ref_no_cpp&sourcekey=0

.. REPLACE DICTONARIES LINK WITH SPHINX-LIKE REFERENCE

.. rubric:: Footnotes

.. [#] These key-value pairs enclosed with curly braces are called `associative arrays`_, and JSON files use syntax for these arrays that is similar to `Python dictionaries`_.
.. [#] The end uses also largely correspond to the residential__ and commercial__ end uses specified in the AEO.
.. [#] Note that this document does not cover lighting, where varying bulb types are used, or Miscellaneous Electric Loads (MELs), which are not broken into specific technologies in the Annual Energy Outlook.
.. [#] The "applicable baseline market" is comprised of the |baseline-market| fields.
.. [#] Acceptable domains include eia.gov, doe.gov, energy.gov, data.gov, energystar.gov, epa.gov, census.gov, pnnl.gov, lbl.gov, nrel.gov, sciencedirect.com, costar.com, and navigantresearch.com.
.. [#] The retrofit rate assumption only affects the :ref:`Maximum Adoption Potential <overview-adoption>` scenario results, in which realistic equipment turnover dynamics are considered.
.. [#] The size parameter specifies the number of samples to draw from the specified distribution. The number of samples is preset to be the same for all ECMs to ensure consistency.
.. [#] To produce the rate estimates in the table, we focus on the proportion of buildings in the data that report retrofitting a given technology before the end of its expected useful lifetime. For example, for commercial HVAC equipment, we find the total number of buildings constructed between 1990 and 2008 that report an HVAC renovation during that period, under the assumption that HVAC equipment typically functions for 20 years and thus would not be regularly replaced until 2010 at the earliest (1990 --- the earliest construction year in the building sample --- plus 20 years). We divide that number by the total number of buildings constructed in that time period, and annualize by dividing the result by 18 years (2008-1990).
.. [#] Total and net peak and low demand hour ranges by season, EMM region, and projection year are summarized in the files |html-filepath| ./scout/supporting_data/tsv_data/tsv_hrs_net_base.csv |html-fp-end|, |html-filepath| ./scout/supporting_data/tsv_data/tsv_hrs_net_lowogs.csv |html-fp-end|, |html-filepath| ./scout/supporting_data/tsv_data/tsv_hrs_tot_base.csv |html-fp-end|, and |html-filepath| ./scout/supporting_data/tsv_data/tsv_hrs_tot_lowogs.csv |html-fp-end|. The default periods assumed when a user adds the ``--tsv_metrics`` option reflect the projection year 2050 and a representative subset of system load shapes from 16 EMM regions: BASN, CANO, CASO, FRCC, ISNE, MISS, MISE, MISW, NWPP, PJME, PJMW, RMRG, SRCE, SRSE, SRSG, TRE. For a graphical example of the *net* system load shapes and peak/low demand period definitions used to support the ``--tsv_metrics`` option, refer to `this plot`_.
.. [#] With this option, low/high estimates of public health benefits are added directly to electricity costs, yielding greater savings for ECMs that are able to reduce electricity use.
.. [#] The EPA report also includes low and high estimates of the public health benefits of avoided electricity generation from energy efficiency during the peak hours of 12-6 PM. While these estimates are ultimately very similar to the "Uniform EE" estimates and not included in Scout's health cost adders, they are summarized by region alongside the "Uniform EE" estimates in the file |html-filepath| ./scout/supporting_data/convert_data/epa_costs.csv |html-fp-end|.
.. [#bldg-class] Building class corresponds to the four combinations of :ref:`building type <json-bldg_type>` and :ref:`structure type <json-structure_type>`.
.. [#indirect-competition] When ECMs are competed against each other, demand-side heating and cooling ECMs that improve the performance of the building envelope reduce the energy required to meet heating and cooling needs (supply-side energy), and that reduction in energy requirements for heating and cooling is reflected in a reduced baseline for supply-side heating and cooling ECMs. At the same time, supply-side heating and cooling ECMs that are more efficient reduce the energy used to provide heating and cooling services, thus reducing the baseline energy for demand-side ECMs. The description of :ref:`ECM competition <ecm-competition>` in Step 3 of the analysis approach section includes further details regarding supply-side and demand-side heating and cooling energy use balancing.

.. _this plot: https://drive.google.com/file/d/1PNp47uEneuhREx3-AIwPXufXDNpkrZCp/view?usp=sharing
.. _NLR Cambium scenarios: https://scenarioviewer.nlr.gov
.. _Scout DECARB scenarios: https://zenodo.org/records/10653885
.. _EIA Annual Energy Outlook Low Oil and Gas Supply Side Case: https://www.eia.gov/outlooks/aeo/assumptions/case_descriptions.php
.. _EIA Annual Energy Outlook Low Zero-carbon Technology Cost: https://www.eia.gov/outlooks/aeo/assumptions/case_descriptions.php 
.. _NLR Cambium Low Renewable Energy Cost Scenario: https://cambium.nlr.gov
.. _IECC climate regions: https://codes.iccsafe.org/content/IECC2021P1/chapter-3-ce-general-requirements
.. _AIA: https://www.eia.gov/consumption/residential/reports/images/climatezone-lg.jpg
.. _AEO Reference Case: https://www.eia.gov/outlooks/aeo/tables_ref.php
.. _Significant New Alternatives Policy (SNAP): https://www.epa.gov/snap
.. _AEO Low Oil and Gas Supply: https://www.eia.gov/outlooks/aeo/assumptions/case_descriptions.php
.. _EIA Reference Case technology documentation: https://www.eia.gov/analysis/studies/buildings/equipcosts/
.. _Buildings Sector Scenarios: https://doi.org/10.1038/s41597-026-07616-2
.. _CBECS 2012: https://www.eia.gov/consumption/commercial/data/2012/bc/cfm/b1.php
.. _AHS 2019: https://www.census.gov/programs-surveys/ahs/data/interactive/ahstablecreator.html?s_areas=00000&s_year=2019&s_tablename=TABLE16&s_bygroup1=4&s_bygroup2=1&s_filtergroup1=1&s_filtergroup2=1
.. _2019 EPA AVERT regions: https://www.epa.gov/sites/default/files/2019-05/documents/avert_emission_factors_05-30-19_508.pdf
.. _U.S. Census Divisions: https://www2.census.gov/geo/pdfs/maps-data/maps/reference/us_regdiv.pdf
.. _sample configuration file: https://github.com/scout-bto/scout/tree/master/inputs/config_default.yml
