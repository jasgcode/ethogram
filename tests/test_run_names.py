import json

from harness.runs import HEADER_FILENAME, claim_dir, run_names

DAY = "2026-12-08"


def test_a_days_runs_are_counted_from_the_bare_date(tmp_path):
    names = [claim_dir(tmp_path, None, DAY).name for _ in range(3)]

    assert names == ["2026-12-08", "2026-12-08-2", "2026-12-08-3"]


def test_each_label_is_counted_on_its_own(tmp_path):
    claim_dir(tmp_path, None, DAY)

    assert claim_dir(tmp_path, "toy-lr", DAY).name == "toy-lr-2026-12-08"
    assert claim_dir(tmp_path, "toy-lr", DAY).name == "toy-lr-2026-12-08-2"
    assert claim_dir(tmp_path, "toy-pick", DAY).name == "toy-pick-2026-12-08"


def test_a_name_already_on_disk_is_skipped(tmp_path):
    (tmp_path / "2026-12-08").mkdir()

    assert claim_dir(tmp_path, None, DAY).name == "2026-12-08-2"


def test_runs_are_listed_newest_first_by_when_they_started_not_by_name(tmp_path):
    starts = {"2026-12-08-2": "12:00", "2026-12-08-10": "13:00", "toy-lr-2026-12-08": "11:00", "2026-12-09": "09:00"}
    for name, clock in starts.items():
        day = "2026-12-09" if name == "2026-12-09" else DAY
        (tmp_path / name).mkdir()
        (tmp_path / name / HEADER_FILENAME).write_text(json.dumps({"started": f"{day}T{clock}:00.000+00:00"}))

    (tmp_path / "half-written").mkdir()
    (tmp_path / "half-written" / HEADER_FILENAME).write_text('{"started": "2026-')
    (tmp_path / "not-a-run").mkdir()

    names = ["2026-12-09", "2026-12-08-10", "2026-12-08-2", "toy-lr-2026-12-08", "half-written"]
    assert run_names(tmp_path) == names
