# 0014: Surplus NH3 leaves storage by ship

**Context.** Coupled to AmmoniaSim, about 19 t/h more NH3 arrives than the urea plant uses. A 30-day run ends with
storage near 75 %; a live site (PlantSimCore ADR 0008) runs for months, and storage reached 100 % after ~55 days.
**Decision.** Model the export the way a real site does it, in ship loads: when storage reaches 80 % (32,000 t) a
ship loads 15,000 t at 600 t/h (about 25 h), or until storage falls to 10 %. New tag FI-105 (NH3 export to ships).
Values are assumed (references.md). A level controller on a continuous export was rejected: more tags, and the
inventory would sit flat; an unmeasured export would make the level fall with nothing to explain it.
**Consequences.** LI-100 becomes a sawtooth with a period of about a month at design rates. 30-day batch demos do
not reach 80 %, so they show no shipment, but they gain the tag (true flow 0; the reading is
instrument noise and offset near the bottom of range, like FI-103's) and, because the instrument bank draws noise
for one more tag, a different noise realization; spike artifacts, picked by tag position, land on other tags. Consumers with a curated tag list must add FI-105.
