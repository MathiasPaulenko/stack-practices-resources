from pathlib import Path
import json
import subprocess
import sys

import prompt_lab


def test_extract_label_uses_last_contract_line():
    text = "Some reasoning\nLABEL: BILLING\nLABEL: SUPPORT"
    assert prompt_lab.extract_label(text) == "SUPPORT"


def test_extract_number_uses_last_answer():
    assert prompt_lab.extract_number("ANSWER: 41\nANSWER: 42") == 42


def test_extract_json_object_accepts_fenced_output():
    value, error = prompt_lab.extract_json_object('```json\n{"customer":"Ana"}\n```')
    assert error is None
    assert value == {"customer": "Ana"}


def test_extraction_schema_requires_exact_keys():
    value = {"customer": "Ana", "order_id": None, "issue_type": "account", "amount": None, "currency": None}
    ok, error = prompt_lab.validate_extraction(value)
    assert ok, error
    bad = dict(value)
    bad.pop("currency")
    ok, error = prompt_lab.validate_extraction(bad)
    assert not ok
    assert "keys" in error


def test_extraction_scoring_normalizes_order_hash_and_int_amount():
    case = {
        "expected": {
            "customer": "Ana Ruiz",
            "order_id": "A-1042",
            "issue_type": "delivery",
            "amount": 25.0,
            "currency": "EUR",
        }
    }
    text = json.dumps({
        "customer": "Ana Ruiz",
        "order_id": "#A-1042",
        "issue_type": "delivery",
        "amount": 25,
        "currency": "EUR",
    })
    score = prompt_lab.score_extraction(case, text)
    assert score["correct"]
    assert score["contract"]
    assert score["score"] == 1


def test_grounded_refusal_scoring():
    case = {"expected_answer": "NO_ANSWER", "required": []}
    assert prompt_lab.score_case("grounded_qa", case, "NO_ANSWER")["correct"]
    assert prompt_lab.score_case("grounded_qa", case, "The context does not contain that fact")["correct"]
    assert not prompt_lab.score_case("grounded_qa", case, "The region is eu-west-1")["correct"]


def test_grounded_required_facts_reject_no_answer_containing_keyword():
    case = {
        "expected_answer": "yes, when one is present",
        "required": ["vat", "present"],
        "rejected": ["not present", "does not include", "no vat"],
    }
    text = "NO_ANSWER\n\nNote: VAT ID requirements vary by country; the context does not say when one is present."
    assert not prompt_lab.score_case("grounded_qa", case, text)["correct"]


def test_grounded_required_facts_reject_wrong_polarity():
    case = {
        "expected_answer": "no, partial-year refunds are not prorated",
        "required": ["not prorated"],
        "rejected": ["yes"],
    }
    assert not prompt_lab.score_case("grounded_qa", case, "Yes, partial-year refunds are not prorated.")["correct"]
    assert prompt_lab.score_case("grounded_qa", case, "No, partial-year refunds are not prorated.")["correct"]


def test_dataset_renders_every_prompt_variant():
    dataset = json.loads((Path(prompt_lab.DATA) / "cases.json").read_text(encoding="utf-8"))
    count = 0
    for task in prompt_lab.TASK_ORDER:
        for arm in prompt_lab.TASK_ARMS[task]:
            for case in dataset["tasks"][task]:
                system, prompt, max_tokens = prompt_lab.render_prompt(task, arm, case, dataset)
                assert system and prompt and max_tokens > 0
                count += 1
    assert count == 132


def test_ci_gate_fails_in_sabotaged_lab_copy(tmp_path):
    root = Path(prompt_lab.__file__).resolve().parent
    target = tmp_path / "sabotaged-lab"
    subprocess.run(
        [sys.executable, str(root / "scripts" / "prepare_ci_sabotage.py"), str(target)],
        check=True,
        capture_output=True,
        text=True,
    )
    cases = json.loads((target / "data" / "cases.json").read_text(encoding="utf-8"))
    expectations = {case["id"]: case["expected"] for case in cases["tasks"]["classification"]}
    assert expectations["cls-01"] == "BILLING"
    assert expectations["cls-02"] == "BILLING"

    completed = subprocess.run(
        [sys.executable, "prompt_lab.py", "ci", "--threshold", "0.9"],
        cwd=target,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 1
    assert "8/10 passed (80%)" in completed.stdout
