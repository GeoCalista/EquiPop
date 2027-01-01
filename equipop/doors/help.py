# -*- coding: utf-8 -*-
"""
help.py - the explanation beside every box, written once.

Every door has to explain the same parameters, and until now each
one carried its own copy. ArcGIS Pro reads these to build the small
comment beside each box and the panel behind the '?' (through the
sidecar XML files that make_help_xml.py writes). QGIS reads the very
same strings at run time for shortHelpString. R and SPSS will read
them for their own help pages.

Keys are PARAMETER NAMES, and they are the same names in every door.
That is what keeps a dialog and its help from drifting apart: a
parameter with no entry here is caught by the test suite, in both
doors, before release.

Text moved unchanged from arcgis/make_help_xml.py in 1.18.0.
"""

HELP = {
    # -- tool 3d, point layers into one layer (BACKLOG 549; R-70 to
    #    R-74) ---------------------------------------------------------
    "mergelayers":
        "THE POINT LAYERS: two or more layers of points - population "
        "points, places from OpenStreetMap, addresses - of any file "
        "types and in any coordinate systems. Every point of every "
        "layer becomes one row of the result; nothing is counted or "
        "added up. THE FIRST LAYER GIVES THE RESULT ITS COORDINATE "
        "SYSTEM: the others are placed in it for the run. The layers "
        "themselves are only read. Points only for now: a layer of "
        "lines or areas is refused.",
    "mergenames":
        "SHORT NAMES, one per layer in the layers' order, separated by "
        "commas: pop, poi. A layer's short name is what the result's "
        "'layer' column says for its points, and what is put in front "
        "of a field name that two layers have - name becomes pop_name "
        "and poi_name - so that no column is shared by mistake. Empty "
        "= the layers' own names. A short name starts with a letter "
        "and holds letters, digits and underscores.",
    "out_merged":
        "THE MERGED LAYER, a new point layer: one row per point, a "
        "column 'layer' that says which layer the point came from, "
        "then every layer's fields. Where a point's own layer has no "
        "such field, a number is 0 and a text is empty. To add one "
        "more layer later, run the tool again with this result and "
        "the new layer: the result's points keep what 'layer' says. "
        "It is never one of the layers merged, nor the file that holds "
        "one: the run stops before writing (BACKLOG 556) - a new layer "
        "in the same GeoPackage is fine.",
    # -- tool 3c, layers onto the population grid (BACKLOG 548; R-66
    #    to R-69) ------------------------------------------------------
    "gridtable":
        "THE GRID TABLE: a point layer with one point per grid cell - "
        "tool 3's output when its k box is left empty, every population "
        "raster a field - or a table this tool has already added to. "
        "The tool reads the grid from the points themselves, so they "
        "must be as tool 3 wrote them, in the rasters' own coordinate "
        "system, not reprojected. THE NEW COLUMNS ARE WRITTEN INTO THIS "
        "TABLE, not into a copy: keep a copy yourself if the table took "
        "long to make.",
    "gridlayer":
        "THE LAYER TO ADD: points, lines or areas - points of interest, "
        "roads, rivers, land use, buildings. It may be in any "
        "coordinate system: it is placed in the table's for the run, "
        "and the layer itself is not changed. One layer per run; run "
        "the tool again for the next layer.",
    "gridclass":
        "THE CLASS FIELD: the field that says what each feature is - "
        "fclass in a Geofabrik download of OpenStreetMap, or highway, "
        "amenity, landuse. Leave it empty to take the whole layer as "
        "ONE column, named by the short name.",
    "gridclasses":
        "THE CLASSES YOU WANT, separated by commas: pharmacy, school, "
        "hospital. Each becomes one column. Several classes can share a "
        "column under a name of your own: food=cafe+restaurant+"
        "fast_food. Capital letters count. Leave the box empty to find "
        "out what the layer holds: the run stops, changes nothing, and "
        "lists the classes with their numbers of features. A class the "
        "layer does not hold is refused, not written as a column of "
        "zeros.",
    "gridname":
        "A SHORT NAME for this layer, such as pois or roads. It starts "
        "the name of each new column - pois_pharmacy, roads_primary - "
        "so the columns of different layers cannot collide and you can "
        "see where each came from. Letters, digits and underscores, "
        "beginning with a letter. A column name the table already has "
        "is refused: nothing is overwritten.",
    "gridhow":
        "WHAT A CELL GETS from the features of a class. By default a "
        "point is counted in its cell, a line gives the METRES of it "
        "inside the cell - true metres, also when the table is in "
        "degrees - and an area gives the SHARE of the cell it covers, "
        "from 0 to 1. 'Count' counts features by their midpoint "
        "instead: buildings per cell, say. 'Present' gives 1 where the "
        "class touches the cell at all, and 0 elsewhere.",
    # -- tool 1b, summaries by area (BACKLOG 521; R-61, R-62) ----------
    "areapoints":
        "THE POINTS to summarise: people, addresses, the cells of a "
        "population grid as points, or the output of tool 1, 2 or 7 - "
        "whatever holds the numbers you want per area. In degrees, they "
        "are placed in metres for the run, as in every tool.",
    "areas":
        "THE AREAS: a polygon layer - wards, census tracts, DeSO, "
        "municipalities, counties. They may overlap: one layer can hold "
        "municipalities AND counties, and each area gets its own "
        "results. In another coordinate system than the points, they "
        "are placed in the points' system for the run; the layer itself "
        "is not changed. Leave it empty to have the tool make HEXAGONS "
        "instead, in the next box.",
    # -- tool 1b's hexagons (BACKLOG 533; R-64) ------------------------
    "areahex":
        "OR HEXAGONS, MADE BY THE TOOL where the points are, instead of "
        "an areas layer - so that any result, a population grid or the "
        "output of tool 1, 2 or 3b, can be put on a hexagon grid. "
        "EquiPop's OWN hexagons are laid in metres from the points' own "
        "coordinate system, pointed at the top - the hexagons the "
        "Python engine lays: 107.5 m across has about the area of a "
        "100 m square (10,008 square metres), and the larger ones match "
        "250 m, 500 m and 1 km squares; or type a width. H3 hexagons are "
        "Uber's global grid, which many others use: each hexagon's id "
        "is its H3 index, so the results join to any H3 layer. "
        "Resolution 8 has about the area of an 860 m square, and each "
        "higher resolution is seven times smaller. H3 needs the h3 "
        "package - if it is missing, the tool says how to install it on "
        "this computer - and the points' coordinate system. A point counts "
        "in the ONE hexagon it lies in, by its location - a grid cell's "
        "people are never split - and only hexagons that hold a point "
        "are made. Each reports what an area does: N, the counts, the "
        "statistics, and the hide threshold.",
    "areahexwidth":
        "THE WIDTH OF OWN HEXAGONS, in metres across the flats - from "
        "one flat side to the opposite one, which is also the distance "
        "between the centres of two neighbouring hexagons. Read only "
        "with 'Own hexagons, the width typed in the next box'. A "
        "hexagon w across has the area of a square of 0.93 w: 214.9 m "
        "across matches a 200 m square.",
    "areaname":
        "THE FIELD THAT NAMES EACH AREA - a code or a name. Optional: it "
        "names the area on the points output (without it the areas are "
        "numbered 1, 2, 3 in the layer's order); the areas output keeps "
        "all its own fields anyway. Not used with hexagons, which are "
        "named by their ids.",
    "arealevel":
        "THE LEVEL FIELD, for areas that overlap: which areas belong "
        "together, such as 'municipality' and 'county'. Within a level a "
        "point counts in ONE area - a person lives in one municipality "
        "and one county - and the points output gets one set of columns "
        "per level. Without it, a point inside two overlapping areas "
        "counts in both, which is right for the areas' own results, and "
        "the points output is refused because a point cannot hold two "
        "areas' results in one column. It also matters on borders: a "
        "point on a border that a municipality shares with its county "
        "counts once in each level with it, and in one area only "
        "without it. Not used with hexagons, which never overlap.",
    "areapeople":
        "PEOPLE PER POINT - a population field. Every result is then PER "
        "PERSON: a point of 40 people weighs 40 times one of 1, in the "
        "counts, the shares and every statistic. Empty: each point is "
        "one.",
    "areacounts":
        "COUNT FIELDS - people of a group, households, jobs. Each is "
        "SUMMED over the area (T_) and divided by the area's people "
        "(R_), the same T_ and R_ as tool 1.",
    "areavalues":
        "VALUE FIELDS - income, rent, age, or a result of tool 1 or 2 "
        "such as R_ or Dist_. Each is summarised over the area with the "
        "statistics ticked below, weighted by the people at each point.",
    "areastats":
        "THE STATISTICS of each value field, with tool 2's definitions: "
        "the variance divides by n - 1, the median is interpolated, "
        "percentiles by weight. Mean and median unless you tick others.",
    "areahide":
        "HIDE AREAS WITH FEWER THAN ... PEOPLE: such an area keeps its N "
        "and shows no other result - not Npts, not a count, not a "
        "statistic (Hidden = 1), so a value describing three people is "
        "not published. The same threshold applies to each VALUE field "
        "on its own: where fewer people than that hold a value, that "
        "field's statistics are hidden however many live in the area "
        "(an area of 100 people with one recorded income would "
        "otherwise publish that income as its mean); Nv_ says how many "
        "held a value. Empty: nothing is hidden. WHY "
        "EQUIPOP HELPS HERE: an area can hold three people; a "
        "neighbourhood of k people (tools 1 and 2) always holds k. With "
        "k at or above this threshold, no value rests on fewer people "
        "than it allows, wherever the borders are drawn. Overlapping "
        "neighbourhoods can still differ by only a few people, so this "
        "REDUCES the risk of disclosure; it does not remove it.",
    "areaoutside":
        "POINTS IN NO AREA - on the coast, beyond the edge of the layer, "
        "in a gap between two areas. Snapped (the default): each goes "
        "to the nearest area, at the same distance to the first in the "
        "file, and the run says how many went and how far the farthest "
        "was. Left out: they count nowhere, and the run says how many. "
        "With a level field, this is done within each level. Not used "
        "with hexagons, which leave no point outside one.",
    "areasnap":
        "SNAP ONLY WITHIN ... METRES: a point farther than this from "
        "every area is left out instead, and counted in the messages. "
        "Empty: any distance. Not used when points in no area are left "
        "out, nor with hexagons.",
    "out_areas":
        "THE AREAS, WITH THEIR RESULTS: every area of the layer, also "
        "those with nobody in them (N = 0), with N people, Npts points, "
        "T_ and R_ for each count field, Nv_ (the people with a value) "
        "and a column per statistic for each value field, and Hidden. "
        "With hexagons, a NEW polygon layer of the hexagons that hold a "
        "point, each with Hexagon - its id: the H3 index, or q|r for "
        "EquiPop's own - and the same results.",
    "out_points":
        "THE POINTS, WITH THEIR AREA'S RESULTS (optional): each point "
        "with the name and results of the area it counts in - one set "
        "of columns per level when a level field is given. A point in "
        "no area keeps empty columns. With hexagons, Hexagon names the "
        "point's hexagon.",
    # -- machine 7, step 1: tool 7, who goes where (BACKLOG 515) ------
    "origins":
        "THE PEOPLE: a point layer, in a projected system in metres - "
        "homes, address points, or the cells of a population grid as "
        "points. Each point sends its people to the destinations.",
    "peoplefield":
        "HOW MANY LIVE AT EACH POINT - a population field. Leave empty "
        "when every point is one person. A point with no value is "
        "refused rather than read as 0.",
    "dests":
        "THE DESTINATIONS: a point layer in the same coordinate system "
        "as the people - schools, preschools, workplaces, clinics, "
        "shops.",
    "capfield":
        "HOW MANY EACH DESTINATION TAKES - places, seats, jobs. Leave "
        "empty for no limit at all (then nobody is turned away). 0 is "
        "a destination that is closed. A destination with no value is "
        "refused rather than read as 0.",
    "choose":
        "HOW PEOPLE CHOOSE. Random order, the nearest with room: agents "
        "- people who move together - from every point join one queue "
        "in a random order, "
        "and each takes the nearest destination that still has room - "
        "first come, first served, as at a clinic or a shop. Random "
        "order, drawn by distance decay: the same queue, but each agent "
        "draws among the destinations with room, a nearer one more "
        "often (set the half-life). Closest first: no randomness - the "
        "closest person-destination pairs are matched first, as when "
        "the nearest have priority (preschools, schools). Flows: no "
        "queue and no capacity - each point's people are spread over "
        "the destinations by distance decay, and each destination's "
        "load is the PRESSURE on it, which Sim_Ratio compares with its "
        "places.",
    "decayhalf":
        "THE HALF-LIFE, in metres, for 'drawn by distance decay' and "
        "'flows': a destination this far away weighs half as much as "
        "one at the door, twice as far a quarter. With destinations "
        "spread evenly the average trip comes out near 2.9 half-lives "
        "and the most common one near 1.4 (John's point, 23 November "
        "2026). Not used by the other two choices.",
    "farthest":
        "THE FARTHEST anyone goes, in metres. Beyond it nobody travels: "
        "people whose destinations within it are all full are counted "
        "as unmet. Empty: no limit, so people are unmet only when every "
        "destination is full.",
    "groupsize":
        "AGENT SIZE: the people who move together in the random queue, "
        "as one agent - 10 by default, 1 for one person at a time. "
        "Agents of equal size keep a big point from taking all its luck "
        "at once. An agent that finds less room than it has people "
        "fills it, and the rest go on to the next choice.",
    "runs":
        "HOW MANY TIMES the random queue is drawn. The Sim_ columns are "
        "averages over the runs, and Sim_Spread and Sim_LoadSd say how "
        "much they move from run to run. 20 is a start; more runs, "
        "steadier averages. Closest first and flows draw nothing, so "
        "they run once.",
    "runseed":
        "THE SEED: the same seed, the same numbers, on any computer. "
        "The queue's order and the choices are drawn from two separate "
        "streams of it. To compare two situations - a school closed, a "
        "new one built - keep the seed, so the difference is the change "
        "and not luck.",
    "speed":
        "THE SPEED, in km/h, that turns metres into minutes: 5 for "
        "walking, 15 for cycling. Distances are straight lines in this "
        "first version; streets, barriers and slope come later.",
    "out_origins":
        "THE PEOPLE, WITH THEIR RESULTS: the people layer, each point "
        "with how many found a place, how many did not, and how far "
        "they went.",
    "out_dests":
        "THE DESTINATIONS, WITH THEIR LOAD: how many came, against how "
        "many places, and how often each filled.",
    "out_trips":
        "THE TRIPS: one line from a people point to a destination for "
        "each pair used in the FIRST run, with how many made it. A map "
        "of who goes where.",
    # -- machine 7, step 2: tool 7b, a day (BACKLOG 534, R-65) -------
    "start":
        "WHERE THE DAY STARTS. The first time, the people: a point layer "
        "in metres, as in tool 7. Every time after that, the CHAIN the "
        "run before wrote - it carries every agent's day so far: its "
        "tier-1 place and hours, the stops it has made and when. Run "
        "the activities in the order of priority: tier 1 first (work, "
        "school), then services, then recreation.",
    "whofield":
        "WHO: a field of the people layer saying what KIND of people "
        "each point holds - children, workers, retired. Give the people "
        "layer one point per place and kind: the same place twice, once "
        "for its children and once for its workers, is fine. The chain "
        "keeps it, as Who. Empty: everyone is alike.",
    "who":
        "WHO TAKES PART in this activity: the Who values that do it, "
        "separated by commas, written as they are in the Who field. "
        "Empty: everyone. To send children to school and workers to "
        "work, run 7b twice: first with children here and the schools "
        "as destinations; then, starting from the chain that run wrote, "
        "with workers here and the workplaces. Tier 1 comes first: an "
        "agent has one tier-1 place a day, and none after a stop.",
    "tier":
        "THE ACTIVITY. Tier 1, a necessity - work, school: from home, "
        "for its hours; it becomes the agent's ANCHOR for the day. "
        "Tiers 2 and 3, a service or recreation: a STOP between two "
        "anchors in a time slot - home and back in the evening, work "
        "and home on the way home, work and back in the lunch break - "
        "and what it costs is the DETOUR, the metres beyond going "
        "straight between the anchors. The whole trip and the stay "
        "must fit in the free time the slot leaves.",
    "opens":
        "FROM, hh:mm. For tier 1: when it starts (08:00). For a stop: "
        "when its slot opens - 16:45 for on the way home, when the "
        "tier-1 hours end; 12:00 for the lunch break. The way to and "
        "from the tier-1 place takes NO TIME here: an agent is at home "
        "the moment its hours end, unless a slot opening then holds the "
        "way home.",
    "closes":
        "TO, hh:mm - a stop's slot closes. The stop must be made and the "
        "agent be where the slot leaves it (home, or back at work) by "
        "then. Not used by tier 1, whose end is its start, its hours "
        "and its break.",
    "hours":
        "HOURS - a number, or the name of a field of the start layer. "
        "For tier 1: the hours spent there (8). For a stop: how long it "
        "lasts there (0.5 for half an hour at a shop).",
    "breakat":
        "BREAK AT, hh:mm - tier 1 only. The break is free time AT the "
        "tier-1 place: a stop in it goes from work and back to work, "
        "so only places near work fit. Empty: no break.",
    "breakmin":
        "BREAK MINUTES - the break's length (45). Tier 1 only; its end "
        "is the start, the hours and the break.",
    "days":
        "DAYS. Every agent lives a weekday and a weekend day. Each day "
        "has its own queue and its own places - a capacity is per day. "
        "Weekdays for work and school; a week for a shop, whose results "
        "then weigh a weekday 5 and a weekend day 2.",
    "daychoose":
        "HOW PEOPLE CHOOSE, as in tool 7 but without flows. Random "
        "order, the nearest with room: one queue in a random order, "
        "each agent taking the place with room - for a stop, the one "
        "least out of its way. Drawn by decay: the same queue, each "
        "agent drawing among places with room, one a half-life further "
        "out of its way half as often. Closest first: no randomness, "
        "the closest pairs - for a stop, the smallest detours - first.",
    "dayhalf":
        "THE HALF-LIFE in metres, for 'drawn by decay': for tier 1 of "
        "the trip from home, for a stop of the detour.",
    "dayfar":
        "THE FARTHEST, in metres: for tier 1 the trip from home, for a "
        "stop the detour - the metres beyond going straight between the "
        "anchors. People whose places within it are all full are "
        "unmet. Empty: no limit.",
    "dayspeed":
        "THE SPEED in km/h - a number, or a field of the start layer (4 "
        "for the elderly walking, say). It turns a stop's metres into "
        "minutes, which must fit in the free time. Empty: 5, or the "
        "speeds the chain already has. On a chain, a speed given here "
        "is the speed of the people taking part, on this run's days, "
        "from now on; everyone else keeps their own - and a field is "
        "read only where people take part, so it may hold 0 or nothing "
        "for the rest. Distances are straight lines.",
    "dayruns":
        "RUNS - possible worlds. Run 2 of every activity continues run 2 "
        "of the one before, so an agent's day holds together, and the "
        "runs show how much the outcome depends on chance. Set when the "
        "chain starts; a chain keeps its own.",
    "daygroup":
        "AGENT SIZE: the people who travel together as one AGENT - 10 "
        "by default, 1 for one person at a time. Set when the chain "
        "starts. An agent that finds room for only some of its people "
        "splits in two: both keep the agent's number, Part tells them "
        "apart, and each part then lives its own day.",
    "out_people":
        "THE PEOPLE, WITH THIS ACTIVITY'S RESULTS: one point per people "
        "point, Home being its row - how many took part, got a place, "
        "found every place full, or (a stop) had no time; and how far "
        "they went, or how far out of their way.",
    "out_daytrips":
        "THE TRIPS of the first run as lines: tier 1 from home to its "
        "place; a stop from one anchor through the place to the next, "
        "with when it left and when it was back. Agent and Part say "
        "whose trip it is; FromPlace and ToPlace where it starts and "
        "ends.",
    "out_chain":
        "THE CHAIN: every agent's day so far, one point at home per "
        "agent, run and day. Start the next activity from it. It is the "
        "simulation's own record: what each agent did, where and when.",
    # v1.62.0, BACKLOG 438: tool 0's one box.
    "show":
        "WHICH TOOLS THE TOOLBOX SHOWS. Tools 1 and 2 - counts and "
        "shares, value statistics - are always shown. Tools 3 to 7 - "
        "raster curation, spatial demography, the downloads (5a to "
        "5c), the folder inventory and who goes where - are hidden "
        "until you choose "
        "'All tools' here. Hiding only changes the list: nothing is "
        "uninstalled, results do not change, and the choice is kept "
        "for the next session and for both QGIS and ArcGIS Pro on this "
        "computer. Choose 'Only tools 1 and 2' to hide them again.",
    # BACKLOG 102/42. Stata reached the decay boxes first (1.39);
    # QGIS still has none, and Pro's wording should come from here
    # when 102 is done rather than being written a third time.
    "decaymodel":
        "Weights each neighbour by how far away it is, and reports the "
        "weighted totals alongside the plain ones: ND_ for the "
        "population, TD_ for each group, RD_ for the share. "
        "THE NEIGHBOURHOOD ITSELF IS UNCHANGED. k still means the k "
        "nearest people - ask for 300 and you get the 300 nearest - "
        "and the radius is still the distance you must travel to "
        "reach them. Only the contents are re-weighted, so a person "
        "at the edge counts for less than one standing beside you. "
        "The decayed totals are therefore always smaller than the "
        "plain ones. "
        "negexp halves the weight every half-life and is the usual "
        "choice. power falls quickly and then very slowly, so distant "
        "places never quite stop counting. expnormal, expsqrt and "
        "lognormal shape the curve differently again - see the "
        "manual.",

    # BACKLOG 168. Written here so every door says the same thing;
    # Stata reached it first (1.38), QGIS and Pro still to come.
    "missingcodes":
        "Values that mean NO DATA rather than a number, listed and "
        "separated by spaces. Census and register extracts carry "
        "these: -666666666 for a suppressed median in US ACS data, "
        "-9 or 999 elsewhere. Left undeclared they are arithmetic - a "
        "neighbourhood mean lands near minus forty million, and it "
        "lands there quietly. "
        "A case whose value is declared missing STILL COUNTS AS "
        "PEOPLE towards k, and still receives its own results; only "
        "its value drops out. Shares are then divided by the people "
        "actually observed, never by everybody present: 400 people "
        "with 60 of unknown group gives a denominator of 340. "
        # BACKLOG 566, R-77 (John, 31 December 2026)
        "The codes are taken out of the group and value columns "
        "only, never out of the population: a group may use 1 for "
        "'not known' where a household of one person is real. A "
        "population that holds a declared code still counts as that "
        "many people, and the run says so. If the code means 'not "
        "known' in the population too, set those rows to missing "
        "before the run; they then hold nobody and still get their "
        "own results.",

    "layer": "The points to analyse - a point layer (coordinates are "
             "read straight from the geometry) or a plain table with "
             "coordinate columns. Coordinates must be metric; degree "
             "data is refused unless auto-projection is ticked.",
    "coordsrc": "Auto uses the geometry when the input has any, and "
                "attribute fields otherwise. Choose Attribute fields "
                "to override, e.g. when a layer carries coordinates "
                "in columns you trust more than its geometry.",
    "xfield": "The easting column - only for tables or attribute "
              "mode. Guessed when the name is recognisable "
              "(X/East/Easting/POINT_X...); no renaming is needed.",
    "yfield": "The northing column - only for tables or attribute "
              "mode.",
    # BACKLOG 351, JOHN'S QUESTION. The last two sentences are here
    # because the runtime refusal alone came too late: he asked
    # whether a negative population could be allowed, meaning net
    # migration, and the answer belongs where somebody chooses the
    # field rather than only where they are stopped. Shared text, so
    # all four doors say it - a second copy is how wording drifts
    # (105, 338).
    "pop": "How many each point stands for - people, jobs, dwellings, "
           "services, anything countable. Leave empty when every point "
           "counts as one. k counts these, so this field decides how "
           "far the k-search must travel - and in Value Statistics "
           "every statistic is weighted by it, so a point standing for "
           "40 counts 40 times a point standing for one. It must be "
           "ZERO OR MORE: a neighbourhood grows outward until it holds "
           "k of these, so a total that can FALL with distance has no "
           "single radius at which k was reached, and the run is "
           "refused rather than guessed at. Fractions are fine - "
           "WorldPop counts are fractional and are carried as given. "
           "A quantity that is legitimately negative - population "
           "CHANGE, net migration, a balance - is a MEASUREMENT and "
           "not a population: put it in Value Statistics' value field "
           "and keep the headcount here, and you get its "
           "population-weighted mean, median and spread over each "
           "neighbourhood.",
    "treat": "Group counts: persons of the group at this point (use "
             "0/1 when points are individuals). Produces T_<group>_k "
             "(count) and R_<group>_k (share). These columns are "
             "ADDED UP across the neighbourhood, so give TOTALS, "
             "never averages: total income at this point, not mean "
             "income per person here. A per-point average belongs in "
             "tool 2 (Value Statistics), which weights it by the "
             "reference population instead of summing it.",
    "k": "One or more k values, space-separated (200 1600). Each k "
         "gives its own neighbourhood: the nearest k PERSONS, so the "
         "radius floats and Dist_k reports it.",
    # BACKLOG 337/338. The shared text, so all three doors say it.
    # Marina's pull request added a Stata-only copy of this; the box
    # is not Stata-specific and a second copy is how the wording
    # drifts (BACKLOG 105). What IS Stata-specific lives in
    # STATA_EXTRA in tools/make_sthlp.py.
    "r": "Fixed radii in your coordinate units, space-separated. The "
         "mirror image of k: the area is fixed and the population "
         "floats (N_r###), and there is no Dist_ - the radius IS the "
         "distance. Each radius becomes part of a column name, with a "
         "decimal point written as an underscore, so r=100.5 gives "
         "N_r100_5. Radii are carried to six decimal places; two that "
         "differ by less than that cannot be told apart in a name, "
         "and the run stops rather than quietly writing one column "
         "where you asked for two.",
    "model": "Distance decay weighting. 'no decay' counts every "
             "neighbour equally inside the neighbourhood.",
    "halflife": "A distance in metres that anchors the decay curve. "
                "WHAT IT MEANS is set by the calibration box: by "
                "default, half of all trips are shorter than this, so "
                "a median commute from a survey goes straight in. Only "
                "used when a decay model is chosen.",
    # BACKLOG 317 -----------------------------------------------------
    "calibration": "WHAT THE HALF-LIFE DISTANCE MEANS. Only matters for "
                   "expnormal, expsqrt and lognormal - for negexp the two "
                   "readings give the same answer, and power has only "
                   "one. HALF-LIFE (the default): half of all trips are "
                   "shorter than this distance, so a survey median goes "
                   "straight in. This is the reading Östh, Lyhagen and "
                   "Reggiani (2016) advocate and that old EquiPop used. "
                   "HALF-PROBABILITY: a neighbour at this distance counts "
                   "half as much as one next door. EquiPop 1.30 to 1.47 "
                   "used this for every model without saying so. Power "
                   "has no half-life - its curve never encloses a finite "
                   "area, so no median exists - and uses half-probability "
                   "whatever is chosen, saying so in the messages. Both "
                   "betas are always printed, so the difference is "
                   "visible.",
    "decayeps": "Where the decayed sum is cut off: neighbours whose "
                "weight falls below this are ignored. A decayed sum "
                "has no natural edge, so this is what bounds the "
                "search. 1e-6 (the default) reaches about 20 "
                "half-lives and is slow; 1e-3 reaches about 10 and "
                "runs roughly four times faster, with a difference "
                "far below any sampling error. The actual distance "
                "in metres is reported in the messages.",
    "restgroup":
        "Optional. Name only the values you care about in the table "
        "above, then type a name here - say 'other' - and EVERY "
        "remaining value of the category field joins that group "
        "automatically. With 130 POI types this is the difference "
        "between five rows and a hundred and thirty.",
    "restinpop":
        "This tick decides what the shares are shares OF, so it is "
        "worth a moment. TICKED: the other values count as "
        "population, so 'fast food' is measured against everything "
        "present - benches and postboxes included. UNTICKED: only "
        "the values you named are population, so 'fast food' is "
        "measured against the eating places you listed. Both are "
        "real questions and they look identical on screen; pick the "
        "denominator you mean.",
    "keepoutside":
        "What happens to a row whose type you did NOT include - a "
        "library, when the reference population is eating places. "
        "'Give them results, counting as zero' (the default): the "
        "library is nobody's neighbour and changes no one else's "
        "numbers, but it still gets its own results, so you can ask "
        "what is around the library. 'Leave their results Null': the "
        "row is dropped from the run entirely. Note that a row you "
        "DID include whose count field is empty behaves like the "
        "first case anyway - zero people, still gets results.",
    "refmode":
        "How the reference population is built, from the simplest "
        "way upward. 'Every point counts as one' needs nothing else - "
        "one row, one thing; if the count field is filled all the "
        "same, each row counts as its value there, and the run says "
        "so. 'A field holds the count' is for rows "
        "that stand for several people (or guests, or dwellings), "
        "and refuses to run without the field. "
        "'Only selected types' is for a layer holding many kinds of "
        "object where only some belong: eating places among all POIs, "
        "say. Boxes that the chosen way does not need are greyed out.",
    "treatmode":
        "How the treatment population is built - the thing you count "
        "inside each neighbourhood. 'Not measuring one' is a real "
        "answer: you then get N and Dist_k alone, which is how far "
        "away the k nearest are. 'One column per group' suits data "
        "with a column of counts per group. 'Types from a type field' "
        "suits a labelled column, and you say which labels form which "
        "group. There is no count field here: k belongs to the "
        "reference population, so the treatment is counted in the "
        "same units and every share sits between 0 and 1 - unless "
        "'Count each typed group as' says one per row.",
    # BACKLOG 553, R-75
    "typecount":
        "Read only with 'Types from a type field, grouped'. A typed "
        "group is counted in the reference population's count field, "
        "as the reference is, so R_ is a share between 0 and 1: of "
        "the 500 people around you, how many are of that type. That "
        "suits types that belong to the people themselves, such as "
        "country of birth. When the layer holds people AND places - "
        "a population column, 0 in the place rows, and the places' "
        "types in the type field - a place holds no people, so every "
        "group would come out zero. 'One per row' counts each row of "
        "a group once: T_ is how many places of the group are among "
        "your neighbours, and R_ is places per person, which can go "
        "above 1. With no count field every row counts as one "
        "anyway, and the two choices give the same numbers.",
    "treatcatfield":
        "The column holding the type of each object, for building "
        "the groups. Usually the same column the reference "
        "population used - choose it here as well, so this section "
        "reads on its own.",
    "reftable":
        "Which values of the category field belong to the REFERENCE "
        "population - the people or places whose k nearest form each "
        "neighbourhood. Leave it EMPTY and every row belongs. This "
        "one choice decides what your shares are shares OF: list the "
        "eating places and 'fast food' is measured against eating "
        "places; leave it empty and the same run measures fast food "
        "against every point in the layer.",
    "treattable":
        "Which values form which GROUP in the treatment population - "
        "the thing you are counting inside each neighbourhood. One "
        "row per value: the value, and the name of the group it "
        "joins. Rows sharing a group name merge, so 'restaurant', "
        "'cafe' and 'pub' can all become 'eating'. You get a T_ "
        "column (the count) and an R_ column (its share of the "
        "reference population) for each group.",
    "treatvalue_RETIRED":
        "How much each row counts in the TREATMENT population. Leave "
        "it empty and the reference population's field is used, which "
        "is almost always what you want: both populations counted in "
        "the same units, so every share sits between 0 and 1. Give a "
        "different field and the R_ columns become a ratio of two "
        "different things - revenue per guest, say - which is a real "
        "measure but not a percentage.",
    "cattable": "One row per category value: which group it joins "
                "(leave blank for none) and whether it counts as "
                "population. Rows sharing a group name merge into "
                "that group - so no separators to remember, and a "
                "value can belong to a group WITHOUT being part of "
                "the population (services near residents).",
    "groupscount": "Whether category groups count PERSONS (weighted "
                   "by the population field, so shares have the same "
                   "denominator as N) or PLACES (rows).",
    "barrierraster":
        "A raster of crossing costs, one number per cell: how much "
        "effort it takes to pass through there. NoData or zero means "
        "free. Use it when the obstacle is continuous - marshland, "
        "rough terrain, a built-up core - rather than a line on a "
        "map.",
    "barrierrasters": "Friction rasters, where each cell value is "
                      "the crossing cost - positive deters, negative "
                      "carries, and -1 is the refused floor. They "
                      "combine with the rows "
                      "of the barrier table by the same overlap "
                      "rule.",
    "barriertable": "One row per barrier source - a point, line or "
                    "polygon layer, or a table of cells - "
                    "with the field holding its friction. Friction is "
                    "a DELAY, not a distance: entering a cell costs "
                    "1 + friction, so 3 is a river (four rounds), 0 "
                    "is open ground, and a NEGATIVE value down to -1 "
                    "is a facilitator - -0.9 makes a cell a tenth of "
                    "a round, which is how a motorway is modelled. "
                    "-1 and below are refused. That is the cost of "
                    "crossing a cell: the cell a trip starts in and "
                    "the cell it ends in count as open ground, so a "
                    "home beside a railway is not inside it. Several "
                    "sources combine per the overlap rule, so a "
                    "river, a railway and a lake can be given "
                    "together.",
    "hlfield": "A field giving each point its OWN half-life in "
               "metres - an estimated median travel distance, a "
               "group-specific potential, whatever you have "
               "estimated. Rows are grouped into bandwidth bins and "
               "each bin gets its own exact pass.",
    "hlfromdist": "Self-calibrating bandwidth: enter a k, and each "
                  "point's own Dist_k - the radius it needed to "
                  "gather k persons - becomes its half-life. Dense "
                  "places get sharp kernels, thin places broad ones, "
                  "with no external estimate.",
    "hlbins": "How many bandwidth bins to use when the half-life "
              "varies. More bins follow the distribution more "
              "closely and cost more passes; distinct values fewer "
              "than this get an exact pass each.",
    "seed": "Seed for the parts of EquiPop that draw at random. Two "
            "uses. (1) Permutations, so a pseudo-p-value can be "
            "reproduced. (2) From 1.30, the 'sampled' growth model, "
            "where the cells of the ring that crosses k enter in an "
            "order drawn from this seed. Under 'whole' and "
            "'proportional' the counting engines remain fully "
            "deterministic and this seed does not affect them; under "
            "'sampled' it decides the answer. The order depends on "
            "the seed and on each cell's position, not on the row "
            "order of your file, so a re-sorted or re-exported "
            "dataset reproduces the same run. Leave it empty and one "
            "is drawn AND PRINTED, so an unplanned run can still be "
            "repeated afterwards. Recorded in the run manifest.",
    "catfield": "Build population and groups from the VALUES of one "
                "column (codes or names both work) instead of "
                "count fields.",
    "popvalues": "Which category values form the population. Empty "
                 "means all rows. Comma-separated, no quotes needed.",
    "treatvalues": "Which category values form groups: typeA; typeB "
                   "for one group each, or groupname: typeA, typeB "
                   "to merge several values into one named group.",
    "barrier": "Barriers as a DISTANCE INGREDIENT: a point, line or "
               "polygon layer, a table of cells, or a raster. Lines "
               "charge every grid cell they cross, polygons every "
               "cell they cover, rasters are sampled at cell "
               "midpoints.",
    # BACKLOG 306 -----------------------------------------------------
    "barrierclass": "OPTIONAL, AND IT CHANGES THE ARITHMETIC. Without "
                    "it every barrier FEATURE is charged to every cell "
                    "it crosses, and OSM cuts one street into a new "
                    "record wherever a tag changes - so a junction "
                    "holding 'unclassified' three times and "
                    "'trunk_link' twice is charged five times, which "
                    "is a fact about how the data was fragmented "
                    "rather than about the world. Name the field "
                    "holding the class (fclass on OSM roads) and each "
                    "CLASS is charged once per cell instead. Measured "
                    "on downtown Los Angeles, per-feature counting "
                    "gave cell costs from 1 to 166 where the friction "
                    "table topped out at 8. The same rule machine 3's "
                    "vector join has used since 1.47.4. Dissolving by "
                    "class first achieves the same thing and is a "
                    "reasonable GIS step; this saves it.",
    "barrierfield": "The numeric field holding each feature's "
                    "crossing cost in rounds. For rasters the cell "
                    "value is the cost and this box is unused.",
    # v1.66.0, R-57 and R-58 (BACKLOG 516)
    "barrierrole":
        "WHAT THE BARRIER LAYER DOES. Ground is what you move ON - "
        "forest 5, marsh 8, a field 0.5. An obstacle is what you must "
        "CROSS - a river 3, a railway 2 - and adds to the ground: a "
        "river in a forest costs both. A way is what CARRIES you - a "
        "path 0, a road -0.5, a bridge - and where there is one it "
        "replaces everything else in the cell; the best way wins and "
        "ways never add up. Each cell takes the lower of ground + "
        "obstacles and its best way, so a path through a forest is "
        "simply 0, not a correction of the forest's 5. 'As the overlap "
        "rule says' keeps the behaviour before 1.66.0. When some "
        "sources have a role, one without counts as an obstacle.",
    "barrierrolefield":
        "A FIELD GIVING EACH FEATURE ITS OWN ROLE - ground, obstacle or "
        "way - for a barrier layer holding several kinds (paths and "
        "rivers merged into one layer). An empty value takes the "
        "layer's role from the box above.",
    "rasterrole":
        "WHAT THE FRICTION RASTER DOES - usually GROUND: a land-cover "
        "raster of forest, marsh and fields that the paths and roads of "
        "the barrier layer then cut through as ways. Same choices as "
        "the barrier layer's role.",
    "barrieragg": "How several barrier features sharing one cell "
                  "combine. Additive (the default) stacks costs - a "
                  "river crossed at a railway costs both. Max/min/"
                  "mean are available when stacking is wrong. With "
                  "roles, it combines the ground values of a cell, "
                  "and its obstacle values; ways always take the "
                  "best. However they combine, no cell ends below "
                  "-0.99 - a hundredth of a round: where facilitators "
                  "add up past that (two roads at -0.6 are -1.2) the "
                  "cell is set to -0.99 and the run says how many "
                  "(R-58).",
    "barrierx": "Easting column of a TABULAR barrier input.",
    "barriery": "Northing column of a tabular barrier input.",
    "dem": "Elevation raster: slopes become extra effort, so uphill "
           "neighbours are farther away than flat ones.",
    "tau": "Effort budgets in rounds, space-separated. With barriers "
           "or terrain, N_tau### counts the persons reachable within "
           "that many rounds instead of within a plain radius.",
    "roundtrip": "Count the journey home as well - the budget must "
                 "cover getting there AND back.",
    "existing": "What to do when result fields of the same name are "
                "already present: overwrite them, or stop.",
    "outmode": "Append results to the input layer, or write a new "
               "feature class (recommended for shapefiles: a file "
               "geodatabase has no 10-character field-name limit).",
    "outfc": "Path and name of the new {target}. Put it in "
             "{container} to keep full-length result names - "
             "shapefile field names are capped at 10 "
             "characters.{formatnote}",
    "outtable": "Where a TABLE input's results are written (.csv). "
                "The output carries your coordinates plus the result "
                "columns, in the original row order. A table input "
                "can take BOTH this and a new feature class, and then "
                "both are written.",
    "tablecrs": "The coordinate system your X and Y columns are in. "
                "A table carries none - a CSV of eastings and "
                "northings is two columns of numbers and nothing "
                "more - so EquiPop has to be told, and it will not "
                "guess. Leave it blank and the run still works: the "
                "distances are in whatever unit the columns are, and "
                "nothing about the numbers changes. What it costs is "
                "the MAP - a new feature class written from a table "
                "with no coordinate system declared cannot be placed "
                "on a basemap or reprojected until you run Define "
                "Projection on it. Filling this box is also what puts "
                "an honest CRS in the run manifest instead of the "
                "word 'unknown'. Only projected (metric) systems are "
                "accepted: EquiPop measures neighbourhoods in metres, "
                "and a degree is not a length.",
    # JOHN, 10 OCTOBER 2026: "it doesn't indicate how to ask the data
    # (i.e. run and rerun with information described in output)". The
    # old text said the report exists and never said how to see it,
    # which makes it a fact rather than an instruction. The LOOP is
    # the answer and it is door-neutral: leave the size unset, read
    # the note the run prints, set the size, run again.
    "unit": "The grid cell size in metres. Bigger cells mean fewer "
            "origins and much faster runs; smaller cells mean finer "
            "geography. This is the strongest speed control you "
            "have. Any size above zero works, fractions included "
            "(2.5 is fine).\n\n"
            "NOT SURE WHAT TO PUT HERE? Ask the data, in two runs. "
            "Leave the size unset and run as usual: at the end, "
            "EquiPop reports whether another size would suit this "
            "data better, naming one. Then set it and run again. "
            "The report gives, for each candidate size, how many "
            "cells it makes - the cost - and what share of your "
            "people would end up in a cell that already holds k on "
            "its own. Those people have no measured radius: their "
            "whole neighbourhood is that one cell, so k stops making "
            "any difference to them. Nothing is ever changed for "
            "you; the size stays whatever you set or inherited.",
    # BACKLOG 385. One text, four doors: `equipop unit` in Stata, the
    # report in the QGIS log and the Pro messages, and
    # equipop.unitsize.advise_unit() in Python.
    "unitadvice":
        "What cell size does this data want? A read-only report, and "
        "a cheap one - it needs no neighbour search, only a count per "
        "candidate size. For each size it gives the number of cells "
        "(the cost) and the share of people living in a cell that "
        "already holds k on its own. Those people have no measured "
        "radius: their whole neighbourhood is that one cell, the "
        "distance comes from the self-potential formula instead of "
        "from the data, and asking for a bigger k returns the same "
        "answer. It also flags sizes finer than the data itself, "
        "where the extra cells buy nothing. There is deliberately no "
        "single recommended number, because density is not uniform - "
        "what you get is the trade-off, and the choice stays yours. "
        "Nothing is changed by running it.",
    "selfpot": "Self-potential: how far away what is LOCAL - what "
               "your own cell already holds, the quantity "
               "reported as N_local - is treated as being. Rows "
               "are snapped to a "
               "grid, so everything in the origin's own cell sits at "
               "exactly the origin - distance zero - unless you say "
               "otherwise. That matters wherever one cell already "
               "contains k of whatever you are counting, which "
               "happens in a dense block or at a large cell size: "
               "the radius comes out as zero and k stops making any "
               "difference, so the nearest 100 and the nearest 1000 "
               "give the same answer. Leave this at 1 and the "
               "distance is estimated by spreading the cell's "
               "contents evenly across it, which recovers the radius "
               "you would have measured from individual points to "
               "within a fraction of a percent. Set it to 0.71 for "
               "the median distance instead of the radius, or to 0 "
               "to reproduce results from before this setting "
               "existed.",
    # ---- machines 3 and 4, BACKLOG 294 -----------------------------
    # Added v1.47.11. These THIRTEEN parameters had no entry, which is
    # why make_help_xml.py covered only two of the four tools: it
    # refuses to write a sidecar with a gap, so it wrote none, and
    # both tools showed "There is no explanation for this parameter"
    # against every box. Their summary and usage text existed all
    # along and could not reach Pro for want of a file.
    # ---- machine 6, BACKLOG 269 -------------------------------------
    # ---- the lattice join, BACKLOG 298 -------------------------------
    "joincombine": "WHAT HAPPENS WHEN SEVERAL CHARGES LAND IN ONE "
                   "CELL. 'Add them up' is the default and the "
                   "barrier model's rule since it began: a river "
                   "crossed at a railway costs both. Largest, "
                   "smallest and average are there for measures that "
                   "should not stack - a slope does not get steeper "
                   "because two polygons describe it.",
    "joinhow": "HOW MUCH OF A FEATURE A CELL HAS TO HOLD before it is "
               "charged. 'Centroid only' takes the feature's midpoint "
               "and charges one cell - right for shops, clinics and "
               "bus stops, and badly wrong for a road, which is put "
               "wherever its middle happens to fall. 'EACH CLASS "
               "ONCE' (the default) charges every cell the feature "
               "genuinely touches, and charges each CLASS in that "
               "cell once however many features carry it - which "
               "matters because OSM cuts one street into many records "
               "wherever a tag changes, so a junction holding five "
               "pieces of the same road would otherwise cost five "
               "times and the friction would be partly a fact about "
               "how the data was cut. 'Length or share' keeps the "
               "measure instead: metres of line, or the fraction of "
               "the cell a polygon covers. Use it for a COMPOSITION "
               "question - what share of this cell is forest - and "
               "not for a barrier, where what matters is that the "
               "thing has to be crossed at all. Corner and edge "
               "touches are free under every rule. POINT LAYERS are "
               "detected and use the centroid rule, because a point "
               "has no length and no area and the three are the same "
               "thing for it.",
    "joinclass": "THE FIELD THAT SAYS WHAT EACH FEATURE IS - fclass "
                 "on an OSM extract, or highway, landuse, natural. "
                 "Required by 'each class once', because without it "
                 "there is nothing to collapse on and every segment "
                 "would be charged separately. Run 'What is in this "
                 "folder?' over the data first and it lists the "
                 "distinct values of exactly these columns, so you "
                 "never have to remember them.",
    "joinfield": "THE VALUE EACH CHARGE IS WORTH - a number you "
                 "prepared in GIS, one per feature. Give every road "
                 "class its friction, every land use its cost, and "
                 "the tool adds up what a cell holds. Left blank, "
                 "each charge is worth 1, which counts rather than "
                 "weighs. THE VALUES ARE YOURS TO SET AND THAT IS "
                 "DELIBERATE: a table of class values inside this "
                 "dialog would be a second vocabulary to maintain, "
                 "and the one on the layer is already right. A NULL "
                 "is read as 1 rather than 0, so a missing value "
                 "leaves an additive run's total unchanged - fill "
                 "them yourself if 0 is what you mean, because a "
                 "silent 0 and a real 0 must not look alike.",
    "joinname": "The name of the new column on the output points. It "
                "joins on the LATTICE INDEX rather than by distance, "
                "so a cell either holds the feature or it does not, "
                "and cells the layer never touched carry a real 0.0 "
                "- the same rule the rasters follow.",
    "joinlayer": "A LAYER TO PUT ON THE SAME GRID as the rasters - "
                 "points, roads, land use, water, railways. QGIS can "
                 "join layers perfectly well; THE HARD PART IS THE "
                 "LATTICE, because EquiPop knows the exact grid the "
                 "raster points sit on and a join done outside is "
                 "approximate at every cell boundary. Here it is "
                 "exact, because the grid is ours. It must be in a "
                 "coordinate system that can be converted to the "
                 "rasters'; the conversion is done for you.",
    "sidecars": "The companion files folded into this row. A "
                "SHAPEFILE IS ONE THING IN FIVE FILES - .shp, .dbf, "
                ".shx, .prj, .cpg - and listing all five buries the "
                "layers you came to see: a Swedish OSM extract came "
                "out as 109 rows of which 91 were companions. They "
                "are counted here instead. A .dbf with NO .shp beside "
                "it is not a companion and is listed on its own, as a "
                "vector with no geometry, because it still holds real "
                "data.",
    "deep": "ALSO LIST THE DISTINCT VALUES of any classification "
            "column - fclass, highway, landuse, natural, amenity. "
            "This is the part that saves typing later: the grouping "
            "you want for an OSM extract is built FROM the values "
            "actually present, and reading them here means no other "
            "tool has to ask you to remember them. It reads the class "
            "column only, never the geometry, so a 700 MB country "
            "extract is inventoried without being loaded - but on a "
            "folder of many large vector files it is still the slow "
            "part, so untick it when you only want the lattices. A "
            "column with thousands of distinct values is reported as "
            "a COUNT rather than a list, because forty thousand "
            "street names are an identifier and not a "
            "classification.",
    "write": "SAVE equipop_inventory.json IN THE FOLDER. Ticked by "
             "default, because the file is what other tools read "
             "instead of asking you to type class names into a "
             "dropdown. It records everything, including the class "
             "values this table truncates. Nothing else in the folder "
             "is touched. Untick it when the folder is read-only, or "
             "when you are looking at somebody else's data and would "
             "rather leave no trace - the table still appears either "
             "way.",
    "folder": "THE FOLDER OF POPULATION RASTERS (.tif). Subfolders "
              "are searched, so a download that arrived as one folder "
              "per country can stay exactly as it is - nothing needs "
              "renaming, moving or merging. EquiPop reads the "
              "filenames to work out what each raster is: which "
              "country, which year, which age-and-sex cohort. It "
              "recognises the WorldPop and GHSL conventions without "
              "being told. If your files follow some other scheme, "
              "describe it in the Filename pattern box rather than "
              "renaming hundreds of files. One file may need a new "
              "name all the same: a raster whose name would give a "
              "column called gx, gy, lon, lat or iso3 is refused, "
              "because those five are the names of EquiPop's own "
              "columns. Every raster in the folder "
              "must share one coordinate system; a mixed folder is "
              "refused with a list of what it found, because silently "
              "mixing two CRS is how a continental run produces a map "
              "that looks plausible and is wrong.",
    "crs": "THE PROJECTION TO WORK IN. Leave it blank and EquiPop "
           "suggests one from the data's own extent - UTM or a "
           "national grid, whichever fits - and says in the messages "
           "which it chose. Set it when you need results to line up "
           "with something else, or when the suggestion straddles two "
           "zones. It must be a METRIC system: k-nearest-neighbour "
           "distances are metres, and degrees are not a length. "
           "Degree data is refused with the projection that fits, "
           "rather than quietly analysed as if a degree of longitude "
           "were the same distance everywhere.",
    "weight": "WHICH PEOPLE DEFINE THE NEIGHBOURHOOD - k is a number "
              "of them. With one population raster, leave it blank and "
              "EquiPop will say which it used. A folder of age and sex "
              "cohorts has no single column of people; LEFT BLANK, it "
              "is taken as EVERYBODY when the folder settles who that "
              "is - every age band for women and men of one year (f_ "
              "plus m_, as 5a fetches by default), or every band of the "
              "t_ files - and the log says which. Any other folder is "
              "refused, with the reason, rather than guessed at. To "
              "choose, name the sum: 'total' (the t_ files - everybody) "
              "or 'sexes' (f_ plus m_ - everybody). Or name one column "
              "to make that cohort the population. Whatever "
              "it holds, k counts: if the column holds households, k is "
              "households. Leave k blank as well and no population is "
              "needed at all - you get the point table.",
    "sumcohorts": "ADD ALL COHORTS INTO ONE POPULATION. Age-and-sex "
                  "downloads arrive as many rasters - one per cohort "
                  "per country - and most questions want the total. "
                  "Tick this and they are summed into a single "
                  "population before anything is counted. Leave it "
                  "unticked to keep the cohorts apart, which is what "
                  "you want when the cohorts themselves are the "
                  "subject. Ticking it does not discard anything: the "
                  "cohort files are read, not altered.",
    "pattern": "YOUR OWN FILENAME PATTERN, when the files do not "
               "follow a convention EquiPop knows. Leave it blank and "
               "the WorldPop and GHSL schemes are recognised "
               "automatically. Supply one - naming the parts that "
               "carry the country, the year and the cohort - and "
               "EquiPop reads yours instead. This exists so that a "
               "folder of several hundred files can be used as it "
               "stands. Renaming them to suit the software is the "
               "thing this box is here to prevent.",
    "tiles": "A FOLDER FOR A TILED, RESUMABLE RUN. Leave it blank and "
             "the run happens in memory, which is right for a study "
             "area and wrong for a continent. Give a folder and the "
             "work is split into tiles written as they finish, so a "
             "run that stops - a crash, a full disk, a closed laptop "
             "- can be started again and picks up from the tiles "
             "already done rather than from the beginning. Use it "
             "whenever the run is long enough that losing it would "
             "matter. The folder should be empty or hold tiles from "
             "the same run; EquiPop checks the settings match before "
             "it reuses anything.",
    "indices": "WHICH DEMOGRAPHIC INDICES to compute - ageing index, "
               "child-woman ratio, dependency ratio, sex ratio. Tick "
               "as many as you want: THEY COST ONE PASS, NOT ONE "
               "EACH. The neighbourhoods are built once and every "
               "ticked index is read off the same counts, so four "
               "indices take barely longer than one. Each arrives as "
               "its own column, per k.",
    "points": "THE POINTS MACHINE 3 MADE, INSTEAD OF THE FOLDER "
              "(v1.60.1). Machine 3 with no k writes the rasters as one "
              "point layer - every cohort a field, iso3 beside them. "
              "Those points are the same people as the folder, so "
              "machine 4 can start from either, and gives the same "
              "answers from both. Use this box OR the folder box, not "
              "both. The layer must keep the cohort fields (f_15_2020 "
              "and so on) and, for rates and life expectancy, iso3; "
              "the long shape (one row per point per cohort) is turned "
              "back into fields. A layer made with 'Add all cohorts "
              "into one population' holds only 'pop', which no index "
              "can be read from. A blank cohort value is read as "
              "nobody, and the log counts them per field; text or a "
              "negative number is refused.",
    "rates": "RATES AND LIFE EXPECTANCY, MODEL-BASED (v1.60.0). An "
             "age-and-sex folder holds people, not births or deaths, so "
             "none of these is measured: each neighbourhood's age "
             "pyramid is read AGAINST ITS NATION'S, and the nation's "
             "own age patterns of death and birth (UN World Population "
             "Prospects 2024, shipped with EquiPop) do the rest. Life "
             "expectancy at 60 holds up in tests on populations with "
             "known answers; at 50, 30 and birth it does not - a place "
             "growing faster than the nation, or drawing young "
             "migrants, reads as one with different mortality - so "
             "those three are marked UNRELIABLE and belong in a model "
             "as predictors only. TFR comes from the children under "
             "five per woman, weighted by the nation's fertility by "
             "age; CBR from the same children; CDR uses the nation's "
             "death rates below 60 and, from 60, the level this "
             "neighbourhood's e60 implies. Use a k of 5,000 or more for "
             "life expectancy - fewer people leave the oldest bands "
             "nearly empty. The reference is each point's own country, "
             "read from the file names; the nation's pyramid is the "
             "folder's own total for it, so give whole countries - "
             "the log warns when a country holds under 90% of WPP's "
             "population for it. Every formula, its assumptions and "
             "references: METHODS_RATES.md, in the release and inside "
             "the installed package.",
    "rateref": "WHOSE NATION THE PEOPLE ARE READ AGAINST (v1.61.0). "
               "Each person's own country, the default: a neighbourhood "
               "that crosses a border pools both sides, each person "
               "against their own nation's life table, fertility and "
               "pyramid - so the rates change smoothly across the "
               "border instead of jumping where the reference flips. "
               "Within one country this gives exactly what the other "
               "choice gives. The country of the neighbourhood's cell "
               "reads everybody in it against that one country, as "
               "EquiPop did to 1.60.3. In the main dialog since 1.62.0, "
               "because it matters for every run with more than one "
               "country.",
    "ratesex": "WHOSE LIFE TABLES - both sexes, women or men - for the "
               "life expectancies and the crude death rate. Women and "
               "men each get their own national table. TFR and CBR "
               "always use the women and the children of both sexes.",
    "year": "WHICH YEAR, when the folder holds several. Leave it "
            "blank if there is only one and EquiPop will use it and "
            "say so. Set it when a folder holds a series and you want "
            "one year of it - which is the common case for a download "
            "that arrived covering a decade. Rasters from different "
            "years are never mixed into one neighbourhood; that would "
            "count the same people twice.",
    "settings": "CHANGE WHAT A MEASURE MEANS - one row per index. "
                "Every index here is a ratio of one age group to "
                "another, and the conventional boundaries are not "
                "universal: the dependency ratio's working ages "
                "differ between literatures, and a study of a young "
                "population may want different cut-points entirely. "
                "The table opens showing the values actually in use, "
                "so you can see what you are changing before you "
                "change it. Write ages as '0-4', as '65-' for "
                "open-ended, as 'f:15-49' to restrict to one sex, or "
                "as two ranges '0-14,65-'. Edit a cell to alter that "
                "half of the ratio. Leave the table alone and the "
                "standard definitions apply.",
    "out": "THE OUTPUT FEATURE CLASS. One row per populated analysis "
           "cell, carrying the coordinates and every result column. "
           "A FILE GEODATABASE IS THE HONEST HOME for this: "
           "shapefiles cut field names at 10 characters, and these "
           "runs produce names like Dependency_1000 that do not "
           "survive it. EquiPop refuses a shapefile destination "
           "before the run rather than after, with the names that "
           "would have collided.",

    "originrule": "WHETHER THE ORIGIN COUNTS AS ITS OWN NEIGHBOUR. "
                  "EquiPop grows a neighbourhood outward from each "
                  "place until it holds k people, and it has always "
                  "started counting AT THAT PLACE - your own cell's "
                  "residents are your nearest neighbours, and they "
                  "include you. 'Include' keeps that, and it is the "
                  "rule behind EVERY PUBLISHED EquiPop result, so "
                  "leave it alone if you are reproducing or extending "
                  "published work. 'Exclude' leaves the origin cell "
                  "out entirely - the w(ii)=0 convention that spatial "
                  "regression requires (SAR, SDM, SLX), and what "
                  "EquiPop's own spatial-weights builder has always "
                  "used. Choose it when a place's own value must not "
                  "appear inside its own context variable. HOW MUCH "
                  "THIS MATTERS DEPENDS ON HOW BIG YOUR UNITS ARE. On "
                  "US census blocks averaging 113 people, isolation "
                  "at k=100 fell 13.6% for African Americans and "
                  "under 1% for Whites - the shift is "
                  "largest for concentrated minorities, because their "
                  "own block is a large part of their measured "
                  "isolation, and smallest for the majority. On fine "
                  "grids holding a handful of people it barely "
                  "registers. BEWARE: the AVERAGES hardly move under "
                  "either rule, so you cannot tell from the numbers "
                  "which one produced them - the run says so in its "
                  "log, and results under the two rules are not "
                  "comparable with each other.",
    "overshoot": "What happens to the ring of cells that CROSSES k. "
                 "EquiPop grows a neighbourhood outward until it "
                 "holds k people, and the ring that takes it past k "
                 "almost never lands on k exactly. 'Whole ring' takes "
                 "all of it - what EquiPop did before 1.30 - so ask a "
                 "3x3 of cells holding ten each for k=11 and you "
                 "receive 50. That is worst at SMALL k and AT "
                 "BOUNDARIES, which is exactly where segregation is "
                 "measured: on a planted sharp edge the share R_k in "
                 "the boundary cell reads 0.20 whole against 0.02 "
                 "proportional. 'Proportional share' takes the same "
                 "fraction of every cell in that ring, so N_k is "
                 "exactly k; it produces FRACTIONAL PEOPLE, which are "
                 "estimates rather than persons. Value statistics "
                 "weight by them, so a quarter of a boundary cell "
                 "counts as a quarter of its people in a mean, a "
                 "median, a Gini or an MLD. 'Sampled' takes "
                 "whole cells one at a time, in an order drawn from "
                 "the seed, until k is reached - this is the original "
                 "EquiPop method from the 2014 C# tool, kept so old "
                 "results can be reproduced and compared. Sampled is "
                 "NOT proportional with the fractions removed: it is "
                 "that answer rounded up to a whole cell, and "
                 "different seeds do not average the difference away. "
                 "Set 'whole ring' to reproduce numbers from before "
                 "1.30 exactly.",
    "autoproj": "When the input is in degrees, project it on the fly "
                "to the metric CRS that fits the data (the UTM zone "
                "is computed from the extent). The stored data is "
                "not modified. Tables cannot be auto-projected.",
    "shortnames": "Allow result names to be shortened to 10 "
                  "characters so they fit a shapefile. Names stay "
                  "unique - no two results ever merge - and the full "
                  "mapping is printed in the messages.",
    "values": "The treatment fields - what you measure among the "
              "neighbours: income, rent, age. One set of result "
              "columns per field. These are AVERAGED over the "
              "reference population, never added up, so give values "
              "per unit: income per person, not the household total. "
              "A column meant to be summed belongs in tool 1.",
    "measures": "Tick the statistics you want; only those are "
                "calculated. Leaving every box unticked means the "
                "classic trio - mean, median and Gini. "
                "Nv_<field>_k always reports how many neighbours "
                "actually had a value. MLD (mean log deviation) and "
                "Theil are inequality indices that split exactly into "
                "a part between groups and a part within them - give "
                "a grouping field to get that split. MLD takes the "
                "logarithm of every value, so it refuses a field "
                "holding zeros; Theil accepts zeros. On a 0/1 field "
                "neither adds anything to the share itself. For a "
                "value that can be zero or negative - a net income, "
                "a change - neither is defined: the variance is, and "
                "with a grouping field it is split the same way.",
    "pcts": "Percentiles as plain numbers, e.g. 10 25 75 90. Used "
            "only when 'percentiles' is ticked; results arrive as "
            "P10_<field>_k and so on. A percentile (the median "
            "included) is the average value of one person's width of "
            "the neighbourhood, sorted by value, at that position: "
            "for whole numbers of people the usual interpolated "
            "percentile, and well defined where a row stands for a "
            "fraction of a person. The count field must therefore "
            "hold numbers of people, not shares that sum to one.",
    # v1.55.0, BACKLOG 405
    "decompose": "Optional. A field holding each row's GROUP - born "
                 "abroad or not, parental education: a circumstance "
                 "with a few categories (up to 20), as text or codes. "
                 "MLD, Theil and the variance - whichever are ticked "
                 "- are then split, in every "
                 "neighbourhood, into the inequality BETWEEN the "
                 "groups and WITHIN them - MLDb_ and MLDw_ (Theilb_, "
                 "Theilw_; Varb_, Varw_) - and MLDsh_ (Theilsh_, "
                 "Varsh_), the between-group share of "
                 "the total. The variance is the one for a value that "
                 "can be zero or negative; its share does not change "
                 "with the currency or when a constant is added to "
                 "everybody. Ng_ says how many groups were present, "
                 "NgMin_ how many people the smallest held, and NgN_ "
                 "how many people the split covers - fewer than Nv_ "
                 "where some have a value but no group. k still "
                 "counts everybody, and rows with no group stay in "
                 "every other statistic. Whether a between-group share "
                 "measures OPPORTUNITY depends on whether the grouping "
                 "is a circumstance beyond a person's control - that "
                 "is your judgement, not the tool's. COST: small - "
                 "measured on 50,000 points at k=400, one field split "
                 "into twenty groups took 28 s against 20 s unsplit.",
    "mingroup": "The smallest group, in people, for the split to be "
                "reported. Between-group inequality is biased UPWARD "
                "when a group is small - a handful of people have a "
                "noisy mean, and noise between means reads as "
                "inequality - so where any group present holds fewer "
                "people than this, or only one group is present, the "
                "split columns are left EMPTY rather than guessed. "
                "Default 30; zero means no minimum.",
    # ---- machine 5, catalogue first (v1.58.0, BACKLOG 414) ----
    "wp_theme": "WHAT TO LIST. Age and sex gives one file per sex and "
                "age band - 0 (under one), 1-4, then five-year bands to "
                "90+ - so a country and year is 40 files. Total "
                "population gives ONE file per country and year holding "
                "everyone, not split by age or sex: it is not the age-"
                "and-sex files with a total added. For totals BESIDE the "
                "bands, choose age and sex and tick 1e.",
    "wp_places": "THE COUNTRIES, by name or three-letter code, separated "
                 "by commas: Sweden, KEN, Burundi. A part of a name "
                 "works when it fits one country only ('United Kingdom'); "
                 "a name that fits several, or none, is refused with the "
                 "candidates or the nearest names.",
    "wp_years": "THE YEARS: 2015, 2020 - or a span, 2010-2020. Empty "
                "lists every year of the newest release. WHEN ONE "
                "SERIES COVERS EVERY YEAR GIVEN, ALL ROWS COME FROM IT, "
                "even at another resolution: WorldPop's 2000-2020 series "
                "and its R2025A release differ in method and in their "
                "top age band (80+ against 90+), and a change between "
                "two years must not be a change between two products. "
                "When none does, every row says so.",
    "wp_resolution": "1 KM IS THE DEFAULT, AND THE SIZES ARE WHY: a "
                     "Swedish age-sex file is about 2 MB at 1 km and "
                     "47 MB at 100 m - three countries and two years "
                     "are 0.15 GB against 5.5 GB. Take 100 m when the "
                     "neighbourhoods are smaller than a kilometre.",
    "wp_totals": "FOR AGE AND SEX, ALSO LIST THE TOTALS WorldPop "
                 "publishes beside the bands: t_ (both sexes in one band, "
                 "the sum of f_ and m_) and T_F / T_M (all ages of one "
                 "sex, 100 m only). Off by default: they add nothing that "
                 "cannot be added up from the bands, and at 100 m they "
                 "are a third of the download. For everyone in one file "
                 "per year, choose Total population in 1a instead.",
    "wp_exact": "MEASURE EVERY FILE'S SIZE, one request each. Off: one "
                "file per country and year is measured and the rest are "
                "estimated from it - the size_is column says which.",
    "osm_places": "THE REGIONS: names, two-letter country codes or "
                  "Geofabrik's ids - Sweden, KE, bayern. Any level "
                  "works: a continent, a country, a state. WHERE "
                  "GEOFABRIK PUBLISHES NO SHAPEFILE FOR A COUNTRY - "
                  "Germany, France, the United States - its parts that "
                  "have one are listed instead, each saying whose part "
                  "it is.",
    "osm_layers": "WHICH LAYERS. Each is one row per region: buildings, "
                  "roads, railways, POIs (points and areas, two rows), "
                  "places, landuse, water and more. Only the layers "
                  "ticked are downloaded - Sweden's buildings are 329 "
                  "MB of a 1.87 GB zip, and only those bytes come.",
    "osm_years": "PAST YEARS, as Geofabrik's 1 January extracts: 2018, "
                 "2022. Empty: today's extract only. WITH YEARS, EVERY "
                 "ROW COMES FROM OSM's RAW .pbf - today's too - because "
                 "the dated extracts exist only as .pbf, and its raw "
                 "tags are classified differently from the shapefiles: "
                 "two years must not be two classifications. A year "
                 "Geofabrik does not hold is said, not guessed.",
    "osm_latest": "WITH YEARS GIVEN, ALSO LIST TODAY'S EXTRACT, from "
                  "the same kind of .pbf as the past years, so it "
                  "compares like with like.",
    "CATALOGUE": "THE CATALOGUE TABLE: one row per downloadable thing, "
                 "with its size, date, licence and a note. Nothing has "
                 "been downloaded. Keep it as {temptable}, open it, "
                 "select the rows you want and run 5c on them.",
    "rows": "THE ROWS TO FETCH: the table 5a or 5b made - "
            "{selectionrule} - or a saved equipop_recipe.csv to fetch "
            "a selection again. A row pointing anywhere but WorldPop or "
            "Geofabrik is refused.",
    "max_mb": "A SAFETY LIMIT, in MB: a selection larger than this is "
              "refused before anything is downloaded, so 'select all' "
              "on a 100 m table cannot quietly start a 50 GB fetch. The "
              "bytes are also counted as they arrive, so a file of "
              "unknown size, or one that has grown since the catalogue "
              "was made, stops the fetch at the limit; the file it "
              "stops in is not kept, and those before it are. 0 means "
              "no limit.",
    "keep_pbf": "KEEP THE OpenStreetMap .pbf after its layers have been "
                "written to GeoPackages. Ticked by default: it is the "
                "publisher's file, checked against its .md5, and more "
                "layers can be taken from it later. Unticked, it is "
                "deleted and the manifest says so.",
    "FOLDER": "THE FOLDER TO FETCH INTO - a folder on disk, not a "
              "geodatabase, since the files are GeoTIFFs and "
              "shapefiles. A file already there is "
              "reused only if its checksum matches what was fetched "
              "before; anything else stops the run - nothing is ever "
              "overwritten. equipop_fetch.json (the manifest) and "
              "equipop_recipe.csv (the rows) are written beside the "
              "files.",
    # v1.65.0, BACKLOG 509: tool 3b, pixels as mass. v1.66.0, BACKLOG
    # 510: the chain - value, base, treatment, hectares, radius, cell.
    "rasters": "THE IMAGE OR MAP whose pixels are the mass - a "
               "land-cover map (ESA WorldCover, CORINE, Urban Atlas), an "
               "index layer (NDVI) - or SEVERAL rasters, as many as a "
               "formula needs: a Sentinel-2 download's B04 and B08, two "
               "years of one map. The pixel value names each by its "
               "layer name, so the order they are listed in does not "
               "matter. They must share one pixel size and one grid; "
               "where their extents differ, only the overlap is used. "
               "A raster in METRES must be in the SAME coordinate system "
               "as the people layer. A raster in DEGREES (latitude and "
               "longitude, as ESA WorldCover comes) is used as it is: "
               "each pixel that counts keeps its value and its own area, "
               "and only its centre is placed in the people's system, "
               "by the GIS itself. EquiPop never resamples: that blends "
               "pixels, and a land-cover class with them. A raster the "
               "formula does not name is not read.",
    "value": "THE VALUE OF EACH PIXEL. Empty: the raster as it is (one "
             "raster, band 1). A number: that band of the one raster - "
             "3 is its band 3. A FORMULA names "
             "rasters by their layer names IN QUOTES, as Raster "
             "Calculator does: (\"B08\" - \"B04\") / (\"B08\" + "
             "\"B04\"), or a named index: ndvi(nir, red), ndwi(green, "
             "nir), ndbi(swir, nir), savi(nir, red) - ndvi(\"B08\", "
             "\"B04\"). A band of a multiband raster: \"S2 stack\"[8]. "
             "A name is found whatever its case, and with or without "
             "its file ending (\"B04\" finds B04.tif). Arithmetic: + - "
             "* /, powers as ^ or ** (^ is a power here, as in QGIS; in "
             "Pro's Raster Calculator it means XOR), brackets, sqrt() "
             "exp() ln() "
             "log10() abs() floor() ceil(), min(a, b, ...) and max(a, "
             "b, ...). Comparisons > >= < <= == != give 1 or 0, with and, "
             "or, not; where(test, then, else) picks one of two values. "
             "Decimals take a point: 0.5. A pixel with nodata in any "
             "raster it uses, a division by zero or the root of a "
             "negative has no value and never counts - also through a "
             "comparison. The run's messages say which raster played "
             "which part, and warn when a Sentinel-2 band code in a "
             "name does not fit its part (B04 given as nir).",
    "base": "OPTIONAL. WHICH PIXELS COUNT as mass - the k hectares are "
            "gathered from these. Class codes with spaces between - 10 "
            "20 takes WorldCover's trees and shrubs - or a range with "
            "'to' - 0,01 to 1 takes all vegetation in an NDVI. Both "
            "ends of a range count. Empty: every pixel with a value "
            "counts, so k hectares are simply a disc of ground (and sea "
            "pixels count where the image covers sea).",
    "treatment": "OPTIONAL. WHICH OF THE BASE PIXELS TO LOOK FOR among "
                 "them - codes or a range, as for the base: 0,7 to 1 "
                 "with a base of 0,01 to 1 is the very green among all "
                 "green. Adds T_ (its hectares among the k) and R_ (T_ "
                 "divided by k, a share from 0 to 1). A treatment pixel "
                 "outside the base does not count.",
    "hectares": "HOW MUCH TO GATHER, in hectares, with spaces between - "
                "1 5 20. Each gives a Dist_ column: the metres from the "
                "point to where that many hectares of base have been "
                "gathered. Hectares, not pixels, so the answer does not "
                "change with the image's resolution. The least a Dist_ "
                "can be is the radius of a disc of k hectares: 56 m for "
                "1 ha, 126 m for 5 ha. Where the whole raster holds "
                "less than k hectares of base, Dist_ is left empty.",
    "radius": "OPTIONAL. One or more radii in metres, with spaces "
              "between - 100 200. Each adds B_r, the hectares of base "
              "within it, and with a treatment T_r and R_r, the "
              "treatment's hectares and their share of the base within "
              "the circle. A radius as wide as the whole raster makes "
              "every point count every pixel: slow, and no different "
              "from the raster's own totals.",
    "cell": "OPTIONAL. THE ANALYSIS CELL in metres - 50. Base and "
            "treatment are decided at the image's own resolution first, "
            "pixel by pixel, and only THEN are the hectares summed into "
            "cells of this size (on a grid from 0, 0), so no hectare is "
            "lost or invented: a 50 m cell with 7 of its 25 pixels "
            "green holds 0.07 ha of green, whatever their mean value. "
            "Distances are then exact to half a cell, and a 10 m image "
            "runs 25 times faster at 50 m. Empty: the image's own "
            "pixel.",
}

