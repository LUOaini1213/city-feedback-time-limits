"""The check of the numbers in the text must itself notice mistakes."""
import importlib.util

import pytest
from helpers import ROOT

spec = importlib.util.spec_from_file_location("check_numbers", ROOT / "scripts" / "check_numbers.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


@pytest.fixture()
def results(tmp_path, monkeypatch):
    (tmp_path / "r.csv").write_text("topic,share,n\nLights,31.6,12345\nRoads,2.4,7\nRoads,9,8\nSigns,69.5,1\n", encoding="utf-8")
    monkeypatch.setattr(check, "ROOT", tmp_path)


def tie(words, row="topic=Lights", column="share", places="0"):
    return {"file": "a.md", "words": words, "source": "r.csv", "row": row, "column": column, "places": places}


def ask(text, *ties):
    return check.problems({"a.md": text}, list(ties))


def test_a_right_number_passes(results):
    assert ask("Only 32% were closed.", tie("Only [32]% were")) == []
    assert ask("Of 12,345 requests.", tie("Of [12,345] requests", column="n")) == []
    assert ask("There are 15 in all.", tie("are [15] in", row="topic=Roads", column="sum of n")) == []
    assert ask("There are 2 rows.", tie("are [2] rows", row="topic=Roads", column="number of rows")) == []


def test_a_wrong_number_is_found(results):
    assert "should say 32" in ask("Only 31% were closed.", tie("Only [31]% were"))[0]


def test_a_share_is_not_rounded_twice(results):
    # 69.46 was stored as 69.5; writing 70 would be wrong
    assert "already rounded" in ask("In all 70% said so.", tie("all [70]% said", row="topic=Signs"))[0]
    assert ask("In all 69.5% said so.", tie("all [69.5]% said", row="topic=Signs", places="1")) == []


def test_a_number_without_a_source_is_found(results):
    assert "without a source" in ask("Only 32% were closed, and 7 were not.", tie("Only [32]% were"))[0]


def test_a_changed_sentence_is_found(results):
    assert any("0 times" in p for p in ask("Just 32% were closed.", tie("Only [32]% were")))


def test_a_row_that_is_not_unique_is_found(results):
    assert "2 rows fit" in ask("Only 2% were closed.", tie("Only [2]% were", row="topic=Roads"))[0]


def test_dates_and_rules_need_no_source(results):
    assert ask("Fetched on 25 December 2026. Closed within 5 working days.") == []


def test_an_edited_or_empty_table_is_found():
    good = f"<!-- table: topics -->\n{check.topic_table()}\n<!-- end -->\n"
    assert check.problems({"a.md": good}, []) == []
    assert "not the one" in check.problems({"a.md": good.replace("31.3%", "41.3%")}, [])[0]
    assert "not the one" in check.problems({"a.md": "<!-- table: topics -->\n<!-- end -->\n"}, [])[0]
    assert "marker" in check.problems({"a.md": "<!-- table: topic -->\n<!-- end -->\n"}, [])[0]


def test_the_texts_of_this_repository_pass():
    texts = {f: (ROOT / f).read_text(encoding="utf-8") for f in check.TEXTS}
    assert check.problems(texts, check.read("docs/numbers.csv")) == []
    assert "<!-- table: topics -->" in texts["README.md"] and "<!-- table: other ways -->" in texts["docs/method.md"]
