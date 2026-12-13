# Current Repo Launch Notes

## 2026-12-12: Empty-sequence generation error

The launcher reported `Cannot choose from an empty sequence` after obstacle
layout generation. The cause was `pcg/style/style_db.json` containing zero sky
presets for all themes. The style learner scanned levels but the tile parser
did not understand the current `tiles.strf` compressed blocks, which use
`(image ...)` while the parser only accepted `(images ...)`.

Fix applied:

- `pcg/supertux/tiles.py` now accepts both image-node spellings.
- The style database was rebuilt with `python -m pcg.style.learn`.
- The database now contains snow and cave sky presets and decorations for all
  three themes.

## Runtime compatibility exposed by the retest

The hard cave test then reached validation but found references unavailable in
this repo's game data: tile `5400`, the old igloo decal names, and
`cavetheme_alt.music`. These were normalized at the integration boundary in
`pcg/supertux/runtime_compat.py`:

- missing igloo decals map to the available `exitbg.png` and `exitfg.png`;
- unavailable music maps to the available `salcon.music`;
- tile `5400` maps to compatible solid tile `11`.

The obstacle, music, and background generator modules were not modified.

## Verification

```text
python -m pcg --difficulty 0.8 --length 350 --theme cave --seed 94793 --no-preview
```

Result: validation passed and the level was saved to:

```text
game/user/levels/pcg/pcg_cave_d080_l350_s94793.stl
```

## 2026-12-12: Black gameplay screen compatibility fix

Research against the official SuperTux Level Format documentation showed that
the bundled runtime is safest with the documented v2 envelope and that solid
tilemaps require both `(speed 1.0)` and `(speed-y 1.0)`.

The integration writer was updated to:

- emit level version 2;
- emit one solid tilemap containing the generated terrain;
- include the required solid-map speed fields;
- use quoted direct v2 music syntax;
- omit the extra generated background/decorative tilemap nodes that were not
  rendering in the bundled runtime;
- retain generated enemies, coins, bonus blocks, checkpoints, spawnpoint,
  camera, and finish triggers.

The obstacle, music, and background generator modules were not changed.

The regenerated cave level now contains:

```text
(version 2)
(music "/music/antarctic/salcon.music")
(speed 1.0)
(speed-y 1.0)
```

Official reference: https://github.com/SuperTux/supertux/wiki/Level-Format

2026-12-12: Real cause of the black screen (SuperTux 0.6.3 runtime)

The bundled game is SuperTux v0.6.3 (game/bin/supertux2.exe). The writer emitted
tile lists in the newer run-length format ("-354 2391" = 354 copies of 2391).
0.6.3 cannot read that format, so it rejected the tilemap and the sector loaded
with no terrain: black screen, music only. The earlier v2/speed changes did not
address this.

Fixes:
- pcg/supertux/level_writer.py: tile lists are written uncompressed; the
  generated background/gradient blocks, ambient light and the decoration tilemap
  are restored (only blocks whose images exist in game/data are kept).
- pcg/supertux/themes.py: snow fill no longer uses tiles 5368/5369 and spikes
  use tile 295; those newer ids do not exist in the 0.6.3 tileset.
- pcg/supertux/runtime_compat.py: removed the text-wide "5400" -> "11" rewrite;
  forest house decals map to available exit decals.
- pcg/generators/background.py: built-in forest sky when the style database has
  no forest preset (previously forest generation crashed).
- Golden test files refreshed. Full suite: 409 passed.

Backups of the edited files are kept next to them as *.bak.

2026-12-12: Evaluation reorganised by segment

Folder layout (evaluation/):
- obstacle_gen/fitness_convergence: GA fitness convergence (Moses)
- obstacle_gen/persona_agents: persona agents (Moses)
- level_gen/expressive_range: expressive range analysis (level generator)
- music_gen: placeholder for the music evaluations
- human: shared playtest sheets
- .cache: cached levels and GA runs so long evaluations can resume

Code (pcg/evaluate/):
- run.py replaced by fitness.py, personas.py and expressive_range.py, one per method,
  plus common.py for the shared level grid and cache.
- The difficulty controllability analysis was removed.
- Expressive range no longer includes music tier, mood or persona columns.

Persona agent fixes found in the audit:
- Coin collection used a reach of 5 rows while path choice used 4. Both now use 4.
- Rusher enjoyment was always 1.0. It now drops with damage and with every enemy
  on the path (stomped or hit), since a rusher wants an uninterrupted run.
- New field enemies_stomped.
- New tests: pcg/tests/test_evaluate.py (10 tests on hand made levels).

Obstacle generator:
- obstacles.py, patterns.py and rewards.py: comments rewritten. An AST comparison
  confirms the code is identical, and the golden tests still pass.
- obstacles.py keeps a per generation fitness record (LAST_LOGBOOK) for the
  fitness evaluation. It only reads fitness values, so levels are unchanged.

Docs:
- pcg/__init__.py and pcg/generators/__init__.py now list obstacles.py as the
  obstacle generator. pcg/obstacle_gen.py is marked as an older standalone GA
  that the pipeline does not use.
- evaluation/README.md rewritten for the new layout.

Old evaluation/results folder and evaluation/run_log.txt were deleted.
Full suite: 419 passed.

2026-12-12: Human playtest removed

evaluation/human, pcg/evaluate/human.py and the four playtest levels (seeds 501 to 504)
were deleted, and the playtest section was removed from evaluation/README.md.

2026-12-12: Evaluation folders tidied

- Every method folder now has the same layout: Evaluation_Briefing.md, summary.md,
  CSV data, and a figures/ subfolder for graphs.
- Evaluation_Briefing.md added for fitness convergence, persona agents and expressive range
  (files, how to rerun, settings, results, limitations).
- evaluation/README.md shows the folder layout.
- metrics.py docstring no longer mentions controllability. fitness.py prints where its
  results were saved, like the other two.
- All three evaluations rerun from the cache. Full suite: 419 passed.
