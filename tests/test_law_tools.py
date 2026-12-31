"""What changed in the law, and which sections refer to each other."""
from src import agent, law_changes, law_graph, retrieval


def test_the_real_changes_of_june_2026_are_found():
    (old, a), (new, b) = law_changes.versions()
    changes = {c.section: c for c in law_changes.compare(a, b)}
    assert (old, new) == ("20.02.2026", "30.06.2026") and len(changes) > 60
    rates = {(before, after) for _, before, after, _ in changes["First Schedule – Part I, Division I"].edits}
    assert ("23%", "20%") in rates
    assert changes["Section 7E"].kind == "removed" and changes["Section 7G"].kind == "new"          # tax on deemed income was abolished
    assert "Section 61" not in changes and "Section 60D" not in changes
    assert list(changes.values())[0].personal


def test_only_real_changes_count():
    words = law_changes._words
    assert law_changes._edits(words("the [tax] payable, by him"), words("the tax payable by him")) == []
    assert law_changes._edits(words("a rate of ten percent"), words("a rate of five percent")) == [("a rate of", "ten", "five", "percent")]


def test_references_in_the_text():
    assert set(law_graph.references("under sections 61 and 63, section 149(1) or sub-section (2)")) == {"Section 61", "Section 63", "Section 149"}
    assert list(law_graph.references("Division III of Part I of the First Schedule")) == ["First Schedule – Part I, Division III"]
    assert not list(law_graph.references("section 42 of the Companies Act, 2017"))


def test_the_graph_links_salary_tax_to_its_credits():
    assert {"Section 61", "Section 63", "First Schedule – Part I, Division I"} <= set(law_graph.linked_sections("Section 149"))
    picture = law_graph.drawing(["Section 149"])
    assert picture.startswith("digraph") and '"Section 149" -> "Section 61"' in picture


def test_the_agent_follows_references_only_after_a_first_search(monkeypatch):
    start = [c for c in retrieval.load_chunks() if c["section"].startswith("Section 149.")]
    monkeypatch.setattr(retrieval, "search", lambda *queries: [])
    state = {"queries": ["a"], "legal_queries": [], "relevant": start, "rules_question": "tax credit for charitable donations"}
    assert agent.retrieve(state)["passages"] == []
    found = agent.retrieve({**state, "queries": ["a", "b"]})["passages"]
    assert any(c["section"].startswith("Section 61.") for c in found)