# THE TOOL NAMES, in one place. BACKLOG 237: the two doors had drifted
# on three of four - Pro still said "3. Continental run from a folder
# of rasters" after QGIS was renamed, and machines 1 and 2 differed in
# their parenthetical. door_parity.py checked parameter NAMES but not
# LABELS, so nothing noticed. A name in two places drifts, exactly like
# a rule in two places.
LABELS = {
    # v1.62.0, BACKLOG 438. Numbered 0: it is about the toolbox, not
    # an analysis, and it must sort first so it is found.
    "ShowTools": "0. Show or hide tools 3-7",
    "CountsShares": "1. Counts and Shares (k / radius / decay)",
    # v1.67.0, BACKLOG 521: John, 27 November 2026 - "1b. Summaries by
    # area" is enough. Areas, not neighbourhoods, but it answers the
    # same question tool 1 does, for people who start from areas.
    "AreaSummaries": "1b. Summaries by area",
    "ValueStatistics": "2. Value Statistics (numeric fields among the "
                       "k nearest)",
    "ContinentalRasters": "3. Raster Data Curation",
    "SpatialDemography": "4. Spatial Demographic Analysis",
    # v1.47.11, BACKLOG 269. Numbered 6 rather than 5 because machine 5
    # is fetching; this reads a folder that is already on disk.
    "FolderInventory": "6. What is in this folder? (reads, changes "
                       "nothing)",
    # v1.65.0, BACKLOG 509. 3b: it belongs with raster curation, and the
    # board's first target (image analysis) starts here.
    "PixelReach": "3b. Pixels as mass: green reach and share",
    # v1.70.0, BACKLOG 548: John, 7 December 2026 - WorldPop and
    # OpenStreetMap in one table, "under the C-tool".
    "GridLayers": "3c. Layers onto the population grid",
    # v1.70.0, BACKLOG 549: John, the same evening - "Let us start
    # with points only ... when you merge them they all become one
    # layer - in this layer - the missing fields renders a 0".
    "MergePoints": "3d. Point layers into one layer",
    # v1.66.0, BACKLOG 515: machine 7, step 1 (PROPOSALS.md section 3).
    "Assignment": "7. Who goes where: destinations that fill up",
    # v1.69.0, BACKLOG 534: machine 7, step 2 - a day, one activity per
    # run, in the order of priority (PROPOSALS.md section 3, point 4).
    "Day": "7b. A day: necessities first, then stops in time slots",
    # v1.58.0 in QGIS, v1.59.0 in Pro (BACKLOG 414): look, select, fetch.
    "WorldPopCatalogue": "5a. WorldPop - what is there? (lists, downloads "
                         "nothing)",
    "OsmCatalogue": "5b. OpenStreetMap (Geofabrik) - what is there? "
                    "(lists, downloads nothing)",
    "FetchSelected": "5c. Fetch the rows you selected (downloads into a "
                     "folder)",
}


