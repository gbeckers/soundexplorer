# soundlab

Tools for bioacoustics on top of [soundexplorer](https://github.com/gbeckers/soundexplorer): at present an
annotation mode for marking many sounds quickly and exactly, in which the
edges of each sound are found in the sound itself, and the functions that
find them (`from soundlab import snap, split, SnapSettings`).

`soundlab [FOLDER or FILE]` opens the explorer with these tools.

**In development.** What it finds and the settings it finds it with can
change from one version to the next. Each annotation keeps all that its edges
were found with, so that what was done stays known.

See the [repository](https://github.com/gbeckers/soundexplorer) for the guide and for how to install it.

BSD 3-clause; see LICENSE.
