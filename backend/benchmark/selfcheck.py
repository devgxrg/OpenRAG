"""Scorer sanity checks against the frozen tasks themselves (no system involved).

    python -m benchmark.selfcheck

Every scorer must give a perfect score to the ground truth and fail empty output.
Run by freeze.py before the manifest is written.
"""
import dataclasses
import json
from pathlib import Path

from benchmark.scoring import olmocr_checks as oc
from benchmark.scoring.dude_anls import score_question
from benchmark.scoring.text_metrics import contains_answer, page_ned, word_f1

FROZEN = Path(__file__).resolve().parent / "frozen"


def load(name):
    return [json.loads(line) for line in (FROZEN / name).read_text().splitlines() if line.strip()]


def check_dude():
    qs = load("dude_questions.jsonl")
    for q in qs:
        assert score_question(q["answer_type"], q["answers"], q["answers"]) == 1.0, q["qid"]
        if q["answer_type"] == "not-answerable":
            assert score_question(q["answer_type"], q["answers"], []) == 1.0, q["qid"]
            assert score_question(q["answer_type"], q["answers"], ["something"]) == 0, q["qid"]
        else:
            assert score_question(q["answer_type"], q["answers"], []) == 0, q["qid"]
            assert contains_answer(q["answer_type"], q["answers"], " ".join(q["answers"])), q["qid"]
            assert not contains_answer(q["answer_type"], q["answers"], ""), q["qid"]
    return len(qs)


def check_olmocr():
    classes = {"present": oc.TextPresenceTest, "order": oc.TextOrderTest, "table": oc.TableTest, "baseline": oc.BaselineTest}
    tests = load("olmocr_tests.jsonl")
    for t in tests:
        cls = classes[t["type"]]
        obj = cls(**{f.name: t[f.name] for f in dataclasses.fields(cls) if f.name in t})
        assert not obj.run("")[0], t["id"]  # empty output never passes
        if t["type"] == "present":
            assert obj.run(t["text"])[0], t["id"]
        elif t["type"] == "order":
            assert obj.run(t["before"] + "\n\n" + t["after"])[0], t["id"]
        elif t["type"] == "baseline":
            assert obj.run("A plain readable page of text.")[0], t["id"]
    return len(tests)


def check_text_metrics():
    assert page_ned("Hello  World", "hello world") == 0.0
    assert word_f1("a b c", "c b a") == 1.0
    assert word_f1("a b c", "x y z") == 0.0 and page_ned("abc", "") == 1.0
    assert contains_answer("list/extractive", ["red", "blue"], "Blue and red") and not contains_answer("list/extractive", ["red", "blue"], "red only")
    assert contains_answer("extractive", ["1247", "1,247"], "it was 1,247.") and not contains_answer("extractive", ["5"], "page 15")


def main():
    n_dude, n_olm = check_dude(), check_olmocr()
    check_text_metrics()
    print(f"selfcheck ok: {n_dude} DUDE questions, {n_olm} olmOCR checks, text metrics")


if __name__ == "__main__":
    main()
