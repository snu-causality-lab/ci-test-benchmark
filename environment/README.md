# Recorded environments

The [reproduction guide](../docs/reproduction.md) explains which environment to install. The [core requirements](../requirements-core.txt) suffice for the quickstart.

- [Release installer](install-release.sh), [Conda lock](conda-linux-64.lock), and [Python pins](requirements-release.txt) specify the full Linux x86-64 environment.
- [micd installer](install-micd.sh) and [micd lock](micd-linux-64.lock) provide the R dependency overlay for the mixed conditional Gaussian test.
- [R extension archive list](r-extension-archives.txt) records version and checksum pins used by the [extension build](../extension/build.sh).
- [GFCM and FFCI installer](install-gfcm-ffci.sh) adds the pinned author GFCM source, Tetrad JAR, Java and JPype to the release Python environment.
- [Typed test source installer](install-mixed-source.sh) fetches the checked MXM and MRCIT sources. The [typed comparison setup](../docs/reproduction.md#run-the-typed-mixed-data-comparison) specifies the R and Python dependencies.
- [Replay generator installer](install-replay-generators.sh) adds the pinned GFCM and Popescu simulators and their Python dependencies to the typed comparison setup.

[Project overview](../README.md)
