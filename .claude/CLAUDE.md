# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---


## 5. Update plan and architecture

* **State Updates:** Maintain an overarching plan.md file. After completing a task from the plan, automatically update the `[ ]` checkbox to `[x]` in this file.
* **Diagram Sync:** Maintain a Mermaid diagram. If you add a new service, database table, or major data flow, update the Mermaid diagram.
* **Code Style:** Prefer functional components, strict TypeScript types (no `any`), and descriptive variable names.

Documentation and tracking (in the repo, so it versions with the code)

The repo holds three packages, each in its own folder with its own venv and docs: `PlantSimCore/` (the shared core
`plantsim`), `AmmoniaSim/` (`ammsim`) and `UreaSim/` (`ureasim`). Start with `AGENTS.md` at the root: what the
simulator provides, the data contracts and the commands. In each package folder:

 - docs/ARCHITECTURE.md: covers the layers (process → control → instruments → historian → outputs), the data flow from scenario to run folder, the interfaces between modules (the step() signature, the tag registry, the Historian client), and where the answer key lives and why. It is updated in the same commit as any interface change.
 - docs/decisions/NNNN-title.md: short ADRs, each about 10 lines (context, decision, consequences), numbered per package. Repo-wide decisions are PlantSimCore's (0007: one repository).
 - docs/PLAN.md: the package's milestone list as a checklist. Each item is ticked only when its tests pass, with the commit hash. Open questions and deferred work go in a "Later" section.
 - docs/references.md (units): every literature source, plus which params.py values and test reference values come from it.
 - CHANGELOG.md: one entry per milestone; release tags are per package (`plantsim-vX.Y.Z`, `ammsim-vX.Y.Z`, `ureasim-vX.Y.Z`).
 - A core change runs `PlantSimCore/scripts/test_units.sh` (every unit's suite) before its commit; CI runs everything on push.
 - When the simulator's capabilities, commands or data contracts change, update `AGENTS.md` in the same commit.
 - Repo-wide open decisions and next steps live in `ROADMAP.md`; update it when one is decided or done.

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.