"""The five checker bugs from the retest, one test each."""
from types import SimpleNamespace

from app.ai import engine, quality
from app.ai.agents import AGENTS

REWRITE = AGENTS["marketing"]["skills"]["rewrite"]["instruction"]


def _job(agent, skill):
    return SimpleNamespace(agent=agent, skill=skill)


def test_instructions_are_not_facts():
    system = f"You are the Marketing Agent of OD AI Hub. {REWRITE} Use only facts you are given; never invent prices, dates or results."
    _, notes = engine.answer_for(_job("marketing", "rewrite"), system, "Request: Send the draft by Friday at noon",
                                 lambda *a, **k: "Please find the draft attached by Friday at noon.")
    assert any("attached" in n for n in notes)


def test_whole_numbers_and_units():
    check = lambda given, text: quality.warnings("ciinzo", "question", given, text)
    assert any("45" in n for n in check("One export holds at most 450 rows", "It holds 45 rows"))
    assert not check("One export holds at most 450 rows.", "It holds 450 rows.")
    assert any("2 days" in n for n in check("The course lasts 2 hours", "It lasts 2 days"))
    assert not check("A 2 hour class costing Rs 1,500", "A 2-hour class for ₹1500")
    assert any("free" in n for n in check("Freedom of speech talk", "A free talk"))


def test_titles_starting_with_task_are_kept():
    assert quality.task_lines("- Task owners review plan | high\n- Description page draft\n**Task:**\nTask title: x\n- Task 2: Book room") == [
        "- Task owners review plan | high", "- Description page draft | medium", "- Book room | medium"]


def test_repeated_tasks_count_once():
    same = "- Book room | low\n- book room. | high\n- Book room | low"
    assert quality.task_lines(same) == ["- Book room | low"]
    assert quality.shape_problem("tasks", same)


def test_every_advert_is_checked():
    assert quality.shape_problem("ad", "Headline: X\n" * 3)
    good = "Headline: Learn Python\nText: A workshop for beginners.\nCall to action: Sign up today"
    assert not quality.shape_problem("ad", "\n\n".join([good] * 3))
    assert not quality.shape_problem("ad", "\n\n".join([good.replace(": ", ":\n")] * 3))
    for bad in (good.replace("Sign up today", "(write one before using this)"), good.replace("A workshop for beginners.", "..."),
                good.split("\nCall")[0]):
        problem = quality.shape_problem("ad", "\n\n".join([good, bad, good]))
        assert "Ad 2" in problem and "Ad 1" not in problem and "Ad 3" not in problem
