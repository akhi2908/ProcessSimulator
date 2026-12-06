"""Measurement layer: sensor lag, coloured noise, quantization, calibration offset and drift, delays,
analyzer sample-and-hold. Vectorised over all tags, one call per DCS scan."""
import numpy as np

# Recalibration (ADR 0010): every transmitter's drift is reset every CAL_PERIOD_DAYS. A tag's first recalibration
# falls between day CAL_FIRST_DAYS and CAL_FIRST_DAYS + CAL_PERIOD_DAYS / 2 (spread over the tags without drawing random
# numbers), so runs of up to 30 days are unchanged and drift stays bounded in long (live) runs.
CAL_PERIOD_DAYS = 60.0
CAL_FIRST_DAYS = 30.0

# class: lag s, noise sigma (fraction of span), noise correlation s, resolution (fraction of span),
#        drift (fraction of span per day), update period s, historian deadband (% of span)
CLASSES = {
    "analyzer":    dict(lag=60.0, noise=0.003, corr=600.0, res=0.0005, drift=0.0002, update=300.0, deadband=0.3),
    "flow":        dict(lag=2.0, noise=0.005, corr=25.0, res=0.00024, drift=0.00004, update=0.0, deadband=0.4),
    "level":       dict(lag=8.0, noise=0.0025, corr=90.0, res=0.00024, drift=0.00012, update=0.0, deadband=0.3),
    "pressure":    dict(lag=1.5, noise=0.0015, corr=18.0, res=0.00024, drift=0.00003, update=0.0, deadband=0.2),
    "temperature": dict(lag=30.0, noise=0.0005, corr=240.0, res=0.00024, drift=0.00002, update=0.0, deadband=0.1),
    "valve":       dict(lag=3.0, noise=0.0006, corr=30.0, res=0.00098, drift=0.0, update=0.0, deadband=0.2),
    "power":       dict(lag=2.0, noise=0.005, corr=30.0, res=0.00024, drift=0.00005, update=0.0, deadband=0.4),
    "speed":       dict(lag=1.0, noise=0.0005, corr=10.0, res=0.0001, drift=0.0, update=0.0, deadband=0.1),
    "status":      dict(lag=0.0, noise=0.0, corr=1.0, res=0.0, drift=0.0, update=0.0, deadband=0.0),
    # laboratory result: grab sample every 6 h, analysis error ~1 % of span; set the reporting delay
    # (typically 1-2 h) per tag with delay_s
    "lab":         dict(lag=0.0, noise=0.01, corr=1.0, res=0.001, drift=0.0, update=21600.0, deadband=0.0),
}


class InstrumentBank:
    def __init__(self, tags, rng: np.random.Generator, dt: float):
        self.dt = dt
        n = len(tags)
        g = lambda k: np.array([CLASSES[t.cls][k] for t in tags])
        span = np.array([t.span for t in tags])
        self.lo, self.hi, self.span = np.array([t.lo for t in tags]), np.array([t.hi for t in tags]), span
        self.raw = np.array([t.cls == "status" or t.role == "OP" for t in tags])   # passed through exactly
        self.alpha = dt / (g("lag") + dt)
        self.phi = np.exp(-dt / g("corr"))
        self.sigma = g("noise") * span * np.sqrt(1 - self.phi ** 2)
        self.res = g("res") * span
        self.update = g("update")
        self.offset = rng.normal(0, 0.001, n) * span * (~self.raw)
        self.drift_rate = rng.choice([-1, 1], n) * rng.uniform(0.3, 1.0, n) * g("drift") * span / 86400.0
        self.delay = np.array([int(round(t.delay_s / dt)) for t in tags])
        self.hist = np.full((self.delay.max() + 1, n), np.nan)
        self.rng = rng
        self.noise = np.zeros(n)
        self.lagged = None
        self.held = None
        self.k = 0
        self.bias = np.zeros(n)        # fault-injected measurement bias, engineering units
        golden = np.mod(np.arange(n) * 0.6180339887, 1.0)
        self.cal_first = (CAL_FIRST_DAYS + golden * CAL_PERIOD_DAYS / 2) * 86400.0

    def measure(self, true):
        """true: array of process values (one per tag, NaN-free). Returns the measured values."""
        if self.lagged is None:
            self.lagged = true.copy()
            self.hist[:] = true
            self.held = true.copy()
        self.hist = np.roll(self.hist, 1, axis=0)
        self.hist[0] = true
        delayed = self.hist[self.delay, np.arange(len(true))]
        self.lagged += self.alpha * (delayed - self.lagged)
        self.noise = self.phi * self.noise + self.sigma * self.rng.standard_normal(len(true))
        t = self.k * self.dt
        p = CAL_PERIOD_DAYS * 86400.0
        since_cal = np.where(t < self.cal_first, t, np.mod(t - self.cal_first, p))
        m = self.lagged + self.noise + self.offset + self.drift_rate * since_cal + self.bias
        q = np.where(self.res > 0, np.round(m / np.where(self.res > 0, self.res, 1)) * self.res, m)
        q = np.clip(q, self.lo, self.hi)
        sample = (self.update <= 0) | (np.mod(t, np.where(self.update > 0, self.update, 1)) < self.dt / 2)
        self.held = np.where(sample, q, self.held)
        self.k += 1
        return np.where(self.raw, true, self.held)
