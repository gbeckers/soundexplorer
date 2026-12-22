# Measuring spectra and contours

The functions in `soundlab.features` work directly on arrays. You can use
them with audio analysed in Soundlab or with estimates made elsewhere.
For example, consider the power in three frequency bins of one syllable.

```python
import numpy as np
from soundlab.features import (
    spectral_entropy, spectral_flatness, weighted_moments, weighted_quantiles,
)

frequency = np.array([1000, 2000, 3000])  # Hz
power = np.array([1, 2, 1])
moments = weighted_moments(frequency, power)
centroid = moments.mean                  # 2000 Hz
bandwidth = np.sqrt(moments.variance)    # about 707 Hz
quartiles = weighted_quantiles(frequency, power)  # [1000, 2000, 2000] Hz
entropy = spectral_entropy(power)
flatness_db = spectral_flatness(power)
```

All calculations use float64. The default `axis=0` identifies the bins or
observations to summarize. Each combination of the other axes is independent.
For power shaped `(time, frequency, channel)`, use `axis=spg.frequencyaxis`
(1) on `spg.psd` to obtain
`(time, channel)` summaries. A single result is a float. Array results are
read-only and grouped results are frozen dataclasses.

## How evenly is power distributed?

Supply at least two equally spaced bins of finite, nonnegative linear
power. Use the same frequency band, window and FFT length when comparing
spectra. Zero padding changes the set of bins entering both statistics.

- `spectral_entropy` computes `-sum(p * log(p)) / log(N)` for the
  fractions of total power in the N bins. Zero fractions contribute zero.
  The result ranges from 0 for one occupied bin to 1 for uniform power.
- `spectral_flatness` computes `10 * log10(G / A)` dB for the geometric
  and arithmetic means of the powers. Uniform positive power gives 0 dB.
  A zero bin alongside positive power gives negative infinity.

Silence gives NaN for both. The calculations rescale powers before summing
and use logarithms for the geometric mean. Multiplying all powers by a
common positive factor leaves the mathematical definitions unchanged.

## Where is the mass concentrated?

Use explicit coordinates in Hz, seconds or any other consistent unit.
Supply a shared vector or an array with the same rank as the weights and
one coordinate per bin along the chosen axis. Other coordinate dimensions
may be singleton. Coordinates must be finite. Weights must be finite and
nonnegative. Each weight is the mass at its coordinate. For a density on
unequal bins, account for bin widths when preparing the weights.

`weighted_moments` normalizes the weights to probabilities p. It returns
the population mean `sum(p * x)`, variance `sum(p * (x - mean)**2)`,
skewness `sum(p * z**3)` and **excess** kurtosis `sum(p * z**4) - 3`,
where `z = (x - mean) / sqrt(variance)`. A point mass has zero variance
and undefined skewness and kurtosis. Variance has squared coordinate units.

`weighted_quantiles` orders coordinates with their weights. For each
level it selects the first positive-mass coordinate whose cumulative
probability reaches that level. Levels 0 and 1 return the endpoints of
the positive mass. A scalar level removes the distribution axis. A vector
adds a leading axis in the requested order. The default levels are
0.25, 0.5 and 0.75. Floating-point rounding can affect a choice exactly
at a cumulative boundary.

Zero total weight gives NaN for every statistic of that distribution.
Other distributions in the same array remain usable.

## How does a contour change?

```python
from soundlab.features import contour_statistics

times = [0.01, 0.02, 0.03, 0.04]
peak_hz = [3000, 2900, np.nan, 2400]
stats = contour_statistics(times, peak_hz, duration=0.05)
assert stats.delta == -600
assert stats.rate_mean == -10000
```

Supply strictly increasing finite times in seconds relative to the target
start and its finite positive duration in seconds. All channels share these
times. Each observation carries equal weight even at irregular intervals.
An infinite estimate raises `ValueError`. Keep missing observations in the
array as NaN to mark breaks in the contour.

| Fields | Definition |
|---|---|
| `mean`, `var`, `sd` | Population mean, variance and standard deviation of observed values |
| `min`, `max`, `min_trel`, `max_trel` | Extrema and their first occurrence times divided by the target duration, without clipping |
| `q10`, `q25`, `q50`, `q75`, `q90`, `iqr` | Linearly interpolated sample percentiles and the difference `q75 - q25` |
| `start`, `end`, `delta` | First and last observed values and their difference `end - start` |
| `slope` | Least-squares slope against time with an intercept, using all observed points |
| `rate_mean`, `rate_sd`, `absrate_mean` | Mean, population standard deviation and mean absolute value of adjacent rates of change |

In the example, only the first two points form a valid adjacent pair.
The final estimate contributes to the overall slope and change. No local
rate spans the missing point. Slope and rates are in Hz/s here.

With one observation, delta and slope are undefined. Without adjacent
observations the three rate statistics are undefined. With no observations
all statistics are undefined. Each undefined result is NaN.
