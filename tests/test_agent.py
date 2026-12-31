"""Every path through the agent, with a scripted LLM. Checks the workflow, not the quality of a real model."""
from datetime import date
from types import SimpleNamespace

import pytest

from src import agent, messages, retrieval
from src.file_intake import PayDetails
from src.agent import Check, Grade, Proof, Proofs, Rewrite, Route, SalaryDetails


def first_words(prompt):
    return " ".join(prompt.split("\n[1] ", 1)[1].split()[:8])


class ScriptedLLM:
    """Returns the next scripted reply for each schema; plain text replies are under the key 'text'."""
    def __init__(self, **replies):
        self.replies = {k: list(v) for k, v in replies.items()}

    def with_structured_output(self, schema):
        if schema is Proofs and "Proofs" not in self.replies:                    # every sentence is proved, unless the test says otherwise
            return SimpleNamespace(invoke=lambda prompt: Proofs(proofs=[Proof(sentence=n, supported=True, passage=1, quote=first_words(prompt)) for n in range(1, 20)]))
        return SimpleNamespace(invoke=lambda prompt: self.replies[schema.__name__].pop(0))

    def invoke(self, prompt):
        return SimpleNamespace(content=self.replies["text"].pop(0))


@pytest.fixture
def run(monkeypatch):
    def _run(question="test question", facts=None, **replies):
        llm = ScriptedLLM(**replies)
        monkeypatch.setattr(agent, "get_llm", lambda: llm)
        monkeypatch.setattr(retrieval, "search", lambda *queries: retrieval.search_bm25(queries[0]))
        result = agent.ask(question, facts=facts)
        assert not any(llm.replies.values()), "the agent skipped a step it should have taken"
        return result
    return _run


def to(route, language="english", question="penalty for late return of income", rules_part=None):
    return [Route(route=route, language=language, question_in_english=question, rules_part=rules_part, legal_queries=[])]


OK = [Check(problem="none", verdict="ok")]


def salary(salary=None, period=None, yearly_bonus=None, tax_years=()):
    return [SalaryDetails(salary=salary, period=period, yearly_bonus=yearly_bonus, tax_years=list(tax_years))]


def test_calculation_is_written_by_code_and_cited(run):
    r = run(Route=to("calculation"), SalaryDetails=salary("1.5 lakh", "monthly", tax_years=[2027]))
    assert r["outcome"] == "answered" and "Rs 72,000" in r["answer"] and "Rs 6,000 a month" in r["answer"]
    assert [s["doc_id"] for s in r["sources"]] == ["circular-2"]


def test_calculation_compares_two_years(run):
    r = run(Route=to("calculation"), SalaryDetails=salary("3 lakh", "monthly", tax_years=[2027, 2026]))
    assert [x.total_tax for x in r["calculation"]] == [466_000, 416_000] and "Rs 50,000" in r["answer"]


def test_bonus_is_added(run):
    r = run(Route=to("calculation"), SalaryDetails=salary("200000", "monthly", "300000", [2027]))
    assert r["calculation"][0].total_tax == 216_000


def test_year_defaults_to_the_current_tax_year(run):
    r = run(Route=to("calculation"), SalaryDetails=salary("100000", "monthly"))
    assert r["calculation"][0].tax_year == agent.current_tax_year()
    assert agent.current_tax_year(date(2026, 6, 30)) == 2026 and agent.current_tax_year(date(2026, 7, 1)) == 2027


@pytest.mark.parametrize("details,expected", [
    (salary(), messages.ASK_AMOUNT["roman_urdu"]),
    (salary("a lot", "monthly"), messages.ASK_AMOUNT["roman_urdu"]),
    (salary("2 lakh"), messages.ASK_PERIOD["roman_urdu"].format(amount=200_000)),
    (salary("2 lakh", "monthly", tax_years=[2020]), messages.YEAR_NOT_SUPPORTED["roman_urdu"].format(years="2026, 2027")),
])
def test_missing_detail_is_asked_for_not_guessed(run, details, expected):
    r = run(Route=to("calculation", "roman_urdu"), SalaryDetails=details)
    assert r["outcome"] == "asked" and r["answer"] == expected


