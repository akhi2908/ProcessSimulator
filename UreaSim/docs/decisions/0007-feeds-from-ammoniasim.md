# 0007: Feeds from AmmoniaSim: NH3 via storage, CO2 from the makeup-H2 proxy

**Context.** AmmoniaSim exports true NH3 product and makeup gas flows but does not model the front end, so there is
no CO2 stream. A world-scale urea unit rarely takes exactly the ammonia unit's output.
**Decision.** NH3 product goes to a storage tank; urea draws its NH3 from storage and the surplus stays there (level
tag). Available CO2 = a literature t CO2 per kmol makeup H2 ratio times the exported makeup H2 flow.
**Consequences.** AmmoniaSim is unchanged. An upstream rate cut reduces CO2 at once and NH3 through the tank, a
realistic cross-unit disturbance. The CO2 ratio is a documented calibration, not a front-end model.
