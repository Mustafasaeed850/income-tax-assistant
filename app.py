"""The chat app. Run:  streamlit run app.py"""
import html
import logging
import os
from dataclasses import replace
from datetime import date, datetime

import openai
import streamlit as st

from src import commands, law_graph, learning, local_mode, map_chat, memory, news, saving, tools, trap_chat, traps, updates
from src.agent import URDU_SCRIPT, ask, current_tax_year
from src.file_intake import SUPPORTED, FileError, PayDetails, file_error, read_pay_file, read_text
from src.messages import CALC, PER
from src.style import css, slip
from src.tax_calculator import SLABS, parse_amount, to_annual
from src.tools_text import TOOLS_TEXT
from src.ui_text import CARD, LANGUAGES, TEXT
from src.voice import transcribe

FILE_TYPES = [s[1:] for s in SUPPORTED]
PERIODS = ["monthly", "yearly"]
AVATARS = {"user": ":material/person:", "assistant": ":material/receipt_long:"}


# ---------- An answer ----------

def direction(text):
    return "rtl" if URDU_SCRIPT.search(text) else "ltr"


def markdown(text):
    st.markdown(text.replace("$", "\\$").replace("\n", "  \n"))


def show_tax(message):
    """The figures first, then how they were worked out."""
    results, language = message["calculation"], message["language"]
    card = CARD[language]
    rs = card["rs"].format
    if message["comparison"]:
        verdict, text = message["comparison"]
        headline, *details = text.split("\n")
        box, icon = {"same": (st.success, ":material/check_circle:"), "no_tax": (st.info, ":material/info:")}.get(
            verdict, (st.warning, ":material/warning:"))
        box(headline, icon=icon)
        markdown("\n".join(details))
    for r in results:
        left = r.annual_income - r.total_tax
        st.html(slip((f"{card['tax_year']} {r.tax_year}", CALC[language]["income"].format(income=r.annual_income)),
                     (card["month"], rs(r.monthly_tax)),
                     [(card["year"], rs(r.total_tax)), (card["left"], rs(round(left / 12)))],
                     (100 * r.total_tax / r.annual_income, card["share_tax"], card["share_left"]) if r.total_tax else None))
    if len(results) == 2:
        st.markdown(f"**{CALC[language]['difference'].format(difference=abs(results[0].total_tax - results[1].total_tax))}**")
    with st.expander(card["how"]):
        for r in results:
            rows = [(card["above"].format(amount=b["amount"], low=b["from"]), f"{b['rate']}%", rs(b["tax"])) for b in r.breakdown]
            if r.surcharge:
                rows.append((card["surcharge"], "", rs(r.surcharge)))
            rows.append((f"**{card['total'].format(income=r.annual_income)}**", "", f"**{rs(r.total_tax)}**"))
            st.markdown(f"**{card['tax_year']} {r.tax_year}**")
            st.table([dict(zip(card["slab"], row)) for row in rows], hide_index=True)
    st.caption(CALC[language]["note"])


def fbr_links(message, number):
    """Where to check a result: the official pages it came from, then FBR's website."""
    card = CARD[message["language"]]
    links = list(dict.fromkeys(
        f"[{s['title'].split(' (')[0]}{', ' + card['page'].format(n=s['page']) if s['page'] else ''}]({s['url']}{'#page=' + str(s['page']) if s['page'] else ''})"
        for s in message["sources"]))[:3]
    with st.container(key=f"{'rtl' if message['language'] == 'urdu' else 'ltr'}-fbr-{number}"):
        st.markdown(f":material/open_in_new: **{card['check_fbr']}** " + " · ".join([*links, "[fbr.gov.pk](https://www.fbr.gov.pk)"]))


