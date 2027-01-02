# EquiPop from an AI assistant - the MCP server

*The short reference. New to this? MANUAL_MCP.md is the gentle guide.*

EquiPop's fourth door, beside QGIS, ArcGIS Pro and Stata. An AI
assistant that speaks MCP (Claude, ChatGPT, Copilot, VS Code and
others) connects to a small server running on your own computer, and
can then:

- list EquiPop's tools and read each one's help, in the words of the
  QGIS and Pro dialogs;
- cite EquiPop correctly - the software report, the version, and the
  method paper behind the tool you used (these come from CITATION.cff;
  the assistant does not invent them);
- look at a file or folder of yours without seeing its rows;
- run **tool 1** (counts and shares), **tool 1b** (summaries by area),
  **tool 2** (value statistics) and, with rasterio installed, **tool
  3b** (green reach) on a file you name, with the same boxes as the
  dialogs;
- explain what a result column means.

The other tools (rasters, demography, fetching, who goes where) run in
QGIS, Pro or Python today, not through the server yet.

## What leaves your computer - ruling R-63

The server runs on your computer, but **everything a tool returns goes
to the assistant, and so to the AI company's servers**. With register
microdata that is the leak to close. So:

- a tool returns **descriptions and summaries only**: column names, how
  many rows, the extent, the coordinate system, and per column how
  many are missing, how many distinct values, the mean, the median and
  the 10th and 90th percentiles. Not the minimum or the maximum, which
  are one person's values; and **none of those below ten values**,
  because a summary of so few is the rows. Only the count of missing
  values is said at any size. The ten are counted where the numbers
  come from: a result column made from a field with four numbers in
  it gets no statistics, however many rows the table has;
- **messages and stops are the server's own** (BACKLOG 568): a code,
  the field it is about, and what to do - never a value from your
  data, and nothing of its own about a field with fewer than ten
  numbers. What EquiPop itself printed for the run - its notes and
  warnings, which name extremes and counts on purpose - is written to
  a text file next to the result, `name_counts_messages.txt`. A run
  that stops leaves `name_counts_stopped.txt` with the full reason.
  The assistant is told where that file is, not what is in it: open
  it yourself, and tell the assistant what you choose to;
- **the floor of ten guards one answer, not every question**
  (BACKLOG 590, decided): a result file is your own table, with many
  rows. A later look at it, or a run on it, summarises its columns
  like any other's - also a column that the run's own answer gave no
  statistics - and a column of minima, maxima or sums (`Min_`,
  `Max_`, `Sum_`) is summarised like any other. What you point the
  assistant at is data you may share; data too fine to share is
  restricted by whoever keeps it, before it reaches you;
- the full result is written to a **new file next to the input**, and
  the assistant receives the file's path;
- **no row leaves** unless you start the server yourself with
  `--rows`, and then only through `equipop_peek`, at most twenty;
- nothing is overwritten or deleted. A second run writes
  `name_counts_2.csv` beside `name_counts.csv`, and a result column
  whose name the table already has (a second run on a result file)
  is written beside it with a letter, `Dist_2b`, as the GIS tools do;
- the server opens files **only under the folders you allowed** when
  you started it (`--allow FOLDER`, the environment
  `EQUIPOP_MCP_ALLOW`, or the bundle's setting; your home folder when
  none is given, and nothing when every folder given is unusable or
  `--allow` has no folder after it - BACKLOG 539, 544), **never an
  archive**, and the file or folder it is
  given and nothing beside
  it.

If your data may not leave your computer at all, not even as a mean,
do not connect it to an assistant hosted elsewhere.

## Install

### Claude Desktop, one click

1. On the release page, download `equipop-<version>.mcpb`.
2. Open it (double-click). Claude Desktop shows what it is and
   installs it. The first start takes a minute: the app fetches its
   own Python and EquiPop's dependencies into a private environment.
   Nothing is added to your Python, conda or QGIS.
3. In a new chat, ask: *"Which EquiPop tools are there?"*

### Any assistant, from the Python package

