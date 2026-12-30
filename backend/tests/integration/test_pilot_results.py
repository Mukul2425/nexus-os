import json

import pytest

from evaluation.pilot_results import Summary, combine, read


def test_combine_browser_exports(client, tmp_path):
    blank = client.get("reviews/pilot-summary").json()
    assert combine([Summary.model_validate(blank)])["median_of_participant_medians_pct"] is None
    paths = []
    for i, value in enumerate([30, 25, None, 45, -10]):
        row = dict(blank, evaluations=1, reviews=2, ratings={"helpful": 1},
                   evidence={"supported": 2}, decisions={"ignored": 1},
                   pairs=int(value is not None), median_saved_pct=value,
                   actions_reported=1, later_review_with_action_14d=i < 3)
        path = tmp_path / f"{i}.json"
        path.write_text(json.dumps(row))
        paths.append(path)
    result = combine(read(paths))
    assert result["participants"] == 5 and result["participants_with_return_action"] == 3
    assert result["participants_with_timing"] == 4
    assert result["median_of_participant_medians_pct"] == 27.5
    assert result["evidence"] == {"supported": 10}
    assert result["decisions"] == {"ignored": 5}
    with pytest.raises(ValueError):
        read([*paths, paths[0]])


@pytest.mark.parametrize("bad", [
    {"ratings": {"private note": 1}}, {"pairs": 1}, {"median_saved_pct": 10},
    {"actions_reported": 1}, {"note": "secret"}, {"evidence": {"supported": -1}},
    {"schema": 2}, {"later_review_with_action_14d": True},
])
def test_reject_inconsistent_exports(client, bad):
    valid = client.get("reviews/pilot-summary").json()
    with pytest.raises(ValueError):
        Summary.model_validate({**valid, **bad})
