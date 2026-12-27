import csv
import json
from hashlib import sha256

import numpy as np
import pytest

from extension import challenge
from extension.check_challenge import (
    MANIFEST, ROOT, RUNNER, SOURCE, assert_nested, check_shards, digest,
    empirical_covariates, estimate, input_type, matrix_digest, reconstruct,
)


def test_independent_equations_and_types_match_tiny_draws():
    population = empirical_covariates(ROOT / SOURCE)
    original = challenge.penguins()
    np.testing.assert_array_equal(population, original)
    assert_nested(
        reconstruct(("linear", 16, 2), "localized", 0, 81, population)[0],
        reconstruct(("linear", 16, 7), "localized", 0, 81, population)[0],
        "paired fixture",
    )
    for family, _, dz in {tuple(case) for case in challenge.PLAN["cases"]}:
        for split in ("null", "local_1.5", "localized"):
            case = family, 16, dz
            x, y, z, types = challenge.draw(case, split, 2, original, seed=81)
            data, reconstructed_types = reconstruct(case, split, 2, 81, population)
            assert reconstructed_types == types
            assert matrix_digest(data) == challenge.data_digest(x, y, z)


def test_complete_inclusive_ranks_handle_reference_ties_and_missing_answers():
    ref = [.01] + [1.] * 18
    evaluation = [0., .01, .8, None]
    rates = estimate(ref, evaluation, .05)
    assert rates["scheduled"] == 4 and rates["completed"] == 3 and rates["valid_reference"] == 19
    assert rates["native_rate"] == 2 / 3 and rates["rank_rate"] == 1 / 3
    assert (rates["rank_worst_low"], rates["rank_worst_high"]) == (.25, .5)
    assert estimate([None, *ref[1:]], evaluation, .05)["rank_rate"] is None


def test_checker_rejects_a_duplicate_even_if_the_raw_file_checksum_matches(tmp_path):
    p = dict(challenge.PLAN, cases=[["binary", 16, 2]], reference=1, evaluation=1, block=1)
    for name in (MANIFEST, RUNNER, SOURCE):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    plan = tmp_path / MANIFEST
    plan.write_text(json.dumps(p))
    raw = tmp_path / "raw"
    raw.mkdir()
    filename = raw / "0000.csv"
    family, n, dz = p["cases"][0]
    panel = input_type(family)
    checksum = matrix_digest(reconstruct((family, n, dz), "reference", 0, p["seed"], None)[0])
    with filename.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(challenge.FIELDS)
        repeated = (0, family, n, dz, panel, "reference", 0, p["panels"][panel][0],
                    checksum, "ok", .02, .004, .003, 20, 0)
        writer.writerows([repeated, repeated])
    known_source = sha256("".join(digest(tmp_path / p) for p in (MANIFEST, SOURCE, RUNNER)).encode()).hexdigest()
    filename.with_suffix(".json").write_text(json.dumps(
        dict(sha256=digest(filename), source=known_source, python="test", numpy="test")))
    with pytest.raises(ValueError, match="duplicate or misplaced trial"):
        check_shards(raw, tmp_path, p)
