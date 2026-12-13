# Reference

What can be used from Python. Reading recordings themselves is the
[sound](https://github.com/gbeckers/sound) library's; see [its reference](https://github.com/gbeckers/sound/blob/main/docs/api.md).

## Looking at a recording

Imported from `soundexplorer`. `Sound.browse()` of the sound library does the
same for a recording that is already open.

```{eval-rst}
.. autofunction:: soundexplorer.browse
```

## Finding edges

Imported from `soundlab`. It is in development: what it finds and its
settings can change from one version to the next.

```{eval-rst}
.. automodule:: soundlab._edges
   :no-members:

.. autofunction:: soundlab.snap

.. autofunction:: soundlab.split

.. autofunction:: soundlab.snapped

.. autofunction:: soundlab.split_into

.. autofunction:: soundlab.find_again

.. autofunction:: soundlab.boundary_info

.. autofunction:: soundlab.manual

.. autofunction:: soundlab.snap_settings

.. autofunction:: soundlab.with_snap_settings

.. autoclass:: soundlab.Box
   :members:

.. autoclass:: soundlab.Background
   :members:

.. autoclass:: soundlab.BoundaryInfo
   :members:

.. autofunction:: soundlab.overlapping

.. autofunction:: soundlab.floor_of

.. autoclass:: soundlab.SnapSettings
   :members:

.. autoclass:: soundlab.Edges
   :members:

.. autofunction:: soundlab.band_level

.. autofunction:: soundlab.find_sounds
```

## Building on the browser

A program that adds to the browser, as the lab does, uses what
`BrowserPanel` offers to tools.

```{eval-rst}
.. autoclass:: soundexplorer.browser.BrowserPanel
   :no-members:

.. autoclass:: soundexplorer.browser.Source
   :members:

.. autoclass:: soundlab.tools.LabTools
   :members:
```