With a Python you can type in (Anaconda Prompt, a terminal):

```
pip install "equipop[mcp]"
equipop mcp
```

`equipop mcp` starts the server on standard input and output and waits
for an assistant; it prints nothing. Tell the assistant where it is.
For Claude Desktop that is `claude_desktop_config.json`, for others
their own settings file; the entry is the same:

```json
{
  "mcpServers": {
    "equipop": {
      "command": "equipop",
      "args": ["mcp"]
    }
  }
}
```

If `equipop` is not on the assistant's PATH, give the full path of the
Python that has it, with `-m equipop mcp`:

```json
{
  "mcpServers": {
    "equipop": {
      "command": "C:\\Users\\you\\.conda\\envs\\equipop\\python.exe",
      "args": ["-m", "equipop", "mcp"]
    }
  }
}
```

With [uv](https://docs.astral.sh/uv/) installed, no install at all:

```json
{
  "mcpServers": {
    "equipop": {
      "command": "uvx",
      "args": ["--python", ">=3.11", "--from", "equipop[mcp]", "equipop", "mcp"]
    }
  }
}
```

To let rows leave (R-63), add `"--rows"` to `args`. To open files
outside your home folder, add `"--allow", "D:/data"` (several folders
after one `--allow`, or `--allow` twice).

### The registry

The server is listed in the official MCP Registry as
`io.github.GeoCalista/equipop`, so an assistant that searches the
registry finds it by the problems it solves: individualised
neighbourhoods, k nearest neighbours, segregation at many scales,
accessibility, summaries by area.

## What to ask

- *"Look at C:\data\people.gpkg and tell me what is in it."*
- *"Run tool 1 on it with k = 100, 500 and 2000, people in the field
  `pop`, counting `foreign`."*
- *"Summarise the result's R_foreign_500 by the municipalities in
  C:\data\kommuner.gpkg."*
- *"What does Dist_500 mean?"*
- *"How do I cite this?"*

The assistant calls `equipop_look`, `equipop_counts_and_shares`,
`equipop_summaries_by_area`, `equipop_columns` and `equipop_cite`, and
tells you the path of each file it wrote.

## The tools

| Tool | Does |
|---|---|
| `equipop_tools` | lists the tools, their groups, what each does, and whether it runs here (`needs` names a missing package) |
| `equipop_help` | one tool's help: summary, usage, every box |
| `equipop_cite` | how to cite, text and BibTeX, per tool or aspect |
| `equipop_columns` | what result columns mean |
| `equipop_look` | what is in a file or folder, without rows |
| `equipop_counts_and_shares` | tool 1 on a file |
| `equipop_value_statistics` | tool 2 on a file |
| `equipop_summaries_by_area` | tool 1b on a points file and an areas layer, or on hexagons it makes (EquiPop's own or H3) |
| `equipop_green_reach` | tool 3b on a points file and a raster (rasterio) |
| `equipop_peek` | the first rows - only with `--rows` |

Files it reads: csv, tsv, xlsx, parquet, dta, sav, dbf; gpkg, shp,
geojson, fgb (geopandas); tif, vrt, img, asc (rasterio). The mcp extra
and the bundle carry both. Points in degrees, or in a projected system whose unit is not the
metre (feet), are refused unless the call says `project: true`, which
places them in UTM metres for the run and says which zone. Tool 1b
places an areas file in the same zone with them, and on H3 hexagons
takes degrees as they are: H3 cells are made from longitude and
latitude (BACKLOG 537). A layer's own coordinate system decides -
one with no EPSG number too - and degrees in an older datum (RT 90's,
ED50's) are moved by it, not read as WGS 84's; points and an areas
file are compared by their whole systems (BACKLOG 539).

## The same words everywhere

The help the assistant reads is the help the dialogs show
(`equipop/doors/help.py`), and the numbers are the engine's, the same
every door gives: a run through the server and the same run in QGIS
agree to the last decimal. `equipop help 1b` prints the same help in
a terminal; `equipop doctor` says what is installed.
