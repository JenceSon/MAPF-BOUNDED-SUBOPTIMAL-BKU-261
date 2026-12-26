import hashlib
import io
import zipfile

import pytest

from M4 import download_data
from M4.download_data import DATA_DIR, unpack, verify


def make_zip(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in members.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def write_sums(data_dir, files):
    lines = [f"{hashlib.sha256(content).hexdigest()}  {name}\n" for name, content in files.items()]
    (data_dir / "SHA256SUMS").write_text("".join(lines))


def make_data_dir(tmp_path, files):
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return tmp_path


FILES = {"maps/tiny.map": b"type octile\n", "scen-random/tiny-random-1.scen": b"version 1\n"}


def test_unpack_writes_the_wanted_files_without_the_archive_folders(tmp_path):
    archive = make_zip({"scen-random/a-random-1.scen": b"one\r\n", "scen-random/a-random-2.scen": b"two"})

    unpack(archive, tmp_path, ["a-random-1.scen", "a-random-2.scen"])

    assert (tmp_path / "a-random-1.scen").read_bytes() == b"one\r\n"  # bytes kept exactly
    assert (tmp_path / "a-random-2.scen").read_bytes() == b"two"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a-random-1.scen", "a-random-2.scen"]


def test_unpack_writes_nothing_but_the_wanted_files(tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    archive = make_zip({"../evil.scen": b"x", "scen-random/extra.scen": b"y", "wanted.scen": b"z"})

    unpack(archive, dest, ["wanted.scen"])

    assert [p.name for p in dest.iterdir()] == ["wanted.scen"]
    assert [p.name for p in tmp_path.iterdir()] == ["dest"]  # nothing escaped the folder


def test_unpack_fails_when_a_wanted_file_is_not_in_the_archive(tmp_path):
    archive = make_zip({"a-random-1.scen": b"one"})

    with pytest.raises(ValueError, match="a-random-2.scen"):
        unpack(archive, tmp_path, ["a-random-1.scen", "a-random-2.scen"])


def test_verify_finds_no_problem_when_files_match_their_checksums(tmp_path):
    data_dir = make_data_dir(tmp_path, FILES)
    write_sums(data_dir, FILES)

    assert verify(data_dir) == []


def test_verify_reports_a_changed_file(tmp_path):
    data_dir = make_data_dir(tmp_path, FILES)
    write_sums(data_dir, FILES)
    (data_dir / "maps/tiny.map").write_bytes(b"type octile\r\n")

    assert verify(data_dir) == ["changed: maps/tiny.map"]


def test_verify_reports_a_missing_file(tmp_path):
    data_dir = make_data_dir(tmp_path, FILES)
    write_sums(data_dir, FILES)
    (data_dir / "scen-random/tiny-random-1.scen").unlink()

    assert verify(data_dir) == ["missing: scen-random/tiny-random-1.scen"]


def test_verify_reports_a_data_file_that_has_no_checksum(tmp_path):
    data_dir = make_data_dir(tmp_path, {**FILES, "scen-even/tiny-even-1.scen": b"version 1\n"})
    write_sums(data_dir, FILES)

    assert verify(data_dir) == ["not listed: scen-even/tiny-even-1.scen"]


def test_verify_reports_a_missing_checksum_file(tmp_path):
    data_dir = make_data_dir(tmp_path, FILES)

    assert verify(data_dir) == ["missing: SHA256SUMS"]


def test_the_committed_data_is_complete_and_unchanged():
    assert verify(DATA_DIR) == []
    listed = (DATA_DIR / "SHA256SUMS").read_text().split()[1::2]
    # 3 maps, and for each map 25 "random" and 25 "even" scenario files.
    assert len(listed) == 3 + 3 * 25 + 3 * 25
    assert sorted(listed) == sorted(download_data.expected_files())
    assert "maps/warehouse-10-20-10-2-1.map" in listed
    assert "scen-random/random-32-32-20-random-25.scen" in listed
    assert "scen-even/empty-32-32-even-1.scen" in listed
