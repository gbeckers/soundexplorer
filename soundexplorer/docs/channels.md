# Compare channels and listen in stereo

The browser opens with all channels visible. Click a channel in the
**Channel** menu to hide it.

The **Channel** button shows which channels you are looking at. Click it for a
menu:

- **All channels** shows every channel.
- Below it is each channel with a tick mark. Click a channel to add it or take
  it away; the menu stays open so that you can tick several. Click outside the
  menu to close it. The last tick cannot be removed.

With several channels shown:

- They are stacked, each with its own oscillogram and spectrogram and its name
  in the top-right corner. There is one time axis at the bottom.
- They are drawn to the same scale, in colour and in the height of the
  oscillogram, so that a sound that is louder in one channel looks louder
  there.
- A thin vertical line follows the pointer through all channels, to compare
  when something happens in each. Enable **Settings ▸ Pointer guides**
  and point at a spectrogram to compare levels at the same time and
  frequency across all visible channels.
- A selection is the same in all channels. You can make it or change it in any
  of them.
- The details of the selection have one line of measurements for each channel,
  beginning with its name. Comparing the levels tells you in which channel a
  sound was louder.

![Two channels, one below the other](images/browser-channels.png)

*A stereo recording. The selection is in both, there is a line of
measurements for each, and `ch1` is highlighted: it is the one that is played.*

## Which channel is played

The channel you last clicked in is the one that is played. Its name in the
corner is highlighted. Any click with the left button counts, also the start
of a drag. Clicking in another channel while sound is playing switches to that
channel.

## Stereo

Tick **Stereo** in [Settings](settings.md) to hear two channels at once, one in each ear.
It counts when more than one channel is shown:

- With two channels shown, both are played: the upper one on the left, the
  lower one on the right.
- With more than two, it is the channel you last clicked in and the one shown
  below it. If you clicked in the lowest one, it is that one and the one above
  it. The upper of the two is always on the left.
- Both names are highlighted, and say **left** and **right**.

To hear two channels that are not next to each other, show only those two.
With one channel shown, or with **Stereo** off, one channel is played and you
hear it on both sides. All of this can be changed while sound is playing.

Each spectrogram gets less height as you add channels, so with many channels
tick only the ones you want to compare.
