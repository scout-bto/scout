# Populating cost/performance/lifetime data from BTB

`bss_meas_v2.xlsx` (sheet `meas_in`) is the curated spreadsheet that feeds
`meas_pkg_gen.py` (repo root) to generate Scout measure JSONs. Many rows
cite "Buildings Annual Technology Baseline. NREL, forthcoming" as the
source for their Energy Performance / Installed Cost / Lifetime values --
that dataset has since been published on OpenEI as the **2024 Buildings
Technology Baseline (BTB)** (https://data.openei.org/submissions/8342).
The three scripts here pull directly from the published BTB CSVs instead
of hand-transcribing values from a Google Sheet.

**Scope:** only technologies BTB explicitly covers with clear cost/
performance data -- HVAC, Water Heating, Lighting, Refrigeration, and
Cooking, both residential and commercial. Envelope (windows, walls,
infiltration) and electronics/MELs (laptops, TVs, smart speakers, etc.)
have no BTB coverage and are not touched by this workflow.

**Nothing here ever overwrites `bss_meas_v2.xlsx` directly.** The pipeline
ends in a separate reviewable file with a diff sheet, so a human can
sanity-check every proposed change before merging any of it back into the
curated original by hand.

## 1. Download the BTB data

```
cd scout/supporting_data/btb
python download_btb_data.py
```

Downloads the residential and commercial CSVs (from OpenEI submission
8342) to `raw/btb_residential.csv` and `raw/btb_commercial.csv`. That
directory is git-ignored (large, re-downloadable). Pass `--overwrite` to
re-download; otherwise existing files are left alone.

## 2. Build (and review) the technology crosswalk

```
python build_tech_crosswalk.py
```

Matches every Scout technology token used in `meas_in`'s `Baseline
Technology`/`Switched to Technology` columns against BTB's Display
Name/Component/Technology-Measure/Fuel Type text, using the rule table in
`MATCH_RULES` at the top of the script. Writes/updates `tech_crosswalk.csv`
(checked into git -- this is meant to be hand-curated over time, not
regenerated from scratch each run).

Each matched technology is expanded into the 4 `meas_in` efficiency tiers
(Ref. Case, Min. Efficiency, ESTAR, Best) using a default performance
"bound" (see `TIER_DEFAULTS`) -- **this default is a starting point for
review, not a validated result.** The bound sets which performance level is
used, and cost is then evaluated at that performance:

| Tier | `bound` | Performance | Cost |
|---|---|---|---|
| Ref. Case | Typical | BTB Typical | BTB cost regression at BTB Typical |
| Min. Efficiency, ESTAR | Existing | Left as-is in `meas_in` (set by a standard / ENERGY STAR) | BTB cost regression at the `meas_in` performance |
| Best | High | BTB High | BTB cost regression at BTB High |

All tiers use BTB's 2023 Reference values (2023 values are the same across
scenarios for nearly all technologies). Known limits:

- All 4 tiers currently draw from the *same* matched BTB Technology ID.
  Where BTB has a genuinely distinct higher-efficiency product (e.g. a
  condensing vs. non-condensing gas boiler), this script does not
  auto-detect and switch technology -- those cases surface as
  `needs_review` (ambiguous, multiple candidates) instead, or may need a
  manual crosswalk row pointing a specific tier at a different Technology ID.
- Breakthrough ("Brk.") measures are not BTB technologies, so they have no
  crosswalk rows (see "Breakthrough measures" below for their cost).

**Only 48 of the ~100 Scout technology tokens used in `meas_in` have an
authored rule** (see `MATCH_RULES`); the rest print a warning and are left
out of the crosswalk entirely. Add a rule to cover more.

Rows come out flagged `needs_review = True` (and no BTB id filled in) when:
- No BTB row matched the rule (`match_confidence = none`), or
- More than one BTB row matched (`match_confidence = ambiguous` -- the
  `notes` column lists every candidate found).

A token used by both residential and commercial measures (e.g. `HPWH`) has
a rule, and so crosswalk rows, for each sector; the populate step picks the
entry matching the `(R)`/`(C)` prefix of the measure's Name. Tokens that
only have the other sector's entry are left alone (except those deliberately
crosswalked across sectors, `CROSS_SECTOR_TECHS`).

Re-running this script only *adds* missing `(technology, sector, tier)` rows --
existing rows (including ones you've hand-corrected) are left alone. Pass
`--refresh` to recompute everything from scratch (discards manual edits).

## 3. Propose values and review the diff

```
python populate_meas_in_from_btb.py
```

For every `meas_in` row and every technology in it that has a
non-`needs_review` crosswalk entry matching that row's inferred tier
(parsed from the `Name` column), this looks up the matching BTB row
(technology + projection year + scenario) and computes what the Energy
Performance / Installed Cost / Lifetime values would be, converting units
where needed (see `unit_conversions.py` -- anything without a known
conversion rule is silently skipped here, not guessed at).

**Cost** starts from BTB's precomputed Mid installed cost, which is at
Typical performance, and is moved to the tier's performance using BTB's
retail-price regression (see "Installed costs" in `btb_doc.pdf`):

```
retail change = coef2_mid * (performance - typical) * unit_multiplier
installed     = installed_typical + installation_multiplier * retail change
```

This is the same as evaluating the full regression and applying the
installation multiplier/adder (the method of the "BTB Key Costs" sheet), but
always agrees with BTB at Typical. Per the documentation a technology uses
either a multiplier or an adder (an adder is a multiplier of 1 for this
purpose). The residential CSV gives the multiplier; the commercial CSV does
not, so it is recovered from each row's Low/Mid/High retail and installed
prices (this reproduces the sheet's commercial multipliers). Only regression
metric 2 is treated as the performance metric.

**Breakthrough measures.** "Brk." measures are assumptions, not BTB
technologies: their performance and lifetime are left alone. Their cost is
defined as half that of the current best technology, so once the Best
measures have their BTB costs, each Brk. cost is set to half its Best
counterpart's (the Name with "Brk." replaced by "Best", or
`BREAKTHROUGH_BASIS`; `(R) Brk. HP LFL` uses `(R) Best HP TS (Resist.)`).
An oil equipment removal in the Best cost is a fixed cost and is not
halved. Neither is the backup furnace in a dual-fuel ("Pt.") Best measure's
new-construction cost (see "Composite costs"): only the heat pump portion is
halved, and existing construction, which keeps the existing furnace, is
halved whole. The cost is cited to BTB.

**Source citations on unchanged values.** Values hand-copied from BTB
before it was published often equal the published values. Where a BTB value
matches but the row still cites the pre-release BTB (the "NREL, forthcoming"
citation, or BTB named in the notes with no Source Details), the source is
updated to the published citation anyway.

**Row guards.** Every row is considered except breakthrough measures (see
above). An installed cost is proposed only when:
- the row's `Cost Units` are `2023$/unit` or `2023$/kBtu/h` of heating,
  cooling, water heating or cooking capacity, or the same in 2022$ (see
  below);
- the cost is not a `$0` placeholder (a cost deliberately shared with a
  paired technology, or an airflow system anchored on the heating/cooling
  cost), unless the crosswalk turns a zero-cost add-on into a full service
  measure (see "Measure-level rows");
- the Cost Source Notes describe nothing that can't be rebuilt from BTB.

Per-kBtu/h costs are the whole-unit cost divided by a capacity in kBtu/h:
- *Heating, cooling, water heating*: BTB's Typical capacity (the "div
  capacity" columns of the BTB Key Costs sheet). The commercial gas storage
  water heater is described by volume, so it uses the 199 kBtu/h that the
  Key Costs sheet divides by (cell AG55; Scout assumes about 200 kBtu/h for
  a typical commercial gas water heater).
- *Cooking*: BTB's ranges have no capacity, only a Combined Idle Energy
  Rate. That is a standby rate, about twice as high for gas (10.35 kBtu/h)
  as for electric (1.4 kW = 4.78 kBtu/h), and Scout converts $/kBtu/h
  cooking to $/ft^2 with one factor for every fuel, so dividing by it would
  turn BTB's 1.3x electric-to-gas cost ratio into 2.8x. The commercial gas
  and electric ranges are therefore divided by the same ~2.6 kBtu/h EIA
  cooking capacity, which keeps BTB's per-unit cost ratios.
- *Commercial induction ranges*: BTB has no commercial induction range (its
  induction cooktop and wells are not comparable to a range with griddle and
  oven). `(C) Induction Range FS/TS` therefore take BTB's commercial electric
  range cost times EIA's ratio of High to Typical cost for that range
  (4353/4319 new, 4423/4388 existing), which keeps EIA's small premium on the
  same cost basis as the reference ranges.
- *Refrigeration* is not taken from BTB at all (see below).

2022$ rows are only replaced when the cell holds a single cost, or when
every technology in a multi-technology cell has a crosswalk entry (so all
its costs move to $2023 together); their `Cost Units` are then changed to
2023$ (BTB costs are $2023).
Costs that can't be evaluated at the tier's performance (e.g. kept
performance that can't be converted to the BTB metric) are skipped. Every
skip is logged in `BTB Diff` with its reason.

**Source notes and details.** Whenever the pipeline changes a performance,
cost or lifetime value from BTB it also updates that category's Source Notes
and Source Details, logging each in `BTB Diff`:
- Source Details gets the BTB citation ("2024 Buildings Technology Baseline;
  Moore, N., Wilson, E., Butrico, M., Langevin, J., & Ciraulo, R.; 2024; NA;
  https://data.openei.org/submissions/8342"), in the form the measure
  generator reads.
- Source Notes describes what was used (for example "BTB installed cost
  (mid estimate, 2023$) at high performance, divided by 90 kBtu/h"),
  including adders such as a backup furnace.
- If every entry in the cell came from BTB, the old source is replaced;
  otherwise BTB is added to the existing source (notes get the technologies
  listed, details get a second line), so entries that were not touched stay
  correctly cited.

**Composite costs** are rebuilt from BTB pieces, using the row's Cost Source
Notes:
- *Dual-fuel heat pump* ("also add retail cost of typical gas/oil furnace"):
  new construction = the heat pump plus BTB's typical gas (Furnace Gas-fired)
  or oil (Furnace Oil-Fired) furnace; existing construction = the heat pump
  alone, as the existing backup unit is kept.
- *Oil equipment removal*: existing construction of a residential "Other
  Fossil" full fuel switch (and of residential rows whose notes mention tank
  removal), and of a commercial one costed from residential systems (where it
  is divided by 36 kBtu/h like the rest of the cost), includes $1,744 (2023$)
  for demolition of the oil furnace or
  boiler with tank removal: EIA's national average of $1,675 (2022$) for
  oil furnaces and boilers ("Residential Technology and Fuel Switching
  Costs", tab "13 Space Heating Costs", Demolition Costs), converted to
  2023$ with annual CPI as Scout does, and cited alongside BTB. Demolition
  of gas and electric resistance heating is taken to be covered by BTB's heat
  pump retrofit cost. Any other commercial row whose notes mention tank
  removal would keep $1,030 (2023$) from the earlier 2015 EIA report; no
  current row does. Breakthrough measures carry the removal cost unhalved. In
  a cell costing several
  technologies, the removal is added to the heating equipment's entry only.
  It is not counted in the dual-fuel rows above, where the backup furnace is
  kept and so nothing is removed.
- *Electric boiler rows* ("switched to elec boiler"): the baseline boiler's
  cost, performance and lifetime entries describe the electric boiler
  switched to, so the cost comes from BTB's electric boiler and the
  performance and lifetime of those entries are left alone.

**Overrides** (optional crosswalk columns):
- `cost_at = Typical` evaluates the cost at BTB's Typical performance
  whatever the tier, and writes it even when the regression has no
  performance metric to move it along (used for the heat pump dryer, whose
  BTB cost regression falls as efficiency rises, and for residential
  induction ranges, whose regression is on volume only; without it the
  induction measures would be skipped and keep an older EIA cost below
  BTB's reference electric range).
- `keep_lifetime = yes` leaves the existing lifetime alone (used for the
  electric dryer, whose BTB lifetime of 22.3 years is judged implausible
  and flagged as a potential BTB issue).
- `lifetime_value` uses a given lifetime instead of BTB's (used for
  induction ranges: 11 years like the electric range, instead of BTB's 17).
- `perf_by_end_use` takes each end use's performance from a named BTB bound
  instead of the tier's bound, e.g. `heating: Upper Bound; cooling: Lower
  Bound`. Used for the gas-fired heat pump (`NGHP`, residential ID 95), whose
  single COP metric holds the cooling COP (0.7) as its Lower Bound and the
  heating COP (1.3) as its Upper Bound; its Typical and High (1.0) are only
  their average (per BTB's Notes). BTB has one gas heat pump product, so the
  Ref. Case and Best NGHP measures get the same COPs, matching the Scout
  baseline NGHP (heating 1.3, cooling 0.7). It applies to the `heating:` and
  `cooling:` keys of rows where NGHP is the technology or the one switched to.

**Commercial heat pump rows.** Commercial rows whose cost notes say "Uses
residential system costs and normalizes by typical capacity of residential
systems (36 kBtu/h)" take the residential ASHP entry for their *cost only*,
divided by BTB's 3-ton capacity (36 kBtu/h); their performance and lifetime
are left alone. Min. Efficiency and ESTAR rows are costed at the residential
tier performance (taken from the residential heat pump measures), not at the
commercial row's own values. Dual-fuel rows are recognized by "Pt." in the
Name, as well as by their cost notes: new construction adds the BTB furnace
(gas or oil, from "NG" or "Other Fossil" in the Name) and existing is the heat
pump alone. The other commercial heat pump rows (the "RTU" ones, costed per kBtu/h
from commercial rooftop heat pumps) take BTB's standard RTU Heat Pump (7.5
tons = 90 kBtu/h; the cold climate version is not used) for cost only,
evaluated at the IEER of each tier from EIA's "Updated Buildings Sector
Appliance and Equipment Costs and Efficiencies" report (p. 139, 2023):
Min. Efficiency 14.25 (typical), ESTAR 15.3 (ENERGY STAR v4.0), Best 20.3
(`RTU_TIER_IEER`). Their COPs (3.4, 3.5, 3.7) are EIA's values for the same
tiers and are left as they are; dual-fuel rows do not add a furnace.

**IEER** is treated like the other Btu/Wh efficiency metrics (divided by
3.412), so rooftop unit cooling performance can be updated from BTB.

**Other rules.** Commercial rows that represent a residential-type furnace
in a commercial setting (their cost notes say "residential furnaces") use the
residential furnace's BTB entry for `oil_furnace` and `gas_furnace`, with the
cost divided by the typical residential capacity (36 kBtu/h), not the furnace's
own capacity (105 kBtu/h oil, 80 kBtu/h gas). Scout converts $/kBtu/h heating
to $/ft^2 with one factor for every technology, so dividing these rows and the
heat pumps they compete with by the same capacity keeps BTB's per-unit cost
ratios.

**Refrigeration uses EIA entirely.** The commercial refrigeration
technologies (reach-in freezers and refrigerators, supermarket display cases,
walk-in freezers and refrigerators, beverage merchandisers, ice machines,
vending machines) have no BTB rules. BTB describes them by volume, area or
ice output rather than capacity, and EIA's report "Updated Buildings Sector
Appliance and Equipment Costs and Efficiencies" (Appendix C) gives each one's
cost, cooling capacity and lifetime, so using EIA throughout avoids mixing
sources and dollar years (EIA is 2022$) within a measure. The zero-cost
reference-case measure `(C) Ref. Case Refrigeration` becomes a full service
measure with EIA's typical retail (new) and total installed (existing) costs
per kBtu/h (`EIA_REFRIGERATION_COST`) and EIA's lifetimes
(`EIA_REFRIGERATION_LIFETIME`: 10 years, except ice machines 8.5 and vending
machines 13.5); `(C) Best Refrigeration` already holds EIA's High values.

**Measure edits.** `MEASURE_EDITS` in `populate_meas_in_from_btb.py` lists
edits to specific measures that came out of review and are not derived from
BTB: the best heat pump dryer measures lose "120V" from their Name and
Description (no 120V products are on the market), and the fuel switch
measure gets `240V circuit: true` for its Electrical Upgrade Costs; and the
commercial ground source heat pump's cooling COP is set to 6.33 (EIA's EER of
21.6, p. 141, divided by 3.412) because BTB has no cooling efficiency for it
(its heating COP comes from BTB through the crosswalk). They are
applied to the proposed workbook and logged in `BTB Diff`. Renaming a
measure also means regenerating its file under `ecm_definitions/` and
updating the exported `meas_in.csv`.

**Measure-level rows.** Measures whose baseline technology is the
placeholder `all` have no technology to match on, so the crosswalk has rows
keyed by the measure's exact `Name` (the residential and commercial gas
water heater measures, the commercial gas/electric range measures, and the
residential reference-case electric range add-ons). A row with
`measure_type = full service` also changes a zero-cost reference-case
add-on to a full service measure carrying the BTB cost.

A cell holding one bare value (e.g. `2.3`, or `new: X; existing: Y` with no
technology name) is only updated for the row's single Switched-to
technology (or the Baseline technology if there is no switch), never for
the other technologies in the row. Likewise, in a row that switches
technology, a cell keyed by end use (`heating: X; cooling: Y`) holds the
switched-to technology's performance, so only that technology's BTB value
is written to it, never a baseline technology's (e.g. a furnace's AFUE is
not written to a heat pump's heating COP).

Writes `bss_meas_v2_btb_proposed.xlsx` (git-ignored, not meant to be
committed) containing:
- A copy of `meas_in` with proposed values substituted in for just the
  resolved technology/column combinations -- everything else in a shared
  cell (other technologies, formatting, unrelated columns) is left
  byte-for-byte as it was.
- A `BTB Diff` sheet: one row per changed cell, with the old value, the
  proposed new value, and the matched BTB technology/scenario/year, so
  you can judge each change before copying it into the real file.

**Known gotcha:** a cost of exactly `$0` for a technology in the original
sheet usually means its cost was deliberately zeroed out because it
shares physical equipment with a paired heating/cooling technology in the
same row (e.g. a heat pump's cost entered once under "heat" and zeroed
under "cool" to avoid double-counting). The script recognizes this pattern
and leaves those cells alone (logged in the diff as `(skipped)` with a
note) rather than reintroducing a double-count -- but double-check any
row where this fires, since it's a heuristic, not a certainty.

## Known issues in the BTB data

A running list of places where the BTB data look wrong and the pipeline
departs from them, to be sent to the BTB team for review once the work is
done (see `btb_doc.pdf` for the authors; dataset:
data.openei.org/submissions/8342). Each is marked where it applies: a note on
the `tech_crosswalk.csv` rows, and a note in the `BTB Diff` sheet on the
affected cell. Add new issues here as they come up.

Flagged in review (decision taken):

| BTB entry | What is wrong | What we do |
|---|---|---|
| Clothes Dryer Electric (residential ID 14) | Lifetime 22.33 years, implausibly long | Keep the existing 13 (`keep_lifetime = yes`) |
| Clothes Dryer Heat Pump (residential ID 17) | The CEF cost coefficient is negative (-4.67), so cost falls as efficiency rises: Typical (CEF 5.45) is $1,595 but BTB's High (CEF 11) would be $1,569 | Use the Typical cost for every tier (`cost_at = Typical`) |
| Beverage Merchandisers - Standard (commercial ID 30) | Lifetime 31 years; EIA's Appendix C gives 10 | Not used: refrigeration measures use EIA entirely |
| Commercial Ice Machine Standard (commercial ID 18) | Lifetime 21 years; EIA's Appendix C gives 8.5 | Not used: refrigeration measures use EIA entirely |
| Heat Pump Gas-fired (residential ID 95) | One COP metric for heating and cooling: Lower Bound 0.7 is the cooling COP, Upper Bound 1.3 the heating COP, and Typical and High (1.0) are their average (BTB's Notes) | Heating from the Upper Bound, cooling from the Lower Bound (`perf_by_end_use`) |
| Cooking Range Electric / Gas / Induction (residential IDs 27 / 28 / 29) | Lifetimes 11 / 15 / 17 years. Gas matches EIA (15) but electric differs from EIA (17), and induction lasting longer than an electric resistance range is not credible | Use 11 for electric (BTB's value) and for induction (`lifetime_value = 11`) |
| (none: BTB has no residential electric boiler) | Residential electric boiler rows would match `resistance heat` to Furnace Electric Resistance (residential ID 90: COP 1.0, lifetime 23) and their `boiler (NG)` / `boiler (distillate)` cost keys, which hold the electric boiler's cost, to the gas or oil boiler's BTB cost (IDs 9 / 8) | Leave `(R) ... Elec. Boiler ...` rows entirely as-is, keeping EIA's values (`keeps_eia_values`) |

Observed while building the pipeline, not yet reviewed:

| BTB entry | Observation |
|---|---|
| Boiler Oil (residential ID 8) | The precomputed retail price ($3,767) differs from the price its own regression gives ($3,982); installed costs follow the former |
| Commercial Ground Source Heat Pump (commercial ID 10) | Its Notes say "There is no available efficiency data" and "Typical retail price refers to the total installed cost"; only Heating COP is given |

## After reviewing

There is currently no automated "apply" step. The BTB values stay proposals
(`bss_meas_v2_btb_proposed.xlsx`, which is git-ignored) until they are
accepted and copied into `bss_meas_v2.xlsx`, so this work does not itself
change `meas_in.csv` or the measure JSON files.

Do the following after merging into the branch that holds the current measure
set, not before: `meas_in.csv` and the JSON files in `ecm_definitions/` are
edited on that branch too, so regenerating them from an older copy would
conflict on nearly every file.

1. Copy the accepted values from the proposed workbook into
   `bss_meas_v2.xlsx` by hand. The proposed workbook already carries the
   matching Source Notes/Details (see "Source notes and details" above), so
   copy those cells together with the values they describe.
2. Export the `meas_in` sheet with Excel's "CSV UTF-8 (Comma delimited)" to
   `ecm_definitions/meas_pkg_gen_io/inputs/meas_in.csv`. Export through Excel
   rather than a script, because some cells are formulas (for example
   `=1-(397/510)`) and the proposed workbook has lost their cached values.
   The export will also pick up other edits made to the workbook since the
   last export (for example Market Entry Year or Author Details), so review
   the `git diff` to tell them apart from the BTB changes.
3. Run `python meas_pkg_gen.py` from the repository root to regenerate the
   measure JSON files, and copy them into `ecm_definitions/`.
4. The two heat pump dryer measures were renamed (`(R) Best 120V HP Dryer
   FS/TS` to `(R) Best HP Dryer FS/TS`), so delete the old-named JSON files
   in `ecm_definitions/`.
