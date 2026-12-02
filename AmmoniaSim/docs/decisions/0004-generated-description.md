# 0004: Process description generated from code; physics text fixed

**Context.** A hand-written description drifts from the model.
**Decision.** `ammsim describe` builds PROCESS_DESCRIPTION.md. The physics section is copied verbatim from
`templates/process_physics.md`; design basis, tags, control loops and instrument tables are generated from
`params.py`, `tags.py`, `plant.py` and `instruments.py`.
**Consequences.** Changing the physics text is a deliberate template edit; `test_describe.py` checks every tag
is documented and the template is included verbatim.
