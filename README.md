# RhythmIQ

Live at [https://rhythmiq.255labs.xyz/](https://rhythmiq.255labs.xyz/)

## Introduction

RhythmIQ is an automated AI music generator that allows users to stream unlimited music.

app/ contains the webapp

agent/ containes the fetch agents

## Agent installation

cosmpy 0.12.2 pins PyNaCl 1.6.0. Its bundled libsodium predates the
[CVE-2025-69277 fix in PyNaCl 1.6.2](https://github.com/advisories/GHSA-mrfv-m5wm-5w6w).
The builder verifies both PyPI archives, replaces only the vendored libsodium
source and labels the backport with a local version. The exact requirement
prevents an unpatched wheel from being installed if the build step is missed.

Use a clean Python 3.12 environment on Linux with a C compiler, make and
libffi development headers. From the repository root run the following.

```sh
python -m pip install -r agent/build-requirements.txt
wheel_dir=$(mktemp -d)
python agent/build_pynacl.py "$wheel_dir"
python -m pip install --find-links="$wheel_dir" -r agent/requirements.txt
python -m pip check
python tests/test_agent_dependencies.py
```

The Docker build and compatibility workflow do this automatically. Rebuild on
a compatible platform for a new Python ABI or architecture. Once cosmpy
accepts a patched upstream PyNaCl, remove the local build and pin the upstream
release in the agent requirements.
