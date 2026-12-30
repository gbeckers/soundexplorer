# Check the browser with a reference sound

Choose **File ▸ Open reference sound** in Sound Explorer or Sound Browser.
Sound Explorer opens a separate browser so you can keep your place in the
folder. Sound Browser replaces its current recording. The example is
generated in memory. You only need a file if you want to share it.

![Reference sound and the table of expected times, frequencies and amplitudes](images/reference-sound.png)

Start playback at low volume. The sound contains sudden clicks and high
tones. You can do all the checks below without playing it.

## Three quick checks

1. **Time.** Zoom into the first click at 0.500 s. Keep zooming until
   individual dots appear in the oscillogram. Point at the top of the
   spike. The status line should give frame **24000** and amplitude
   **+0.5** relative to full scale. Its neighbours are zero. The click
   spans several spectrogram windows even though it lasts one sample.
2. **Frequency.** In [Settings](settings.md) choose **Complete**, a
   **10 ms** window and **None** for zero padding. The horizontal lines
   between 1 and 4 seconds should be at **1, 6 and 18 kHz**, respectively.
   Zoom on the frequency axis to check each line. Turn on **View ▸ Show
   reference markers** to compare the line centres with the dashed guides.
   The sweep crosses **10 kHz at 5.500 s**.
3. **Channels.** Choose **Channel ▸ All channels** and zoom into the last
   second. The upper channel has a 2 kHz tone and the lower one an 8 kHz
   tone. The last two clicks are **48 frames** apart. Check the first at
   frame 468000 on ch0 and the second at 468048 on ch1.

Reopen the table with **View ▸ Reference sound properties**. The markers
come from the expected event coordinates. They stay separate from the
measured values, audio and annotations.

Enable **Settings ▸ Pointer guides** and point at the first of the two
final clicks. The orange dot marks the sample under inspection. The
vertical line shows the same instant on both channels.

![The guide at frame 468000 on ch0 crosses ch1 exactly 48 frames before its click](images/reference-samples.png)

## What the recording contains

The sound lasts exactly 10 seconds at 48,000 frames per second. Both
channels contain the same samples until 9 seconds. Unlisted regions are
digital silence. Times start at frame zero. Intervals include the first
frame and exclude the stop frame.

| Time (s) | Signal | Peak amplitude per component (FS) |
|---|---|---|
| 0.500 | One positive sample | 0.5 |
| 0.600–0.900 | 1050 Hz | 0.5 |
| 1–2 | 1000 Hz, abrupt start and stop | 0.5 |
| 2–3 | 6000 Hz | 0.5 |
| 3–4 | 18000 Hz | 0.5 |
| 4–5 | 1000, 2000, 4000, 8000 and 16000 Hz together | 0.1 each |
| 5–6 | Linear sweep from 2000 towards 18000 Hz | 0.5 |
| 6.000–6.900 | Ten single samples, 100 ms apart, alternating signs | +0.5 then −0.5, repeated |
| 7.000, 7.250, 7.500, 7.750 | 3000 Hz for 200 ms each | 0.5, 0.05, 0.005, 0.0005 |
| 8–9 | 4000 and 4200 Hz together | 0.25 each |
| 9–9.500 | 2000 Hz on ch0, 8000 Hz on ch1 | 0.5 |
| 9.750, 9.751 | One positive sample on ch0, then one on ch1 | 0.5 |

Each tone starts with cosine phase zero. At time *t* seconds from the
start of the sweep, its phase in cycles is `2000 t + 8000 t²`. The
instantaneous frequency reaches 18000 Hz at the excluded endpoint.
Except for the abrupt 1000 Hz tone, the tones and sweep have 5 ms ramps.
The first 240 samples are multiplied by `sin²(π n / 480)` for sample
indices 0 through 239. The last 240 use the reversed weights. Samples
are stored as 32-bit floating-point amplitudes without rescaling.

## Explore the limits of the display

**Between bins.** At 10 ms there are 480 frames in the window. Without
padding the bins are 100 Hz apart. The 1050 Hz tone falls midway between
two bins. Try doubling the FFT length with zero padding to put a bin at
1050 Hz. Then compare 2 ms and 20 ms windows on the two tones at 8–9 s.
A longer window can separate nearby tones that padding alone cannot resolve.

**Levels.** At 10 ms, point at 3000 Hz well inside each burst between
7 and 8 seconds. The expected levels relative to a full-scale sine are
approximately −6.02, −26.02, −46.02 and −66.02 dB. Use fixed colour
limits across the four bursts to compare them visually. A column that
includes a ramp or silence can have a lower mean. At high zoom, the guide
reports the same level throughout each [spectral cell](overview.md).

## Compare with another program

Choose **File ▸ Save reference sound as…** to write all 480000 stereo
frames to a WAVE file, even if a shorter interval is selected. The
[usual export checks](export.md) apply. Open the WAVE file in Praat,
Raven or another viewer. The optional markers stay in Sound Browser.

First compare the impulse positions. Check whether the other program
numbers samples from zero or one and how it assigns a time to the first
sample. Then compare the steady parts of the tones. Record the sample
rate, window length and shape, FFT length, time step, display scaling and
level reference. The browser uses a periodic Hann window and a quarter-window
hop rounded to whole frames. Other choices can change the width, peak bin
or brightness of a line. An offset that persists across several steady
bin-centred tones deserves closer inspection.

## Sample times in Praat

For a recording starting at zero, Sound Browser places frame `n` at
`n / fs` seconds, where `fs` is the effective sample rate in Hz.
For an ordinary WAVE import, [Praat](https://praat.org/manual/Sound.html)
normally places the first sample half a sampling period after zero.
Its sample number `n + 1` then has time `(n + 0.5) / fs`.

```text
Frame boundaries   0           1           2           3
                   |-----------|-----------|-----------|
Sound Browser      ●           ●           ●
Praat                    ●           ●           ●
```

At 48 kHz the difference is about **10.417 µs**. Compare the same
samples in the exported reference sound.

| Browser frame | Praat sample | Browser time (s) | Praat time (s, rounded) |
|---|---|---|---|
| 0 | 1 | 0.000000 | 0.000010417 |
| 24000 | 24001 | 0.500000 | 0.500010417 |
| 468000 | 468001 | 9.750000 | 9.750010417 |
| 468048 | 468049 | 9.751000 | 9.751010417 |

Both programs give exactly 1 ms between the last two clicks. The
half-sample difference concerns the timestamp assigned to each sample.
Leave the audio and interval boundaries unchanged when comparing these
sample positions.
