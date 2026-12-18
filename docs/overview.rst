.. _overview:

An Overview of Scout
====================

.. _overview-who-what:

What is Scout and who should use it?
------------------------------------

* Scout is a software program that estimates the national energy savings, avoided |CO2| emissions, and operating cost impact potential of various :ref:`energy conservation measures (ECMs) <overview-ecms>` in the U.S. residential and commercial building sectors.
* With Scout, users can explore the energy demand impact and cost-effectiveness of ECMs under multiple technology, market, and policy conditions across the entire U.S. or broken out by EIA Electricity Market Module (EMM) regions, contiguous U.S. states, or AIA climate zones.
* Scout can help organizations with large building energy efficiency programs or portfolios frame their high-level program benefits and costs. Researchers, building managers, architects/engineers, and the general public can also use Scout to determine where certain energy-saving technologies or approaches of interest fit into the larger U.S. market for building energy efficiency.
* Scout is under active development by the U.S. Department of Energy Building Technologies Office (BTO). The latest release of the software can be downloaded or forked_ from the `GitHub repository`_.

.. _forked: https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/working-with-forks/fork-a-repo
.. _GitHub repository: https://github.com/scout-bto/scout

.. _overview-results:

Results specify U.S. energy, |CO2|, and cost savings
----------------------------------------------------

* Scout yields the following national-scale results for individual ECMs and ECM packages:

   * energy savings (in quadrillion Btus, reported as primary/source, site, or captured energy), with optional sub-annual time-sensitive valuation (TSV) metrics and sector-level hourly (8760) electric load shapes,
   * operational energy cost savings (with optional public health cost benefits and fuel price sensitivity scenarios),
   * avoided |CO2| emissions (in million metric tons), with optional assessment of fugitive emissions from natural gas supply-chain methane leakage and equipment refrigerant leakage as well as alternate electric grid decarbonization scenarios,
   * optional stock unit counts, market penetration fractions, and capital investment totals, and
   * per-unit cost-effectiveness, expressed by multiple financial metrics including `internal rate of return (IRR)`_, `simple payback`_, `cost of conserved energy (CCE)`_, and cost of conserved |CO2| (CCC) (conceptually equivalent to CCE, but should be compared with |CO2| prices).

* Results may be aggregated across multiple ECMs and filtered by variables such as region, building type/vintage, end use, and fuel type.

.. _internal rate of return (IRR): https://numpy.org/numpy-financial/latest/irr.html
.. _simple payback: https://beopt.nrel.gov/sites/beopt.nrel.gov/files/help/Simple_Payback.htm
.. _cost of conserved energy (CCE): https://eetd.lbl.gov/ee/price-graphic.html

.. _overview-ecms:

Scout ECMs and their baseline markets
-------------------------------------

* ECMs represent building technologies or operational approaches that improve upon the unit efficiency and/or lifetime operational costs of the comparable incumbent or “business-as-usual” technology or approach. Individual ECMs may also be combined into :ref:`ECM packages <package-ecms>` (e.g., coupling HVAC and envelope upgrades).
* :ref:`ECMs are characterized <analysis-step-1>` by their energy efficiency, installed cost, lifetime, and applicable baseline markets; whether they add-on to or fully replace the service of a “business-as-usual” technology; whether they involve fuel switching; and their year of market entry and exit.
* The :ref:`applicable baseline market <ecm-applicable-baseline-market>` for an ECM enumerates all of the :ref:`regions/climate zones <json-climate_zone>`, :ref:`building types <json-bldg_type>`, :ref:`structure types <json-structure_type>`, :ref:`end uses <json-end_use>`, :ref:`fuel types <json-fuel_type>`, and :ref:`technologies <json-technology>` that are relevant to an ECM.
* ECM definitions can include distinct cost, efficiency, and lifetime values for each region, building type, fuel type, end use, and/or technology type.
* Analyses can optionally incorporate federal, state, and/or utility incentives, electrical infrastructure upgrade costs, and other sub-federal policy drivers including state/local new building codes, Building Performance Standards (BPS), appliance emissions regulations, and equipment-specific electric rates (see :ref:`tuts-3-cmd-opts`).

See :ref:`eia-update` for details on how Scout aligns its baseline with the latest
EIA Annual Energy Outlook.

.. _overview-adoption:

ECMs are adopted one of two ways
--------------------------------

There are two different scenarios that are used to represent consumer adoption of an ECM.

* The technical potential scenario assumes that as soon as an ECM is introduced, the entire baseline market instantaneously and completely switches to the new ECM, and the ECM retains a complete sales monopoly in subsequent years. Results from this scenario represent the maximum impact an ECM could have, limited only by baseline market size.
* The max adoption potential scenario assumes an ECM is only able to capture the portion of its baseline market associated with new construction, regular end-of-life equipment replacement, and (optionally) early retrofits of existing equipment in a given year. Results from this scenario represent an ECM’s maximum impact considering typical building and equipment turnover and generally show a gradual accumulation of ECM savings over time.

.. _overview-competition:

Competition of overlapping ECM markets
--------------------------------------

* In cases where multiple ECMs apply to the same baseline market, the market is apportioned among the competing ECMs based on each ECM’s incremental capital costs and operating cost savings.
* In general, ECMs with lower incremental capital costs and higher operating cost savings will capture a greater share of a baseline market being competed. The importance of capital and operating cost savings on market share is weighted differently depending on the end use affected. Optional run settings allow resolving competition costs at the microsegment level, imposing lowest first-cost technology choice, or applying exogenous heat pump switching rates (see :ref:`tuts-3-cmd-opts` and :ref:`tuts-5-cmd-opts`).
* ECM competition is needed to ensure there is no double-counting of energy, |CO2|, and operating cost savings impacts when aggregating results across multiple ECMs.