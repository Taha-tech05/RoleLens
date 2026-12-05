"""Human evaluation tooling (rubric D6): blind sheets, agreement statistics, judge-vs-human check."""
import csv
import json

import pytest

from app.services.evaluation import human_eval as H
from app.services.evaluation.labels import weighted_kappa


def items(n=10):
    return [{"item_id": f"i{k}", "source": "extra", "task": "t", "text": f"finding {k}", "evidence": "e",
             "key": {"judge_valid": k % 2 == 0}} for k in range(n)]


def fill(path, valid, quality):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for r in rows:
        k = int(r["item_id"][1:])
        r["valid"], r["quality"] = str(valid(k)), str(quality(k))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=H.SHEET_COLUMNS)
        w.writeheader()
        w.writerows(rows)


def test_sheets_are_blind_shuffled_and_the_key_is_separate(tmp_path):
    H.make_sheets(items(), tmp_path)
    a, b = (list(csv.DictReader(open(tmp_path / f"{r}.csv", encoding="utf-8"))) for r in ("rater_a", "rater_b"))
    assert [r["item_id"] for r in a] != [r["item_id"] for r in b]                        # different order per rater
    assert {r["item_id"] for r in a} == {r["item_id"] for r in b}
    text = (tmp_path / "rater_a.csv").read_text(encoding="utf-8")
    assert "judge_valid" not in text and "True" not in text                                # the judge's verdicts never reach raters
    assert json.loads((tmp_path / "KEY_do_not_share.json").read_text())["i0"]["judge_valid"] is True


def test_agreement_statistics(tmp_path):
    H.make_sheets(items(), tmp_path)
    fill(tmp_path / "rater_a.csv", lambda k: k % 2, lambda k: 1 + k % 3)
    fill(tmp_path / "rater_b.csv", lambda k: k % 2 if k != 3 else 0, lambda k: 1 + k % 3)
    r = H.agreement(tmp_path / "rater_a.csv", tmp_path / "rater_b.csv")
    assert r["valid"]["n"] == 10 and r["valid"]["disagreements"] == 1 and 0.5 < r["valid"]["kappa"] < 1
    assert r["quality"]["kappa"] == pytest.approx(1.0) and r["missing_ratings"] == 0


def test_missing_ratings_are_reported_not_invented(tmp_path):
    H.make_sheets(items(4), tmp_path)
    r = H.agreement(tmp_path / "rater_a.csv", tmp_path / "rater_b.csv")                    # nothing rated yet
    assert r["valid"] is None and r["quality"] is None and r["missing_ratings"] == 8


def test_judge_is_checked_against_human_consensus_only(tmp_path):
    H.make_sheets(items(), tmp_path)
    fill(tmp_path / "rater_a.csv", lambda k: 1 if k % 2 == 0 else 0, lambda k: 2)
    fill(tmp_path / "rater_b.csv", lambda k: (1 if k % 2 == 0 else 0) if k != 5 else 1, lambda k: 2)   # raters disagree on i5
    r = H.judge_vs_humans(tmp_path / "KEY_do_not_share.json", tmp_path / "rater_a.csv", tmp_path / "rater_b.csv")
    assert r["n"] == 9 and r["skipped_no_consensus_or_verdict"] == 1 and r["accuracy"] == 1.0 and r["kappa"] == 1.0


def test_weighted_kappa_penalises_far_disagreement_more():
    near = weighted_kappa([1, 2, 3, 1, 2, 3], [1, 2, 2, 1, 2, 3], [1, 2, 3])["kappa"]
    far = weighted_kappa([1, 2, 3, 1, 2, 3], [1, 2, 1, 1, 2, 3], [1, 2, 3])["kappa"]
    assert near > far and weighted_kappa([1, 2, 3], [1, 2, 3], [1, 2, 3])["kappa"] == 1.0
