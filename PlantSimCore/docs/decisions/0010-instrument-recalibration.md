# 0010: Transmitters are recalibrated every 60 days

**Context.** Calibration drift grew linearly for the whole run. Over 30 days that is realistic; in a live site
running for months (ADR 0008) it is not: a 6-month run took AmmoniaSim's oxygenate analyzer AI-103 from its 2 ppm
base down to 0, where it sat at its range limit for about 10 hours.
**Decision.** `InstrumentBank` resets each tag's drift every 60 days, as a calibration round would. A tag's first
recalibration falls between day 30 and day 60, spread over the tags by a fixed sequence (no random numbers drawn),
so the drift resets are staggered and any run of up to 30 days is unchanged.
**Consequences.** Drift stays within 60 days' worth (e.g. at most 1.2 % of span for an analyzer). A recalibration
shows as a small step in a tag; it is not recorded in the answer key. 30-day batch runs are byte-identical.