def show(message, number):
    with st.container(key=f"{message['role']}-{number}"), st.chat_message(message["role"], avatar=AVATARS[message["role"]]):
        with st.container(key=f"{direction(message['content'])}-{number}"):
            if message.get("calculation"):
                show_tax(message)
            text = message.get("text", message["content"])
            if text:
                markdown(text)
        if message.get("outcome") == "answered":
            if isinstance(number, int) and number and news.ASKS.search(state.messages[number - 1]["content"]):
                tools.filing_date()
            fbr_links(message, number)
        if message.get("sources"):
            with st.expander(CARD[message["language"]]["sources"].format(n=len(message["sources"])), expanded=bool(message.get("passages_shown"))), st.container(key=f"ltr-sources-{number}"):
                seen = set()
                for place, source in enumerate(message["sources"]):
                    page = f"#page={source['page']}" if source["page"] else ""
                    cited = f"[{source['number']}] " if "number" in source else ""
                    st.markdown(f"**{cited}{source['section']}**  \n[{source['title']}]({source['url']}{page})")
                    tools.law_words(source, f"{number}-{place}", seen)
        if message.get("trace"):
            behind(message, number)


def behind(message, number):
    """The steps the agent took, and how the sections it used refer to each other."""
    words = TOOLS_TEXT[message["language"]]
    sections = list(dict.fromkeys(law_graph.key(s["section"]) for s in message["sources"] if s.get("doc_id") == "ordinance"))
    with st.expander(words["behind"]):
        st.markdown(f"**{words['steps']}**")
        with st.container(key=f"ltr-steps-{number}"):
            st.text("\n".join(f"{n}. {step}" for n, step in enumerate(message["trace"], 1)))
        if message.get("proofs"):
            st.markdown(f"**{words['proofs']}**")
            for proof in message["proofs"]:
                st.html(f'<div class="proof">{html.escape(proof["sentence"].replace("**", ""))}<q dir="ltr">{html.escape(" ".join(proof["quote"].split()))} [{proof["passage"]}]</q></div>')
        if any(law_graph.linked_sections(s) for s in sections):
            st.markdown(f"**{words['links']}**")
            st.graphviz_chart(law_graph.drawing(sections[:3], limit=4))


def correct(question):
    """The local model understood a question wrongly: the user says what it was about, and the model learns it."""
    with st.expander(w["wrong_topic"]):
        topic = st.selectbox(w["right_topic"], learning.TOPICS, None, format_func=w["topics"].get, key=f"topic-{len(state.messages)}")
        st.caption(w["teach_note"])
        if st.button(w["teach"], disabled=not topic):
            with st.spinner(""):
                learned = learning.learn(question, topic)
            st.toast(w["learned" if learned else "not_learned"], icon=":material/school:")
            if learned:
                del state.messages[-2:]
                submit(question)
                st.rerun()


def report(question):
    """The answer was wrong: the user says why, and the question is answered again with that note."""
    with st.expander(w["wrong_answer"]), st.form(f"report-{len(state.messages)}", border=False):
        note = st.text_input(w["what_wrong"], placeholder=w["what_wrong_example"], max_chars=300)
        st.caption(w["answer_note"])
        if st.form_submit_button(w["try_with_note"]) and note.strip():
            learning.learn_answer(question, note, state.messages[-1]["language"])
            del state.messages[-2:]
            submit(question)
            st.rerun()


def learn_from(pay):
    """The confirmed figures are right. If the slip network reads this file differently, it learns from it."""
    if pay.rows and pay.salary_period == (pay.tax_period or pay.salary_period) and learning.is_misread(pay.rows, pay.salary, pay.tax_deducted) and memory.ready():
        with st.spinner(w["slip_learning"]):
            good = learning.learn_slip(pay.rows, pay.salary, pay.tax_deducted)
        st.toast(w["slip_learned" if good else "slip_not_learned"], icon=":material/school:")


def follow_ups(message):
    """What to ask next, or the possible replies when the agent asked for a detail."""
    if message["choices"]:
        periods = CARD[message["language"]]["periods"]
        return [periods.get(choice, str(choice)) for choice in message["choices"]]
    names = ["deadline", "late", "credits", "filer"]
    if message["calculation"]:
        names = ["deadline", "credits"]
        if message["comparison"] and message["comparison"][0] == "more":
            names.insert(0, "refund")
        elif len(message["calculation"]) == 1 and message["calculation"][0].tax_year - 1 in SLABS:
            names.insert(0, "other_year")
    labels = {**t["follow_ups"]}
    if "other_year" in names:
        labels["other_year"] = labels["other_year"].format(year=message["calculation"][0].tax_year - 1)
    asked = {m["content"] for m in state.messages}
    return [labels[name] for name in names if labels[name] not in asked][:3]


