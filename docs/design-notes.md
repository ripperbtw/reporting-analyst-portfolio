# Design notes — Royal Blue / Technical Editorial

The three portfolio deliverables share one quiet visual system: a white
canvas, a single royal-blue accent, pale-blue information surfaces and clear
typographic hierarchy. The aim is not decoration. It is to make the main
number easy to find, the supporting detail easy to scan and the report easy
to trust.

## Palette

| Role | Hex | Typical use |
|---|---|---|
| Primary blue | `#1D4ED8` | Titles, bars, selected values, chart series |
| Dark royal blue | `#1E3A8A` | Headline metrics and strong emphasis |
| Pale blue | `#EFF6FF` | KPI cards, label bands, quiet surfaces |
| Neutral slate | `#64748B` | Secondary text, axes and captions |
| White | `#FFFFFF` | Canvas and breathing room |

## Report principles

- **White background, one blue accent.** Royal blue marks emphasis; dark royal
  blue carries important numbers. Everything else stays white, pale blue or
  muted grey.
- **No decorative underlines.** Section headings rely on colour, weight and
  spacing rather than rules. Table borders are minimal; fills separate areas.
- **Use a gradient only when it communicates magnitude.** Weekly Won revenue in
  Excel carries a soft royal-blue gradient data bar. Its scale is capped at
  900,000 so the longest bar uses less than half the cell and the right-aligned
  number stays readable.
- **Light hierarchy.** Small blue labels sit above large numbers; KPI cards use
  pale `#EFF6FF` fills, not heavy outlines. Chart axes are small and grey,
  series are one blue, and gridlines are quiet.
- **Few numbers, well placed.** KPI cards show the main result; detail lives
  in monthly, weekly, manager or SQL tables. Values are right-aligned and use
  one decimal convention.
- **Show the month once.** Excel uses a month slicer at the top right; Power BI
  uses a dropdown slicer. In both, the month filter drives the cards and
  selected-month views while the monthly trend still shows the full year.

## Implementation

- **Excel:** white sheets; royal-blue headings; pale-blue KPI label bands and
  alternating `#F7FAFF` rows; header fills in `#1D4ED8`. The weekly Won revenue
  range carries the only gradient data bar. Pivot headers and chart titles use
  the same palette. Formatting code lives in
  [`excel-report/build_power_query_workbook.py`](../excel-report/build_power_query_workbook.py).
- **Power BI:** white page, pale-blue KPI cards, royal-blue bars and table
  header, dark-blue card values, no borders or shadows. The month slicer
  defaults to `2017-12` and its monthly trend uses a `NoFilter` visual
  interaction so all ten months remain visible. Formatting is stored in the
  PBIR visual files; model and report details are in
  [`sql-reporting/bi/README.md`](../sql-reporting/bi/README.md).
- **Reconciliation scorecard:** white canvas, pale-blue KPI cards,
  royal-blue gradient bars and no decorative rules. The preview is generated
  from [`reconciliation-audit/output/metrics.json`](../reconciliation-audit/output/metrics.json)
  by [`render_dashboard.py`](../reconciliation-audit/src/render_dashboard.py).
  It uses the same primary blue, dark royal blue and pale blue as the other two
  projects.

## Reading a preview

The PNG files in the repository are the actual report views or their direct
renders; they are documentation, not mock-ups. Use them to compare the visual
hierarchy, but treat the workbook, Power BI Project and SQL outputs as the
source deliverables. The narrative behind each report is in the project
README and its linked report or output files.
