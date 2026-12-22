# How segmentation works

`snap` and `split` look for changes in the level of one frequency band
on one channel. They share the calculation below. `split` reports each
retained interval. `snap` spans the first start through the last stop,
including any intervening gaps. Try the [two-burst example](detection.md)
to see the difference.

## Settings and units

These are the built-in `SnapSettings()` values. Desktop session defaults
and settings saved with a recording can differ. The defaults describe
the implementation. Choose and evaluate settings for the signals and
backgrounds in your study.

| Setting | Default | Meaning |
|---|---:|---|
| `window` | 128 | Analysis window in frames |
| `hop` | 16 | Distance between window starts in frames |
| `smooth` | 0.001 | Power averaging duration in seconds |
| `margin` | 0.1 | Fraction of level columns at each end for background |
| `threshold_db` | 12 | Required level above background in dB |
| `min_gap` | 0.005 | Merge gaps shorter than this many seconds |
| `min_duration` | 0.003 | Minimum duration in seconds for closed events |
| `dip_db` | `None` | Optional minimum dip depth in dB |
| `decay_db` | `None` | Optional drop from peak in dB for trimming tails |

At an effective sample rate of 48 kHz, a 128-frame window spans about
2.67 ms, the hop is about 0.33 ms and the FFT bins are 375 Hz apart.
Doubling the sample rate with these frame counts halves both durations
and doubles the bin spacing. Settings given in seconds retain their
physical meaning, subject to rounding.

## Compute the band level

Let `W` be the window length and `H` the hop. The search reads up to
`W // 2` additional frames on either side of the box, limited by the
recording ends. Starting at the first frame read, take complete windows
every `H` frames. Assign each window the time of its start plus `W // 2`
frames. The last centre need not coincide with the box end. Fewer than
three columns yield no detections.

Multiply each window of native samples converted to float64 by the
symmetric Hann taper `w = numpy.hanning(W)`. Compute the unscaled real
FFT of length `W` without subtracting the mean. Sum squared magnitudes
over bins whose centres fall within the inclusive band. If no centre
lies inside, use the bin nearest the band midpoint. This differs from
[peak frequency estimation](representations.md#interpreting-a-peak),
which rejects an empty band.

For column `i` with transform `X_i` and selected bins `B`, the relative
power is

```text
P[i] = 4 * sum(abs(X_i[k])**2 for k in B) / sum(w)**2
```

Average linear power over `max(1, round(smooth * samplerate / H))`
columns. Repeat the end values for padding. An even-length average uses
one more column before the centre than after it. Convert the result to
`10 * log10(max(average_power, 1e-30))` dB.

This level depends on the sample representation. In particular, native
integer PCM codes and normalized amplitudes have different scales.
Compare a signal and its background on the same scale. The result is a
relative band level, distinct from calibrated sound pressure and from
the [analytical power spectral density](representations.md#power-and-frequency).

The low-level `band_level` function takes a single vector, band limits in
fractions of the sample rate and smoothing in **columns**. Its own defaults
are 256 frames, a 32-frame hop and one column. Pass the resolved values
explicitly to reproduce the detector.

## Estimate the background

For `n` columns take the first and last `ceil(margin * n)` levels and
compute the median of the combined dB values. A call occupying much of
these margins can raise the threshold enough to hide a quieter event.

With a noise annotation as `floor_from`, the search uses that interval
in the target band and channel. It takes the median of all its levels.
Like the search, `floor_of` can read half a window beyond either edge.
Check for nearby sounds even outside the marked interval. A fixed
`floor_db` bypasses estimation. The desktop review also supports
[other background methods](boundaries.md#background) using complete
windows inside reference intervals.

## Locate and separate events

1. Mark columns **strictly above** the background plus `threshold_db`.
   Estimate each crossing by linear interpolation of dB levels between
   neighbouring column centres. The first and last columns can leave
   the corresponding edge open.
2. Join consecutive runs when the crossing-to-crossing gap is shorter
   than `min_gap`. This happens before the final duration check.
3. If `dip_db` is set, measure each dip from the lower of the highest
   levels on either side. Split at the deepest qualifying dip that
   leaves both parts at least `min_duration` long, then repeat within
   each part. A previously joined gap can reopen at its threshold
   crossings. Within an above-threshold run the parts meet at a common
   bottom. A three-column parabolic fit refines its position by at most
   half a column.
4. If `decay_db` is set, look for a fall to the peak level minus
   `decay_db`. When this level exceeds the threshold, the detector can
   shorten the tail by interpolating after the last column above this
   level within the event. It leaves the stop unchanged if the last
   above-threshold column still exceeds that level. Open stops and
   stops at a shared dip are exempt.
5. Reject closed events shorter than `min_duration`. An event with an
   open start or stop is retained because its full duration is unknown.

`find_sounds` returns fractional column indices. The recording functions
convert them to frame intervals `[start, stop)`, rounding starts down
and stops up within the search box. Parts meeting at a dip share one
frame boundary. An open edge takes the corresponding box boundary.
Empty frame intervals are discarded.

## Interpret the result

An interpolated crossing can fall between columns. Its precision still
depends on window length, smoothing, level contrast and interference.
A window containing part of a loud sound can make the sound appear
longer and the next gap shorter. Changing the window can therefore
change the number of events.

Check coverage of the search and background regions including padding.
Inspect open boundaries, missed quiet events and splits in noisy or
reverberant passages. Compare a representative sample against independent
manual annotations and examine both timing differences and event counts.
Keep the [settings and estimates](boundaries.md) alongside corrections.
