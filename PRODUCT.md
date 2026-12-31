# John Crossword

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Python engine and localhost server. Static Next.js application with bundled fonts and open source icons. A single Python command opens the experience.

## Users

A judge evaluating an engineering assignment and the developer testing changes on their laptop. The judge should see a real puzzle replay first, with live run controls and the learning results in reach.

## Product Purpose

Create eight-word crosswords from one day of news and show how a creator adjusts its decisions after three different readers play the same board. The challenge is to keep each reader within five to six solves.

## Operating Context

Local use only. A reviewer can inspect the evidence and run experiments without uploading data or configuring a cloud account. Saved runs and jobs in progress must be distinguishable. A full run can take longer than a visit.

## Capabilities and Constraints

- Let the reviewer choose the experiment size, see progress and inspect completed tests.
- Connect a move to its clue, visible reading, source and learning update.
- Expose datasets and distinguish the fixed control, learning sequence, development trials and unseen tests.
- Preserve the assignment's single-command five-round experiment and its checker format.
- Keep screens clear and controls easy to scan. Use familiar icons with accessible names and concise labels. No placeholder results or decorative activity.

## Evidence on Hand

The original brief, checker and fictional format example are in `init/`. Actual measurements must come from the engine. The research journal is in `docs/log.md`.

## Product Principles

1. Let a reader verify a claim with the next interaction.
2. State what the player saw and what only the referee knew.
3. Give disappointing results the same visibility as good ones.
4. Keep repeated experiments reproducible on a local machine.
