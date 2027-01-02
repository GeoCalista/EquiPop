# EquiPop rulings

**The method decisions in force: what EquiPop must compute or refuse, and why.**
A ruling is decided by the method lead (today John Östh) and changes only through a method decision. Code that contradicts a ruling is a defect, even when every test passes.

*Started 12 November 2026 at 1.64.1 from BACKLOG.md and the handovers (now in `docs/archive/`). Each entry names where it was decided.*

---

## How a ruling is made or changed

1. **Open a method-decision issue** (template in `.github/ISSUE_TEMPLATE`). State the rule today, the rule proposed, a worked example, and which numbers change.
2. **The method lead decides.** A decision in a meeting or an email counts once it is written here.
3. **Record it here**, in the same pull request that builds it:
   - give it the next number;
   - name a test that fails if the rule is broken;
   - write the BACKLOG entry for the work.
4. **Never renumber, never delete.**
   - A changed ruling gets an *Amended* line.
   - A replaced ruling gets the status *Superseded by R-nn*.
   - A declined proposal stays as *Ruled out*, so the next person to have the idea finds the answer here instead of raising it again.

`tests/test_rulings_register.py` keeps this file honest. Every ID is unique and in the index below, every status is one of the six listed, every BACKLOG number cited exists, and every test named under *Pinned by* exists.

**Each entry:** *Rule*, what the code does. *Why*, the reason, in the decider's words where we have them. *Source*, where it was decided. *Pinned by*, the test that fails if the rule is broken (*none yet* is a to-do). *Status*, one of:
- **In force**
- **In force, not yet built**
- **Ruled out** (a proposal declined)
- **Superseded by R-nn**
- **On ice** (the method lead has looked, and decides later)
- **To confirm** (the record is unclear and the method lead should look)

## Index

| ID | Ruling | Status |
|---|---|---|
| R-01 | k counts people, so a population is never negative | In force |
| R-02 | The ring that crosses k: proportional share by default | In force |
| R-03 | Self-potential: three choices, the full radius by default | In force |
| R-04 | A place is its own neighbour unless the user says otherwise | In force |
| R-05 | Dist_k is the outer edge of the accepted ring | In force |
| R-06 | A radius run reports no distance | Ruled out |
| R-07 | k or a radius: either may be empty, not both | In force |
| R-08 | Decay does not choose the neighbourhood | In force |
| R-09 | Large runs: correctness before speed | In force |
| R-10 | Missing values: excluded, and the share divides by the observed | In force |
| R-11 | Rows outside the reference count as nobody but still get results | In force |
| R-12 | A treatment holds counts of people | In force |
| R-13 | A group larger than its population is reported, not refused | In force |
| R-14 | Anything may be a weight | In force |
| R-15 | The first population choice counts a filled count field | In force |
| R-16 | k is a whole number of people; "1,000" is refused | In force |
| R-17 | Any positive cell size, fractions included | In force |
| R-18 | Percentiles are interpolated, never stepped | In force |
| R-19 | No warning about few distinct values | Ruled out |
| R-20 | MLD refuses a zero; the group split has a minimum size | In force |
| R-21 | Segregation profiles weigh people by default | In force |
| R-22 | Decay curves use half-life, as published | In force |
| R-23 | "No decay" means no decay | In force |
| R-24 | A diagonal step costs √2 | In force |
| R-25 | An empty friction value means no obstacle | In force |
| R-26 | A barrier is charged once per class, not per feature | In force |
| R-27 | Vectors are converted; rasters and missing systems are refused | In force |
| R-28 | Projection from degrees is for the beginner, and says what it did | In force |
| R-29 | Wide data in one zone gets a note and carries on | In force |
| R-30 | The working frame is chosen by extent | Ruled out |
| R-31 | One engine, many doors: a rule lives once | In force |
| R-32 | Existing result fields: overwrite, stop or keep both | In force |
| R-33 | Every run leaves a record where the user can find it | In force |
| R-34 | Words, not numbers, in every door | In force |
| R-35 | One QGIS plugin, 3.38 to 4.x, advanced tools shown on request | In force |
| R-36 | In Stata, if/in choose who gets results, not who counts | In force |
| R-37 | Demographic indices are bare ratios | In force |
| R-38 | Age bands above 90 fold into 90+, and the run says so | In force |
| R-39 | A user's own index is computed as given, its gaps written down | In force |
| R-40 | Mortality from year differences: never clamp the negatives | In force, not yet built |
| R-41 | A decayed denominator reports its effective sample size | In force, not yet built |
| R-42 | Life expectancy below age 60 is built, and flagged unreliable | In force |
| R-43 | No value-statistics door in the main Stata command | Ruled out |
| R-44 | No friction or slope in the main Stata command | Ruled out |
| R-45 | No disclosure-control profile | Ruled out |
| R-46 | Anything that touches the network produces files and stops | In force |
| R-47 | Provider knowledge lives apart from the tool | In force |
| R-48 | Demography as a separate package | On ice |
| R-49 | A correctness fix ships at once | In force |
| R-50 | Dead code is deleted, not commented out | In force |
| R-51 | The sample data stays as it is until a publication leans on it | In force |
| R-52 | A trip's start and end squares count as ordinary ground | In force |
| R-53 | Pixels count as mass through one chain: value, base, treatment, hectares, analysis cell | In force |
| R-54 | A place with nobody in it does not move anyone's distance | In force |
| R-55 | Mass inside a cell is spread evenly over the cell's real area | In force |
| R-56 | Who goes where: one queue of equal groups in a random order, full is full | In force |
| R-57 | A friction source is ground, obstacle or way | In force |
| R-58 | No cell is faster than a hundredth of a round | In force |
| R-59 | A raster in degrees is used as it is: its pixels keep their values and true areas, and only their centres move | In force |
| R-60 | A person on no pixel gathers the first pixel within that pixel's own disc | In force |
| R-61 | A point counts in one area per level: inside it, else the first whose border it is on, else the nearest | In force |
| R-62 | An area reports per person, with tool 2's statistics, and hides them below a threshold while keeping N | In force, amended 28 Nov 2026 |
| R-63 | What leaves the computer through the MCP server: descriptions and summaries, never rows; results to a new file; only allowed folders, never an archive | In force, amended 528, 539, 544, 568 and 590 |
| R-64 | Tool 1b's hexagons: a point counts in the one hexagon it lies in - EquiPop's own of a width, or H3 at a resolution - and only hexagons that hold a point are made | In force |
| R-65 | A day (tool 7b): tier 1 first, from home, for its hours; a stop between two anchors costs the detour and must fit in the free time of its slot; a timetable; at home outside the tier-1 hours, the way there taking no time; days weighed 5:2; runs are possible worlds | In force, amended 536 and 540 |
| R-66 | Layers onto a grid (tool 3c): one row per grid cell, the layer's classes as columns | To confirm |
| R-67 | Tool 3c's table holds every cell with people or with something of a listed class, and what a cell lacks is a real 0 | To confirm |
| R-68 | Tool 3c makes one column per class the user lists, never one per class the layer happens to hold | To confirm |
| R-69 | Another layer goes into the same table as new columns: the old columns stay, a new cell gets 0 in them, and no name is used twice | To confirm |
| R-70 | Point layers into one layer (tool 3d): one row per point, and nothing counted or added up | In force |
| R-71 | Tool 3d writes a new layer and leaves the layers it merges as they are; another layer is added later by merging the result with it | In force |
| R-72 | Tool 3d's result is in the first layer's coordinate system, whatever systems and file types the layers have | In force |
| R-73 | In tool 3d's result a number that a point's own layer does not have is 0, and a text is empty | In force |
| R-74 | A field name that two layers have gets its layer's short name in front in both, and a column `layer` says which layer a row came from | In force |
| R-75 | A typed group counts in the reference's count field, unless the user chooses one per row | In force |
| R-76 | A typed group that is 0 in every row is written so, with a warning that says why | In force |
| R-77 | A missing code is taken out of groups and values, never out of the population | In force |
| R-78 | The accessibility engine refuses a negative demand and a negative supply | In force |
| R-79 | In the accessibility engine, no number given is zero and the row stays | In force |
| R-80 | A value that can be zero or negative is split by its variance; no safe log is offered | In force |

---

## A. The neighbourhood

### R-01 · k counts people, so a population is never negative
**Rule.** A neighbourhood is grown outward from its origin until it holds k of the population (the weight column), not k points. A negative population is refused by every machine.
**Why.** With a negative weight the running total can rise, fall and cross k several times, so "the radius at which k was reached" has no answer. John: "negative population is refused and for a good reason."
**Source.** BACKLOG 351 (v1.51.2); 566 (the effort engines, friction and slope, had not checked).
**Pinned by.** `tests/test_review_1_51.py::test_f2_a_negative_population_is_refused_by_both_machines`, `tests/test_inputs_in_every_engine.py::test_what_cannot_be_true_is_refused_by_every_engine`
**Status.** In force.

### R-02 · The ring that crosses k: proportional share by default
**Rule.** The ring of cells that crosses k is taken in one of three ways:
- *whole*: the whole ring, as before 1.30;
- *proportional*: the same fraction of each cell, so N_k is exactly k. This is **the default**, in every door and for effort runs too;
- *sampled*: whole cells drawn one at a time in seeded order. It reproduces the original 2014 method, and is for the point estimate, not for a spread. Stata refuses it by name.

**Why.** John: "the original EquiPop was developed to counter the overshoot effects so this is not a wish. We have to manage this." At a sharp group boundary the whole ring gave a share of 0.20 where the proportional share gives 0.02.
**Source.** BACKLOG 99 (v1.30); HANDOVER_7; HANDOVER_11 §3.
**Pinned by.** `tests/test_overshoot_doors.py::test_2_the_qgis_default_is_the_engines_default`, `tests/test_stata_boxes.py::test_sampled_is_refused_by_name_not_ignored`
**Status.** In force.

