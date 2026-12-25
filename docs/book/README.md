# EquiPop: The Book

A teaching book for EquiPop. Its examples use Gridby, the invented town that ships with the package, which has planted properties (a west-east gradient in the minority share, a river with one bridge, a hill) so that a figure can be checked against a known truth. The chapters are written to be read in order, and each can also be read alone.

Figures are made by the scripts in [`examples/`](../../examples) (`cookbook_01` to `cookbook_14`). A single Word version of the whole Book is built with `build.sh` in this folder and is kept as [`EquiPop_Book.docx`](EquiPop_Book.docx).

## Chapters

| | Chapter | What it covers |
|---|---|---|
| 0 | [Why individual neighbourhoods](ch00_why_individual_neighbourhoods.md) | The reason for drawing a neighbourhood around each person |
| 1 | [What EquiPop measures](ch01_what_equipop_measures.md) | The k nearest neighbours of every person, and Gridby |
| 2 | [Install and first run](ch02_install_first_run.md) | `pip install equipop` and a first analysis of seven people |
| 3 | [Data in: files, coordinates, and the quiet traps](ch03_data_in.md) | Reading files and coordinates |
| 4 | [The neighbourhood definition menu](ch04_neighbourhood_menu.md) | k, radius, effort, the decayed sum and areas |
| 5 | [Counts and ratios: the fast engine](ch05_counts_and_ratios.md) | Counts and group shares |
| 6 | [Value statistics: the neighbourhood as a distribution](ch06_value_statistics.md) | Mean, median and Gini of a value such as income among the k nearest |
| 7 | [Distance decay: nearer matters more](ch07_distance_decay.md) | The half-life and the five curve shapes |
| 8 | [Hexagons: changing the tiles under the town](ch08_hexagons.md) | The same analysis on hexagons |
| 9 | [Friction: when straight lines lie](ch09_friction.md) | Rivers, roads and barriers, on foot and by car |
| 10 | [Slopes and the journey home](ch10_slopes.md) | Terrain and effort |
| 11 | [Spatial autocorrelation: clusters, hot spots, and one loud warning](ch11_spatial_autocorrelation.md) | Local clusters |
| 12 | [Access potential: what can be reached, and from where it comes](ch12_access_potential.md) | Access to opportunities |
| 13 | [Competition: the FCA family and the propensity matrix](ch13_fca_competition.md) | Access when others compete for the same supply |
| 15 | [The ArcGIS door: EquiPop where the data already lives](ch15_arcgis_door.md) | EquiPop in ArcGIS Pro |
| 16 | [EquiPop inside Stata](ch16_stata.md) | EquiPop in Stata |

Chapters 14 and 17 are mentioned in the text (for example in chapters 2, 3 and 5) but are not in this folder.

## Where to go next

The manuals are in the root of the repository: `MANUAL_BEGINNER.md` (the Beginner's Manual), `MANUAL_TOPICS.md` (the User Manual by Topic) and `MANUAL.md` (the User and Developer Manual). The method decisions the code must keep are in `RULINGS.md`.
