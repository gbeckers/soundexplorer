# Open a recording from Python

From Python, for example in a Jupyter notebook, any recording that you have
opened can be looked at with its `browse` method:

```python
from sound import open_sound

s = open_sound("recording.wav")
s.browse()
```

This also works for a recording that you have put together in Python from
several files. `from soundexplorer import browse` gives the same as a function,
which also takes the path of a file: `browse("recording.wav")`.

In Jupyter and IPython the window stays open while you go on working in the
notebook. In a script, `browse` waits until you close the window. The window
reads from the recording for as long as it is open, so close the window
before you close the recording. It opens on the computer that runs Python,
which is not your own if the notebook runs on a server.

See the [Python API](api.md) for `browse` and [Embedding the sound browser](embedding.md)
to add a browser to your own application.
