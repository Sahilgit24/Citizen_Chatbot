"""Accuracy benchmark over tests/benchmark_cases.py.

Fails if accuracy drops below MIN_ACCURACY, listing every question that went wrong,
so a change to the knowledge files or matching code cannot quietly make things worse.

Run on its own for a readable report:  python -m tests.test_benchmark
"""
from app import chat, rag
from tests.benchmark_cases import CASES

MIN_ACCURACY = 0.95


def answer_id(message: str) -> str | None:
    talk = rag.small_talk(message)
    if talk:
        return talk["id"]
    match = chat.understand(message)
    return match[1]["id"] if match else None


def run() -> tuple[float, list[tuple[str, str | None, str | None]]]:
    wrong = [(m, want, got) for m, want in CASES if (got := answer_id(m)) != want]
    return 1 - len(wrong) / len(CASES), wrong


def test_benchmark_accuracy():
    accuracy, wrong = run()
    report = "\n".join(f"  {m!r}: expected {want}, got {got}" for m, want, got in wrong)
    assert accuracy >= MIN_ACCURACY, f"accuracy {accuracy:.1%} < {MIN_ACCURACY:.0%}\n{report}"


if __name__ == "__main__":
    accuracy, wrong = run()
    print(f"accuracy {len(CASES) - len(wrong)}/{len(CASES)} = {accuracy:.1%}")
    for m, want, got in wrong:
        print(f"  WRONG {m!r}: expected {want}, got {got}")