def buttons(labels, key, as_list=False):
    """Suggested questions; returns the one that was clicked."""
    with st.container(horizontal=not as_list, gap=None if as_list else "small", key=f"{'example' if as_list else 'suggest'}-{key}"):
        clicked = [st.button(label, key=f"{key}-{n}-{label}", width="stretch" if as_list else "content") for n, label in enumerate(labels)]
    return next((label for label, click in zip(labels, clicked) if click), None)


# ---------- The user's file ----------

def read(files, question=None):
    """Only the pay details are kept; the files themselves are dropped as soon as they are read."""
    state.file_error = None
    if len(files) > 1 or commands.about(question or "") == "savings":
        read_all(files, question or w["lower_question"])
    file = files[0]
    try:
        with st.spinner(t["reading"]):
            found = read_pay_file(file.name, file.getvalue(), private)
    except FileError as error:
        state.file_error = file_error(error.code, state.language)
    except openai.OpenAIError as error:
        state.file_error = t["errors"][problem(error)]
    except Exception:
        state.file_error = file_error("damaged", state.language)
    else:
        start_checking(found, question)
    state.uploads += 1                          # a new, empty uploader
    st.rerun()


def read_all(files, question):
    """Every kind of paper at once: the figures go into the return, and the answer says how this person can lower the tax."""
    with st.spinner(t["reading"]):
        found, result = tools.read_papers(files, question, private)
    state.messages += as_messages("\n".join([*(f.name for f in files), question]), result)
    state.uploads += 1
    tools.start("return", {"read": found})


def own_figures():
    """(tax year, {name: rupees a year}, children) from the return or the salary slip in use, or None."""
    if state.get("papers"):
        return state.papers
    if pay := state.facts:
        return pay.tax_year, {"salary": to_annual(pay.salary, pay.salary_period), **({"tax": to_annual(pay.tax_deducted, pay.tax_period)} if pay.tax_deducted is not None else {})}, 0
    return None


def start_checking(found, question=None):
    state.found, state.file_question, state.form_errors = found, question, {}
    state.forms += 1


