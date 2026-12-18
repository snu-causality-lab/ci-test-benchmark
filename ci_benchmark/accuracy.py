"""Run paired accuracy sweeps with one reusable process per method and case.

Use the cold runner for single-call cost measurements. Accuracy rows omit
RSS, and the first call and any restarts include process startup in isolation
time. Each call regenerates its dataset from the same seed as the cold runner.
"""

import argparse
import multiprocessing
import time
from pathlib import Path

import numpy as np

from . import runner


class _Reply:
    """Use the cold runner's method-call handling on a connection that stays open."""

    def __init__(self, connection, digest):
        self.connection = connection
        self.digest = digest

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def send(self, result):
        result["peak_rss_mib"] = None
        result["data_sha256"] = self.digest
        self.connection.send(result)


def _worker(connection, method, swap_xy):
    sampler_key = "sample_y_given_z" if swap_xy else "sample_x_given_z"
    with connection:
        while True:
            try:
                spec, data_seed, method_seed, is_null = connection.recv()
            except EOFError:
                return
            try:
                x, y, z, truth = runner.draw(spec, data_seed, swap_xy, is_null)
                sampler = (
                    {"sample_x_given_z": truth[sampler_key]}
                    if runner.METHODS[method].oracle
                    else None
                )
                binary = runner.binary_columns(spec, swap_xy) if runner.METHODS[method].typed else None
                reply = _Reply(connection, runner.data_digest(x, y, z))
            except Exception as error:
                connection.send({"dgp_error": f"{type(error).__name__}: {error}"})
                return
            runner._worker(reply, method, x, y, z, method_seed, sampler, binary=binary)


class _ReusableWorker:
    def __init__(self, method, swap_xy):
        self.method = method
        self.swap_xy = swap_xy
        self.process = None
        self.connection = None

    def _start(self):
        # Spawn keeps sibling connections out of the new process.
        context = multiprocessing.get_context("spawn")
        parent, child = context.Pipe()
        process = context.Process(
            target=_worker, args=(child, self.method, self.swap_xy)
        )
        try:
            process.start()
        except BaseException:
            parent.close()
            raise
        finally:
            child.close()
        self.process, self.connection = process, parent

    def close(self, *, kill=False):
        if self.process is None:
            return None
        process, connection = self.process, self.connection
        self.process, self.connection = None, None
        connection.close()
        if kill and process.is_alive():
            process.kill()
        process.join(timeout=0.5)
        if process.is_alive():
            process.kill()
            process.join()
        exitcode = process.exitcode
        process.close()
        return exitcode

    def call(self, spec, data_seed, method_seed, is_null, timeout_s):
        start = time.perf_counter()
        if self.process is None:
            self._start()
        try:
            self.connection.send((spec, data_seed, method_seed, is_null))
            remaining = timeout_s - (time.perf_counter() - start)
            if remaining > 0 and self.connection.poll(remaining):
                result = self.connection.recv()
            else:
                self.close(kill=True)
                result = {"status": "timeout", "detail": f"deadline {timeout_s:g} s"}
        except (EOFError, OSError):
            exitcode = self.close()
            result = {"status": "worker_exit", "detail": f"exit code {exitcode}"}
        if "dgp_error" in result:
            raise ValueError(
                f"failed to draw accuracy data for {spec!r}: {result['dgp_error']}"
            )
        if result["status"] == "memory_error":
            self.close(kill=True)
        return dict(result, isolation_wall_s=time.perf_counter() - start)


def case_rows(suite, case):
    spec = runner.dgp_spec(case)
    methods = runner.eligible_methods(suite, case)
    swap_xy = case.get("swap_xy", False)
    recovery = suite.get("recovery", {})
    replay_variant = tuple(recovery.get("variant", ()))
    offset = recovery.get("replicate_offset", 0)
    variants = tuple(runner.variants(case))
    if (
        type(offset) is not int
        or offset < 0
        or (offset and replay_variant not in variants)
    ):
        raise ValueError("invalid replicate offset or recovery variant")
    workers = {method: _ReusableWorker(method, swap_xy) for method in methods}
    try:
        for split, alternative, strength in variants:
            is_null = split != "alternative"
            dgp = dict(spec, alternative=alternative, strength=strength)
            stream_offset = (
                offset if (split, alternative, strength) == replay_variant else 0
            )
            for repeat in range(suite["replicates"][split]):
                keys = (
                    suite["seed"],
                    case["id"],
                    split,
                    alternative,
                    strength,
                    stream_offset + repeat,
                )
                data_seed = runner.seed_for("data", *keys)
                order = np.random.default_rng(
                    runner.seed_for("order", *keys)
                ).permutation(methods)
                results = []
                digests = set()
                for method in order.tolist():
                    method_seed = runner.method_seed_for(method, *keys)
                    result = workers[method].call(
                        dgp, data_seed, method_seed, is_null, suite["timeout_s"]
                    )
                    digest = result.pop("data_sha256", None)
                    if digest is not None:
                        digests.add(digest)
                    results.append((method, result))
                if len(digests) > 1:
                    raise ValueError(
                        f"paired workers generated different data: {keys!r}"
                    )
                if digests:
                    digest = digests.pop()
                else:
                    # An attempt that times out or exits still belongs to its paired dataset.
                    x, y, z, _ = runner.draw(dgp, data_seed, swap_xy, is_null)
                    digest = runner.data_digest(x, y, z)
                for method, result in results:
                    yield {
                        "case": case["id"],
                        "split": split,
                        "alternative": alternative,
                        "strength": strength,
                        "replicate": repeat,
                        "method": method,
                        "data_sha256": digest,
                        **result,
                    }
    finally:
        for worker in workers.values():
            worker.close()


def run_shard(suite_file, output_dir, shard_index, shard_count):
    runner.run_shard(
        suite_file,
        output_dir,
        shard_index,
        shard_count,
        case_iterator=case_rows,
        execution_mode="reusable_worker",
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("suite", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--shard-index", type=int, default=0)
    cli.add_argument("--shard-count", type=int, default=1)
    args = cli.parse_args()
    run_shard(args.suite, args.output, args.shard_index, args.shard_count)


if __name__ == "__main__":
    main()
