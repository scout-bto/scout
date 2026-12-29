.. _policy-inputs:

Policy Inputs
=============

This section describes the state and local policy data that Scout uses to adjust its baseline, and how to select or build policy scenarios from them.

Scout represents these policies with five input files in |html-filepath| ./scout/supporting_data/sub_fed/ |html-fp-end|. Each file is turned on by its own option, and Scout reads the files only when ``--alt_regions`` is ``State``.

.. list-table:: Sub-federal policy inputs.
   :header-rows: 1
   :widths: 20 30 50

   * - File
     - Option
     - Contents
   * - ``incentives.csv``
     - ``--incentive_levels``
     - Rebates and tax credits that reduce installed costs. See :ref:`policy-incentives`.
   * - ``rates.csv``
     - ``--low_volume_rate``
     - Lower volumetric electricity rates, possibly with higher fixed charges.
   * - ``appl_regs.csv``
     - ``--state_appl_regs``
     - Regulations that remove certain appliance choices from the market.
   * - ``codes.csv``
     - ``--codes``
     - Building codes for new construction, beyond the model code.
   * - ``bps.csv``
     - ``--bps``
     - Building performance standards for existing buildings.

In a run configuration file, ``incentive_levels`` sits under ``ecm_prep: incentives:`` and the other four options under ``ecm_prep: sub_fed_policy:``.

.. _policy-scenarios:

Policy scenarios
----------------

How scenarios work
~~~~~~~~~~~~~~~~~~

Every row of each file has a ``scenario`` value, and the option for that file selects which scenario's rows to use. Only the rows of the selected scenario are used.

* ``reference`` rows represent currently enacted policies.
* ``optimistic`` and ``aggressive`` rows represent stronger policies, such as programs that run for longer, policies in more states, or higher incentive levels. ``incentives.csv`` also has an ``aggressive state`` scenario.
* ``null`` turns the input off. For incentives, ``aeo`` (the default) plays this role and keeps the AEO incentives with no modifications.

Each scenario is self-contained. A non-reference scenario must therefore include every row that it uses, including rows that are the same as in ``reference``. A file with no rows for a selected scenario gives the same result as ``null``.

Creating a scenario
~~~~~~~~~~~~~~~~~~~

#. **Add rows.** Choose a scenario name and add rows with that name to each file that the scenario uses. Copy any ``reference`` rows that should remain in effect. The same name can be used in several files, so that one setting describes a consistent policy scenario across them.
#. **Allow the name.** Scout only accepts option values listed in |html-filepath| ./scout/supporting_data/config_schema.yml |html-fp-end|. Add the name to the ``enum`` list of each option that should accept it, then run ``docs/generate_readable_cfg.py`` to update ``docs/config_readable.yml``.
#. **Select it.** Set the options to the new name, either on the command line or in a run configuration file:

   .. code-block:: yaml

      ecm_prep:
        alt_regions: State
        sub_fed_policy:
          low_volume_rate: my-scenario
          state_appl_regs: my-scenario
          bps: my-scenario
          codes: my-scenario
        incentives:
          incentive_levels: my-scenario
          incentive_restrictions: null

   Each option is set separately, so a run can mix scenarios, for example ``reference`` codes with ``my-scenario`` incentives. ``--incentive_restrictions`` can further remove incentives from any scenario (see :ref:`policy-incentives`).

.. _policy-incentives:

Incentives
----------

Scout's baseline includes the equipment incentives represented in the EIA Annual Energy Outlook (AEO). The file |html-filepath| ./scout/supporting_data/sub_fed/incentives.csv |html-fp-end| modifies those incentives to reflect federal, state, and utility programs, such as rebates and tax credits. Incentives reduce the installed cost of both baseline and measure technologies in the applicable segments. Installed costs cannot fall below zero.

Selecting incentives
~~~~~~~~~~~~~~~~~~~~

``--incentive_levels`` selects a scenario from the file, as described in :ref:`policy-scenarios`. The default, ``aeo``, uses the AEO incentives only. For other regions than ``State``, ``--incentive_levels`` has no effect and only the AEO incentives are used.

``--incentive_restrictions`` removes selected incentives from the analysis. Valid options are:

* "all" removes all incentives, including the AEO incentives and rows from the file.
* "no ira" removes rows tagged as funded by the Inflation Reduction Act (IRA) in the ``ira`` column.
* "no federal" and "no sub-federal" remove federal and non-federal incentives, based on the ``scope`` of rows in the file. The AEO incentives are treated as federal (see the notes below).
* "no electric" and "no fossil" remove incentives for electric and non-electric technologies.
* "no federal electric", "no federal fossil", "no sub-federal electric", and "no sub-federal fossil" combine these two restrictions.

.. note::
   The AEO incentives combine federal and non-federal incentives in a single value, so rows of any ``scope`` modify the full AEO incentive. For restrictions, this value is treated as federal: "no federal" removes it and "no sub-federal" keeps it. Rows with ``scope`` set to ``all`` count as both federal and non-federal, so either restriction removes them.

.. note::
   A ``replace`` row that is removed by a restriction, including "no ira", gives no incentive but still replaces the AEO incentive. For example, under "no sub-federal", a segment with only a non-federal ``replace`` row receives no incentive, while a segment with no rows keeps its AEO incentive. Restrictions do not affect ``remove`` rows.

.. note::
   For envelope incentives, "no electric" and "no fossil" apply based on the heating fuel of the segment. For example, "no fossil" removes a wall insulation credit in homes heated with natural gas but keeps it in homes heated with electricity.

Which rows apply
~~~~~~~~~~~~~~~~