def test_rules_answer_lists_only_cited_passages(run):
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1, 2, 99], sufficient=True)], text=["The minimum is Rs 10,000 [2]."], Check=OK)
    assert r["outcome"] == "answered" and len(r["sources"]) == 1
    assert "[2] Income Tax Ordinance" in r["answer"] and "\n[1]" not in r["answer"]


def test_search_is_rewritten_at_most_twice_then_refused(run):
    r = run("ٹیکس؟", Route=to("rules", "urdu"), Grade=[Grade(relevant=[], sufficient=False)] * 3,
            Rewrite=[Rewrite(query="second search"), Rewrite(query="third search")])
    assert len(r["queries"]) == 3 and r["outcome"] == "not_found" and r["answer"] == messages.NOT_FOUND["urdu"]


def test_a_repeated_search_is_not_run_again(run):
    r = run(Route=to("rules", question="first search"), Grade=[Grade(relevant=[1], sufficient=False)],
            Rewrite=[Rewrite(query="first search")], text=["Rule [1]."], Check=OK)
    assert r["outcome"] == "answered"


def test_invented_citations_are_removed(run):
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)], text=["By 30 September [8][9]."], Check=OK)
    assert r["answer"].startswith("By 30 September.") and "[8]" not in r["answer"]


@pytest.mark.parametrize("question,llm_says,expected", [
    ("مجھے کتنا ٹیکس دینا ہوگا؟", "english", "urdu"),
    ("Mera tax kitna hai?", "urdu", "roman_urdu"),
    ("How much is my tax?", "english", "english"),
])
def test_script_corrects_the_language(run, question, llm_says, expected):
    assert run(question, Route=to("out_of_scope", llm_says))["language"] == expected


def test_this_year_returned_as_a_nonsense_year(run):
    r = run(Route=to("calculation"), SalaryDetails=salary("3 lakh", "monthly", tax_years=[1]))
    assert r["calculation"][0].tax_year == agent.current_tax_year()


def test_unsupported_answer_triggers_a_new_search_and_is_never_shown(run):
    bad = Check(problem="passages are silent", verdict="wrong")
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)] * 2, text=["Not required [1].", "Required [1]."],
            Check=[bad, *OK], Rewrite=[Rewrite(query="second search")])
    assert r["answer"].startswith("Required [1].")
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)] * 3, text=["Not required [1]."] * 3,
            Check=[bad] * 3, Rewrite=[Rewrite(query="second search"), Rewrite(query="third search")])
    assert r["answer"] == messages.NOT_FOUND["english"] and r["sources"] == []


def test_incomplete_answer_is_redone_once_and_then_shown(run):
    short = Check(problem="leaves out the exception", verdict="incomplete")
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)], text=["20% [1].", "20%, or more from age 41 [1(a)]."],
            Check=[short, short])
    assert r["answer"].startswith("20%, or more from age 41 [1].") and len(r["queries"]) == 1


def test_first_draft_is_kept_if_the_redo_adds_a_mistake(run):
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)], text=["20% [1].", "20%, or 30% for everyone [1]."],
            Check=[Check(problem="short", verdict="incomplete"), Check(problem="30% is wrong", verdict="wrong")])
    assert r["answer"].startswith("20% [1].") and r["outcome"] == "answered"


def test_not_found_reply_becomes_a_refusal_without_sources(run):
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)] * 3, text=["NOT_FOUND"] * 3,
            Rewrite=[Rewrite(query="second search"), Rewrite(query="third search")])
    assert r["outcome"] == "not_found" and r["sources"] == []


