"""
atomic.py - put a finished file in place, even on Windows.

Every file EquiPop writes to keep - a fetch manifest, a recipe, a
catalogue, a download, a GeoPackage, a tile of a long run - is written
beside its destination and then swapped in with os.replace, so a
reader sees the old version or the new one and never half of one.

ON WINDOWS THE SWAP CAN BE REFUSED FOR A MOMENT. A virus scanner, a
cloud-sync client (OneDrive, Dropbox) or the search indexer opens a
file that has just been written in order to look at it, and while it
holds the file Windows will not move or replace it: PermissionError,
"Access is denied" (WinError 5) or "being used by another process"
(WinError 32). The external review of 1.59.1 met it on the fetch
manifest, intermittently, on an ordinary Windows machine. It lasts from
milliseconds to a second or two, so the swap is tried again a few times
with short waits - and only then reported, in words that say what to
do. Nothing else is retried: a missing folder or a full disk is not a
moment's lock, and waiting cannot change it.

v1.59.2. One function, used at every swap, so the rule cannot drift
between the places that write.

AND WHERE THE FILE WAITS UNTIL IT IS FINISHED (BACKLOG 569, the
review of 1.71.0.dev8, its C2). "Beside its destination" used to mean
UNDER A NAME MADE FROM THE DESTINATION'S: roads.gpkg was written as
roads.partial.gpkg, a download as its name with .part after it. Such
a name can be somebody's file. Tool 5c removed roads.partial.gpkg
before it wrote there - so with a first layer fetched under that very
name, fetching roads.gpkg deleted it - and a download opened
pop.tif.part for writing whatever was in it. Now the unfinished file
waits in a SCRATCH FOLDER OF THE RUN'S OWN (staging, below): a folder
made new for this one file, next to the destination and so on the
same disk, where the swap is still one step. Nothing in a folder that
did not exist a moment ago can be anybody's, so everything in it may
be removed when the run is over - and nothing outside it ever is.

AN UNFINISHED FILE IS NOT TO BE TAKEN FOR A FINISHED ONE. The raster
reader takes every *.tif under a folder, subfolders included, so half
a download must not be called pop.tif anywhere under it: in its
scratch folder it is pop.tif.part. Only a writer that chooses its
format by the extension (a GeoPackage) keeps the name, and the
readers that walk a folder pass over scratch folders (is_scratch).
"""

from __future__ import annotations

import contextlib
import os
import shutil
import time

#: What a scratch folder's name begins with. Normally it is gone a
#: moment later; after a power cut it is left, and says what it is.
SCRATCH = "equipop-writing-"

#: Seconds to wait before each new try - about four seconds in all,
#: longer than a scanner normally holds a small file.
WAITS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.0)


class LockedError(PermissionError):
    """The file was held open through every try."""


def _locked(exc):
    """Is this Windows refusing because something has the file open?
    (PermissionError covers WinError 5, 32 and 33 on Windows; the
    winerror test is for the rare build that raises plain OSError.)"""
    return (isinstance(exc, PermissionError)
            or getattr(exc, "winerror", None) in (5, 32, 33))


def swap_in(tmp, dest, waits=None, sleep=time.sleep):
    """os.replace(tmp, dest), tried again while the file is locked.

    `tmp` is left where it is if every try fails, so the caller's own
    clean-up (which every caller has) decides what happens to it.
    """
    waits = WAITS if waits is None else tuple(waits)
    for i in range(len(waits) + 1):
        try:
            os.replace(tmp, dest)
            return dest
        except OSError as exc:
            if not _locked(exc):
                raise
            if i == len(waits):
                where = os.path.dirname(os.path.abspath(dest))
                raise LockedError(
                    f"could not put {os.path.basename(dest)} in place in "
                    f"{where}: Windows refused {len(waits) + 1} times over "
                    f"{sum(waits):g} s ({exc.strerror or exc}). Something "
                    "is holding the file open - most often a virus "
                    "scanner, a cloud-sync client such as OneDrive, or "
                    "the file open in another program - or you may not "
                    "be allowed to write there. Close that program, or "
                    "use a folder that is not synced, and run again."
                ) from exc
            sleep(waits[i])
    return dest                                        # pragma: no cover


def is_scratch(name):
    """Is this folder name a scratch folder of EquiPop's own? For the
    readers that walk a folder: what is in one is unfinished, or left
    by a run that was cut off, and is not data."""
    return os.path.basename(str(name).rstrip("/\\")).startswith(SCRATCH)


def _clear(scratch, sleep=time.sleep):
    """Remove a scratch folder and whatever is still in it. Tried a
    few times: on Windows a scanner can hold a folder for a moment as
    it holds a file. A folder that will not go is left - it is empty
    or holds an unfinished file, its name says what it is, and a run
    that did its work must not fail over its own litter."""
    for wait in (0,) + WAITS[:4]:
        if wait:
            sleep(wait)
        shutil.rmtree(scratch, ignore_errors=True)
        if not os.path.exists(scratch):
            return


def _new_folder(parent):
    """A scratch folder in `parent` that did not exist until now.

    MADE AS ANY FOLDER THERE IS MADE, not with tempfile.mkdtemp, which
    makes a folder only its maker may open. That is right for a temp
    folder and wrong here: the file written in it is moved into
    `parent`, and on Windows a file moved within a disk KEEPS THE
    ACCESS IT WAS MADE WITH. Since Python 3.12.4 mkdtemp closes its
    folder on Windows too, so a layer fetched into a folder a team
    shares would have been readable by the person who fetched it and
    by nobody else. Made plainly, the scratch folder takes its access
    from `parent`, and so does the file - as if written there
    directly, which until now it was.

    os.mkdir fails if the name is taken, so the folder is new."""
    for _ in range(100):
        path = os.path.join(parent, SCRATCH + os.urandom(4).hex())
        try:
            os.mkdir(path)
        except FileExistsError:                      # pragma: no cover
            continue
        return path
    raise FileExistsError(                           # pragma: no cover
        f"could not make a scratch folder in {parent}")


@contextlib.contextmanager
def staging(dest, as_named=False):
    """Where to write `dest` until it is finished: a file in a scratch
    folder made for it, next to it.

        with staging(out) as tmp:
            write(tmp)
            swap_in(tmp, out)

    The folder is NEW (_new_folder), so nothing in it was there
    before this run, and on leaving it is removed with whatever is
    still in it - the unfinished file after a failure, a journal a
    GeoPackage writer left. No file outside it is touched: not one
    that looks like a leftover, and not `dest`.

    The file there is `dest`'s name with .part after it, so that
    nothing which goes by the extension takes it for the finished
    file. as_named=True keeps the name itself, for a writer that
    chooses its format by the extension."""
    dest = os.path.abspath(dest)
    scratch = _new_folder(os.path.dirname(dest))
    name = os.path.basename(dest)
    try:
        yield os.path.join(scratch, name if as_named else name + ".part")
    finally:
        _clear(scratch)


__all__ = ["swap_in", "staging", "is_scratch", "LockedError", "WAITS",
           "SCRATCH"]