SUMMARY = {
    "MergePoints":
        "Makes one point layer of several. Every point of every layer "
        "becomes one row of a new layer - population points and "
        "places from OpenStreetMap, say - with all the layers' fields "
        "as its columns. A field that a point's own layer does not "
        "have is 0 if it holds numbers and empty if it holds text, so "
        "the table has no gaps. A column called layer says which layer "
        "each point came from. The layers may be of different file "
        "types and coordinate systems; the result takes the first "
        "layer's. Nothing is counted or added up, and the layers "
        "themselves are not changed.",
    "GridLayers":
        "Puts another layer onto a population grid. OpenStreetMap's "
        "points of interest, roads or land use - any points, lines or "
        "areas - become columns of the grid table, which has one row "
        "per grid cell. You list the classes you want - pharmacy, "
        "school, primary - and each becomes a column: points are "
        "counted in their cell, lines give the metres of line in the "
        "cell, areas the share of the cell they cover. A cell with "
        "none of a class gets a real 0, and a cell with something of "
        "the layer but no row in the table gets a new row, with 0 "
        "people. The columns are written INTO the grid table itself, "
        "so layer after layer can be added to one table. The layer may "
        "be in any coordinate system; it is placed in the table's for "
        "the run.",
    "AreaSummaries":
        "Summarises points over areas - wards, census tracts, DeSO, "
        "municipalities, counties - the way an area-based statistic is "
        "made: per area, how many people, how many of each group and "
        "their share, and the mean, median, spread or any other "
        "statistic of a value such as income, weighted per person. "
        "Areas may overlap (municipalities and counties in one layer); "
        "each gets its own results. A point on a border counts once, in "
        "the first area; a point in no area is snapped to the nearest "
        "or left out, as you choose; areas with too few people can have "
        "their results hidden. The results come back on the areas, and "
        "if you like on the points. Instead of a layer of areas, the "
        "tool can make HEXAGONS where the points are - EquiPop's own, "
        "about the area of a 100 m square or larger, or H3 cells at a "
        "resolution from 5 to 11 - so that any result can be put on a "
        "hexagon grid.",
    "Assignment":
        "Sends the people at each point to destinations that can fill "
        "up - schools, preschools, workplaces, clinics. People choose "
        "the nearest destination with room, or draw one by distance "
        "decay, in a random order repeated over several runs; or the "
        "closest pairs are matched first; or, without capacity, each "
        "point's people are spread as flows to show the pressure on "
        "each destination. Three layers come back: the people with how "
        "many found a place and how far they went, the destinations "
        "with their load against their places, and the trips of the "
        "first run as lines. Machine 7, step 1: straight-line "
        "distances, one activity at a time.",
    "Day":
        "Gives the people a DAY, one activity per run, in the order of "
        "priority. Tier 1 - work, school - takes people from home to a "
        "place for their hours, as tool 7 does, and becomes their "
        "anchor. Services and recreation are STOPS between two anchors "
        "in a time slot - in the lunch break, on the way home, in the "
        "evening - costing the detour, and they must fit in the time "
        "the slot leaves. Places fill up, each day has its own, and a "
        "week weighs weekdays 5 and weekends 2. Four layers come back: "
        "the people with this activity's results, the destinations with "
        "their load, the trips of the first run, and the chain - every "
        "agent's day so far - which the next run starts from. Machine "
        "7, step 2: the way to and from work or school takes no time, "
        "and distances are straight lines.",
    "PixelReach":
        "Treats the pixels of an image or a land-cover map as MASS and "
        "measures, from every point, how far one must go to gather k "
        "hectares of them - and, given a treatment, how much of those k "
        "hectares is of a particular kind. The value of a pixel is a "
        "raster as it is, or a formula over any number of rasters named by "
        "their layer names (NDVI from a Sentinel-2 download's B04 and "
        "B08); the base says which pixels count, the treatment "
        "which of them to look for. It is EquiPop's k-nearest engine "
        "with pixels in place of people, so Dist_, T_ and R_ mean what "
        "they mean in Counts and Shares. k is in HECTARES, so a 10 m "
        "and a 30 m map give the same answer for the same ground.",
    "ShowTools":
        "Shows or hides tools 3 to 7 in the toolbox. Tools 1 and 2 are "
        "EquiPop's standard set and are always there; 3 to 7 - raster "
        "curation, spatial demography, downloads from WorldPop and "
        "OpenStreetMap, the folder inventory and who goes where - are "
        "hidden until "
        "you show them here. Nothing is installed or removed, and no "
        "result changes.",
    "WorldPopCatalogue":
        "Lists what WorldPop has for some countries and years - one "
        "row per GeoTIFF, with its sex, age band, resolution, size, "
        "licence and citation as WorldPop states them - and downloads "
        "NOTHING. You then select rows in the table and fetch them with "
        "5c. Rows from different series, methods or resolutions say so "
        "in their note, because a difference between two years must "
        "not be a difference between two products.",
    "OsmCatalogue":
        "Lists OpenStreetMap layers from Geofabrik for some regions - "
        "one row per layer (buildings, roads, POIs...) - with its size "
        "and the date of the extract, and downloads NOTHING. Today's "
        "extract comes as single shapefile layers out of Geofabrik's "
        "zip, so only the layer you take is downloaded; past years come "
        "from 1 January .pbf extracts, written out to GeoPackage by "
        "GDAL. OpenStreetMap is ODbL: attribution and SHARE-ALIKE on "
        "derived databases.",
    "FetchSelected":
        "Downloads the catalogue rows you selected into a folder, and "
        "stops. Every file is checked - against WorldPop's declared "
        "length, the CRC-32 Geofabrik's zip records for each layer, or "
        "the .md5 beside a .pbf - and recorded in equipop_fetch.json "
        "as it arrives; the rows themselves are kept as "
        "equipop_recipe.csv, which this tool can fetch again. Nothing "
        "is ever overwritten.",
    "FolderInventory":
        "Looks at a folder of rasters and vector files and reports "
        "what is in it: layers, fields, coordinate systems, extents, "
        "feature counts, and the distinct values of the columns you "
        "would group on - OSM's fclass above all. THE LATTICE COLUMN "
        "IS THE POINT. Two files on the same lattice join by integer "
        "index and the result is exact; different lattices force a "
        "choice between resampling and keeping them apart, and this "
        "tells you which you are facing BEFORE a merge combines "
        "rasters that do not line up. Nothing is changed, and a file "
        "that cannot be read is listed WITH ITS ERROR rather than "
        "skipped - a file missing from an inventory without "
        "explanation is worse than one marked unreadable.",
    "CountsShares":
        "Builds an egocentric neighbourhood around EVERY point and "
        "counts what is inside it. Two ways to draw it: k (the "
        "nearest k persons - population fixed, radius floats, "
        "reported as Dist_k) or a radius in metres (area fixed, "
        "population floats). Group fields add counts and shares "
        "(T_ and R_). Barriers and terrain turn plain distance into "
        "EFFORT: rivers, railways, lakes, friction rasters and "
        "slopes make neighbours farther away in rounds, and N_tau### "
        "counts who is reachable within a budget. Inputs may be "
        "point layers (geometry is read directly) or tables with "
        "coordinate columns; coordinates must be metric.",
    "ValueStatistics":
        "Describes TREATMENT fields - income, rent, age - among the "
        "k nearest members of the REFERENCE population around every "
        "point. Tick the measures you need (mean, median, Gini, sd, "
        "variance, se, min, max, count, sum, range, percentiles); "
        "only those are computed. With a count field every statistic "
        "is weighted by it, so a point standing for forty counts "
        "forty times a point standing for one - including the "
        "median, the Gini and every percentile. Nv_<field>_k reports "
        "how many neighbours had a usable value, so thin coverage is "
        "visible rather than hidden.",
    "SpatialDataFetch":
        "Downloads data into a folder, writes a manifest recording "
        "exactly what was fetched and from where, and STOPS. It "
        "produces no layer on purpose: a tool that both downloads and "
        "analyses makes every result computed through it "
        "unreproducible offline, because the same call next year may "
        "return revised estimates or nothing at all. The manifest is "
        "the deliverable rather than the files - it carries the DOI, "
        "the citation, the licence and a checksum per file, taken "
        "from what the provider states - so the folder stays citable "
        "and can be checked years later.",
    "SpatialDemography":
        "Demographic indices computed over the k NEAREST PEOPLE rather "
        "than over an administrative unit. WorldPop publishes a "
        "gridded dependency ratio built from each cell's own age "
        "structure; this describes the population a person is actually "
        "among, and inherits nothing from any boundary. Every index is "
        "a ratio of two groups counted over the same neighbourhood, so "
        "several cost one pass over the data rather than one each. "
        "Rates and life expectancy (box 1e) are MODEL-BASED: an "
        "age-sex folder carries people, not births or deaths, so each "
        "neighbourhood's age pyramid is read against its nation's, "
        "with the nation's age patterns from UN WPP 2024. Life "
        "expectancy at 50, 30 and birth is marked UNRELIABLE - use it "
        "as a predictor only.",
    "ContinentalRasters":
        "Builds k-neighbourhoods straight from a FOLDER of population "
        "rasters, at the scale of a continent. Subfolders are "
        "searched, so a download that arrives one folder per country "
        "can stay exactly as it is. Filenames are read for the cohort "
        "- sex, age, year - and the COUNTRY is deliberately ignored, "
        "because different countries are different GROUND and stack "
        "as rows, while different cohorts are different COLUMNS on "
        "the same ground. Which is which is decided by measuring "
        "where the rasters actually hold data, never by their names, "
        "so the rule survives any renaming. Population counts are "
        "kept as FRACTIONS: a cell holding 0.4 people stays 0.4, "
        "because rounding them away deleted half the population and "
        "more of it the further north you went.",
}

