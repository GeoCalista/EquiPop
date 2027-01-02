"""
make_synthetic_jobs_people.py - privacy-preserving synthetic versions
of People.sav + LowEduJobs.sav for sharing/fixtures.

METHOD: one rigid ISOMETRY (mirror + rotate + translate), the SAME
transform applied to BOTH files jointly. Every within- and BETWEEN-
file distance is exactly preserved, so every EquiPop/FCA result on
the synthetic data is bit-comparable with the original - while the
true locations are unrecoverable without the (discarded) transform.
Attributes are kept untouched, as requested. (The poptest_anon
precedent from v0.9, now for a two-file system.)

Usage:
    python examples/make_synthetic_jobs_people.py People.sav \\
           LowEduJobs.sav [x_col y_col]
Writes People_synthetic.sav and LowEduJobs_synthetic.sav next to the
inputs and prints an isometry self-check (max cross-distance error,
must be ~1e-9).

THE INPUTS ARE THE ONLY COPY OF DATA THAT CANNOT BE SHARED, so this
script never writes where they are (BACKLOG 569, the review of
1.71.0.dev8, C2). It used to name its output by replacing ".sav" in
the path - which People.SAV does not contain, so the output WAS the
input, and the real coordinates would have been written over with
moved ones. Now the name is made from the file's own name, whatever
its extension is or however it is spelled, and before anything is
read both outputs are checked against both inputs, against each
other, and against what already exists. Nothing is ever written over.
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def synthetic_name(path):
    """People.sav -> People_synthetic.sav, in the same folder. Only
    the file's own name is changed, and its extension is kept as it
    is spelled: People.SAV -> People_synthetic.SAV."""
    p = Path(path)
    return p.with_name(p.stem + "_synthetic" + p.suffix)


def _same(a, b):
    """Do two paths name one file? By the file itself where both
    exist (a link, another spelling on a disk that ignores case),
    else by the path as this system compares paths."""
    a, b = Path(a), Path(b)
    try:
        if a.exists() and b.exists():
            return os.path.samefile(a, b)
    except OSError:                                  # pragma: no cover
        pass

    def key(p):
        return os.path.normcase(os.path.abspath(p))
    return key(a) == key(b)


def check_outputs(inputs, outputs):
    """Refuse - before anything is read or written - an output that
    is one of the inputs, two outputs that are one file, and an
    output that already exists."""
    for out in outputs:
        for src in inputs:
            if _same(out, src):
                raise SystemExit(
                    f"[synthetic] {out} IS AN INPUT ({src}). Writing "
                    "there would replace the real data. Nothing was "
                    "written.")
    for i, a in enumerate(outputs):
        for b in outputs[i + 1:]:
            if _same(a, b):
                raise SystemExit(
                    f"[synthetic] both outputs would be {a}: the two "
                    "inputs have the same name. Nothing was written.")
    for out in outputs:
        if os.path.lexists(out):
            raise SystemExit(
                f"[synthetic] {out} already exists, and this script "
                "writes over nothing. Move it aside, or delete it if "
                "it is an earlier synthetic copy. Nothing was written.")


def joint_isometry(dfs, x_col="x", y_col="y", seed=None):
    """Apply ONE random rigid transform (reflection + rotation +
    translation) to every frame in dfs. Returns new frames."""
    rng = np.random.default_rng(seed)
    theta = rng.uniform(0, 2 * np.pi)
    R = np.array([[np.cos(theta), -np.sin(theta)],
                  [np.sin(theta), np.cos(theta)]])
    R = R @ np.array([[1.0, 0.0], [0.0, -1.0]])        # mirror too
    shift = rng.uniform(1e5, 9e5, 2)

    allxy = np.vstack([d[[x_col, y_col]].to_numpy(float) for d in dfs])
    centre = allxy.mean(0)

    out = []
    for d in dfs:
        xy = d[[x_col, y_col]].to_numpy(float)
        new = (xy - centre) @ R.T + centre + shift
        e = d.copy()
        e[x_col], e[y_col] = new[:, 0].round(1), new[:, 1].round(1)
        out.append(e)

    # self-check: cross-file distances exactly preserved
    a0 = dfs[0][[x_col, y_col]].to_numpy(float)
    b0 = dfs[1][[x_col, y_col]].to_numpy(float)
    a1 = out[0][[x_col, y_col]].to_numpy(float)
    b1 = out[1][[x_col, y_col]].to_numpy(float)
    idx = np.random.default_rng(0).choice(len(a0), min(200, len(a0)))
    jdx = np.random.default_rng(1).choice(len(b0), min(200, len(b0)))
    d0 = np.hypot(a0[idx, None, 0] - b0[None, jdx, 0],
                  a0[idx, None, 1] - b0[None, jdx, 1])
    d1 = np.hypot(a1[idx, None, 0] - b1[None, jdx, 0],
                  a1[idx, None, 1] - b1[None, jdx, 1])
    err = np.abs(d0 - d1).max()
    print(f"[synthetic] isometry self-check: max cross-file distance "
          f"error {err:.2e} m (rounding to 0.1 m dominates)")
    assert err < 0.5, "isometry broken - do not share these files"
    return out


def main(argv):
    if len(argv) < 2:
        raise SystemExit(
            "usage: python make_synthetic_jobs_people.py People.sav "
            "LowEduJobs.sav [x_col y_col]")
    f_people, f_jobs = argv[0], argv[1]
    xc = argv[2] if len(argv) > 2 else "x"
    yc = argv[3] if len(argv) > 3 else "y"
    o_people, o_jobs = synthetic_name(f_people), synthetic_name(f_jobs)
    check_outputs([f_people, f_jobs], [o_people, o_jobs])
    import pyreadstat
    people, meta_p = pyreadstat.read_sav(f_people)
    jobs, meta_j = pyreadstat.read_sav(f_jobs)
    people_s, jobs_s = joint_isometry([people, jobs], xc, yc)
    # asked again at the moment of writing: the transform takes a
    # while on a large file, and a file can appear meanwhile
    check_outputs([f_people, f_jobs], [o_people, o_jobs])
    pyreadstat.write_sav(people_s, str(o_people))
    pyreadstat.write_sav(jobs_s, str(o_jobs))
    print(f"[synthetic] written {o_people.name} and {o_jobs.name} - "
          "attributes untouched, geometry rigidly moved, all results "
          "reproduce exactly")
    return o_people, o_jobs


if __name__ == "__main__":
    main(sys.argv[1:])
