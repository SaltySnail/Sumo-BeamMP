# Easter Arenas Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add the arenas EggBasket, CrackedEgg, BunnyBurrow and ChocolateFactory.

**Architecture:** Scripts draw the materials, build the models in Blender 3.4 and write the arena files. They import the helpers of `tools/halloweenPack`. A checker loads the result and follows the routes.

**Tech Stack:** Python (numpy, Pillow), Blender 3.4, Lua tests in Neovim.

**Spec:** docs/superpowers/specs/2026-12-24-easter-arenas-design.md

## Global Constraints

- 12 spawns, at least 8 goals, safezone times 30 / 45 / 45 / 60. No gravity changes.
- Fits in the dojo hall (`HALL_LOW` / `HALL_HIGH` in the checker).
- Other arenas in `arenas.json` don't change.

## Review Focus

- A car pushed at a bridge's side slides off instead of getting stuck: `check_bridges`.
- Every hole and crack goes all the way down: ray casts in the checker.
- Spawns are 6.5 m apart, on solid ground, with nothing ahead: `check_places`.
- No dark spots in the dojo: `check_lights`.
- Collision materials have a ground type, else cars have no grip: `load`.

### Task 1: Test
- [ ] `tests/easterArenas_test.lua`, like `halloweenArenas_test.lua`, with the four names and times. Run `nvim -l tests/easterArenas_test.lua`, expect "is missing from arenas.json".

### Task 2: Materials and models
- [ ] `tools/easterPack/make_materials.py`: textures and `easterPack/main.materials.json` for every level.
- [ ] `tools/easterPack/easter_shapes.py`: the sizes the scripts share.
- [ ] `tools/easterPack/build_models.py`: `GROUPS` with one group of models per arena.

### Task 3: Arenas
- [ ] `tools/easterPack/build_arenas.py`: `ARENAS`, writes the prefabs and `arenas.json`.
- [ ] `tools/easterPack/check_and_render.py`: expect `RESULT <arena>: 0 problem(s)` for all four, and look at the pictures.
- [ ] All tests pass, commit.