def check_values(pay):
    """The user checks or corrects what was read before anything is worked out from it."""
    period = CARD[state.language]["periods"].get
    errors, number = state.form_errors, state.forms

    def error(name):
        if name in errors:
            st.markdown(f":red[:material/error: {t[errors[name]]}]")

    def choice(label, name, options, value, format_func):
        chosen = st.radio(label, options, options.index(value) if value in options else None, format_func, key=f"{name}-{number}", horizontal=True)
        error(name)
        return chosen

    def amount(label, name, value, in_file, hint=None):
        typed = st.text_input(label, f"{value:,}" if value is not None else "", key=f"{name}-{number}")
        error(name)
        if in_file or hint:
            st.caption(t["in_file"].format(label=in_file) if in_file else hint)
        return typed.strip()

    st.subheader(t["check_heading"], anchor=False)
    st.markdown(t["check_hint"].format(file=pay.file))
    if pay.tax_year and pay.tax_year not in SLABS:
        st.warning(t["other_year"].format(year=pay.tax_year, years=", ".join(map(str, SLABS))), icon=":material/warning:")
    if pay.estimated:
        st.info(t["estimate"], icon=":material/info:")
    if pay.credits:
        st.dataframe([dict(zip(t["credits"], (date, f"{rupees:,}", text))) for date, text, rupees in pay.credits], hide_index=True)
    with st.expander(t["sent"]):
        if pay.sent:
            st.text(pay.sent)
        else:
            st.markdown(t["sent_nothing"])
    with st.form(f"values-{number}"):
        left, right = st.columns(2)
        with left:
            salary = amount(t["salary"], "salary", pay.salary, pay.salary_label)
            salary_period = choice(t["salary_period"], "salary_period", PERIODS, pay.salary_period, period)
        with right:
            tax = amount(t["tax"], "tax", pay.tax_deducted, pay.tax_label, t["tax_hint"])
            tax_period = choice(t["tax_period"], "tax_period", PERIODS, pay.tax_period or pay.salary_period, period)
        year = choice(t["year"], "year", sorted(SLABS, reverse=True), pay.tax_year, lambda y: t["year_option"].format(year=y, before=y - 1))
        with st.container(horizontal=True):
            confirm = st.form_submit_button(t["confirm"], type="primary")
            cancel = st.form_submit_button(t["cancel"])
    if cancel:
        state.found = None
        st.rerun()
    if not confirm:
        return
    errors = {name: "choose" for name, value in [("salary_period", salary_period), ("year", year)] if not value}
    amounts = {"salary": salary, "tax": tax}
    for name, typed in amounts.items():
        try:
            amounts[name] = parse_amount(typed) if typed or name == "salary" else None
        except ValueError:
            errors[name] = "bad_amount"
    if amounts["salary"] == 0:
        errors["salary"] = "bad_amount"
    if amounts["tax"] is not None and not tax_period:
        errors["tax_period"] = "choose"
    if not errors and amounts["tax"] and to_annual(amounts["tax"], tax_period) > to_annual(amounts["salary"], salary_period):
        errors["tax"] = "tax_too_big"
    state.form_errors = errors
    if not errors:
        has_tax = amounts["tax"] is not None
        state.facts = replace(pay, salary=amounts["salary"], salary_period=salary_period, tax_deducted=amounts["tax"], tax_year=year,
                              tax_period=tax_period if has_tax else None, estimated=pay.estimated and amounts["salary"] == pay.salary)
        learn_from(state.facts)
        state.found, state.file_from = None, len(state.messages)
        submit(state.file_question or t["file_question" if has_tax else "file_question_no_tax"])
    st.rerun()


def file_in_use(pay):
    per = PER[state.language]
    tax = t["tax_not_shown"] if pay.tax_deducted is None else t["tax_shown"].format(tax=f"{pay.tax_deducted:,}", per=per[pay.tax_period])
    with st.container(border=True, horizontal=True, vertical_alignment="center", key="file-in-use"):
        st.markdown(":material/description: " + t["using"].format(
            file=pay.file, salary=f"{pay.salary:,}", per=per[pay.salary_period], tax=tax, year=pay.tax_year))
        if st.button(t["change"]):
            start_checking(pay)
            st.rerun()
        if st.button(t["remove"]):
            state.facts, state.file_from = None, len(state.messages)
            st.rerun()


# ---------- Asking ----------

def problem(error):
    """Which of the error messages fits."""
    return ("key" if isinstance(error, openai.AuthenticationError) else
            "busy" if isinstance(error, openai.RateLimitError) else
            "offline" if isinstance(error, (openai.APIConnectionError, openai.InternalServerError)) else "other")


def submit(question):
    state.pending, state.failed, state.file_error = question, None, None


def offer_another_try():
    st.error(t["errors"][state.failed], icon=":material/error:")
    if st.button(t["try_again"], type="primary", key="try-again"):
        state.failed = None
        st.rerun()


def as_messages(question, result):
    answer, calculation = result["answer"], result.get("calculation")
    return [{"role": "user", "content": question},
            {"role": "assistant", "content": answer, "text": result.get("rules_answer", "" if calculation else answer),
             "calculation": calculation, "comparison": result.get("comparison"), "choices": result.get("choices", []),
             "language": result["language"], "outcome": result["outcome"], "sources": result["sources"],
             "trace": result.get("trace"), "proofs": result.get("proofs"), "topic": result.get("topic"), "passages_shown": result.get("passages_shown")}]


