"""Author SDCIT at the implementation revision cited by the 2026 correction.

The UAI 2017 figures used a historical implementation. This revision's
tie-aware Monte Carlo convention and native matching updates can change
outputs. The 2026 correction retains the historical figures.

In a separate environment, clone the author repository, check out the fixed
revision in detached mode, run its setup.sh to obtain Blossom V 2.05, then
install the checkout with ``python -m pip install -e .``. SDCIT uses the
research-use Blossom V license and needs no optional GP dependencies here.
"""

import json
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from threading import Lock
from urllib.parse import unquote, urlsplit

import numpy as np


AUTHOR_COMMIT = "a4c990d2976653a3815ee6da3e5e2f3c2931ab0c"
_PACKAGE_VERSION = "2.0.0"
_NULL_SAMPLES = 1000
SDCIT_BACKEND = (
    f"author SDCIT=={_PACKAGE_VERSION} at {AUTHOR_COMMIT} with Blossom V 2.05"
)
SDCIT_SETTINGS = (
    "native c_SDCIT, author RBF median heuristic on X, Y and Z, "
    "conditioning distance induced by the Z kernel, permutation-error adjustment, "
    f"seeded shuffle, {_NULL_SAMPLES} half-sample null draws, one thread, "
    "tie-inclusive finite Monte Carlo p-value. Requires nonempty Z and n >= 8 divisible by 4."
)

_LEGACY_RNG_LOCK = Lock()


def _author_checkout():
    install_error = (
        f"install {SDCIT_BACKEND} from its detached checkout using pip install -e ."
    )
    try:
        package = distribution("SDCIT")
    except PackageNotFoundError as exc:
        raise ImportError(install_error) from exc
    if package.version != _PACKAGE_VERSION:
        raise ImportError(f"{install_error}, found SDCIT=={package.version}")

    origin = json.loads(package.read_text("direct_url.json") or "{}")
    url = urlsplit(origin.get("url", ""))
    if url.scheme != "file" or not origin.get("dir_info", {}).get("editable"):
        raise ImportError(install_error)
    source = Path(unquote(url.path)).resolve()
    try:
        head = (source / ".git" / "HEAD").read_text().strip()
    except OSError as exc:
        raise ImportError(install_error) from exc
    if head != AUTHOR_COMMIT:
        raise ImportError(install_error)
    return source


def run_sdcit(x, y, z, rng, _truth=None) -> float:
    """Run the pinned native SDCIT with the benchmark's RNG."""
    if len(x) < 8 or len(x) % 4 != 0:
        raise ValueError("author SDCIT requires n >= 8 divisible by 4")
    if z.shape[1] == 0:
        raise ValueError("this SDCIT arm requires nonempty Z")

    source = _author_checkout()
    from sdcit import sdcit_mod
    from sdcit.utils import rbf_kernel_median

    if not Path(sdcit_mod.__file__).resolve().is_relative_to(source):
        raise ImportError(
            "the imported SDCIT module is outside the registered checkout"
        )

    kernels = rbf_kernel_median(x[:, None], y[:, None], z)
    seed = int(rng.integers(0, 2**32, dtype=np.uint32))
    with _LEGACY_RNG_LOCK:
        state = np.random.get_state()
        try:
            _, pvalue = sdcit_mod.c_SDCIT(
                *kernels,
                size_of_null_sample=_NULL_SAMPLES,
                seed=seed,
                n_jobs=1,
                adjust=True,
                to_shuffle=True,
            )
        finally:
            np.random.set_state(state)
    result = float(pvalue)
    if not 0.0 <= result <= 1.0:
        raise RuntimeError(f"author SDCIT returned an invalid p-value: {result}")
    return result