### R-03 · Self-potential: three choices, the full radius by default
**Rule.** The people in the origin's own cell are placed at a distance. There are three choices: 0; 0.71 (the median, 2^-0.5); and 1, the radius at which the cell's own people reach k. The default is 1. Choice 0 reproduces pre-1.29.5 numbers exactly.
**Why.** Without it, Dist_k is 0 wherever a cell alone holds k, and the distance says nothing.
**Source.** HANDOVER_6 (v1.29.5); HANDOVER_11 §3 (three choices, John's correction).
**Pinned by.** `tests/test_rungs.py::test_the_middle_choice_really_is_the_median`
**Status.** In force.

### R-04 · A place is its own neighbour unless the user says otherwise
**Rule.** Two rules: *include* (i = j), the default, and *exclude* (i ≠ j), chosen by name (`originrule()` in Stata, a dropdown in the GIS doors).
**Why.** Include is what the 2014 software did. On John's Los Angeles data, 78,208 blocks, EquiPop 1.47 matched the 2014 file to seven decimals, with a mean share of 0.2752264.
**Source.** BACKLOG 290 (v1.47.6).
**Pinned by.** `tests/test_selfrule.py::test_the_default_is_to_include_the_origin`
**Status.** In force.

### R-05 · Dist_k is the outer edge of the accepted ring
**Rule.** Dist_k is the maximum straight-line distance to the accepted ring, in effort runs too, and does not depend on the order of the input rows. A median distance would be a column of its own (MedDist_k, ruled in and not built, BACKLOG 100), never folded into Dist_k.
**Why.** One column meaning two things is the silence this project keeps catching.
**Source.** BACKLOG 115 (v1.29.5), 100.
**Pinned by.** `tests/test_selfpot.py::test_effort_distance_does_not_depend_on_row_order`
**Status.** In force.

### R-06 · A radius run reports no distance
**Rule.** A run by radius reports N_r and shares, and no distance: not the radius itself, not the mean distance, not the furthest neighbour.
**Why.** John: "radius is radius and good enough so let us not persue neither (a) or (b)". The radius is the neighbourhood's definition, so a run owes no second description of it.
**Source.** BACKLOG 203 (session 12).
**Pinned by.** none yet
**Status.** Ruled out (a mean or furthest distance for radius runs).

### R-07 · k or a radius: either may be empty, not both
**Rule.** Both boxes are optional; a run needs one of the two and is refused, before it starts, with neither.
**Why.** John: "no need to restrict missing k, think that there may be only r".
**Source.** BACKLOG 305 (v1.47.8).
**Pinned by.** `tests/test_arcgis_stub.py::test_pro_refuses_a_run_with_neither_k_nor_r`
**Status.** In force.

### R-08 · Decay does not choose the neighbourhood
**Rule.** k is counted without decay; decay then weights the people found. The decayed totals are reported and are never larger than k. Decay alone, without k or a radius, is not a run.
**Why.** John: "the k-values should aim for a NON-DECAYED k. i.e. if k=300 is requested, the 300 nearest population is the right call - the decayed populations should be reported and are always ... smaller than k".
**Source.** HANDOVER_11 §3 (v1.40); BACKLOG 186.
**Pinned by.** `tests/test_decay_at_k.py::test_the_decayed_population_is_always_smaller_than_k`
**Status.** In force.

### R-09 · Large runs: correctness before speed
**Rule.** In tiled and continental runs, a ring cut by the edge of the fetched window is completed by widening the window. It is never treated as a whole ring.
**Why.** John: "continental and possibly global, so correctness over speed."
**Source.** BACKLOG 207; HANDOVER_13.
**Pinned by.** none yet
**Status.** In force.

## B. Who counts, and how much

### R-10 · Missing values: excluded, and the share divides by the observed
**Rule.** A declared missing code becomes ordinary missing; why a value is missing does not matter. For a group, a missing value counts as zero in T, and the share divides by the people whose value is usable: of 400 people with 60 unknown, R divides by 340, never by 400. N_k and Dist_k are unchanged. A blanked case still counts towards k and still gets its own row of results. A missing continuous value is left out, and Nv_ says how many values were used.
**Why.** John: "the cause is unimportant, but the possibility to dismiss/exclude those values would be of importance ... it could still be the placeholder for results - it just doesn't contribute self". Dividing by 400 quietly assumes the 60 were not in the group.
**Source.** BACKLOG 168 (v1.32), 480 (effort engines, v1.63.8); BACKLOG.md's v1.21.0 notes.
**Pinned by.** `tests/test_missing_codes.py::test_a_share_divides_by_the_observed_part_not_by_everybody`, `tests/test_missing_codes_stata.py::test_a_blanked_case_still_counts_as_people_towards_k`
**Status.** In force.

### R-11 · Rows outside the reference count as nobody but still get results
**Rule.** A row outside the reference population counts as zero people: it is nobody's neighbour. It still gets its own results, unless the user chooses "leave their results Null". The same holds for a place with zero weight in Stata's `[fweight=]`.
**Why.** John's rule since 1.22.2, made "an active choice". On zero weights: "they shall have results".
**Source.** BACKLOG 83 (v1.29.2), 192 (v1.40.4); BACKLOG.md's v1.22.2 notes.
**Pinned by.** `tests/test_geopackage.py::test_rows_outside_the_reference_still_get_their_own_results`, `tests/test_geopackage.py::test_a_row_outside_the_reference_is_nobody_s_neighbour`
**Status.** In force.

### R-12 · A treatment holds counts of people
**Rule.** A treatment column holds the number of people of the group at that point, in every door. The old reading, a 0/1 flag multiplied by the population, is available by name (`treatmode(flags)`). Impossible combinations are refused: a flag outside 0 to 1, or counts with no population.
**Why.** It matches the help and both GIS doors. Counts read by the flag rule gave a share of 3000%.
**Source.** BACKLOG 179 (v1.37.1), 475 (`equipop_run`, v1.63.8), 566 (the effort engines had not checked; a negative count ran when no population was given); HANDOVER_11 §3.
**Pinned by.** `tests/test_treatment_contract.py::test_the_reviewers_case_now_gives_the_arithmetic_the_help_promises`, `tests/test_treatment_contract.py::test_counts_without_a_population_are_refused`, `tests/test_inputs_in_every_engine.py::test_what_cannot_be_true_is_refused_by_every_engine`
**Status.** In force.

### R-13 · A group larger than its population is reported, not refused
**Rule.** T_k may exceed N_k. The run reports it, with the ratio, and carries on.
**Why.** John: "not a cause for reject - it is the choice of the user - we should be able to have ratios on the basis of say 77/66". R = T/N is a ratio, and its numerator was never required to be a subset of its denominator. An example is economically active persons per household.
**Source.** BACKLOG 328 (v1.49.1).
**Pinned by.** `tests/test_treatment_contract.py::test_a_group_larger_than_its_population_is_reported_not_refused`
**Status.** In force.

### R-14 · Anything may be a weight
**Rule.** No restriction on what column is the population; the run says which column it used.
**Why.** John: "there might be rasters that have an odd composition that still are valid to run - users of EquiPop are mostly academics, and would understand the problems".
**Source.** BACKLOG 219.
**Pinned by.** none yet
**Status.** In force.

### R-15 · The first population choice counts a filled count field
**Rule.** The first reference choice reads "every point counts as one - or as the value in the count field, if filled", in both GIS doors. Pro shows the count box on it.
**Why.** John: "let us state not that each point counts as one but each point counts as one or as the value stated below". This moves nobody's numbers.
**Source.** BACKLOG 485 (v1.64.0).
**Pinned by.** `tests/test_pro_hidden_boxes.py::test_a_count_field_on_the_first_rung_is_said_plainly`
**Status.** In force.

### R-16 · k is a whole number of people; "1,000" is refused
**Rule.** A k typed with a thousands separator ("1,000", "1.000") is refused and named, never read as 1. A radius keeps its decimal comma ("500,5" metres).
**Why.** John: "yes - in the next round we should refuse 1,000 - and good to keep it for radii". A wrong answer that completes is worse than an error.
**Source.** BACKLOG 375 (v1.53.2), 320.
**Pinned by.** `tests/test_k_reading.py::test_a_thousands_separator_in_k_is_refused_and_named`, `tests/test_k_reading.py::test_a_radius_keeps_its_decimal_comma`
**Status.** In force.

### R-17 · Any positive cell size, fractions included
**Rule.** The cell size may be any number above zero, 2.5 m or 0.1 m included, in every door. A suspicious size is warned about, never reinterpreted.
**Why.** John: "as determined earlier". Fractions were refused only while integer cell centres made the spacing uneven, and that reason is gone.
**Source.** BACKLOG 445 (v1.63.0), replacing 155.
**Pinned by.** `tests/test_fractional_cells.py::test_effort_potential_and_fca_scale`
**Status.** In force.

## C. Statistics

### R-18 · Percentiles are interpolated, never stepped
**Rule.** A median or percentile is the average value of one person's width of the population, sorted by value, at position (n − 1)q. For whole people that is the usual interpolated percentile; it holds for fractions of a person too.
**Why.** John's reason: EquiPop already averages the two middle values for an even count, which is linear interpolation, so interpolating everywhere is the consistent rule. The 1.64.0 repair keeps it for gridded populations.
**Source.** BACKLOG 118 (v1.31), 484 (v1.64.0); HANDOVER_8.
**Pinned by.** `tests/test_wstats.py::test_the_median_moves_smoothly_as_a_ring_is_swallowed`
**Status.** In force. *Amended 11 November 2026 (484): repaired for rows of less than one person.*

### R-19 · No warning about few distinct values
**Rule.** A value statistic over data with few distinct values (block-group incomes copied onto blocks) runs without a warning.
**Why.** John: "no need, the users will either know what they test or understand statistics better than using it with too few distinct values." The observation stays true: a Gini over copied values measures dispersion between areas.
**Source.** BACKLOG 170 (declined at v1.34).
**Pinned by.** none yet
**Status.** Ruled out (the warning).

### R-20 · MLD refuses a zero; the group split has a minimum size
**Rule.** MLD refuses a zero value and names Theil, which is defined at zero. The between/within split is reported only for groups of at least the minimum size (30 by default, settable). Below it, or with one group, the split columns are empty, not zero. The split is ex ante only for now.
**Why.** Replacing zeros makes the replacement the answer: MLD then depends on the currency unit. Between-group inequality is biased upward in small groups.
**Source.** BACKLOG 405 (v1.55.0); 588 (1 January 2027: a "safe log" asked about and not adopted - measured, it fails the same way); R-80 is what is offered for a value that can be zero or negative.
**Pinned by.** `tests/test_decompose.py::test_mld_refuses_a_zero_and_names_theil`
**Status.** In force.

### R-21 · Segregation profiles weigh people by default
**Rule.** `seg_profile` weighs every person's neighbourhood once, so isolation at k is the 2015 paper's SI. Weighing every place once is an option.
**Why.** John: "should 1|2 be an option for the user to decide, with 1 as default?" - yes.
**Source.** BACKLOG 443 (v1.63.0).
**Pinned by.** `tests/test_segregation_weighting.py::test_people_is_the_default_and_counts_people`
**Status.** In force.

## D. Distance, decay and effort

### R-22 · Decay curves use half-life, as published
**Rule.** A decay distance is a half-life: the median splits the area under the curve. This is the method of Östh, Lyhagen & Reggiani (2016) and of old EquiPop. The choice of reading appears only for curves where the two readings differ (expnormal, expsqrt, lognormal); for negexp they coincide.
**Why.** It is what the paper advocates, it matches what users hold (a survey median), and it restores the published method.
**Source.** BACKLOG 317 (v1.48.0).
**Pinned by.** `tests/test_equipop.py::test_decay_half_life_splits_the_area`
**Status.** In force.

### R-23 · "No decay" means no decay
**Rule.** With no decay curve chosen, a filled half-life field or self-calibration box stops the run; it is not quietly run as negexp. In Stata, `equipop_run` refuses `halflife()` outside fca.
**Why.** John: "it should not - let us block that".
**Source.** BACKLOG 486 (v1.64.0), 490 (v1.64.1).
**Pinned by.** `tests/test_pro_no_decay.py::test_no_decay_with_a_half_life_box_filled_is_refused`, `tests/test_stata_run_options.py::test_an_option_the_engine_does_not_read_is_named`
**Status.** In force.

### R-24 · A diagonal step costs √2
**Rule.** On an effort grid a diagonal move costs √2 times a straight one, so open ground measures octile distance, not Chebyshev.
**Why.** John: "a step is a step" was never a considered choice. He ruled it a clean break, with a loud MANUAL row, rather than a setting.
**Source.** BACKLOG 139 (released with v1.30).
**Pinned by.** `tests/test_menu.py::test_tau_flat_grid_is_octile_disc`
**Status.** In force.

### R-25 · An empty friction value means no obstacle
**Rule.** A cell costs 1 + friction. An empty friction value is 0, and the run says how many features carried each value. A friction field empty everywhere is refused.
**Why.** John, after 735,098 OSM roads: "perhaps we should allow missing values and assign these the default = 0 value automatically." An all-empty field is the forgotten field, not a landscape.
**Source.** BACKLOG 312 (v1.47.12).
**Pinned by.** none yet
**Status.** In force.

### R-26 · A barrier is charged once per class, not per feature
**Rule.** A cell crossed by several features of the same class is charged once for that class.
**Why.** OSM cuts one street into a new record wherever a tag changes, so charging per feature charges one street many times.
**Source.** BACKLOG 298, 306 (v1.49.0).
**Pinned by.** none yet
**Status.** In force.

## E. Coordinates

### R-27 · Vectors are converted; rasters and missing systems are refused
**Rule.**
- Vector layers are converted into the analysis's coordinate system as they are read.
- A raster (elevation or barrier) in another system is refused, never resampled.
- A barrier or raster with no coordinate system is refused, never assumed. A table of coordinates with none declared runs, and says so in capitals (NO COORDINATE SYSTEM).

**Why.** John: "vector projected on read, DEM should not, add a loud error to that; no crs should not be silent - a loud error there". Transforming a coordinate is exact; resampling a raster is an analytical choice that belongs to the user.
**Source.** BACKLOG 313 (v1.47.12), 466 (v1.63.8).
**Pinned by.** `tests/test_pro_crs_per_run.py::test_a_barrier_raster_in_another_system_is_refused`, `tests/test_pro_crs_per_run.py::test_a_barrier_with_no_coordinate_system_is_refused`
**Status.** In force.

### R-28 · Projection from degrees is for the beginner, and says what it did
**Rule.** Stata's `project` option turns degree coordinates into one UTM zone, without a new dependency. The output names the EPSG code. The projection refuses rather than guesses outside the degree envelope or beyond 84°N/80°S. Coordinates that look like degrees get a warning when no projection was asked for, never an automatic projection.
**Why.** John: "for professional spatial analysts, this function is not needed ... However, for the unexperienced stat and econ people that are not trained to think beyond lat/long, a simple function to generate good-enough projections are what is needed ... (i.e. EPSG code for UTM would be enough)".
**Source.** BACKLOG 177 (v1.37); HANDOVER_11 §3.
**Pinned by.** `tests/test_stata_projection.py::test_projection_returns_metres_and_names_the_zone`, `tests/test_stata_projection.py::test_degrees_are_warned_about_when_project_is_not_given`
**Status.** In force.

### R-29 · Wide data in one zone gets a note and carries on
**Rule.** Data wider than one UTM zone is still projected to one zone, with a note saying so; it is never refused. The help mentions single-zone distortion briefly.
**Why.** John: "the bespoke neighbourhood departs from the nearest k-neighbours, it becomes almost impossible to find a situation where an erroneous nearest neighbour is selected before the true nearest ... (i.e. for me it is the risk of counting the wrong cafe in Lyon/France from Oslo)".
**Source.** BACKLOG 178 (v1.37), 171.
**Pinned by.** none yet
**Status.** In force.

### R-30 · The working frame is chosen by extent
**Rule.** The GIS doors choose the working frame by the data's extent, not by its file format:
- under 6° of longitude, auto-project;
- 6° to 20°, project with a warning giving the measured scale error;
- beyond 20°, WGS84 with great-circle distances in metres.

**Why.** A great-circle distance gives true metres from degrees, so k, radii and Dist_k keep their meaning.
**Source.** BACKLOG 93 (v1.29.3).
**Pinned by.** none yet
**Status.** Ruled out, for now. John, 12 November 2026: "no I don't think - but there might be exceptions - selections work so the area of use can be selected - for very large areas (i.e. several countries and such) a working frame might be practical, but I don't think we need to stress it - keep it as is for now." The user chooses the area by selecting it; a frame for areas of several countries may come back as a proposal.

## F. What the doors do

### R-31 · One engine, many doors: a rule lives once
**Rule.** Every decision a door would otherwise make lives once, in the package (`equipop/doors/`), and every door uses it. The Stata help is generated from the same sentences the GIS doors show.
**Why.** John: "one ring to rule them all, and different doors that can use it". The doors drifted every time a rule lived in two places.
**Source.** BACKLOG 38, 175 (v1.36), 320.
**Pinned by.** none yet
**Status.** In force.

### R-32 · Existing result fields: overwrite, stop or keep both
**Rule.** When result fields already exist, the user chooses: overwrite them, stop with a message, or keep both. Keeping both gives the new columns letter suffixes (b, c, … aa), added before any shortening. There is no run-label box. Overwriting is never decided by inference.
**Why.** John: "it might be that we are running several - walk, it may be very complex quickly, user that calls the option will be sure to take note, and the log would tell the story".
**Source.** BACKLOG 316 (v1.49.0).
**Pinned by.** `tests/test_qgis_door.py::test_the_letter_suffixes_run_b_c_then_aa`
**Status.** In force.

### R-33 · Every run leaves a record where the user can find it
**Rule.**
- A GIS run writes a manifest beside its output.
- In ArcGIS Pro, for a feature class inside a geodatabase or GeoPackage, the manifest goes in an `EquiPop_runs` folder beside the container, never inside it. The folder is Pro's only.
- In QGIS, the record is two files beside the output file: `town.meta.json` and `town.meta.txt` beside `town.gpkg`. A temporary output has no file to write beside, so its record is printed in the Log.
- Stata prints the record in the log and returns the settings in r().
- CSVs are comma-separated UTF-8 with a byte-order mark.

**Why.** On the folder, John's ruling: "a manifest per run would otherwise scatter through the project folder". It is Pro's only (John, 25 December 2026, asked on GitHub issue 72 whether QGIS should use it too): in Pro a file beside a feature class would lie inside the container, where the Catalog does not show it; in QGIS the output is the file itself, and its record lies beside it in plain view, where a QGIS user already looks. On the comma: Excel's import covers it, and the encoding was the real fault. In Stata, `log using` is where reproducibility already lives.
**Source.** BACKLOG 166 (v1.30.2), 293 (v1.50.0), 320 (v1.48.1), 560.
**Pinned by.** `tests/test_arcgis_stub.py::test_sidecars_never_land_inside_a_geodatabase`, `tests/test_packaging.py::test_the_run_manifests_carry_a_bom_for_excel`, `tests/test_qgis_temporary_record.py::test_a_temporary_output_prints_its_record_and_writes_no_file`, `tests/test_qgis_temporary_record.py::test_a_file_named_in_the_dialog_gets_its_record_beside_it`
**Status.** In force. *Amended 25 December 2026 (560): the folder is ArcGIS Pro's only; QGIS writes beside the output file, and prints the record of a temporary output.*

### R-34 · Words, not numbers, in every door
**Rule.**
- Every Stata option is chosen by a word (`overshoot(proportional)`, `selfpot(median)`).
- Dropdown labels are short, and their explanations live in the help.
- The vocabulary is neutral: a point may stand for people, jobs, dwellings or services.

**Why.** A do-file read six months later has to say what it did.
**Source.** HANDOVER_11 §3; BACKLOG 91; BACKLOG.md's v1.29.0 notes.
**Pinned by.** none yet
**Status.** In force.

### R-35 · One QGIS plugin, 3.38 to 4.x, advanced tools shown on request
**Rule.**
- One plugin covers QGIS 3.38 to 4.x. The minimum was raised rather than writing fallbacks for deprecated calls.
- Tools 3 to 6 are hidden until tool 0 shows them, in QGIS and Pro alike. They are not a separate plugin.

**Why.** John: one plugin for everybody, "the same except for ONE detail - the visualisation of the 3 and up tools".
**Source.** BACKLOG 84 (v1.29.3), 438 (v1.62.0), 464 (v1.63.7).
**Pinned by.** none yet
**Status.** In force.

### R-36 · In Stata, if/in choose who gets results, not who counts
**Rule.** `if` and `in` restrict the rows that receive results. Everybody still counts as a neighbour. This holds in `equipop` and `equipop_run` alike.
**Why.** That is the question a subsample asks; who counts as reference population is a separate option.
**Source.** BACKLOG 118 (Stata conventions), 487 (v1.64.0); HANDOVER_11 §3.
**Pinned by.** `tests/test_stata_run_level.py::test_if_chooses_who_gets_results_not_who_is_a_neighbour`
**Status.** In force.

## G. Demography

### R-37 · Demographic indices are bare ratios
**Rule.** The indices are bare ratios (per one person). The field guide states the convention, since a sex ratio is usually given per 100 women and a child-woman ratio per 1,000.
**Why.** John: "keep the bare ratios."
**Source.** BACKLOG 366 (v1.53.0).
**Pinned by.** `tests/test_raster_review.py::test_366_the_field_guide_states_the_units`
**Status.** In force.

### R-38 · Age bands above 90 fold into 90+, and the run says so
**Rule.** Bands above 90 fold into 90+, only into a side of an index that reaches the top band, and the run says so. Naming t (everybody) together with f or m is refused, since it counts people twice.
**Why.** John: "I think we should fold into 90+ - but note to user in output if found in the run." And: "fmt should not be accepted."
**Source.** BACKLOG 363 (v1.53.4), 359 (v1.53.0).
**Pinned by.** `tests/test_raster_review.py::test_363_the_fold_only_reaches_a_side_that_wants_the_top_band`, `tests/test_raster_review.py::test_359_t_with_f_or_m_is_refused`
**Status.** In force.

### R-39 · A user's own index is computed as given, its gaps written down
**Rule.** An index a user specifies is not altered. If the data lacks part of it, a sex for instance, the index is computed and the restriction recorded, not refused.
**Why.** John's position: experienced users' choices are not to be altered.
**Source.** BACKLOG 361 (v1.53.0).
**Pinned by.** `tests/test_raster_review.py::test_361_a_folder_missing_a_sex_records_it_without_refusing`
**Status.** In force.

### R-40 · Mortality from year differences: never clamp the negatives
**Rule.** Deaths estimated by differencing two modelled population years keep their negative cells.
**Why.** The raw difference is unbiased; clamping to zero inflates mortality 1.7 to 11.8 times, worst where the data is weakest.
**Source.** BACKLOG 98 (v1.29.5).
**Pinned by.** none yet
**Status.** In force, not yet built.

### R-41 · A decayed denominator reports its effective sample size
**Rule.** A rate on a decayed denominator computes its standard error from n_eff = (Σw)² / Σw², not from Σw.
**Why.** Σw understates the uncertainty, silently, and worst where the cohort is thinnest.
**Source.** BACKLOG 97 (v1.29.5).
**Pinned by.** none yet
**Status.** In force, not yet built.

### R-42 · Life expectancy below age 60 is built, and flagged unreliable
**Rule.** e60, TFR, CBR and CDR are built; so are e50, e30 and e0, flagged unreliable.
**Why.** John: "as a researcher I am not looking for truth but variables to make better predictions." He validates against Swedish data.
**Source.** BACKLOG 416 (v1.60.0).
**Pinned by.** none yet
**Status.** In force.

## H. What EquiPop does not do

### R-43 · No value-statistics door in the main Stata command
**Rule.** `equipop` in Stata computes counts and shares only. (`equipop_run, engine(stats)` exists for those who want the engine's statistics.)
**Why.** John: "machine 2 door from stata is not necessary (at least for now) since stata is a statistics software we can rely on the built in functions instead."
**Source.** BACKLOG 205 (session 12).
**Pinned by.** none yet
**Status.** Ruled out.

### R-44 · No friction or slope in the main Stata command
**Rule.** Barriers and terrain are not in `equipop`. (`equipop_run` reaches the effort engines.)
**Why.** John: "stata doors for friction and slope is not needed - those are GIS features, and not needed in statistics". EquiPop builds neighbourhoods, GIS handles geography, Stata handles statistics.
**Source.** BACKLOG 296 (session 12).
**Pinned by.** none yet
**Status.** Ruled out.

### R-45 · No disclosure-control profile
**Rule.** No minimum k and no suppression of thin results for register data.
**Why.** John: "access to restricted or sensitive data means having agreed to ethical protocols already - so no need for extra caution".
**Source.** BACKLOG 122 (v1.29.5).
**Pinned by.** none yet
**Status.** Ruled out.

### R-46 · Anything that touches the network produces files and stops
**Rule.** A tool that downloads writes files and a manifest, and stops; it never analyses. No analysis tool touches the network.
**Why.** John's ruling, as HANDOVER_13 records it: a connector would make the toolbox inconsistent "unless the network is kept out of every analysis tool". The analysis tools give the same answer offline, forever; a downloader cannot.
**Source.** HANDOVER_13 §3c; BACKLOG 240.
**Pinned by.** `tests/test_fetching.py::test_the_fetcher_never_analyses_anything`
**Status.** In force.

### R-47 · Provider knowledge lives apart from the tool
**Rule.** What a data site looks like (URLs, file naming, fields) is data, kept apart from the fetching code, so a site change needs an update of that data, not a release.
**Why.** John: "what if the site specific instructions could be separated from the tool". The WorldPop naming registry, baked into code, failed on all 120 real files.
**Source.** BACKLOG 258.
**Pinned by.** none yet
**Status.** In force.

### R-48 · Demography as a separate package
**Rule.** Machines 3 and 4 were to ship as a separate package, `equipop-demography`, for access control during development.
**Why.** "Alternative A", 1.29.2 session.
**Source.** BACKLOG 82 (v1.29.2).
**Pinned by.** none yet
**Status.** On ice. John, 12 November 2026: "not sure yet - it might be good in the future - keep on ice". Until then the tools ship in the one plugin, hidden until shown (R-35).

## I. How the project works

### R-49 · A correctness fix ships at once
**Rule.** A fix for a wrong number is not held behind feature work. It goes into the next release that John will test; releases are batched to his test rounds, not made per message.
**Why.** He had ruled the opposite for 1.37 and overruled himself the moment the defect was a wrong number.
**Source.** HANDOVER_11 §3; BACKLOG 288.
**Pinned by.** none yet
**Status.** In force.

### R-50 · Dead code is deleted, not commented out
**Rule.** Code that is no longer used is removed.
**Why.** John: "it risks becoming an orphan or picked up in a later session with unknown consequences".
**Source.** HANDOVER_11 §3; BACKLOG 186.
**Pinned by.** none yet
**Status.** In force.

### R-51 · The sample data stays as it is until a publication leans on it
**Rule.** `people_syn.csv`, `jobs_syn.csv` and the Stata test data are left as they are. Their description must be settled before any publication, course or SSC text leans on them.
**Why.** John: "it is not an ethical issue as of now, but it could become if we push in publications etc."
**Source.** BACKLOG 482 (11 November 2026).
**Pinned by.** none yet
**Status.** In force.

## D, continued. Distance, decay and effort

*A ruling keeps its number for good, so one made after the register began sits here, after the last number, rather than in its section.*

### R-52 · A trip's start and end squares count as ordinary ground
**Rule.** On an effort grid a trip pays the friction of the cells it passes through. The cell it starts in and the cell it ends in cost what ordinary ground costs there (a step on the flat, the climb on a slope), with no barrier, facilitator or friction. This holds for every friction value, positive or negative, and in every effort engine: k-nearest by friction or slope, FCA and access by effort, one way or round trip.
**Why.** John, 17 November 2026: "I think it makes sense to free from friction in the start and end square", and for facilitators too, "same everywhere (for logic)". A 100 m cell cannot tell a home beside the railway from one on it. Before this, the trip home paid the whole wall, so 537 of Gridby's 19,036 residents had almost no job access on foot, and a home beside the motorway was reached at motorway speed.
**Source.** BACKLOG 502 (found), 505 (built).
**Pinned by.** `tests/test_start_and_end_are_ordinary_ground.py::test_the_way_home_to_a_wall_square_costs_ordinary_ground`
**Status.** In force.

## B, continued. Who counts, and how much

### R-53 · Pixels count as mass through one chain: value, base, treatment, hectares, analysis cell
**Rule.** Tool 3b turns pixels into mass in one order, the same in every door:
1. **Value:** the raster as it is, one of its bands, or a formula over any number of rasters, each named by its LAYER NAME in quotes ("B08", "S2 stack"[8]) - never by its place in a list. Arithmetic, powers (^ or **), sqrt, exp, ln, log10, abs, floor, ceil, min, max, comparisons, and/or/not, where, and ndvi, ndwi, ndbi, savi. The rasters must share one pixel size and one grid; only their overlap is used. A formula is parsed and checked, never run. A pixel with nodata in any raster it uses, or a division by zero, has no value, and stays without one through a comparison.
2. **Base:** class codes or a range; the k hectares are gathered from these. Empty means every pixel with a value.
3. **Treatment:** class codes or a range, looked for AMONG the base only; a treatment pixel outside the base does not count.
4. **Hectares:** each pixel's own area.
5. **Analysis cell:** base and treatment are decided pixel by pixel at the image's own resolution, and only then are the hectares summed into cells of the chosen size, on a grid anchored at 0, 0. A mean value is never thresholded afterwards.
6. **k-nearest:** Dist_k is the distance at which k hectares of base are gathered; T_k is the treatment's hectares among them and R_k = T_k / k. Where the whole raster holds less than k hectares of base, Dist_k is left empty rather than given the distance to the last pixel.

**Why.** John, 21 November 2026, asking for the share of "the very green out of all green" and for a band calculator: "I like it and it is exactly as I hoped." Deciding before summing keeps hectares: a 50 m cell with 7 of its 25 pixels at NDVI 0.7 holds 0.07 ha of green, while its mean NDVI (0.34) would make it all green or none depending on the threshold. The names follow Counts and Shares, so Dist_, T_ and R_ read the same everywhere. John, 22 November 2026, on naming rasters by their place in a list: in Pro "the rasters are either shown by folder, by layer (top of each other), etc." - so a user can mix up which is the first; and "make sure we do not limit to a few rasters ... and please allow for ... sqrt and power, ln, exp". He chose layer names in quotes, as Raster Calculator writes them.
**Source.** BACKLOG 510; the board paper's target A, 21 November 2026.
**Pinned by.** `tests/test_pixels_door.py::test_treatment_among_the_base_gives_t_and_r_by_hand`, `tests/test_pixels_door.py::test_a_treatment_outside_the_base_counts_nothing`, `tests/test_pixels_door.py::test_the_analysis_cell_sums_hectares_decided_pixel_by_pixel`, `tests/test_pixels.py::test_a_reach_that_never_happens_has_no_distance`, `tests/test_bandmath.py::test_anything_else_is_refused_with_a_sentence`, `tests/test_bandmath.py::test_no_value_stays_no_value_through_comparisons_and_where`, `tests/test_pixels_door.py::test_two_single_band_files_equal_one_two_band_file`, `tests/test_pixels_gis_doors.py::test_qgis_finds_each_raster_by_its_layer_name`
**Status.** In force.

## A, continued. The neighbourhood

### R-54 · A place with nobody in it does not move anyone's distance
**Rule.** When k is reached partway through a ring (R-02), the distance is interpolated from the last neighbour that holds people or mass. A neighbour with nobody in it - a row outside the reference (R-11), a kept zero, a person in tool 3b - is not a ring. Every place's results are the same whether it is run alone, with others, in subsets or in batches, and whether empty rows are kept or not.
**Why.** R-11 says such a row is "nobody's neighbour", and the interpolation broke it: in Counts, 100 people each at 0, 1000 and 2000 m with k = 150 give the person at 0 708 m, and one kept row with no people at 500 m made it 791 m. The external review found the same in tool 3b, 23 November 2026. John: "empty rows should be ignored". The grid engine had always skipped an empty ring; the fast, stats and effort engines now do the same, and an unreached k ends at the last place that held people.
**Source.** BACKLOG 511.
**Pinned by.** `tests/test_empty_rows_move_nothing.py::test_empty_rows_move_no_one_s_distance_in_any_engine`, `tests/test_empty_rows_move_nothing.py::test_the_engines_agree_with_empty_rows_present`, `tests/test_empty_rows_move_nothing.py::test_counts_hand_case_an_empty_row_between_two_full_ones`, `tests/test_empty_rows_move_nothing.py::test_tool_3b_gives_each_person_the_same_answer_alone_together_or_in_batches`
**Status.** In force.

### R-55 · Mass inside a cell is spread evenly over the cell's real area
**Rule.** When a person sits on a cell that holds mass - a pixel, or an analysis cell - the distance to gather part of it is found as if that mass were spread evenly over the cell, the own-cell rule of R-03 applied to mass. The cell is the real one: the pixel's or the analysis cell's own size, a non-square pixel by its area, never a default.
**Why.** The external review, 23 November 2026: one 10 m pixel, k = 0.01 ha, gave 56.42 m - the disc of a hidden 100 m cell - where the pixel's own disc is 5.64 m. Of the three ways to read a little green in a coarse cell (spread evenly, packed in a disc at the centre, or zero), John chose spread evenly, which is how EquiPop already treats people in their own cell. Built the same day, it showed the hidden size reached further than the review found: everyone's first ring starts at the edge of their own cell's disc, so a 100 m cell moved every distance gathered in the nearest pixel (215.85 m against 212.17 m with the real 10 m pixel).
**Source.** BACKLOG 512.
**Pinned by.** `tests/test_pixels_door.py::test_a_person_on_a_pixel_gathers_it_within_the_pixel_s_own_disc`, `tests/test_pixels_door.py::test_a_partly_green_analysis_cell_spreads_its_green_over_the_cell`, `tests/test_pixels_door.py::test_a_non_square_pixel_counts_by_its_area`, `tests/test_pixels_door.py::test_the_first_ring_starts_at_the_edge_of_the_real_cell`
**Status.** In force.

## J. Who goes where (machine 7)

### R-56 · Who goes where: one queue of equal groups in a random order, full is full
**Rule.** When destinations can fill up, every point's people join ONE queue as groups of equal size (10 by default), in an order drawn at random; each group takes its choice among the destinations that still have room, and a group finding less room than it has people fills it and sends the rest to its next choice. A full destination is full for everyone after it, whatever their point. The order and the choices are drawn from separate seed streams, and the numbers are averaged over repeated runs and named Sim_. Where the nearest have priority instead, the closest person-destination pairs are matched first (the stable matching). Flows ignore capacity and report the pressure.
**Why.** John and Claude, 21-23 November 2026 (PROPOSALS.md section 3): capacity makes one person's outcome depend on everyone else's, so the order must be stated; a random order of equal groups keeps a big point from taking all its luck at once ("what if we pick the locations at random and run all individuals there at the same time"), and "closest first" is the deterministic alternative for places with priority by distance.
**Source.** BACKLOG 515.
**Pinned by.** `tests/test_assign.py::test_everyone_arrives_or_is_unmet_and_no_destination_overflows`, `tests/test_assign.py::test_unlimited_capacity_gives_everyone_their_nearest_whatever_the_seed`, `tests/test_assign.py::test_the_same_seed_gives_the_same_numbers_and_another_seed_differs`, `tests/test_assign.py::test_closest_first_is_the_stable_matching`, `tests/test_assign.py::test_destinations_tied_at_the_candidate_cut_off_are_all_looked_at`
**Status.** In force.

## D, continued. Barriers and effort

### R-57 · A friction source is ground, obstacle or way
**Rule.** A barrier source may be given a role. GROUND is what you move on (forest, marsh, field); an OBSTACLE is what you cross (a river, a railway) and adds to the ground; a WAY is what carries you (a path, a road, a bridge). In each cell the friction is the lower of ground + obstacles and the best way: ways replace, and never add up, inside a source or between sources. The overlap rule (R-26 and the overlap box) still combines a cell's ground values and its obstacle values. With no role anywhere, the overlap rule decides everything, as before; once some source has a role, one without counts as an obstacle.
**Why.** John, 24 November 2026: "forest slows down, but a path in the forest mitigates ... could we conclude that the lowest is the king?" Additive is right for obstacles and wrong for paths, min the reverse; the roles let a path through a forest be 0 rather than a correction of the forest. 25 November: "adopt for machine 1, and when we can, machine 7".
**Source.** BACKLOG 516.
**Pinned by.** `tests/test_friction_roles.py::test_the_roles_answer_john_s_forest_and_path`, `tests/test_friction_roles.py::test_without_roles_nothing_changes`, `tests/test_friction_roles.py::test_a_path_makes_the_forest_passable_end_to_end`
**Status.** In force.

### R-58 · No cell is faster than a hundredth of a round
**Rule.** After its sources are combined, no cell's friction is below -0.99: one that comes lower - where facilitators added up - is set to -0.99, and the run says how many. A single value at or below -1 is still refused where it is read.
**Why.** Two roads at -0.6 added up to -1.2, a negative cost the route search cannot order (BACKLOG 516). John, 25 November 2026: "cap such cells to just above -1 - or alternatively the minimum value (... your call)". A fixed floor was chosen because it never makes more facilitation slower; the cell's lowest single value would.
**Source.** BACKLOG 516.
**Pinned by.** `tests/test_friction_roles.py::test_facilitators_that_add_up_past_minus_one_stop_at_the_floor`, `tests/test_friction_roles.py::test_the_route_search_never_sees_a_negative_cost`
**Status.** In force.

## E, continued. Coordinates

### R-59 · A raster in degrees is used as it is: its pixels keep their values and true areas, and only their centres move
**Rule.** A raster in latitude and longitude (ESA WorldCover, say) under people in metres is not refused and not resampled. Each pixel that counts keeps its value and its own area on the WGS84 ellipsoid; only its centre is placed in the people's system - by QGIS's own coordinate transform in QGIS, by Pro's projection engine in Pro, by pyproj in Python (where the caller names the people's system). An analysis cell is laid out in metres after the move. For the within-cell rule (R-55) the cell's side is that of a square of the pixels' mean area. A raster in another METRIC system is still refused.
**Why.** John, 26 November 2026, choosing (b) over keeping the refusal: warping a land-cover raster to metres blurs its classes unless the person knows to choose "nearest neighbour", which novices often do not; moving the points resamples nothing. The area is the ellipsoid's because a sphere of the mean radius was 0.3% too large at the equator and 0.5% too small at 59 N, and true areas were the point of the choice.
**Source.** BACKLOG 518.
**Pinned by.** `tests/test_pixels_door.py::test_a_raster_in_degrees_gives_true_distances`, `tests/test_pixels_door.py::test_the_block_keeps_its_true_area_and_nothing_is_resampled`, `tests/test_pixels.py::test_pixel_area_on_a_latitude_longitude_grid`, `tests/test_pixels_gis_doors.py::test_qgis_uses_a_raster_in_degrees_with_its_own_conversion`, `tests/test_pixels_gis_doors.py::test_pro_uses_a_raster_in_degrees_with_its_own_projection`
**Status.** In force.

## A, continued. The neighbourhood

### R-60 · A person on no pixel gathers the first pixel within that pixel's own disc
**Rule.** In tool 3b, when a person has counted no mass before the ring that crosses k - they stand on no pixel - that ring's hectares are spread over its pixels' own discs (R-55): the distance is interpolated by area from the discs' near edge, the ring's distance less one pixel's equal-area radius, to the ring itself. It never comes out closer than the first pixel's near edge. Once any mass has counted, nothing changes. Tool 1 is not affected: a point of nobody still starts from its own cell's equal-area radius (BACKLOG 191).
**Why.** Found while building R-59 (BACKLOG 519): the interpolation started at the person, so a k smaller than the first pixel was "gathered" closer than that pixel - 0.01 ha from a 10 m pixel 572 m away came back at 404 m, 0.5 ha from 1 ha pixels 2,000 m away at 1,414 m. John, 26 November 2026, chose (a), the pixel's own disc, over the plain distance to the pixel, because it is R-55's rule for the pixel a person stands on.
**Source.** BACKLOG 519.
**Pinned by.** `tests/test_pixels_door.py::test_a_small_k_is_never_gathered_before_the_first_pixel`, `tests/test_pixels_door.py::test_a_coarse_raster_with_a_small_k`, `tests/test_pixels_door.py::test_the_first_ring_starts_at_the_edge_of_the_real_cell`, `tests/test_pixels_door.py::test_tool_1_is_unchanged_by_r_60`
**Status.** In force.

## K. Summaries by area (tool 1b)

### R-61 · A point counts in one area per level: inside it, else the first whose border it is on, else the nearest
**Rule.** In tool 1b a point inside an area counts in it. A point exactly on a border (within a micrometre per kilometre of coordinate size, about 7 mm on a national grid) and inside none counts ONCE, in the first of those areas in the layer. A point in no area is, as the person chooses, snapped to the nearest area (the default; at the same distance from two, the first) or left out; an optional limit leaves out points farther than it. All of this is done within each level when a level field is given (a person lives in one municipality and one county). Without one, a point inside overlapping areas counts in each of them, and the points output is refused. The run reports the points on borders, those snapped with the farthest distance, the ties, and those left out.
**Why.** John, 27 November 2026, on the design of tool 1b: "if we include them we increase the total population (assume we weight on local pop, that pop is counted twice)" - so a border point counts once; and on points in no area, "open up for a choice - either as you suggests or snapped to the nearest (default - if same distance > first or random assignment -> report so)". The first rather than a random draw, so the same input gives the same numbers on any computer.
**Source.** BACKLOG 521.
**Pinned by.** `tests/test_areas_doors.py::test_each_point_counts_where_r61_puts_it`, `tests/test_areas_doors.py::test_points_in_no_area_left_out_or_beyond_the_limit`, `tests/test_areas_doors.py::test_the_points_get_their_area_per_level_and_overlap_is_refused`, `tests/test_zones.py::test_the_same_answers_as_shapely`, `tests/test_zones.py::test_the_nearest_area_and_a_tie_goes_to_the_first`
**Status.** In force.

### R-62 · An area reports per person, with tool 2's statistics, and hides them below a threshold while keeping N
**Rule.** With a people field every result of tool 1b is per person: N is the area's people, T_ sums a count field and R_ divides it by N, and each statistic of a value field is weighted by the people at each point, with tool 2's definitions (the variance over n - 1, the median interpolated, percentiles by weight). Every area of the layer is in the output, those with nobody in them as N = 0. An area with fewer people than the person's threshold keeps N and shows no other result - not Npts, not a count, not a statistic (Hidden = 1). The same threshold applies to each value field on its own: where the people holding a value are fewer than it, that field's statistics are hidden however many live in the area, and Nv_ (the people with a value) stays, as N does.
**Why.** John, 27 November 2026: the weighting "is perfect as you suggest", and the definitions are tool 2's so that a mean by area and a mean by neighbourhood mean the same thing. The threshold is "one of the main points of why we use equipop": an area can hold three people, a neighbourhood of k always holds k, and the help says so - with the caution that overlapping neighbourhoods can differ by a few people, so k reduces the risk of disclosure and does not remove it. Amended 28 November 2026 after the 1.67.0 review, John choosing "per field too": nine people on two points said the nine lived in two houses, and an area of 100 people with one recorded income published that income as its mean.
**Source.** BACKLOG 521; the amendment BACKLOG 523.
**Pinned by.** `tests/test_areas_doors.py::test_the_statistics_are_tool_2_s_per_person`, `tests/test_areas_doors.py::test_few_people_hide_the_results_but_keep_n`, `tests/test_areas_doors.py::test_a_hidden_area_hides_npts_and_a_thin_value_hides_its_statistics`, `tests/test_areas_doors.py::test_qgis_writes_the_shared_numbers_on_the_areas_and_points`, `tests/test_areas_doors.py::test_pro_writes_the_shared_numbers_on_copies_of_both_layers`
**Status.** In force, amended 28 November 2026.

## L. The MCP server (the fourth door)

### R-63 · What leaves the computer through the MCP server: descriptions and summaries, never rows; results to a new file; only allowed folders, never an archive
**Rule.** The MCP server runs on the person's own computer, but everything a tool returns goes to the assistant and so to the AI company's servers. A tool therefore returns descriptions and summaries only: column names, N, the extent, the coordinate system, and per column the missing count, the distinct count, the mean, the median and the 10th and 90th percentiles - not the minimum or the maximum, which are one person's values. **Below ten values a column gets no statistics and below ten points a file gets no extent**, in `equipop_look` and in every result summary, because a summary of so few is the rows; N itself is always said, and so is the missing count. The distinct count has the floor too, a layer of fewer than ten features gets no bounds when its folder is looked at, and **the ten are counted where the numbers come from**: in a run's answer, a result column made from a field with fewer than ten numbers, or from a population of fewer than ten rows, gets no statistics however many rows it has. **What the server says is its own**: every message and every stop that leaves is made by the server - a code, the field, what to do - from what the assistant typed, the names of columns and files, the number of rows, the coordinate system, and a yes or a no it found out by looking itself; never a value, never a count of a few rows, and nothing of its own about a field with fewer than ten numbers. What the engine, a reader or a library printed, or said when it stopped, is written to a new text file next to the result (`..._messages.txt`, or `..._stopped.txt` next to the input) and is never returned: the assistant is told where the file is. Below ten rows, two files with the same columns and the same blanks get the same answer to the letter, whatever their values. **The floor guards one answer**: it is about what one summary of one column says, and it does not follow the numbers from file to file. A result file is the person's own table - a later look at it, or a run on it, summarises its columns like any other's - and a column of minima, maxima or sums is a column like any other. The full result is written to a NEW file next to the input and the assistant receives its path; a name that exists gets a number, and nothing is ever overwritten or deleted. No row leaves unless the person starts the server with `--rows`, and then only through `equipop_peek`, at most twenty. **The server opens files only under the folders the person allowed when starting it** (`--allow`, the environment `EQUIPOP_MCP_ALLOW`, or the bundle's own setting; the home folder when none is given - and NOTHING when folders are given and none of them is usable, `--allow` with no folder after it among them, the one-click install's own untouched `${HOME}` excepted); a tool call cannot widen them. **An archive is never opened**: unpacking writes files next to it, and a look must change nothing.
**Why.** John, 27 November 2026, on the design of the local server (the concept note "EquiPop and MCP", 21 November: "register microdata never leaves the user's machine"). The same reason the hosted server answers only from public material. A mean is a statistic; a row is a person. Amended 29 November 2026 after the external review of the try build showed a one-row file's "summary" to be the row and its extent the coordinates, that any readable file on the computer could be described, and that describing an archive unpacked it: "summaries are not anonymisation". John set the floor at ten and the home folder as the default. Amended 5 December 2026 after the external review of 1.69.0.dev7: a folder list with no usable folder in it fell back to the whole home folder, wider than anything asked for (John: "OK" to stopping instead). Amended 1 January 2027 after the review of 1.71.0.dev8 (its C1): with one row, a population of 10 and a group of 597, the summary was withheld and the MESSAGES carried 59.70 and 587, and a group of -839 came back in the text of the error. The engine writes those numbers on purpose, for somebody at the computer; the server passed its lines and its errors on whole. The review proposed "messages of the server's own for what leaves it - a code, the field, what to do - never the engine's printed lines or a raw error; the full text stays on the computer", and John: "please move with 568". Testing whole answers then showed the floor of ten missing in three more places - the bounds of a small layer in a folder look, the distinct count, and a column of sixty rows made from one person's income - and they are closed in the same change.
Amended 2 January 2027 (590), which changed no code. Building 568 showed that a second call on a result file gives what the first answer withheld, and that with a k as large as the file the summary of a `Max_` column is the file's maximum; marks that follow a column from file to file were proposed. John: "I rather keep the original ways - the reason being that users are always experienced if they work on a server - and the data is restricted by default so we don't want to add more complexity - so if we have only one value it is odd, but it is shared because we can have it", and "close 590 with no change - min, max, sum, etc., are allowed regardless - this due to the nature of shared data ... curators will always restrict data that is too fine". So the floor is a guard against an accident in one answer, and is not described as disclosure control.
**Source.** BACKLOG 522; amended by BACKLOG 528, 539, 544, 568 and 590.
**Pinned by.** `tests/test_mcp_server.py::test_look_describes_a_table_without_a_single_row`, `tests/test_mcp_server.py::test_counts_and_shares_writes_a_new_file_and_returns_summaries`, `tests/test_mcp_server.py::test_rows_leave_only_with_the_switch`, `tests/test_mcp_server.py::test_a_summary_needs_ten_values_or_it_is_the_rows`, `tests/test_mcp_server.py::test_files_outside_the_allowed_folders_are_refused`, `tests/test_mcp_server.py::test_archives_are_refused_and_nothing_is_unpacked`, `tests/test_mcp_server.py::test_an_unusable_folder_list_opens_nothing`, `tests/test_mcp_server.py::test_allow_with_no_folder_after_it_opens_nothing`, `tests/test_mcp_words.py::test_two_files_that_differ_only_in_their_values`, `tests/test_mcp_words.py::test_two_stops_that_differ_only_in_the_value_that_stopped`, `tests/test_mcp_words.py::test_the_review_s_one_row`, `tests/test_mcp_words.py::test_below_ten_numbers_the_server_says_nothing_of_its_own`, `tests/test_mcp_words.py::test_sixty_means_of_one_income_are_not_summarised`, `tests/test_mcp_words.py::test_a_folder_look_keeps_the_floor_for_a_layer_s_extent`, `tests/test_mcp_words.py::test_a_reader_s_words_do_not_leave`, `tests/test_mcp_words.py::test_a_result_file_is_the_person_s_own_table`
**Status.** In force, amended 528, 539, 544, 568 and 590.

## K, continued. Summaries by area (tool 1b)

### R-64 · Tool 1b's hexagons: a point counts in the one hexagon it lies in - EquiPop's own of a width, or H3 at a resolution - and only hexagons that hold a point are made
**Rule.** Instead of reading a polygon layer, tool 1b can make its areas as hexagons where the points are. EquiPop's OWN hexagons are the tessellation `build_hex_cells` lays: pointed at the top, laid from the origin of the points' coordinate system, in metres, of any width across the flats; the doors offer 107.5, 268.6, 537.3 and 1,074.6 m - within 0.1 % of the area of a 100 m, 250 m, 500 m and 1 km square - and a typed width, and refuse own hexagons for points that are not in metres. Their id is `q|r`, as `build_hex_cells` labels its cells. H3 hexagons are Uber's global grid at a resolution from 0 to 15 (the GIS doors offer 5 to 11), found from each point's place on the earth through its coordinates and their system, which they need; their id is the H3 index. **A point counts in the one hexagon its location falls in** - by where it is, never split by area and never shared - so R-61's borders, nearest areas and levels do not arise. Only hexagons that hold a point are made; each reports what an area reports under R-62.
**Why.** John, 3 December 2026: "we could offer the hexagon as output in the 1b tool - there we can suggest the different sizes in H3 a dropdown list, and our own as well (the 107 is closest to 100m grid is a good one) - this way - we can push anything we generate onto a hexagon system". A colleague on the application team works in H3, and an H3 index joins EquiPop's results to anyone's H3 layer. Asked whether a point goes by its location or a grid cell's people are split between hexagons by area: "agree - centre"; on the width that matches a 100 m square: "107.5 it is"; on the doors: "all minus Stata - and as always - everything in Python".
**Source.** BACKLOG 533.
**Pinned by.** `tests/test_hexareas.py::test_own_hexagons_are_the_ones_build_hex_cells_lays`, `tests/test_hexareas.py::test_a_point_on_an_edge_or_a_corner_counts_once`, `tests/test_hexareas.py::test_only_hexagons_that_hold_a_point_are_made`, `tests/test_hexareas.py::test_own_hexagons_are_in_metres`, `tests/test_hexareas.py::test_h3_cells_are_h3_s_own`, `tests/test_hexareas.py::test_hexagons_give_what_tool_1b_gives_on_their_own_outlines`, `tests/test_areas_doors.py::test_qgis_writes_the_hexagons_with_the_shared_numbers`, `tests/test_areas_doors.py::test_pro_writes_the_hexagons_as_a_new_polygon_feature_class`
**Status.** In force.

## J, continued. Who goes where (machine 7)

### R-65 · A day (tool 7b): tier 1 first, from home, for its hours; a stop between two anchors costs the detour and must fit in the free time of its slot; a timetable; at home outside the tier-1 hours, the way there taking no time; days weighed 5:2; runs are possible worlds
**Rule.** A day is built one activity per run, in the order of priority, each run starting from the chain the run before wrote. TIER 1 (a necessity - work, school) takes each group taking part from home to a place as tool 7 does (R-56), for its hours from a start time, with a break if given; that place is the group's ANCHOR, and a group has at most one tier-1 place a day - and none after a stop it has taken part in (met, unmet or out of time) on those days: tier 1 comes before any stop. TIERS 2 AND 3 are STOPS: a stop goes from where the group is when its free time in the slot begins to where it must be when that free time ends, and costs the DETOUR, |previous X| + |X next| - |previous next|; the trip there, the stay and the trip on must fit in that free time. Among the places with room that fit, a group takes the one with the smallest detour, or draws by the detour's decay, or the smallest detours are matched first. WHERE A GROUP IS: at its tier-1 place from the start to the end of its hours, the break included, and at home at any other time - THE WAY TO AND FROM THE TIER-1 PLACE TAKES NO TIME, and every run says so; travel time counts only inside a stop's slot. THE TIMETABLE: each stop is made as early as the group's free time allows and leaves the group where its trip ends; a later activity uses the free time that is left, from there - one stop per trip between two anchors. DAYS: every group lives a weekday and a weekend day; each day has its own queue and its own places; an activity on both is summarised as a week, a weekday weighing 5 and a weekend day 2. RUNS are possible worlds: run r of an activity continues run r of the one before, on its own seed stream. A stop's status is met, unmet (places fit but are full, or beyond the farthest detour) or no time (no place fits in the free time at all). Flows are not offered. THE NAMES: the people who travel together are AGENTS - Agent numbers them at each point and Part the parts of one that split - and a trip's places are FromPlace and ToPlace: names a file geodatabase, a shapefile and a GeoPackage all take. THE SPEED a run is given is the speed of the agents taking part, on the run's days, from then on - an agent keeps its way of travel - and every other row keeps its own.
**Why.** John and Claude, 22-23 November 2026 (PROPOSALS.md section 3, "AGREED 22-23 NOVEMBER 2026", points 3 to 6): tiers in priority order, one activity per run, a stop costing its detour between two anchors, the lunch break as a slot from work back to work, the week as two days weighed 5:2. John, 3 December 2026, on the four questions left: where a group is outside its hours - "Well 2 is more accurate - but it will be difficult to specify sinec time varies between days and congestion - I am inclined to go with your suggestion BUT we should then clearly indicate that it doesn't include travel-time"; what is left for a later activity - "A timetable"; flows in the chain - "Not yet"; what the runs are - "Possible worlds". Amended 4 December 2026 (BACKLOG 536) after the review of the try build: a stop at 12:00 and then work from 08:00 to 16:00 over it left both "met", because the tier-1 check looked only for an earlier tier 1 - John: "yes, refuse!". The same day, in Pro, the project's geodatabase took Group and From as Group_ and From_, words it reserves, and the run stopped; John on the names: "Agent is my favourite", with FromPlace and ToPlace for the trips. Amended 5 December 2026 after the external review of 1.69.0.dev7 (F02): a speed given in one run was written into every row of the chain, so one kind of people's speed became everyone's, on every day; John: "OK" to the speed of those taking part, on the run's days, kept for their later activities.
**Source.** BACKLOG 534; amended in 536 and 540.
**Pinned by.** `tests/test_day.py::test_everyone_is_placed_unmet_or_out_of_time_and_no_place_overflows`, `tests/test_day.py::test_unlimited_capacity_puts_everyone_at_their_nearest_whatever_the_seed`, `tests/test_day.py::test_a_stop_costs_the_detour_between_its_anchors`, `tests/test_day.py::test_the_lunch_break_keeps_a_stop_near_work`, `tests/test_day.py::test_a_slot_after_the_hours_starts_at_home_the_way_home_takes_no_time`, `tests/test_day.py::test_the_timetable_moves_a_group_and_later_stops_use_what_is_left`, `tests/test_day.py::test_days_have_their_own_places_and_weigh_five_to_two`, `tests/test_day.py::test_a_run_continues_its_own_run`, `tests/test_day.py::test_a_group_has_one_tier1_place_a_day`, `tests/test_day.py::test_tier1_after_a_stop_is_refused_for_those_who_stopped`, `tests/test_day.py::test_a_second_tier1_activity_s_trips_are_its_own`, `tests/test_day.py::test_the_columns_are_named_for_every_format`, `tests/test_day.py::test_flows_are_not_offered_in_a_day`, `tests/test_day_doors.py::test_every_run_says_the_way_to_work_takes_no_time`, `tests/test_day_doors.py::test_pro_writes_a_day_into_a_file_geodatabase`, `tests/test_day.py::test_a_runs_speed_is_only_for_those_taking_part_on_its_days`
**Status.** In force, amended 536 and 540.

## M. Layers onto a population grid (tool 3c)

*7 December 2026, the same evening. John ran tool 3c, and wrote: "Now I think we are on two different routes ... It is my bad - I didn't fully understand your description." What he had asked for is the merge of section N. The four rules below are what tool 3c does; they were his answers to four questions put in the abstract, and they are TO CONFIRM until he has said whether tool 3c stays, changes or goes (BACKLOG 549).*

*9 December 2026: tool 3c is withheld from 1.70.0 - "leave the 3c out for now" (BACKLOG 554). Neither toolbox lists it; the code these four rules describe stays, and so do the tests that pin them.*

### R-66 · Layers onto a grid (tool 3c): one row per grid cell, the layer's classes as columns
**Rule.** Tool 3c puts another layer - points of interest, roads, land use, in any coordinate system - onto the grid of a population table. The result has ONE ROW PER GRID CELL: the population the table had, and a column for each class of the layer that was asked for. A feature is reduced to what it gives its cell; its own position and its own fields are not kept. The grid is the table's own, read from its points, and the layer is placed in the table's coordinate system for the run.
**Why.** John, 7 December 2026: "assume we have the worldpop dataset (any) from a country, and we have OSM data with POI and roads, etc., they may even be in different CRS - What I want is to union/merge the two datasets so that there are x,y for population, and x,y for the POI's". Asked whether a row is a grid cell with the points of interest counted in it, or the cells plus each point of interest as a row of its own at its exact place, he chose "One row per grid cell".
**Source.** BACKLOG 548.
**Pinned by.** `tests/test_grid_doors.py::test_one_row_per_cell_with_zeros_and_the_cell_that_is_new`, `tests/test_grid_doors.py::test_both_doors_write_the_same_table`
**Status.** To confirm - an answer given before the description was understood (John, 7 December 2026, the same evening); the rule is what tool 3c does, and whether the tool stays is his to say (BACKLOG 549).

### R-67 · Tool 3c's table holds every cell with people or with something of a listed class, and what a cell lacks is a real 0
**Rule.** After a run the table has a row for every cell that had one - the cells with people - and for every cell that something of a listed class falls in. A cell with people and none of a class has 0 in that class's column; a cell with something of the layer and no row in the table gets a NEW ROW, in which the table's own numbers are 0. Zero is written as 0, never left empty. Cells with nothing at all are not made. (Tool 3's own join box keeps its older rule, cells with people only: BACKLOG 220.)
**Why.** John, 7 December 2026: "for grid cells having no POI or person I want the values to be zero". Of three choices - cells with anything, every cell in the country, only cells with people - he chose "Cells with anything".
**Source.** BACKLOG 548.
**Pinned by.** `tests/test_gridmerge.py::test_every_cell_with_people_or_a_feature_is_a_row_with_real_zeros`, `tests/test_grid_doors.py::test_one_row_per_cell_with_zeros_and_the_cell_that_is_new`, `tests/test_grid_doors.py::test_qgis_writes_the_shared_numbers_into_the_table_itself`, `tests/test_grid_doors.py::test_pro_writes_the_shared_numbers_into_the_table_itself`
**Status.** To confirm - an answer given before the description was understood (John, 7 December 2026, the same evening); the rule is what tool 3c does, and whether the tool stays is his to say (BACKLOG 549).

### R-68 · Tool 3c makes one column per class the user lists, never one per class the layer happens to hold
**Rule.** A layer becomes one column for each class the user lists in the classes box - `pharmacy, school` - and several classes may share a column under a name of the user's own (`food=cafe+restaurant`). A feature of a class that is not listed is in no column. An empty classes box is refused, with the list of the classes the layer holds; a listed class the layer does not hold is refused rather than written as a column of zeros. A layer with no class field chosen is taken whole, as one column.
**Why.** John, 7 December 2026, asked what a layer such as OpenStreetMap's points of interest or roads should become - one total per layer, one column per class he lists, or one per class for all classes (the points of interest have over a hundred) - chose "One per class I list". The refusals, and the layer taken whole when it has no classes to list, are Claude's, in the spirit of house rule 4 (refuse, don't ignore).
**Source.** BACKLOG 548.
**Pinned by.** `tests/test_grid_doors.py::test_only_the_classes_listed_become_columns`, `tests/test_grid_doors.py::test_an_empty_classes_box_is_refused_with_what_the_layer_holds`, `tests/test_grid_doors.py::test_a_class_the_layer_does_not_hold_is_refused_not_zeroed`
**Status.** To confirm - an answer given before the description was understood (John, 7 December 2026, the same evening); the rule is what tool 3c does, and whether the tool stays is his to say (BACKLOG 549).

### R-69 · Another layer goes into the same table as new columns: the old columns stay, a new cell gets 0 in them, and no name is used twice
**Rule.** Tool 3c writes INTO the grid table: a run adds its columns to the table it was given, not to a copy, so that layer after layer is added to one table. The columns already there are not changed. A cell that a later layer makes new gets 0 in the earlier columns. Each new column is named by a short name the user types for the layer, an underscore and the class - `pois_pharmacy`, `roads_primary` - and a name the table already has, compared without regard to capital letters, is refused: nothing is overwritten and nothing is renamed. A write that fails takes its new rows and columns away again.
**Why.** John, 7 December 2026: "I want to be able to add more datasets as I go on. This means that we need to make sure that some fields are not in conflict (GIS-files usually have the same name of at least some fields)". Asked where a later dataset should go - new columns in the same file, or a new file each time, with a short name per dataset in front of its columns either way - he chose "New columns in the same file".
**Source.** BACKLOG 548.
**Pinned by.** `tests/test_grid_doors.py::test_a_second_layer_adds_columns_and_leaves_the_old_alone`, `tests/test_grid_doors.py::test_qgis_adds_roads_in_metres_to_the_same_table`, `tests/test_grid_doors.py::test_pro_adds_roads_in_metres_to_the_same_table`, `tests/test_grid_doors.py::test_qgis_a_write_that_fails_takes_the_new_columns_away`, `tests/test_grid_doors.py::test_pro_a_failed_write_takes_its_rows_and_columns_away`
**Status.** To confirm - an answer given before the description was understood (John, 7 December 2026, the same evening); the rule is what tool 3c does, and whether the tool stays is his to say (BACKLOG 549).

---

## N. Point layers into one layer (tool 3d)

### R-70 · Point layers into one layer (tool 3d): one row per point, and nothing counted or added up
**Rule.** Tool 3d makes one point layer of several. EVERY POINT OF EVERY LAYER IS ONE ROW of the result, at its own place, with its own values; the columns are all the layers' fields together. Nothing is counted, added up or moved to a grid cell: a place does not get the population of the cell it lies in, and two points at one spot are two rows. Points only, for now: a layer of lines or areas is refused.
**Why.** John, 7 December 2026, after his first run of tool 3c: "Let us start with points only, and these may be of different projection and type, but when you merge them they all become one layer - in this layer - the missing fields renders a 0" (his typing tidied). He had been shown three rows of an example - two population points and a pharmacy - and five things Claude would assume, and answered: "1,2,3 = correct, 4 = good point . should be empty, 5=yes". Point 1: "One row per point, and nothing is added up. A place does not get the population of its cell."
**Source.** BACKLOG 549.
**Pinned by.** `tests/test_point_merge.py::test_the_columns_are_all_the_layers_fields_together`, `tests/test_point_merge.py::test_qgis_writes_john_s_example`, `tests/test_point_merge.py::test_pro_writes_john_s_example`, `tests/test_point_merge.py::test_both_doors_write_the_same_table`
**Status.** In force.

### R-71 · Tool 3d writes a new layer and leaves the layers it merges as they are; another layer is added later by merging the result with it
**Rule.** The result is a NEW layer. The layers that are merged are only read: no column and no row is written into them. A dataset is added later by running the tool again with the earlier result and the new layer; the earlier result's points keep what its `layer` column says. (Tool 3c's rule is the other one, R-69: it writes into the table it is given.)
**Why.** John, 7 December 2026. He had been shown three rows of an example - two population points and a pharmacy - and five things Claude would assume, and answered: "1,2,3 = correct, 4 = good point . should be empty, 5=yes". Point 2: "A new layer is written and the inputs stay untouched. Adding another dataset later means merging the result with it." That the earlier result's `layer` values are carried through is Claude's, so that the second sentence gives what it promises.
**Source.** BACKLOG 549.
**Pinned by.** `tests/test_point_merge.py::test_qgis_writes_john_s_example`, `tests/test_point_merge.py::test_pro_writes_john_s_example`, `tests/test_point_merge.py::test_qgis_one_more_layer_is_added_to_an_earlier_result`; since BACKLOG 556 (the merged layer never written where one of its layers is), `tests/test_point_merge.py::test_pro_the_merged_layer_is_never_one_of_its_layers`, `tests/test_point_merge.py::test_qgis_the_merged_layer_is_never_where_one_of_its_layers_is`, `tests_real_qgis/test_real_qgis.py::test_the_merged_layer_never_replaces_the_file_of_its_layers`
**Status.** In force.

### R-72 · Tool 3d's result is in the first layer's coordinate system, whatever systems and file types the layers have
**Rule.** The layers may be in different coordinate systems and of different file types - shapefile, GeoPackage, geodatabase. The result is in the coordinate system of the FIRST layer in the list; the points of the others are placed in it for the run, by QGIS or by Pro, and the layers themselves are not reprojected. A layer without a coordinate system is refused.
**Why.** John, 7 December 2026: "these may be of different projection and type". He had been shown three rows of an example - two population points and a pharmacy - and five things Claude would assume, and answered: "1,2,3 = correct, 4 = good point . should be empty, 5=yes". Point 3: "Everything is placed in the first layer's coordinate system. By 'type' you mean file type (shapefile, GeoPackage, geodatabase)."
**Source.** BACKLOG 549.
**Pinned by.** `tests/test_point_merge.py::test_qgis_the_first_layer_gives_the_coordinate_system`, `tests/test_point_merge.py::test_pro_the_first_layer_gives_the_coordinate_system`
**Status.** In force.

### R-73 · In tool 3d's result a number that a point's own layer does not have is 0, and a text is empty
**Rule.** Where a point's own layer has no such field, the result holds 0 in a column of numbers and the empty text in a column of text - a value, not a gap. A date has no zero and is left without a value. This is about fields a layer does not have: where a layer has the field and one of its points has no value in it, a number stays without a value, because a 0 there would be a number the layer never held; a text is written empty like every other empty text of the result.
**Why.** John, 7 December 2026: "in this layer - the missing fields renders a 0". Asked whether a missing text should be the text 0 or empty, he answered: "good point . should be empty". What happens to a date, and to a layer's own empty values, is Claude's.
**Source.** BACKLOG 549.
**Pinned by.** `tests/test_point_merge.py::test_a_missing_number_is_0_and_a_missing_text_is_empty`, `tests/test_point_merge.py::test_a_layer_s_own_values_are_written_as_they_are`, `tests/test_point_merge.py::test_qgis_a_layer_s_own_gaps_are_not_filled_with_numbers`
**Status.** In force.

### R-74 · A field name that two layers have gets its layer's short name in front in both, and a column `layer` says which layer a row came from
**Rule.** A field that only one layer has keeps its name. A field name that two or more layers have - compared without regard to capital letters - is not shared: in each of them it gets the layer's short name and an underscore in front, `pop_name` and `poi_name`. The result's first column, `layer`, holds the short name of the layer each row came from. A short name is typed, one per layer, or else is the layer's own name. Two columns that would still get one name are refused; nothing is overwritten.
**Why.** John, 7 December 2026 (morning): "we need to make sure that some fields are not in conflict (GIS-files usually have the same name of at least some fields)". He had been shown three rows of an example - two population points and a pharmacy - and five things Claude would assume, and answered: "1,2,3 = correct, 4 = good point . should be empty, 5=yes". Point 5: "A field name that is in two layers (`name`, `id`) gets its layer's short name in front in both (`poi_name`, `pop_name`). A column `layer` says where each row came from."
**Source.** BACKLOG 549.
**Pinned by.** `tests/test_point_merge.py::test_the_columns_are_all_the_layers_fields_together`, `tests/test_point_merge.py::test_names_that_differ_only_in_capitals_are_one_name`, `tests/test_point_merge.py::test_a_field_called_layer_does_not_take_the_result_s_own_column`, `tests/test_point_merge.py::test_two_columns_of_one_name_are_refused_not_written`
**Status.** In force.

## B, continued. Who counts, and how much

### R-75 · A typed group counts in the reference's count field, unless the user chooses one per row
**Rule.** On the third treatment rung, "types from a type field, grouped", each row of a group counts as its value in the reference population's count field, so R_ is a share between 0 and 1. That is the default, and it is John's rule of 1.23 unchanged. The box "Count each typed group as" may instead count each row of a group once ("one per row (places)"): T_ is then the number of places of the group among a point's neighbours, and R_ is places per unit of the count field, which can go above 1. The run says so. The box is read on the third treatment rung only; on another rung a changed box is said to be ignored. With no count field every row counts as one anyway, and the two choices give the same numbers. Both GIS doors; Stata and the MCP server have no typed route.
**Why.** John, 8 December 2026, in Pro, on people and OpenStreetMap's places merged into one layer: with the population as the count field every typed group came out zero, because a place row holds 0 people. He asked: "we make this work when we are running it on the POI alone - and since we can classify combinations, this must be stored outside the file field - so the information should be available?" Offered one box, the count field as the default and one per row as the choice, he answered "Yes - please queue", and on 9 December: "let us build a new version with 553".
**Source.** BACKLOG 553.
**Pinned by.** `tests/test_typed_as_places.py::test_qgis_one_per_row_gives_what_a_column_of_ones_gives`, `tests/test_typed_as_places.py::test_pro_one_per_row_gives_what_a_column_of_ones_gives`, `tests/test_typed_as_places.py::test_qgis_the_default_still_counts_in_the_count_field`, `tests/test_typed_as_places.py::test_pro_the_default_still_counts_in_the_count_field`
**Status.** In force.

### R-76 · A typed group that is 0 in every row is written so, with a warning that says why
**Rule.** On the third treatment rung, a group that the type field holds but that comes out 0 in every row is not refused: its T_ and R_ columns are written, 0 throughout, and the run warns, the same words in both doors (rungs.typed_group_zero). Two causes are named. (1) Every row of the group lies outside the reference population, which a typed group is counted inside of (BACKLOG 468): the warning says to add the group's types to the types to include, where their 0 in the count field adds no people, or to choose "a field holds the count". (2) The group's rows inside the reference all hold 0, or nothing, in the count field it is counted in (R-75's default): the warning says to choose "one per row (places)". A group that matches no row at all is still refused (BACKLOG 467). Both GIS doors.
**Why.** John, 9 December 2026, checking 553 on Gridby's merged layer: both settings gave columns of zeros, and nothing in the messages said why, in Pro or in QGIS. Offered three answers - stop and say why, run but warn, leave it - he chose "Run, but warn".
**Source.** BACKLOG 555.
**Pinned by.** `tests/test_zero_groups.py::test_qgis_places_outside_the_reference_run_and_are_said`, `tests/test_zero_groups.py::test_pro_places_outside_the_reference_run_and_are_said`, `tests/test_zero_groups.py::test_qgis_places_counted_in_the_count_field_run_and_are_said`, `tests/test_zero_groups.py::test_pro_places_counted_in_the_count_field_run_and_are_said`, `tests/test_zero_groups.py::test_the_two_doors_say_the_same`, `tests_real_qgis/test_real_qgis.py::test_a_group_outside_the_reference_is_written_and_said`
**Status.** In force.

### R-77 · A missing code is taken out of groups and values, never out of the population
**Rule.** A declared missing code is applied to the group and value columns only. The population column is never blanked by it: a population that equals a declared code still counts as that many people. When the population holds a declared code above zero, the run says so once, with the number of rows and the line to type to blank them. A user who means "not known" in the population too sets those rows to missing before the run; a row with no population holds nobody, is nobody's neighbour, and still gets its own results. A negative population stays refused (R-01), declared as a code or not, and the refusal names the same remedy.
**Why.** John, 31 December 2026, offered three answers (keep the rule and say so; apply the codes to the population as well; an option of its own for the population): "A is the best solution". The reason is one data set away: a group may use 1 for "not known" where a household of one person is real, and one list of codes for both columns would empty every such household without a word. Before this ruling nothing said that the population had kept a declared code, and the refusal of a negative population advised `missing()`, which did not reach the population in any door.
**Source.** BACKLOG 566 (the review of 1.71.0.dev8, its B2). R-10 says what a code does to a group or a value.
**Pinned by.** `tests/test_inputs_in_every_engine.py::test_a_declared_code_is_not_taken_out_of_the_population`, `tests/test_inputs_in_every_engine.py::test_the_run_says_so_when_the_population_holds_a_declared_code`, `tests/test_inputs_in_every_engine.py::test_the_case_the_decision_was_made_for`, `tests/test_inputs_in_every_engine.py::test_a_negative_population_is_no_longer_sent_to_missing`
**Status.** In force.

### R-78 · The accessibility engine refuses a negative demand and a negative supply
**Rule.** In the accessibility engine a negative demand is refused - it is that machine's population (R-01) - and so is a negative supply. The refusal of a supply names the two things a negative value usually is, a no-data code or a change, and for a change it says: run each year with its own supply and subtract the two results. A sign belongs on what is summed or averaged, and value statistics take one; never on what is divided by or counted up to.
**Why.** John asked, before deciding, when a negative supply would be needed: "think of if we are working with income and we include debt, or if we have a change variable indicating that the count of people has been reduced over time". Then: "please go ahead and refuse a negative supply in 587 as well". Access is linear in supply in 2SFCA and 3SFCA, so the difference of two runs is exactly what a run on the change would give; the balanced version and reach k on the supply side have no meaning with a negative supply; and in census and raster data the usual cause of a negative number is a no-data code. So the refusal costs the legitimate user one subtraction and catches the common fault.
**Source.** BACKLOG 587. The idea of a declared signed mode is BACKLOG 589, not built.
**Pinned by.** `tests/test_fca_inputs.py::test_a_negative_demand_is_refused`, `tests/test_fca_inputs.py::test_a_negative_supply_is_refused`, `tests/test_fca_inputs.py::test_access_is_linear_in_supply`
**Status.** In force.

### R-79 · In the accessibility engine, no number given is zero and the row stays
**Rule.** A demand row with no number given holds nobody in the sharing and still gets its own access, in Stata and in Python. A supply row with no amount given is kept and counts as zero. A line says how many of each there were. A row with no coordinates gets nothing, as before: there is no place to have access from.
**Why.** John, 1 January 2027, on the two questions BACKLOG 587 left him. For a facility with no amount: "if we give the facility the value of zero instead - it acts as value holder but doesn't add". For a row with no demand, asked whether it should still get its own access as a row with no population gets its own counts: "if possible, add results". Before this, one missing amount made the access missing for everybody within that facility's reach; one missing demand made it 0 for everybody near that row through Python, and through Stata the row was left out and got nothing.
**Source.** BACKLOG 587.
**Pinned by.** `tests/test_fca_inputs.py::test_a_row_with_no_demand_holds_nobody_and_keeps_its_results`, `tests/test_fca_inputs.py::test_a_facility_with_no_amount_is_kept_and_counts_as_zero`, `tests/test_fca_inputs.py::test_stata_s_way_in_gives_the_row_its_results_too`, `tests/test_fca_inputs.py::test_no_number_is_zero_in_every_mode`
**Status.** In force.

## C, continued. Statistics

### R-80 · A value that can be zero or negative is split by its variance; no safe log is offered
**Rule.** The between and within split has a third index, the variance, for a value that can be zero or negative: `Varb_`, `Varw_` and the share `Varsh_`. The variance is taken over the people (divided by N), so between plus within is exact; it is (N - 1)/N of the statistic `Var_`, which divides by N - 1. The share is the between-group share of the variance (eta squared) and is empty where the neighbourhood has no variance. The minimum group size of R-20 applies as it does to MLD and Theil. No "safe log" is offered, as an option or otherwise. The refusals of the Gini, MLD and Theil name what is defined for such a value.
**Why.** John, 1 January 2027, on an income with debt in it: "for log values - should we offer safe logs (I think they are just absolute values of the log), or do you suggest we just warn that negative values doesn't work in those cases? No need to ask me - go with your best solution - and if yes - let us make safe logs optional." Measured, a safe log makes the currency unit the answer - 5.3410 in SEK, 1.8961 in thousand SEK and 0.0036 in million SEK for the same four people - and gives a neighbourhood where everybody is in debt an inequality below zero. He then asked "what would be the best solution for 588?" and to the advice said "please proceed". The variance is defined for any sign and splits exactly (the law of total variance). Its share does not move when the unit changes or when a constant is added to everybody, which no logarithm can offer a signed value; and it is the share of half the squared coefficient of variation as well, without that index's failure where a mean is near zero. It listens most to the largest values, where MLD listens to the smallest, so for ordinary positive incomes MLD stays the first choice.
**Source.** BACKLOG 588. R-20 is MLD's refusal of a zero, and this is the way on from it.
**Pinned by.** `tests/test_variance_split.py::test_four_people_one_of_them_in_debt`, `tests/test_variance_split.py::test_between_plus_within_is_the_variance_over_the_people`, `tests/test_variance_split.py::test_the_share_is_eta_squared`, `tests/test_variance_split.py::test_the_share_does_not_move_with_the_unit_or_the_zero`, `tests/test_variance_split.py::test_and_the_safe_log_s_does`, `tests/test_variance_split.py::test_the_minimum_group_size_empties_it_and_the_default_is_thirty`, `tests/test_variance_split.py::test_no_variance_at_all_is_zero_with_an_empty_share`, `tests/test_variance_split.py::test_a_refusal_names_what_does_work`
**Status.** In force.