def answer_pending():
    """Answer the waiting question. If that fails or is stopped, the question stays on the screen with a Try again button."""
    show({"role": "user", "content": state.pending}, "pending")
    if not state.failed:
        state.failed = "stopped"                # stays only if the user stops the run
        with st.container(key="working"):
            status = st.status(t["steps"]["route"], type="compact")
        with st.container(key="stopped"):       # a stopped run can't add anything, so this is ready before; the CSS shows it only then
            offer_another_try()
        for _ in range(8):
            st.empty()                          # clears what the page showed below, which would stay until the answer is ready
        try:
            history = state.messages[state.file_from:]          # nothing from before a file was added or removed
            if commands.about(state.pending) == "savings" and (mine := own_figures()) and not local_mode.read_salary(state.pending)[0]:
                result = saving.answer(local_mode.understand(state.pending)[2], *mine)
            else:
                result = (local_mode.ask if private else ask)(state.pending, history, state.facts, lambda step: status.update(label=t["steps"].get(step)))
        except Exception as error:
            logging.exception("The question could not be answered")
            state.failed = problem(error)
        else:
            state.messages += as_messages(state.pending, result)
            state.pending = state.failed = None
        st.rerun()
    offer_another_try()


def ask_the_map():
    """Questions under the map of the law, answered by the models on this computer. The newest answer is first, next to the map."""
    st.subheader(w["map_ask"], anchor=False)
    section, said = state["map-section"], state.setdefault("map-messages", [])
    with st.container():                        # inside a container the box stays under the map
        typed = st.chat_input(w["map_hint"], key="map-question", max_chars=300, accept_file="multiple", file_type=[kind for kind in FILE_TYPES if kind != "csv"])
    st.caption(w["map_private"])
    choices = follow_ups(said[-1]) if said and said[-1]["choices"] else [e.format(section=section) for e in w["map_examples"]]
    question, files = buttons(choices, f"map-next-{len(said)}") or (typed.text if typed else ""), typed.files if typed else []
    if question.strip() or files:
        try:
            with st.spinner(w["fill_reading"]):
                result = (map_chat.ask_picture("\n".join(read_text(f.name, f.getvalue()) for f in files), question, section, said, state.language) if files
                          else map_chat.ask(question, section, said))
        except Exception as error:
            logging.exception("The question about the map could not be answered")
            st.error(file_error(error.code if isinstance(error, FileError) else "damaged", state.language) if files else t["errors"][problem(error)], icon=":material/error:")
            return
        said += as_messages("\n".join([*(f.name for f in files), question]).strip(), result)
        state["map-answered"] = result["sections"]
        st.rerun()
    for start in range(len(said) - 2, -1, -2):
        for number in (start, start + 1):
            show(said[number], f"map-{number}")


def ask_about_traps():
    """Questions under the tax trap finder, about the figures in its form. A model on this computer understands them (src/trap_model.py)."""
    words, said = w["trap"], state.setdefault("trap-messages", [])
    st.subheader(words["ask"], anchor=False)
    with st.container():
        typed = st.chat_input(words["hint"], key="trap-question", max_chars=300)
    st.caption(words["private"])
    question = buttons(words["examples"], f"trap-next-{len(said)}") or typed or ""
    if question.strip():
        found, bonus = state.get("trap", (None, 0))
        facts = found.facts if found else traps.Facts(tools.this_year(), 0)
        try:
            with st.spinner(w["fill_reading"]):
                said += as_messages(question, trap_chat.ask(question, facts, bonus, said))
        except Exception as error:
            logging.exception("The question about the traps could not be answered")
            st.error(t["errors"][problem(error)], icon=":material/error:")
            return
        st.rerun()
    for start in range(len(said) - 2, -1, -2):
        for number in (start, start + 1):
            show(said[number], f"trap-{number}")


# ---------- The page ----------

