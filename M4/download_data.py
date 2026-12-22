"""Download the MovingAI MAPF benchmark files used by the experiments, and
check that the files on disk are exactly the ones the results were made with.

    python -m M4.download_data            download into M4/data, then check
    python -m M4.download_data --check    only check the files on disk (no network)

The files are also committed to the repo, so downloading is only needed to
refresh them. Source and licence: see M4/data/SOURCE.md.
"""

import argparse
import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

BASE_URL = "https://movingai.com/benchmarks/mapf/"
MAPS = ("empty-32-32", "random-32-32-20", "warehouse-10-20-10-2-1")
SCEN_SETS = ("random", "even")
SCEN_IDS = range(1, 26)  # every map has scenario files 1..25 in each set

DATA_DIR = Path(__file__).resolve().parent / "data"
SUMS_FILE = "SHA256SUMS"


def scen_names(map_name, scen_set):
    return [f"{map_name}-{scen_set}-{i}.scen" for i in SCEN_IDS]


def expected_files():
    """Every data file, as a path relative to the data folder."""
    files = [f"maps/{m}.map" for m in MAPS]
    for scen_set in SCEN_SETS:
        files += [f"scen-{scen_set}/{name}" for m in MAPS for name in scen_names(m, scen_set)]
    return files


def unpack(zip_bytes, dest_dir, names):
    """Write the files called `names` from the archive into dest_dir.

    Folders inside the archive are ignored and nothing else is written, so an
    archive cannot place a file outside dest_dir.
    """
    wanted = set(names)
    found = {}
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        for member in archive.namelist():
            name = PurePosixPath(member).name
            if name in wanted and name not in found:
                found[name] = archive.read(member)
    missing = sorted(wanted - set(found))
    if missing:
        raise ValueError(f"not in the archive: {', '.join(missing)}")
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    for name, content in found.items():
        (dest_dir / name).write_bytes(content)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def data_files(data_dir):
    """The map and scenario files on disk, as relative paths."""
    data_dir = Path(data_dir)
    found = list(data_dir.glob("maps/*.map")) + list(data_dir.glob("scen-*/*.scen"))
    return sorted(p.relative_to(data_dir).as_posix() for p in found)


def read_sums(data_dir):
    sums = {}
    for line in (Path(data_dir) / SUMS_FILE).read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        sums[name] = digest
    return sums


def write_sums(data_dir):
    lines = [f"{sha256(Path(data_dir) / name)}  {name}\n" for name in data_files(data_dir)]
    (Path(data_dir) / SUMS_FILE).write_text("".join(lines))


def verify(data_dir=DATA_DIR):
    """Compare the files on disk with SHA256SUMS. Returns the problems found;
    an empty list means the data is exactly as recorded."""
    data_dir = Path(data_dir)
    if not (data_dir / SUMS_FILE).exists():
        return [f"missing: {SUMS_FILE}"]
    sums = read_sums(data_dir)
    problems = []
    for name, digest in sorted(sums.items()):
        path = data_dir / name
        if not path.exists():
            problems.append(f"missing: {name}")
        elif sha256(path) != digest:
            problems.append(f"changed: {name}")
    problems += [f"not listed: {name}" for name in data_files(data_dir) if name not in sums]
    return problems


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "mapf-benchmark-downloader"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def download(data_dir=DATA_DIR):
    """Fetch the three maps and their 25 + 25 scenario files from MovingAI."""
    data_dir = Path(data_dir)
    for map_name in MAPS:
        print(f"downloading {map_name}")
        unpack(fetch(f"{BASE_URL}{map_name}.map.zip"), data_dir / "maps", [f"{map_name}.map"])
        for scen_set in SCEN_SETS:
            archive = fetch(f"{BASE_URL}{map_name}.map-scen-{scen_set}.zip")
            unpack(archive, data_dir / f"scen-{scen_set}", scen_names(map_name, scen_set))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="only check the files on disk against SHA256SUMS; no download")
    parser.add_argument("--update-sums", action="store_true",
                        help="rewrite SHA256SUMS from the files on disk (only when the data is "
                             "changed on purpose)")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    if not args.check:
        download(args.data_dir)
    if args.update_sums:
        write_sums(args.data_dir)
    problems = verify(args.data_dir)
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} problem(s) in {args.data_dir}")
        return 1
    print(f"data OK: {len(read_sums(args.data_dir))} files in {args.data_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
