"""Run fixed CI queries and PC-Stable on the same fitted-network draws."""

import argparse
import csv
from hashlib import file_digest, sha256
import json
import multiprocessing
import os
from pathlib import Path
import platform
from time import perf_counter, process_time

import numpy as np

from ci_benchmark.graph import pc_stable
from ci_benchmark.methods import METHODS, run
from ci_benchmark.runner import data_digest, peak_rss_mib


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def source_id():
    files = sorted((ROOT / "ci_benchmark").glob("*.py"))
    files += [Path(__file__).resolve(), ROOT / "extension/one_cpu.py",
              ROOT / "extension/network_export.R"]
    return sha256("".join(f"{f.relative_to(ROOT)}\t{digest(f)}\n" for f in files).encode()).hexdigest()


def cpu_model():
    proc = Path("/proc/cpuinfo")
    if proc.exists():
        with proc.open() as source:
            for entry in source:
                key, _, value = entry.partition(":")
                if key.strip() == "model name":
                    return value.strip()
    return platform.processor()


def schedule(plan):
    return [(case, n, method, start)
            for case in plan["cases"] for n in plan["n"]
            for method in plan["panels"][case["panel"]]
            for start in range(0, plan["replicates"], plan["block"])]


def read_schema(path, truth):
    with path.open(newline="") as source:
        fields = list(csv.DictReader(source, delimiter="\t"))
    if [f["name"] for f in fields] != truth["names"] or [f["type"] for f in fields] != truth["types"]:
        raise ValueError("sample column names or types differ from the fitted model")
    counts = tuple(int(f["levels"]) for f in fields)
    if any((k == "continuous" and c != 0) or (k == "nominal" and c < 2)
           or k not in {"continuous", "nominal"} for k, c in zip(truth["types"], counts, strict=True)):
        raise ValueError("invalid declared column levels")
    return counts


def query_keys(truth, max_order):
    keys = []
    width = len(truth["names"])
    for query in truth["bank"]:
        i, j, z = query["i"], query["j"], tuple(query["z"])
        if not 0 <= i < j < width or len(z) > max_order or len(z) != len(set(z)):
            raise ValueError(f"invalid fixed query {i}, {j}, {z}")
        if any(not 0 <= k < width or k in (i, j) for k in z) or type(query["is_null"]) is not bool:
            raise ValueError(f"invalid fixed query {query}")
        keys.append((i, j, *sorted(z)))
    if not keys or len(keys) != len(set(keys)):
        raise ValueError("empty or duplicate fixed queries")
    return keys


def read_draw(path, n, counts):
    data = np.fromfile(path, dtype="<f8").reshape(n, len(counts))
    if not np.isfinite(data).all():
        raise ValueError(f"nonfinite values in {path}")
    missing = np.zeros(len(counts), dtype=int)
    for k, count in enumerate(counts):
        if count == 0:
            continue
        values = np.unique(data[:, k])
        if np.any(values < 0) or np.any(values >= count) or np.any(values != np.floor(values)):
            raise ValueError(f"invalid category in column {k} of {path}")
        missing[k] = count - len(values)
    return data, np.ptp(data, axis=0) == 0, missing


class Draw:
    def __init__(self, data, constant, missing, types, seed):
        self.data, self.constant, self.missing = data, constant, missing
        self.types, self.seed = types, seed

    def flags(self, i, j, z):
        return dict(constant_endpoint=bool(self.constant[i] or self.constant[j]),
                    constant_z=int(sum(self.constant[k] for k in z)),
                    absent_levels=int(sum(self.missing[k] for k in (i, j, *z))))

    def evaluate(self, method, i, j, z):
        if self.constant[i] or self.constant[j]:
            return 1.0
        z = tuple(sorted(k for k in z if not self.constant[k]))
        args = dict(column_types=tuple(self.types[k] for k in (i, j, *z))) if METHODS[method].multitype else {}
        seed = np.random.default_rng([*self.seed, i, j, *z])
        return run(method, self.data[:, i], self.data[:, j], self.data[:, z], seed, **args)


class QueryBudget(Exception):
    pass


def error_text(error):
    return f"{type(error).__name__}: {error}"[:350]