A row applies to a segment in a given year when all of the following are true:

* **Segment:** the state, building type, vintage, end use, and technology match.
* **Year:** the year falls between ``start year`` and ``end year``.
* **Fuel:** ``base fuel`` matches the fuel being replaced, and ``fuel type(s)`` matches the fuel of the technology receiving the incentive.
* **Backup:** for measures that switch fuels, ``base fuel backup`` is compatible with the measure, as shown below.
* **Performance:** the technology meets ``performance level``, in ``performance units`` that match the technology's units.

Unit mismatches are handled as follows:

* If ``performance units`` do not match the technology's units, the row gives no incentive. Scout reports this only as a warning when ``--verbose`` is set, so check the units of new rows carefully.
* If ``rebate units`` do not match the units of the segment's cost data, Scout stops with an error.

.. table:: Fuel switching measures that can receive an incentive, by ``base fuel backup`` value.

   +-------------------------------------------+-------------------------+-----------+
   | ``base fuel backup`` value                | Full electrification    | Dual fuel |
   +===========================================+=========================+===========+
   | ``no`` or blank: backup not allowed       | Yes                     | No        |
   +-------------------------------------------+-------------------------+-----------+
   | ``yes``: backup allowed                   | Yes                     | Yes       |
   +-------------------------------------------+-------------------------+-----------+

Performance levels may be a single value or may vary by climate. Values that vary by warm and cold climate use the value for the segment's region, and dual fuel measures use the warm climate value. Values that vary by IECC climate zone use the value for the largest IECC zone in the region.

How incentives are calculated
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``modification`` column sets how a row changes the AEO incentive.

* ``remove`` removes the incentive for the segment and takes priority over the other two types.
* ``replace`` sets the incentive to the value calculated below.
* ``extend`` applies only if no ``replace`` rows apply. It continues the highest AEO incentive available up to that year, with any increase set by ``increase pct``. If several ``extend`` rows apply, the one with the largest ``increase pct`` is used.

The value of a ``replace`` row is its ``rebate amount``, or ``credit pct`` as a percentage of installed cost. If a row has both, the rebate amount caps the credit. This value is then multiplied by ``applicable fraction``, the share of the state's stock or energy use that the program reaches.

Where several ``replace`` rows apply to one segment, their values are added together. For example, a measure that qualifies for a utility rebate of $500 with a fraction of 0.4 and for a statewide rebate of $1000 with a fraction of 1 receives $500 x 0.4 + $1000 x 1 = $1200.

Because all applicable rows are added, alternatives within one program, such as performance tiers, should not be entered as rows that a single technology can qualify for at the same time. Otherwise, a technology that meets the top tier also receives the lower tiers.

When a row applies to heat pumps for one of the heating or cooling end uses, Scout adds a zero-value copy of the row for the other end use. This prevents the row from combining with any AEO incentive for that other end use.

File format
~~~~~~~~~~~

Each row of the file represents one program for one set of states, building types, vintages, end uses, technologies, and customers. Scout reads some columns by position, so keep the columns in the order below.

.. list-table:: Columns in ``incentives.csv``.
   :header-rows: 1
   :widths: 25 75

   * - Column
     - Contents
   * - ``scenario``
     - Scenario that the row belongs to.
   * - ``description``
     - Program description and source.
   * - ``state(s)``
     - States that the row applies to, separated by commas. ``all`` means every state in the run, and ``USCA`` means the 21 U.S. Climate Alliance states that Scout models (all but HI).
   * - ``building type(s)``
     - Building types, separated by commas. ``all``, ``all residential``, and ``all commercial`` are expanded to the matching Scout building types. ``unspecified`` is ignored.
   * - ``building vintage(s)``
     - ``new``, ``existing``, or ``all``.
   * - ``end use(s)``
     - End uses, separated by commas. ``all`` matches any end use, and ``all fossil`` means heating, water heating, cooking, drying, and other.
   * - ``tech(s)``
     - Technologies, separated by commas. ``all`` matches any technology.
   * - ``fuel type(s)``
     - Fuel of the technology receiving the incentive. ``all`` means all four Scout fuels, and ``all fossil`` means natural gas, distillate, and other fuel.
   * - ``base fuel``
     - Fuel being replaced: one or more specific fuels separated by commas (for example, ``distillate, other fuel``), ``electricity``, ``all``, or ``all fossil``, which limits the row to fuel switching. If blank, the value of ``fuel type(s)`` is used.
   * - ``base fuel backup``
     - Whether the existing system may stay as backup: ``yes``, or ``no`` or blank.
   * - ``modification``
     - ``replace``, ``extend``, or ``remove``. Required.
   * - ``scope``
     - ``federal``, ``non-federal``, or ``all``. A blank or other value is read as ``all``. Used by the federal and sub-federal options of ``--incentive_restrictions``.
   * - ``ira``
     - Any value if funded by the IRA, otherwise blank.
   * - ``increase pct``
     - Percentage increase to apply to an ``extend`` row. If blank, 0.
   * - ``performance level``, ``performance units``
     - Minimum performance needed to qualify, or the maximum for units where a lower value is better.
   * - ``credit pct``
     - Credit as a percentage of installed cost.
   * - ``rebate amount``, ``rebate units``
     - Rebate value and units, which must match the units of the segment's cost data. ``$/home`` is treated as ``$/unit``.
   * - ``start year``, ``end year``
     - First and last years that the row applies. If blank, the row has no start or end limit.
   * - ``applicable fraction``, ``fraction notes``
     - Share of the state's stock or energy use that the program reaches, and the source of that share. A blank fraction is read as 1.
