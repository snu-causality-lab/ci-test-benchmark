"""Compare the adapter with direct R calls on the first sample of each split."""
import argparse
import json
from pathlib import Path

import numpy as np

from extension import weighted_parent as study
from extension.summarize_networks import require


def check(raw=None):
    from rpy2.robjects import FloatVector, r

    for i, (mode, split, start) in enumerate(study.schedule()):
        if start:
            continue
        data = study.draw(mode, split, 0)
        rng = np.random.default_rng(study.seed(split, 0))
        seed = int(rng.integers(0, 2**31 - 1))
        actual = study.trial(mode, split, 0)["p"]
        r["set.seed"](seed, kind="Mersenne-Twister", normal_kind="Inversion", sample_kind="Rejection")
        args = [r.matrix(FloatVector(col.T.flatten()), nrow=len(col)) for col in data]
        expected = r('function(x,y,z) weightedGCM::wgcm.fix(x,y,z,regr.meth="gam",'
                     'weight.num=7,weight.meth="sign",nsim=499)')(*args)
        require(actual == float(expected[0]), "direct R disagreement")
        if raw is not None:
            record = json.loads((raw/f"{i:04d}.json").read_bytes())
            require(actual == record["calls"][0]["p"], "archived p-value disagreement")
        print(mode, split, seed, actual)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", nargs="?", type=Path)
    check(**vars(parser.parse_args()))