def fixed(advance, method, draw, queries):
    for index, query in enumerate(queries):
        i, j, z = query["i"], query["j"], query["z"]
        advance("progress", index)
        try:
            result = dict(status="ok", p=draw.evaluate(method, i, j, z))
        except Exception as error:
            result = dict(status="error", p=None, error=error_text(error))
        advance("answer", (index, result))
    return {}


def live(advance, method, draw, nodes, alpha, order, budget):
    requests = 0
    endpoints_constant = 0
    conditions_constant = 0
    values = {}

    def progress():
        return dict(requests=requests, constant_endpoint_requests=endpoints_constant,
                    constant_z_requests=conditions_constant)

    def ask(i, j, z):
        nonlocal requests, endpoints_constant, conditions_constant
        if requests >= budget:
            raise QueryBudget(f"reached {budget} requests")
        requests += 1
        x, y = sorted((nodes[i], nodes[j]))
        given = tuple(sorted(nodes[k] for k in z))
        flags = draw.flags(x, y, given)
        endpoints_constant += flags["constant_endpoint"]
        conditions_constant += bool(flags["constant_z"])
        key = x, y, tuple(k for k in given if not draw.constant[k])
        advance("progress", progress())
        if key not in values:
            values[key] = draw.evaluate(method, *key)
        return values[key]

    try:
        result = pc_stable(len(nodes), ask, alpha, order)
        return dict(status="ok", edges=sorted(result.skeleton), **progress())
    except QueryBudget as error:
        return dict(status="query_budget", error=str(error), **progress())
    except Exception as error:
        return dict(status="error", error=error_text(error), **progress())


def work(connection, inherited_end, method, truth, plan, budget):
    """One isolated backend process handles several tracks in order."""
    inherited_end.close()

    def advance(event, value):
        connection.send((event, value))

    completed = 0
    while True:
        request = connection.recv()
        if request is None:
            break
        track, draw = request
        advance("start", bool(completed))
        started, cpu = perf_counter(), process_time()
        if track == "fixed":
            result = fixed(advance, method, draw, truth["bank"])
        else:
            result = live(advance, method, draw, truth["search_nodes"],
                          plan["alpha"], plan["max_order"], budget)
        result.update(wall_s=perf_counter() - started, cpu_s=process_time() - cpu,
                      peak_mib=peak_rss_mib())
        advance("done", result)
        completed += 1
    connection.close()


class Worker:
    def __init__(self, method, truth, plan, budget):
        self.arguments = method, truth, plan, budget
        self.track_seconds = plan["wall_seconds"]
        self.call_seconds = plan.get("call_seconds", 60)
        self.process = None

    def start(self):
        # Only the worker imports or starts native runtimes. No native runtime
        # state is inherited if a timeout requires a replacement process.
        context = multiprocessing.get_context("fork")
        self.connection, child = context.Pipe()
        self.process = context.Process(target=work, args=(child, self.connection, *self.arguments))
        self.process.start()
        child.close()

    def close(self, graceful=False):
        if self.process is None:
            return
        if graceful and self.process.is_alive():
            try:
                self.connection.send(None)
            except (BrokenPipeError, EOFError, OSError):
                pass
            self.process.join(timeout=0.25)
        self.connection.close()
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(timeout=0.25)
        if self.process.is_alive():
            self.process.kill()
        self.process.join()
        self.process.close()
        self.process = None

    def execute(self, track, draw, queries):
        if self.process is None:
            self.start()
        if track == "fixed":
            answers = [dict(i=q["i"], j=q["j"], z=q["z"], is_null=q["is_null"],
                            **draw.flags(q["i"], q["j"], q["z"])) for q in queries]
        progress = dict(requests=0, constant_endpoint_requests=0, constant_z_requests=0)
        warm = False
        started = perf_counter()
        track_limit = started + self.track_seconds
        call_limit = track_limit
        try:
            self.connection.send((track, draw))
            while self.connection.poll(max(0, min(track_limit, call_limit) - perf_counter())):
                event, value = self.connection.recv()
                if event == "start":
                    warm = value
                elif event == "progress":
                    call_limit = perf_counter() + self.call_seconds
                    if track == "live":
                        progress = value
                elif event == "answer":
                    index, result = value
                    answers[index].update(result)
                    call_limit = track_limit
                elif event == "done":
                    value.update(warm=warm)
                    if track == "fixed":
                        value["queries"] = answers
                    return value
                else:
                    raise RuntimeError(f"unexpected worker event {event!r}")
                if perf_counter() >= min(track_limit, call_limit):
                    break
            status = "wall_budget"
            which = "track" if track_limit <= call_limit else "CI call"
            error = f"{which} deadline reached"
        except (BrokenPipeError, EOFError, OSError) as exc:
            status, error = "worker_exit", error_text(exc)
        elapsed = perf_counter() - started
        self.close()
        outcome = dict(wall_s=elapsed, cpu_s=None, peak_mib=None, warm=warm)
        if track == "fixed":
            for answer in answers:
                if "status" not in answer:
                    answer.update(status=status, p=None, error=error)
            return dict(queries=answers, **outcome)
        return dict(status=status, error=error, **progress, **outcome)