def header():
    with st.container(key="band"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.html(f'<div class="brand">{t["title"]}</div>')
            if not start and st.button(t["new_chat"], icon=":material/add_comment:"):
                for name in list(state.tools):
                    tools.close(name)
                state.messages, state.pending, state.failed, state.file_from = [], None, None, 0
                state.found = state.file_error = state.heard = None
                st.rerun()
            st.segmented_control(t["language"], LANGUAGES, format_func=LANGUAGES.get, key="language", required=True, label_visibility="collapsed")
        if start:
            st.html(f'<div class="hero"><h1>{t["headline"]}</h1><p>{t["subtitle"]}</p></div>')
        else:
            st.empty()                          # or the headline would stay until the first answer is ready


def question_box():
    """At the bottom of the window during a chat, inside the first card on the start page."""
    with st.container() if start else st.bottom:
        if not start:
            tools.picker()
        typed = st.chat_input(t["placeholder"], accept_file="multiple", file_type=FILE_TYPES, accept_audio=not private, submit_mode="stop")
    if typed:
        state.file_error = None
        if typed.files:
            read(typed.files, typed.text)
        if not private and typed.audio:
            listen(typed.audio)
        if name := commands.wanted(typed.text):
            open_by_message(name, typed.text)
        submit(typed.text)
        if start:
            st.rerun()


def open_by_message(name, text):
    """"Budget banao, salary 2 lakh": the tool opens in the chat, with its form filled in from the same words."""
    title, language = w["names"][name][0], state.language
    state.messages += as_messages(text, {"answer": w["opened"].format(name=title), "language": language, "outcome": "chat", "sources": []})
    tools.start(name, text if name in w["fill_examples"] and any(c.isdigit() for c in text) else None)


def show_tool(name):
    """A tool on its own page, or inside the chat where it was opened. One that is open elsewhere is drawn too, but hidden, so that it keeps its figures."""
    with st.container(border=True, key=f"feature-{name}"):
        tools.show(name, private)
        if name == "map":
            ask_the_map()
        if name == "traps":
            ask_about_traps()


def scroll_to_opened():
    """The feature starts at the top of the window."""
    if name := state.pop("opened", None):
        st.html(f"<script>setTimeout(() => document.querySelector('.st-key-feature-{name}')?.scrollIntoView({{block: 'start'}}), 300)</script>", unsafe_allow_javascript=True)


def listen(audio):
    """The user checks the words before they are answered."""
    try:
        with st.spinner(w["listening"]):
            state.heard = transcribe(audio.getvalue(), language=state.language)
    except openai.OpenAIError as error:
        state.file_error = t["errors"][problem(error)]
    else:
        state.file_error = None if state.heard else w["not_heard"]
    st.rerun()


def check_heard():
    with st.form("heard-form"):
        text = st.text_area(w["heard"], state.heard)
        with st.container(horizontal=True):
            ask_this, cancel = st.form_submit_button(w["ask_this"], type="primary"), st.form_submit_button(t["cancel"])
    if cancel or (ask_this and text.strip()):
        state.heard = None
        if ask_this:
            submit(text.strip())
        st.rerun()


def show_law():
    """How current the law in use is, and a warning if FBR has something newer."""
    status, up_to = updates.status(), f"{law_date:%d.%m.%Y}"
    checked = f"{datetime.fromisoformat(status['checked']):%d.%m.%Y}" if "checked" in status else t["not_checked"]
    if problem := status.get("problem"):
        st.warning(t["newer_law"].format(up_to=f"{date.fromisoformat(problem['up_to']):%d.%m.%Y}", url=problem["url"]), icon=":material/warning:")
    elif current_tax_year() not in SLABS:
        st.warning(t["year_started"].format(year=current_tax_year(), up_to=up_to), icon=":material/warning:")
    st.caption(t["law"].format(up_to=up_to, checked=checked) if has_key else w["law_fixed"].format(up_to=up_to))


def start_page():
    file = None
    tools.news_banner()
    left, right = st.columns([1.15, 1], gap="medium")
    with left, st.container(key="ask-card"):
        st.subheader(t["ask_heading"], anchor=False)
        clicked = buttons(([t["file_question"]] if state.facts else []) + t["examples"], "start", as_list=True)
        st.caption(t["ask_hint"])
        question_box()
        st.caption(w["private_online" if online else "private_only"] if private else ":material/mic: " + w["voice_help"])
    if state.facts:                             # a new chat keeps the same file
        with right:
            file_in_use(state.facts)
    else:
        with right, st.container(key="file-card"):
            st.subheader(t["file_heading"], anchor=False)
            st.markdown(t["file_hint"])
            file = st.file_uploader(t["file_label"], FILE_TYPES, accept_multiple_files=True, key=f"file-{state.uploads}", label_visibility="collapsed")
            st.caption(":material/lock: " + (w["private_file"] if private else t["privacy"]))
            if st.button(w["type_slip"], icon=":material/edit:"):
                start_checking(PayDetails(w["my_figures"], "other"))
                st.rerun()
    tools.menu()
    st.caption(t["about"].format(years=", ".join(map(str, SLABS))))
    show_law()
    if file:
        read(file)
    return clicked


state = st.session_state
for name, value in {"messages": [], "facts": None, "found": None, "file_question": None, "file_error": None, "form_errors": {}, "forms": 0,
                    "uploads": 0, "file_from": 0, "pending": None, "failed": None, "language": "english",
                    "tools": {}, "page": None, "heard": None}.items():
    state.setdefault(name, value)
t, w = TEXT[state.language], TOOLS_TEXT[state.language]
st.set_page_config(page_title=t["title"], page_icon="🧾")
in_chat = {name: place for name, place in state.tools.items() if place is not None}
start = not (state.messages or state.pending or state.found or in_chat or state.heard or state.page)
st.html(css("start" if start or in_chat or state.page else "chat", state.language == "urdu"))
if hidden := [name for name in state.tools if (name != state.page if state.page else name not in in_chat)]:
    st.html(f"<style>{', '.join(f'.st-key-feature-{name}' for name in hidden)} {{display: none !important}}</style>")
online = bool(os.environ.get("TAX_APP_ONLINE"))         # set by online/streamlit_app.py: open to everyone, so it never uses the online model and saves nothing
has_key = bool(os.environ.get("OPENAI_API_KEY")) and not online
private = state.private = not has_key                   # without a key the models on this computer answer (src/local_mode.py)
law_date = updates.use_newest()
if has_key:
    updates.check_daily()                       # a new law needs new embeddings, so only with a key
news.check_daily()

header()
if state.page:                                  # nothing but the feature
    with st.container(key="page"):
        for name in list(state.tools):
            show_tool(name)
    scroll_to_opened()
    st.stop()
if not start:
    question_box()
with st.container(key="page"):
    question = None
    if start:
        question = start_page()
    else:
        st.empty()                              # takes the place of the start page's two cards, which would stay until the answer is ready
    for number, message in enumerate(state.messages):
        for name in [name for name, place in in_chat.items() if place == number]:
            show_tool(name)
        show(message, number)
    newest = [name for name, place in in_chat.items() if place >= len(state.messages)]
    for name in newest:
        show_tool(name)
    if state.pending:
        answer_pending()
    elif state.found:
        check_values(state.found)
    elif state.heard:
        check_heard()
    elif state.messages and not newest:
        last = state.messages[-1]
        if last["outcome"] == "not_found":
            st.markdown(t["reword"])
        if not last["choices"]:
            st.caption(t["next"])
        if state.facts and last["comparison"] and last["comparison"][0] in ("more", "less") and st.button(w["letter_button"], icon=":material/edit_document:"):
            tools.start("letter")
        if (name := commands.about(state.messages[-2]["content"])) and name not in in_chat and st.button(w["names"][name][0], icon=f":material/{tools.ICONS[name]}:", key=f"offer-{name}"):
            tools.start(name)
        question = buttons(follow_ups(last), f"next-{len(state.messages)}")
        if memory.ready():
            if last.get("topic"):
                correct(state.messages[-2]["content"])
            elif not private and last["outcome"] in ("answered", "not_found") and (last["text"] or not last["calculation"]):
                report(state.messages[-2]["content"])
    if state.file_error:
        st.error(state.file_error, icon=":material/error:")
        st.caption(w["other_papers"])
        with st.container(horizontal=True):
            for name in ("return", "budget"):
                if name not in in_chat and st.button(w["names"][name][0], icon=f":material/{tools.ICONS[name]}:", key=f"papers-{name}"):
                    state.file_error = None
                    tools.start(name)
    if state.facts and not state.found and not start:
        file_in_use(state.facts)
    for name in hidden:
        show_tool(name)
    if question:
        submit(question)
        st.rerun()
scroll_to_opened()