USAGE = {
    "MergePoints":
        "Choose the layers, and put first the one whose coordinate "
        "system the result should have. Leave the short names empty "
        "to use the layers' own names, or type one per layer - pop, "
        "poi. Read the messages: how many points each layer gave, "
        "which field names got a short name in front because two "
        "layers had them, and whether any rows had no point and were "
        "left out. A point of the population layer has 0 in the "
        "places' number fields and an empty text in their text "
        "fields, and the other way round. To add one more layer "
        "later, run the tool again with the result and the new layer. "
        "Keep the result in {container}: a shapefile cuts field names "
        "at ten characters, and the tool refuses a name it would cut.",
    "GridLayers":
        "First make the grid table: run tool 3 on your folder of "
        "population rasters with its k box left empty, and keep the "
        "points in {container}. Then run this tool once per layer: the "
        "table, the layer, its class field, the classes you want and a "
        "short name. If you do not know the classes, leave that box "
        "empty the first time: the run stops without changing anything "
        "and lists what the layer holds. A name the table already has "
        "is refused, so nothing is overwritten - type another short "
        "name, or delete the old column first. Read the messages: how "
        "many features each column took, how many cells are new, and "
        "whether anything lay outside the table's area. A new row has "
        "0 people because the table had no row for the cell: inside "
        "your country that means nobody was counted there. What lies "
        "outside the rectangle the table's cells span is left out, "
        "because the table says nothing about who lives there. The "
        "tool changes the table in place: keep a copy before the first "
        "run if the table took long to make.",
    "AreaSummaries":
        "Start with the points, the areas and one value field: you get "
        "N and the mean and median per area. Add count fields for "
        "shares, and the people field when a point is more than one "
        "person - without it, a grid cell of 200 people weighs as much "
        "as one of 2. For municipalities and counties in one layer, give "
        "the level field. The tool also works the other way round from "
        "tool 1: summarise tool 1's R_ or tool 2's Mean_ per area to "
        "compare neighbourhoods drawn by people with areas drawn by "
        "borders. Read the messages: how many points sat on borders, "
        "how many were snapped and how far. Many points on borders "
        "usually means the points are the CORNERS of grid cells, not "
        "their centres. For HEXAGONS, leave the areas box empty and "
        "choose a size: H3 when others work in H3 (its index joins your "
        "results to theirs), EquiPop's own for a size like your grid's. "
        "A hexagon smaller than your grid cells holds one cell or none, "
        "which only redraws the grid.",
    "Assignment":
        "Start with your people and destinations in one projected "
        "system in metres, and a capacity field if places are limited. "
        "'Random order: the nearest with room' is the plain question: "
        "who gets a place, and how far do the others have to go? Keep "
        "the seed when you compare two situations - a destination "
        "closed, one added - so the difference is the change, not "
        "luck. The Sim_ columns are averages over the runs: read "
        "Sim_Spread before trusting a small difference. 'Flows' asks "
        "something else - not who gets in, but how many would like to "
        "- and is the planner's view of the pressure on each place. "
        "Straight lines are a first version: friction, barriers and "
        "travel modes follow. "
        "MORE TOOLS: 3 to 7 are hidden until shown; {showtools}",
    "Day":
        "Run tier 1 first, from the people layer, with Who saying what "
        "kind of people each point holds: workers to work from 08:00 "
        "for 8 hours with a break at 12:00 of 45 minutes, say - and, in "
        "a run of its own, children to school. Then start every next "
        "run from the "
        "chain it wrote: a shop on the way home (16:45 to 19:00, half "
        "an hour, a week), sports in the evening. Keep the seed when "
        "you compare two situations. Sim_Unmet is the shortage of "
        "places; Sim_NoTime the shortage of time. Remember that the way "
        "to work and back is not counted: give a slot room for it, or "
        "open it when the hours end. "
        "MORE TOOLS: 3 to 7 are hidden until shown; {showtools}",
    "PixelReach":
        "Give the people layer, in metres, and the raster - or several "
        "rasters - in the same system or in degrees. Pixel value: empty "
        "for the "
        "raster as it is, or a formula naming the rasters in quotes, "
        "such as ndvi(\"B08\", \"B04\"). Base: which pixels count (empty = all). Treatment: which of "
        "them to look for (0,7 to 1 for the very green). Start with one "
        "k and no radius. The run reports the value it computed and the "
        "hectares of base and treatment: check them against what you "
        "expect before reading any distance. A 10 m image of a city is "
        "tens of millions of pixels: clip it to the study area, or give "
        "an analysis cell of 50 m.",
    "ShowTools":
        "Choose 'All tools, 1 to 7' and run; {afterswitch} Run it again "
        "with 'Only tools 1 and 2' to hide them. The choice is saved "
        "for both QGIS and ArcGIS Pro on this computer.",
    "WorldPopCatalogue":
        "Name the countries and years and run. The table appears as "
        "{temptable}; open it and select rows - {selectby} with "
        "\"sex\" = 'f' AND \"age_from\" >= 15 takes the women from "
        "fifteen up. The size column shows what "
        "the selection will cost before 5c downloads it. 1 km is the "
        "default: the same request at 100 m is 20 to 70 times larger "
        "(measured for Sweden, Kenya and Burundi).",
    "OsmCatalogue":
        "Name the regions, tick the layers, and run. Leave the years "
        "empty for today's extract; give years to compare - every row "
        "then comes from the same kind of .pbf. Select rows in the "
        "table and run 5c. For a country Geofabrik splits (Germany, the "
        "United States) the table lists its parts: select the ones "
        "you need.",
    "FetchSelected":
        "Choose the catalogue table and {selectionrule}. The size "
        "limit in box 2 catches a selection larger than you meant. "
        "Cancel stops a download part-way: that file is not kept, the "
        "ones before it are, and running again continues. Point it at "
        "a folder; machine 3 "
        "and the inventory read that folder afterwards. To repeat a "
        "fetch, load equipop_recipe.csv from the folder as a layer and "
        "run this on it. A .pbf row needs GDAL's Python bindings, which "
        "QGIS always has; in ArcGIS Pro, install pyogrio in the Pro "
        "environment, or take those rows in QGIS.",
    "FolderInventory":
        "Point it at a folder - a country-per-folder download can "
        "stay exactly as it is, subfolders are searched. The table "
        "that comes back has one row per file or layer; SORT IT BY "
        "THE LATTICE COLUMN to see which sets can be merged. Leave "
        "box 3 ticked and equipop_inventory.json is written into the "
        "folder, which is what the other tools read to fill their "
        "grouping dropdowns instead of asking you to type class "
        "names. Rasters need rasterio and vector files need pyogrio; "
        "without them the files are still listed, by name only, and "
        "the run says so.",
    "SpatialDataFetch":
        "FOR WORLDPOP AND OPENSTREETMAP, USE 5a, 5b AND 5c INSTEAD: "
        "they list what exists as a table you select from, so nothing "
        "has to be typed. This tool stays for GHSL, HDX and the "
        "providers defined in providers/. "
        "Run it once with DOWNLOAD unticked: it lists what would be "
        "fetched, how many files and under which licence, and takes "
        "nothing. Leave the dataset box empty and it lists the "
        "datasets; leave the version box empty and it lists those. "
        "Give a year - a release covers 2015 to 2030, so without one "
        "a single country offers about 960 files rather than 60. "
        "Nothing is ever overwritten: a file already present is "
        "reused if its checksum matches and the run stops if it does "
        "not.",
    "SpatialDemography":
        "Point it at the same folder machine 3 uses - or at the point "
        "layer machine 3 made from it, which gives the same answers - "
        "and tick the indices you want, the rates you want, or both; "
        "they share one pass. The suggested columns are shown in the log before "
        "anything is computed, so you can see exactly which cohorts "
        "are being added up; box 2c changes them, one row per index. "
        "For life expectancy use a k of 5,000 or more, and whole "
        "countries. WorldPop's age bands are not all five "
        "years wide - 0 is under-one alone, 1 covers 1-4, and 90 is "
        "open-ended - and the selection accounts for that, so 15-49 "
        "means 15 to 49 and not 15 to 54.",
    "ContinentalRasters":
        "Start with one folder and one k. Leave the projection blank "
        "and a fitting one is suggested from the data. Cell size is "
        "the analysis grid, not the raster's own resolution - 1000 m "
        "is a sensible continental start and 100 m is a very large "
        "run. For anything bigger than a few hundred thousand cells, "
        "give a tiles folder: the answers are identical, they are "
        "written out as the run goes, and it resumes where it stopped "
        "if it is interrupted.",
    "CountsShares":
        "Start simple: input layer, one k, nothing else. Add group "
        "fields for shares. Add a barrier layer only when barriers "
        "matter - it switches the run to the effort engine and takes "
        "longer. Cell size is the speed control: doubling it "
        "quarters the number of origins. Long result names need a "
        "roomy target: shapefile field names cap at 10 characters, "
        "so {container} is the safer home for them. "
        "MORE TOOLS: 3 to 7 - raster curation, spatial demography, "
        "downloads, the folder inventory and who goes where - are "
        "hidden until shown; "
        "{showtools}",
    "ValueStatistics":
        "Give the treatment values, tick the measures, set k. Use the "
        "reference population's count field whenever a point stands "
        "for more than one - people, jobs, dwellings, services. Gini "
        "refuses negative values, and percentiles need numbers in "
        "their box. Tick MLD, Theil or the variance and give a "
        "grouping field to "
        "split inequality between and within groups. As with "
        "machine 1, cell size controls the "
        "runtime and {container} avoids the shapefile name limit. "
        "MORE TOOLS: 3 to 7 - raster curation, spatial demography, "
        "downloads, the folder inventory and who goes where - are "
        "hidden until shown; "
        "{showtools}",
}


