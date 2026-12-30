.. _tlcomponents:

Heating and Cooling Load Components
===================================

This section describes the purpose and derivation of the thermal load components files for :repo_file:`residential <scout/supporting_data/thermal_loads_data/Res_TLoads_Final.txt>` and :repo_file:`commercial <scout/supporting_data/thermal_loads_data/Com_TLoads_Final.txt>` buildings.

.. _tlcomponents_overview:

Overview
--------

Energy conservation measures (ECMs) evaluated by Scout yield savings on either the supply or the demand side of energy consumption. As an example of the former, consider the replacement of electric heating and cooling equipment with a more efficient heat pump: in this case, the new heat pump reduces the amount of electricity needed to provide a fixed amount of heating/cooling to a building space. As the absolute heating/cooling *load* is unchanged, the ECM’s energy savings come from the more efficient manner in which the heating/cooling is supplied.

Conversely, a demand side ECM reduces the absolute load that must be met for a given end use, leaving the supply for that end use unchanged. An example of such a ECM is highly insulating window replacements: in offering improved resistance against thermal conduction from the space to the outdoors, the replacement reduces the amount of heating energy that must be added to the space to maintain a comfortable air temperature, allowing demand side energy savings.

This section focuses on the evaluation of demand side ECMs for the heating and cooling end uses. Here, we might be interested how much national heating and/or cooling energy could be saved through the highly insulating window replacements previously mentioned, or by other ECMs relating to the building envelope such as adding insulation or shading devices, amongst many others. In these cases, estimations of energy savings require an understanding of how a building’s heating/cooling energy use is partitioned. For example, were we to evaluate the heating energy savings potential of highly insulating windows, we would first need to know the amount of heating energy that is lost through a building's windows to the outdoors (which the insulating window would reduce). This figure is obtained by multiplying a building’s total heating energy use by the percentage of heating load attributable to conduction losses through windows, referred to subsequently as the heating load "component” for window conduction.

While the energy use part of this calculation is easily drawn from the U.S. Energy Information Administration (EIA) `Annual Energy Outlook (AEO)`_, establishing heating and cooling load component values for a range of building types and geographical regions is less straightforward. To improve the transparency of this process, the section below outlines the steps that were used to derive a new set of thermal load components for each of the AEO residential and commercial building types, across all nine U.S. census divisions. This approach yields two files, :repo_file:`Res_TLoads_Final.txt <scout/supporting_data/thermal_loads_data/Res_TLoads_Final.txt>` and :repo_file:`Com_TLoads_Final.txt <scout/supporting_data/thermal_loads_data/Com_TLoads_Final.txt>`.

.. _Annual Energy Outlook (AEO): http://www.eia.gov/forecasts/aeo/index.cfm

Thermal load components data are drawn from the National Laboratory of the Rockies (NLR) ResStock and ComStock building stock models, which simulate large samples of building energy models that together represent the U.S. residential and commercial building stock. Residential data come from the `ResStock Annual Baseline Results with Component Loads`_ dataset (Speake et al., 2023), and commercial data come from the baseline (upgrade 0) results of the `ComStock AMY2018 2025 Release 3`_ dataset. Both datasets break each simulated building's annual heating and cooling loads into the contributions of building components such as windows, roofs, walls, infiltration, ventilation, lighting, equipment, and people.

.. _ResStock Annual Baseline Results with Component Loads: https://data.openei.org/submissions/5959
.. _ComStock AMY2018 2025 Release 3: https://data.openei.org/s3_viewer?bucket=oedi-data-lake&prefix=nrel-pds-building-stock%2Fend-use-load-profiles-for-us-building-stock%2F2025%2Fcomstock_amy2018_release_3%2F&limit=50

.. _tlcomponents_derivation:

Deriving heating and cooling load components
--------------------------------------------

The residential and commercial building thermal load component values are derived from the ResStock and ComStock results with the :repo_file:`resstock_to_thermalLoads.py <scout/supporting_data/thermal_loads_data/resstock_to_thermalLoads.py>` and :repo_file:`comstock_to_thermalLoads.py <scout/supporting_data/thermal_loads_data/comstock_to_thermalLoads.py>` scripts.

