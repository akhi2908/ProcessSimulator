# 0006: Generic plant, literature parameters

**Context.** No company's design data is available, and it would be proprietary.
**Decision.** The loop is generic. Flowsheet and nominal operating point follow Araujo & Skogestad (2008);
converter structure and data follow Morud & Skogestad (1998). Values not in either paper are calibrated to
match the AS08 stream table and recorded as [CAL] in `params.py` with the reason.
**Consequences.** The data is plausible for a world-scale loop but is not any real plant. See docs/references.md.