def test_both_gives_the_calculation_and_the_rule(run):
    r = run(Route=to("both", question="Tax on 2 lakh a month, and when is the return due?", rules_part="When is the return due?"),
            SalaryDetails=salary("2 lakh", "monthly", tax_years=[2027]),
            Grade=[Grade(relevant=[1], sufficient=True)], text=["File by 30 September [1]."], Check=OK)
    assert "Rs 156,000" in r["answer"] and "30 September [1]" in r["answer"] and len(r["sources"]) == 2
    assert r["queries"] == ["When is the return due?"]        # the salary part must not steer the search


PASSAGE = retrieval.search_bm25("penalty for late return of income")[0]
REAL = " ".join(PASSAGE["text"].split()[10:20])


def proof(sentence, quote=REAL, passage=1, supported=True):
    return Proof(sentence=sentence, supported=supported, passage=passage, quote=quote)


def test_each_sentence_gets_its_proof_and_an_unproved_one_is_marked(run):
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)], text=["You pay a penalty [1]. It is always Rs. 90,000 [1]."], Check=OK,
            Proofs=[Proofs(proofs=[proof(1), proof(2, "a quote that the model made up itself")])])
    assert "You pay a penalty [1]. It is always Rs. 90,000 [1]. ⚠" in r["answer"] and messages.UNPROVEN["english"] in r["answer"]
    assert len(r["proofs"]) == 1 and r["proofs"][0]["quote"] in PASSAGE["text"] and r["sources"][0]["key_line"] == r["proofs"][0]["quote"]


def test_an_answer_without_any_proof_is_never_shown(run):
    nothing = Proofs(proofs=[proof(1, supported=False), proof(7), proof(1, passage=99)])
    r = run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)] * 3, text=["You pay nothing at all [1]."] * 3, Check=OK * 3,
            Proofs=[nothing] * 3, Rewrite=[Rewrite(query="second search"), Rewrite(query="third search")])
    assert r["answer"] == messages.NOT_FOUND["english"] and r["sources"] == []


def test_an_answer_is_split_without_losing_anything():
    text = "Yes. You must file [1]. It costs Rs. 1,000 a day [2][3].\n\nYou can claim these:\n- Donations to charity [1]\n- A pension fund payment [2]"
    parts = agent.split_sentences(text)
    assert "".join(parts) == text and len(parts) == 4 and parts[0].startswith("Yes. You must file [1].") and parts[2].startswith("You can claim these:")


def test_chat_and_out_of_scope(run):
    assert run(Route=to("chat"), text=["Hello!"])["answer"] == "Hello!"
    assert run("موسم؟", Route=to("out_of_scope", "urdu"))["answer"] == messages.OUT_OF_SCOPE["urdu"]


def test_a_salary_with_rent_is_worked_out_even_when_the_llm_calls_it_out_of_scope(run):
    r = run("Salary 2.5 lakh mahana hai aur rent se 10 lakh salana aata hai, to kya mera tax zyada hoga?", Route=to("out_of_scope", "roman_urdu"))
    assert r["outcome"] == "answered" and "970,000" in r["answer"] and r["sources"] and r["trace"][0].startswith("route")


def test_wording_exists_in_every_language():
    for table in (messages.NOT_FOUND, messages.OUT_OF_SCOPE, messages.ASK_AMOUNT, messages.ASK_PERIOD,
                  messages.YEAR_NOT_SUPPORTED, messages.CALC):
        assert set(table) == {"english", "urdu", "roman_urdu"}
    assert len({tuple(t) for t in messages.CALC.values()}) == 1


SLIP = PayDetails("slip.pdf", "salary_slip", 180_000, "monthly", 12_300, "monthly", 2027)


def test_question_about_an_uploaded_slip(run):
    r = run(Route=to("calculation"), SalaryDetails=salary(None, None), facts=SLIP)
    assert r["answer"].startswith("**Your employer deducted Rs 3,000 a month more") and "Rs 111,600" in r["answer"]


def test_salary_typed_in_the_question_comes_before_the_file(run):
    r = run(Route=to("calculation"), SalaryDetails=salary("2 lakh", "monthly"), facts=SLIP)
    assert "Rs 156,000" in r["answer"] and "employer" not in r["answer"]


