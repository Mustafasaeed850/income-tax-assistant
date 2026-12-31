"""The questions under the map of the law."""
import pytest

from src import law_graph, map_chat

OPEN = "Section 149"


@pytest.mark.parametrize("question", ["Explain this section", "Is ka matlab kya hai?", "samjhao", "اس دفعہ کا مطلب کیا ہے؟", "What does it mean?"])
def test_this_section_is_the_open_one(question):
    result = map_chat.ask(question, OPEN)
    assert result["outcome"] == "answered" and result["sections"] == [OPEN] and result["rules_answer"].startswith("**Section 149. ")


@pytest.mark.parametrize("question", ["How is 149 linked to 61?", "149 ka 61 se kya taluq hai?", "149 کا 61 سے کیا تعلق ہے؟", "How is section 61 related to this section?"])
def test_the_words_that_link_two_sections(question):
    result = map_chat.ask(question, OPEN)
    assert set(result["sections"]) == {"Section 149", "Section 61"} and result["sources"]
    assert "61" in result["sources"][0]["key_line"] and result["sources"][0]["key_line"] in result["sources"][0]["text"]


def test_two_sections_that_are_not_linked():
    result = map_chat.ask("Is section 60 linked to section 182?", OPEN)
    assert not result["sources"] and "don't refer" in result["answer"]


def test_all_the_links_of_a_section():
    result = map_chat.ask("Section 149 kin sections se jura hai?", "Section 61")
    assert result["sections"] == [OPEN] and result["language"] == "roman_urdu"
    assert all(law_graph.law_graph().nodes[n]["title"] in result["answer"] for n in law_graph.linked_sections(OPEN))


@pytest.mark.parametrize("question,section", [("Can Zakat lower my tax?", "Section 60"), ("Return late file karne par kya jurmana hai?", "Section 182"), ("Explain section 63", "Section 63")])
def test_another_question_moves_the_map(question, section):
    assert section in map_chat.ask(question, OPEN)["sections"]


def test_every_section_on_the_map_can_be_explained():
    graph = law_graph.law_graph()
    for section in [n for n in graph if n.startswith("First Schedule – Part I, Division I")] + ["Section 4AB", "Section 60D", "Section 165"]:
        result = map_chat.ask(f"Explain {section}", section)
        assert result["outcome"] == "answered" and section in result["sections"], section


def test_a_picture_that_names_sections():
    one = map_chat.ask_picture("Notice u/s 114(4) of the Income Tax Ordinance, 2001", "", OPEN, language="urdu")
    assert one["sections"] == ["Section 114"] and one["language"] == "urdu" and one["outcome"] == "answered"
    two = map_chat.ask_picture("Notice under section 177 and section 122(9)", "", OPEN)
    assert two["sections"] == ["Section 177", "Section 122"] and len(two["sources"]) == 2
    for question in ("Is section ka kya matlab hai?", "Yeh kya hai?"):
        assert "Section 177" in map_chat.ask_picture("Notice under section 177", question, OPEN)["sections"]


def test_a_picture_without_sections():
    assert "Section 60" in map_chat.ask_picture("Can Zakat\nlower my tax?", "", OPEN)["sections"]                # a photo of a question
    assert map_chat.ask_picture("", "", OPEN)["outcome"] == "not_found" == map_chat.ask_picture("Lorem ipsum dolor " * 40, "", OPEN)["outcome"]


def test_a_salary_question_still_works():
    first = map_chat.ask("Tax on a salary of 150,000?", OPEN)
    assert first["outcome"] == "asked" and first["sections"] == []
