// Customer branding and the key values on the Trends screen (ADR 0012: branding is front-end config, not store data).
// Kestrel Bay Fertilizers and Marrowfield Works are made-up names for the demo.

export const brand = {
  customer: "Kestrel Bay Fertilizers",
  site: "Marrowfield Works",
  siteDescription: "Ammonia & urea complex",
  product: "PlantSim",
};

/** Key-value tiles; a tile whose tag the store lacks is left out. A PV tile also shows its setpoint and mode. */
export const keyValues: { tag: string; label: string }[] = [
  { tag: "AMM:FI-502", label: "NH₃ product" },
  { tag: "AMM:TIC-301.PV", label: "Bed 1 inlet" },
  { tag: "AMM:PI-501", label: "Separator pressure" },
  { tag: "AMM:AI-301", label: "Converter outlet NH₃" },
  { tag: "UREA:FI-100", label: "CO₂ to urea" },
  { tag: "UREA:TIC-701.PV", label: "Evaporator temp" },
];

/** Trends shown on first visit. */
export const defaultTrends = ["AMM:PI-501", "AMM:TI-312", "AMM:TIC-301.PV"];
