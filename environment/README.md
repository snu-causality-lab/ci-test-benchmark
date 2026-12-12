# Recorded environments

The [reproduction guide](../docs/reproduction.md) explains which environment to install. The [core requirements](../requirements-core.txt) suffice for the quickstart.

- [Release installer](install-release.sh), [Conda lock](conda-linux-64.lock), and [Python pins](requirements-release.txt) specify the full Linux x86-64 environment.
- [micd installer](install-micd.sh) and [micd lock](micd-linux-64.lock) provide the R dependency overlay for the mixed conditional Gaussian test.
- [R extension archive list](r-extension-archives.txt) records version and checksum pins used by the [extension build](../extension/build.sh).

[Project overview](../README.md)
