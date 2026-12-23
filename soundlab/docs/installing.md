# Installing Soundlab

Use Python 3.12 or newer.

## Python library

For scripts, notebooks and batch jobs, run

```sh
python -m pip install soundlab
```

Pip installs NumPy and [sound](https://github.com/gbeckers/sound)
(`>=0.3.0,<0.4`). You can run the [first analysis](analysis.md)
without Qt or Sound Explorer.

## Pulse tools

Amplitude envelopes and pulse detection use SciPy for the periodic Hann
window and peak finder. From the repository root, install the development
version with the optional dependency.

```sh
python -m pip install "./soundlab[pulses]"
```

See [Amplitude envelopes and pulses](pulses.md) for a worked example.
The summary function `pulse_statistics` needs only NumPy.

## Optional desktop application

For interactive annotation, install the `gui` extra. It includes the
Python library, Sound Explorer and Qt. Sound Explorer requires
`sound>=0.3.1,<0.4` for Raven export and source file protection.

```sh
python -m pip install "soundlab[gui]"
soundlab /path/to/recordings
```

You can also use `python -m soundlab`. Both commands accept a folder or
a file. See [Annotate and review songs](lab.md) for annotation and song review.