# ---------------------------------------------------------------
# Words that MUST differ per door (v1.29.1)
#
# Almost every box means the same thing in both doors and therefore
# takes the same sentence - that is the whole point of this file, and
# 1.29.0 was spent proving it. A handful of words are the exception:
# only the door knows what a roomy output container is called on its
# own side. Pro writes a feature class into a file geodatabase; QGIS
# writes a layer into a GeoPackage and refuses a name with no
# extension at all.
#
# So the texts carry a TOKEN and the door fills it in - the same
# mechanism fields.py has used for the refusal message since 1.18.0,
# rather than a second dictionary of QGIS wording. One text per box
# stays true, which is what 1.29.0 was for.
#
# Found by John in the field (1.29.0): the Results tooltip told a
# QGIS user to "put it in a file geodatabase", which does not exist
# there, and he reasonably read it as "you must save into a database
# first".
VOCAB = {
    # v1.62.0, BACKLOG 438: how hidden tools are shown, in each door
    "showtools": ("run 0. Show or hide tools 3-7, then right-click the "
                  "EquiPop toolbox in the Catalog pane and choose "
                  "Refresh."),
    "afterswitch": ("then right-click the EquiPop toolbox in the "
                    "Catalog pane and choose Refresh (or restart Pro) "
                    "to see them."),
    "target": "feature class",
    "container": "a file geodatabase",
    "formatnote": "",
    # v1.59.0: machine 5 in both doors. Selecting rows is the same act
    # with different words - and in QGIS a tick-box, in Pro none.
    "temptable": "a table in memory (the default)",
    "selectby": "Select By Attributes",
    "selectionrule": ("select your rows in it: Pro passes only the "
                      "selected rows to a tool (every row when none is "
                      "selected)"),
}
VOCAB_QGIS = {
    "showtools": ("run 0. Show or hide tools 3-7 in the EquiPop group "
                  "of the Processing Toolbox."),
    "afterswitch": ("they appear in the Processing Toolbox at once (if "
                    "not, restart QGIS). Hidden tools still run from "
                    "saved models and scripts."),
    "target": "layer",
    "container": "a GeoPackage (.gpkg)",
    "formatnote": (" QGIS reads the format from the file extension, "
                   "so end the name with .gpkg or .shp - a bare name "
                   "is refused."),
    "temptable": "a temporary layer (the default)",
    "selectby": "Select by Expression",
    "selectionrule": ("select your rows in it and tick 'Selected "
                      "features only' (unticked, it takes every row)"),
}


def fill(text: str, vocab: dict | None = None) -> str:
    """Put the door's own words into a shared sentence.

    An unknown token is LEFT ALONE rather than blanked, so a typo
    shows up as {like_this} in the dialog instead of vanishing - and
    a test refuses to ship any text still holding one.
    """
    words = dict(VOCAB)
    if vocab:
        words.update(vocab)
    for key, value in words.items():
        text = text.replace("{" + key + "}", value)
    return text


def help_for(name: str, default: str = "",
             vocab: dict | None = None) -> str:
    """The explanation for one parameter, or `default` if none."""
    return fill(HELP.get(name, default), vocab)


def summary_for(tool: str, vocab: dict | None = None) -> str:
    """What this tool does, in one paragraph."""
    return fill(SUMMARY[tool], vocab)


def usage_for(tool: str, vocab: dict | None = None) -> str:
    """How to approach it - the advice a first-time user needs."""
    return fill(USAGE[tool], vocab)


def missing_help(names) -> list:
    """Parameter names with no explanation. Empty list = ready to
    ship; anything else is a release blocker in every door."""
    return [n for n in names if n not in HELP]
