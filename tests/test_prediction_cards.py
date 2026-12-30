from gui.tabs.predictions import accuracy_cards


def test_overall_is_the_sum_when_missing():
    rep = {"_old": True, "top_meta": {"correct": 3, "total": 24, "accuracy": 0.125},
           "trending_up": {"correct": 9, "total": 30}, "trending_down": {"correct": 8, "total": 17}}
    cards = accuracy_cards(rep)
    assert cards["overall"] == {"correct": 20, "total": 71} and cards["_old"] is True


def test_overall_kept_when_present_and_empty_report():
    assert accuracy_cards({"overall": {"correct": 1, "total": 2}})["overall"] == {"correct": 1, "total": 2}
    assert accuracy_cards(None)["overall"]["total"] == 0