def test_file_without_a_salary(run):
    no_salary = PayDetails("slip.pdf", "other", None, None, 12_300, "monthly", 2027)
    assert run(Route=to("calculation"), SalaryDetails=salary(None, None), facts=no_salary)["outcome"] == "asked"
    r = run(Route=to("calculation"), SalaryDetails=salary("180000", "monthly"), facts=no_salary)
    assert "Rs 3,000 a month more" in r["answer"]


def test_year_of_a_file_is_never_assumed(run):
    no_year = PayDetails("cert.pdf", "tax_certificate", 3_000_000, "yearly", 276_000, "yearly", None)
    r = run(Route=to("calculation"), SalaryDetails=salary(None, None), facts=no_year)
    assert r["outcome"] == "asked" and "cert.pdf" in r["answer"]
    r = run(Route=to("calculation"), SalaryDetails=salary(None, None, tax_years=[2026]), facts=no_year)
    assert "Rs 24,000 a year less" in r["answer"]


def test_file_year_is_compared_with_a_named_year(run):
    r = run(Route=to("calculation"), SalaryDetails=salary(None, None, tax_years=[2026]), facts=SLIP)
    assert [x.tax_year for x in r["calculation"]] == [2026, 2027] and "Rs 3,000 a month more" in r["answer"]


def test_bonus_typed_beside_a_file_is_added_without_comparing(run):
    r = run(Route=to("calculation"), SalaryDetails=salary(None, None, "200000"), facts=SLIP)
    assert "Rs 148,000" in r["answer"] and "employer" not in r["answer"]


def test_the_rest_of_a_split_section_is_added():
    """Section 118: one chunk holds the date for companies, the next one the date for salaried people."""
    company = next(c for c in retrieval.load_chunks() if c["section"].startswith("Section 118.") and "December" in c["text"])
    found = retrieval.with_neighbours([company])
    assert found[0] is company and any("salaried individual" in c["text"] for c in found)
    assert {c["section"] for c in found} == {company["section"]}


def test_a_rejected_draft_is_rewritten_with_the_reviewers_objection(run, monkeypatch):
    prompts, original = [], ScriptedLLM.invoke
    monkeypatch.setattr(ScriptedLLM, "invoke", lambda self, prompt: prompts.append(prompt) or original(self, prompt))
    run(Route=to("rules"), Grade=[Grade(relevant=[1], sufficient=True)] * 2, text=["Pay by cheque [1].", "Up to 30% [1]."],
        Check=[Check(problem="cheque is only for cash", verdict="wrong")] + OK, Rewrite=[Rewrite(query="donations")])
    assert "cheque is only for cash" not in prompts[0] and "cheque is only for cash" in prompts[1]


def test_every_query_keeps_its_best_passages(monkeypatch):
    monkeypatch.setattr(retrieval, "search_vector", retrieval.search_bm25)
    queries = ["tax credits", "charitable donations tax credit", "contribution to approved pension fund tax credit", "tax credit for a person"]
    found = [c["chunk_id"] for c in retrieval.search(*queries)]
    assert len(found) <= retrieval.TOP_K and all(c["chunk_id"] in found for q in queries for c in retrieval.search_bm25(q)[:2])


def test_the_list_of_who_must_file_is_findable_by_its_title():
    """"Must I file if I own a car?" was answered from the exemptions in section 115, because section 114 was never found."""
    title = next(t for t in agent.SECTION_TITLES.replace("\n", " ").split(";") if t.strip().startswith("114 "))
    assert "above 1000 CC" in "".join(c["text"] for c in retrieval.with_neighbours(retrieval.search_bm25(title, k=4)))


@pytest.mark.parametrize("route", ["rules", "out_of_scope"])
def test_a_named_section_is_found_by_its_number(run, route):
    r = run("Explain section 153", Route=to(route, question="Explain section 153"), Grade=[Grade(relevant=[1], sufficient=True)], text=["It is about goods [1]."], Check=OK)
    assert r["outcome"] == "answered" and all(s["section"].startswith("Section 153.") for s in r["sources"])