1. Identify the relevant ResStock and ComStock results.

* Residential: ResStock: Annual Baseline Results with Component Loads CSV.

    * Simulations cover all three AEO residential building types and nine U.S. census regions, for heating and cooling end uses separately.
    * Baseline tables include unnecessary sub-groupings of residential thermal loads data, including by building vintage and for multiple cities within each census division.
    * Each simulated building type/location combination has an associated number of buildings in the U.S. stock reported with it for weighting purposes.
    * Map residential table building types to AEO building types.
        * Single-Family Detached -> single family home
        * Single-Family Attached -> single family home
        * Mobile Home -> mobile home
        * 50 or more Unit -> multi family home
        * 20 to 49 Unit -> multi family home
        * 10 to 19 Unit -> multi family home
        * 5 to 9 Unit -> multi family home
        * 3 or 4 Unit -> multi family home
        * 2 Unit -> multi family home
        * nan -> None

* Commercial: ComStock AMY2018 2025 Release 3, baseline (upgrade 0) annual results.

    * Simulations cover nine of eleven AEO commercial building types and nine U.S. census divisions (mapped from each building's state), for heating and cooling end uses separately.
    * Each simulated building has an associated sample weight (the number of U.S. buildings it represents) and weighted floor area, used for weighting purposes.
    * Map ComStock building types to AEO building types.
        * Hospital, Outpatient -> Health Care
        * Retail Strip Mall, Retail Standalone -> Merch./Service
        * Full Service Restaurant, Quick Service Restaurant -> Food Service
        * Large Office, Medium Office -> Large Office
        * Small Office -> Small Office
        * Large Hotel, Small Hotel -> Lodging
        * Primary School -> Education
        * Grocery -> Food Sales
        * Warehouse -> Warehouse
        * Secondary School -> used only to derive the missing Assembly building type (see below)

2. Condense CSV tables into final set of thermal load components data.

*Python pseudocode (Residential)*

    #. Import results_up00_update CSV file.
    #. Find subset of CSV rows associated with each unique combination of census division (residential), AEO building type, and heating or cooling end use.
    #. For each subset of rows, calculate a weighted average of the thermal load components across all rows using the number of buildings (residential) associated with each row to establish weighting factors.
    #. Combine the thermal load components calculated for each unique combination of census, AEO building type, and end use into a master table.
    #. Write the final thermal load components table to a text file.    

*Python pseudocode (Commercial)*

    #. Import upgrade0_agg CSV file.
    #. Find subset of CSV rows associated with each unique combination of census division, AEO building type, and heating or cooling end use.
    #. For each subset of rows, calculate a weighted average of the thermal load components across all rows using the number of buildings associated with each row to establish weighting factors.
    #. Combine the thermal load components calculated for each unique combination of census, AEO building type, and end use into a master table.
    #. Calculate thermal load components for missing AEO building types using a weighted combination of similar and available ComStock building types.

        * The missing “Assembly” commercial building type is created as a floor area weighted combination of "Secondary School", “Small Office”, and “Merch/Service” building types.
        * The missing “Other” commercial building type is created as a floor area weighted combination of all building types.

    #. Write the final thermal load components table to a text file.

3. :repo_file:`Res_TLoads_Final.txt <scout/supporting_data/thermal_loads_data/Res_TLoads_Final.txt>` and :repo_file:`Com_TLoads_Final.txt <scout/supporting_data/thermal_loads_data/Com_TLoads_Final.txt>` files contain final thermal loads components broken down by census division, AEO building type, and heating/cooling end use for further analysis.

.. _tlcomponents_references:

References
----------
Speake A, Wilson EJ, Zhou Y, Horowitz S. (2023). Component-level analysis of heating and cooling loads in the US residential building stock. Energy and Buildings, 299, 113559.

National Laboratory of the Rockies. (2025). ComStock AMY2018 2025 Release 3. End-Use Load Profiles for the U.S. Building Stock. Open Energy Data Initiative (OEDI).
