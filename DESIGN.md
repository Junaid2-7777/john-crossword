---
name: "John Crossword"
description: "Desktop crossword replay and experiment review"
colors:
  paper: "#f8f8f4"
  surface: "#fff"
  ink: "#192232"
  board: "#1a2333"
  gray: "#596273"
  quiet: "#606779"
  line: "#dcdedc"
  rule: "#cdd2d5"
  wash: "#eff0ed"
  blue: "#294bca"
  deep: "#203da9"
  sky: "#e9eeff"
  lime: "#c3ef72"
  leaf: "#266243"
  mint: "#e0f3d9"
  rose: "#fde9e5"
  red: "#a3302f"
  sports_fan: "#2e52cf"
  entertainment_fan: "#914996"
  current_affairs_fan: "#137364"
typography:
  display:
    fontFamily: "Literata Variable, Georgia, serif"
    fontSize: "clamp(2.25rem, 3.3vw, 2.92rem)"
    fontWeight: 580
    lineHeight: 1.12
    letterSpacing: "-.038em"
  clue:
    fontFamily: "Literata Variable, Georgia, serif"
    fontSize: "clamp(1.5rem, 2.1vw, 1.97rem)"
    fontWeight: 525
    lineHeight: 1.21
    letterSpacing: "-.03em"
  body:
    fontFamily: "Hanken Grotesk Variable, system-ui, sans-serif"
    fontSize: "16px"
    lineHeight: 1.48
  letter:
    fontFamily: "Atkinson Hyperlegible Next Variable, Hanken Grotesk Variable, system-ui, sans-serif"
    fontSize: "6.1cqi"
    fontWeight: 650
    lineHeight: 1
    letterSpacing: "-.025em"
  action:
    fontFamily: "Hanken Grotesk Variable, system-ui, sans-serif"
    fontSize: ".95rem"
    fontWeight: 640
    lineHeight: 1.25
rounded:
  radius: "12px"
  action: "10px"
  field: "9px"
  board: "6px"
  verdict: "20px"
spacing:
  icon: "8px"
  section: "16px"
  toolbar: "18px"
components:
  primary:
    rounded: "{rounded.action}"
    padding: "10px 16px"
    typography: "{typography.action}"
    backgroundColor: "{colors.blue}"
    textColor: "{colors.surface}"
  secondary:
    rounded: "{rounded.action}"
    padding: "10px 16px"
    typography: "{typography.action}"
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
  field:
    padding: ".65rem .8rem"
    rounded: "{rounded.field}"
    backgroundColor: "{colors.surface}"
  navigation:
    height: "74px"
    textColor: "{colors.gray}"
  selected:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.ink}"
    typography: "{typography.letter}"
  verdict:
    backgroundColor: "{colors.mint}"
    textColor: "{colors.leaf}"
    padding: "5px 10px"
    rounded: "{rounded.verdict}"
  reader:
    padding: "14px 15px"
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
---

# Design System: John Crossword

## Overview

**Library accession labels**

The crossword opens on the page like a printed puzzle. Three reader tabs file different accounts of the same board beside it. A reviewer can trace one letter from the active clue to the credited passage.

- Square cells divided by ink rules
- Reader tabs joined to a shared facts strip
- Tabular figures for comparing runs

## Colors

Cobalt marks actions and the current step. Lime connects the selected word, known crossings and highlighted evidence. White cells sit on ink against warm paper. Sports uses blue, entertainment uses plum and current affairs uses green. Mint and rose distinguish hits and misses.

## Typography

Literata sets titles and clues. Hanken Grotesk carries controls, results and paragraphs up to 73ch. Atkinson Hyperlegible Next keeps board letters and guesses easy to compare. All three variable families ship locally.

## Layout

Center the desktop workspace within 1160px. Give the square board up to 45% on the left and stack reader totals, clue and learning change on the right. At heights up to 830px and widths from 961px, cap replay at 1100px and shorten navigation to 64px. At 1350 × 990px and above, the page expands to 1220px.

## Elevation & Depth

Thin rules separate moves and sections. A small shadow lifts the pressed segment. The evidence sheet slides over a dimmed page from the right at 495px or 620px wide.

## Shapes

Keep the 9 × 9 board square inside its rounded frame, with 1.5px gaps and a 3px edge. Round the upper corners of reader tabs and the lower corners of their facts strip.

## Components

- **Navigation** underlines the current route in cobalt. Run tests becomes View live during a job.
- **Actions** darken on primary hover or use a gray wash on secondary hover. Disabled controls fade to 47% opacity.
- **Fields** use a 1px rule and a cobalt focus border. The standard keyboard outline is 3px with a 3px offset.
- **Replay** reveals letters in order at 23ms intervals. Keep the board fixed when switching readers.
- **Reader tabs** show eight meter segments. Tint the hovered tab and join the pressed tab to its matching strip.

## Do's and Don'ts

### Do

- **Do** keep reset and eight entries aligned with the nine slider stops.
- **Do** pair verdict icons with explicit outcome labels.

### Don't

- **Don't** use the reader tint to signal correctness.
- **Don't** animate letter reveals while scrubbing or when reduced motion is requested.