def run_block(plan_path, truth_dir, data_dir, shard_dir, index):
    if hasattr(os, "sched_getaffinity") and len(os.sched_getaffinity(0)) != 1:
        raise RuntimeError("bind the complete process tree to one CPU")
    plan = json.loads(plan_path.read_text())
    case, n, method, start = schedule(plan)[index]
    source = case["id"]
    truth_file = truth_dir / f"{source}.json"
    truth = json.loads(truth_file.read_text())
    if truth["source"] != source:
        raise ValueError("wrong external-network truth file")
    schema_file = data_dir / source / "schema.tsv"
    counts = read_schema(schema_file, truth)
    query_keys(truth, plan["max_order"])
    nodes = truth["search_nodes"]
    if len(nodes) != len(set(nodes)) or len(nodes) < 2 or any(not 0 <= node < len(counts) for node in nodes):
        raise ValueError("invalid search column subset")
    worker = Worker(method, truth, plan, case.get("max_queries", plan["max_queries"]))
    shard_dir.mkdir(parents=True, exist_ok=True)
    target = shard_dir / f"{index:04d}.jsonl"
    partial = target.with_suffix(".partial")
    if target.exists():
        raise FileExistsError(target)
    header = dict(index=index, case=source, n=n, method=method, start=start,
                  plan_sha256=digest(plan_path), truth_sha256=digest(truth_file),
                  schema_sha256=digest(schema_file), source_sha256=source_id(),
                  host=platform.node(), machine=platform.machine(), cpu_model=cpu_model(),
                  python=platform.python_version(), numpy=np.__version__)
    try:
        with partial.open("x") as out:
            print(json.dumps(header), file=out, flush=True)
            for rep in range(start, min(start + plan["block"], plan["replicates"])):
                data, constant, missing = read_draw(data_dir / source / f"n{n}-r{rep:02d}.bin", n, counts)
                case_seed = int.from_bytes(sha256(source.encode()).digest()[:4], byteorder="little")
                draw = Draw(data, constant, missing, truth["types"], (plan["seed"], case_seed, n, rep))
                row = dict(case=source, n=n, method=method, rep=rep, data_sha256=data_digest(data),
                           constant_columns=int(sum(constant)), absent_levels=int(sum(missing)))
                for track in (("fixed", "live") if rep % 2 == 0 else ("live", "fixed")):
                    eligible = n in plan.get("search_n", plan["n"]) and rep < plan.get("search_replicates", plan["replicates"])
                    if track == "live" and not eligible:
                        row[track] = dict(status="not_scheduled", requests=0,
                                          constant_endpoint_requests=0, constant_z_requests=0,
                                          wall_s=None, cpu_s=None, peak_mib=None, warm=False)
                    else:
                        row[track] = worker.execute(track, draw, truth["bank"])
                print(json.dumps(row, allow_nan=False), file=out, flush=True)
                print(index, rep, row["live"]["status"], flush=True)
        partial.rename(target)
    finally:
        worker.close(graceful=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("plan", "truth_dir", "data_dir", "shard_dir"):
        parser.add_argument(argument, type=Path)
    parser.add_argument("index", type=int, nargs="?")
    args = parser.parse_args()
    count = len(schedule(json.loads(args.plan.read_text())))
    if args.index is None:
        print(count)
    elif 0 <= args.index < count:
        run_block(args.plan, args.truth_dir, args.data_dir, args.shard_dir, args.index)
    else:
        parser.error(f"index must be between 0 and {count - 1}")
