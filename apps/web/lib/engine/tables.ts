// Transcribed from FEMA P-154, third edition, Appendix B, HIGH Level 1 form.
// Order: basic, severe vertical, pre-code, post-benchmark, A/B, E<=3, E>3, minimum.
export const P154: Record<string, number[]> = {
  W1: [3.6, -1.2, -1.1, 1.6, 0.1, 0.2, -0.3, 1.1],
  W1A: [3.2, -1.2, -1, 1.9, 0.3, 0.2, -0.6, 0.9],
  W2: [2.9, -1.2, -0.9, 2.2, 0.5, 0.1, -0.9, 0.7],
  S1: [2.1, -1, -0.6, 1.4, 0.4, -0.2, -0.6, 0.5],
  C1: [1.5, -0.9, -0.4, 1.9, 0.4, 0, -0.5, 0.3],
  C3: [1.2, -0.7, -0.1, NaN, 0.3, -0.2, -0.3, 0.3],
  URM: [1, -0.7, 0, NaN, 0.3, -0.2, -0.2, 0.2],
};
export const P154_SOURCE =
  "https://www.fema.gov/sites/default/files/2020-07/fema_earthquakes_rapid-visual-screening-of-buildings-for-potential-seismic-hazards-a-handbook-third-edition-fema-p-154.pdf";
// Hazus Earthquake Technical Manual 4.2, Tables 5-12 (p5-38), 5-13 (p5-39/40), 5-15 (p5-43).
export const DRIFT: Record<string, Record<string, number[]>> = {
  // Table 5-15 pp5-43/44: pre-code only; no invented high/moderate drift rows.
  C3L: { pre: [.0024,.0048,.012,.028] },
  C3M: { pre: [.0016,.0032,.008,.0187] },
  URML: { pre: [.0024,.0048,.012,.028] },
  URMM: { pre: [.0016,.0032,.008,.0187] },
  W1: {
    pre: [0.0032, 0.0079, 0.0245, 0.06],
    moderate: [0.004, 0.0099, 0.0306, 0.075],
    high: [0.004, 0.012, 0.04, 0.1],
  },
  W2: {
    pre: [0.0032, 0.0079, 0.0245, 0.06],
    moderate: [0.004, 0.0099, 0.0306, 0.075],
    high: [0.004, 0.012, 0.04, 0.1],
  },
  S1L: {
    pre: [0.0048, 0.0076, 0.0162, 0.04],
    moderate: [0.006, 0.0104, 0.0235, 0.06],
    high: [0.006, 0.012, 0.03, 0.08],
  },
  S1M: {
    pre: [0.0032, 0.0051, 0.0108, 0.0267],
    moderate: [0.004, 0.0069, 0.0157, 0.04],
    high: [0.004, 0.008, 0.02, 0.0533],
  },
  C1L: {
    pre: [0.004, 0.0064, 0.016, 0.04],
    moderate: [0.005, 0.0087, 0.0233, 0.06],
    high: [0.005, 0.01, 0.03, 0.08],
  },
  C1M: {
    pre: [0.0027, 0.0043, 0.0107, 0.0267],
    moderate: [0.0033, 0.0058, 0.0156, 0.04],
    high: [0.0033, 0.0067, 0.02, 0.0533],
  },
};
export const HAZUS_SOURCE =
  "https://www.fema.gov/sites/default/files/2020-10/fema_hazus_earthquake_technical_manual_4-2.pdf";
// Project defaults specified in spec §5.1; NOT verified measured building loads.
export const WEIGHT: Record<string, number> = {
  W1: 1.2,
  W1A: 1.2,
  W2: 1.2,
  C1: 7,
  C3: 7,
  URM: 9,
};
