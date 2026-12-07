# ReconfAIGERation same-machine replay

The paper's archived 28 paired runs are under ablation/. Both executables ran in the
challenge's Linux container with one CPU, 4 GiB, and a four-second external cutoff.
The script selects two distinct qualifying graphs per family from the frozen manifest.

1. Download the challenge container and the portable Linux Python archive. Save them
   as Froleyks-2022.tar.gz and portable-python.tar.gz in the same directory.
2. Verify SHA-256 and import the competition container. The Python archive should
   contain python/bin/python3. The machine needs Docker with Linux containers.
3. From the project root, download the CoRe data, then run the script below.

| Third-party input | SHA-256 |
| --- | --- |
| Froleyks-2022.tar.gz | 322c2234408daba2b596f797287c87658c2d40c62dbc5ef11ec7c41fc2b2ae6d |
| portable-python.tar.gz | c2ff2e97422f5d3896a16e0317fd212ba977bbf2688d93a6f7a03d817506bd30 |

[Official competition container](https://github.com/core-challenge/2022solver-showcase/blob/main/Froleyks/README.md) · [Portable Linux Python](https://github.com/astral-sh/python-build-standalone/releases/download/20261110/cpython-3.14.10%2B20261110-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz)

The following commands are for Windows PowerShell. Set $assets to your downloads directory
and run from the standalone artifact or public repository root.

~~~powershell
$project = (Get-Location).Path
$assets = 'C:/your/downloads'
$inputPath = Join-Path $project 'benchmark/instances'
$wheelPath = Join-Path $project 'checked/wheels-linux'
$results = Join-Path $project 'checked'
New-Item -ItemType Directory -Path $wheelPath -Force | Out-Null
docker import (Join-Path $assets 'Froleyks-2022.tar.gz') core-reconfaigeration:showcase2022
python -m pip download --only-binary=:all: --platform manylinux_2_28_x86_64 --platform manylinux_2_27_x86_64 --platform manylinux2014_x86_64 --python-version 3.14 --implementation cp --abi cp314 -r requirements.txt -d $wheelPath

$inside = @'
mkdir -p /tmp/py /tmp/blocklift
tar -xzf /artifacts/portable-python.tar.gz -C /tmp/py
cp -r /src/blocklift /src/benchmark /tmp/blocklift/
cp -r /data /tmp/instances
/tmp/py/python/bin/python3 -m pip install --no-index --find-links=/wheels -r /src/requirements.txt
/tmp/py/python/bin/python3 -B /src/reproduction/container_same_machine.py --solver /tmp/blocklift --inputs /tmp/instances --baseline /2022solver/reconfaigeration --output /out/fresh-same-machine.jsonl
'@
$inside = $inside.Replace([string][char]13,'')
$mounts = @(
  '--mount', "type=bind,source=$assets,target=/artifacts,readonly",
  '--mount', "type=bind,source=$project,target=/src,readonly",
  '--mount', "type=bind,source=$inputPath,target=/data,readonly",
  '--mount', "type=bind,source=$wheelPath,target=/wheels,readonly",
  '--mount', "type=bind,source=$results,target=/out"
)
docker run --rm --network none --cpus 1 --memory 4g @mounts core-reconfaigeration:showcase2022 /bin/sh -ceu $inside
~~~

The rerun writes checked/fresh-same-machine.jsonl. Time-limited coverage and wall times
may vary. Use the archived JSONL for the exact figures in the manuscript.

