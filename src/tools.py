"""The screens of the tools, which open inside the chat. The sums are in planner.py, the law in law_changes.py and law_graph.py."""
import html
import os
import re
from dataclasses import replace
from datetime import date, datetime
from urllib.parse import quote

import altair as alt
import pandas as pd
import streamlit as st

from src import filing, fill, law_changes, law_graph, learning, local_mode, memory, news, notice, pay_items, pay_law, payroll_file, plain_words, planner, saving, search_model, slip_items, slip_model, tax_folder, tax_return, trap_chat, traps, voice
from src.agent import current_tax_year, explain_simply
from src.file_intake import SUPPORTED, FileError, file_error, read_pay_file, read_text, tax_year_of
from src.style import COLOURS
from src.tax_calculator import SLABS, calculate_tax, parse_amount
from src.tools_text import MONTHS, TOOLS_TEXT

ICONS = {"folder": "folder_open", "file": "checklist", "pay": "payments", "letter": "edit_document", "simulator": "tune", "notice": "mail", "news": "campaign", "year": "calendar_month", "return": "assignment_turned_in", "budget": "account_balance_wallet", "savings": "savings", "offers": "compare_arrows", "payroll": "groups", "traps": "crisis_alert", "changes": "difference", "map": "account_tree", "meaning": "manage_search", "learned": "school"}
GROUPS = {"check": ("folder", "file", "return", "year", "payroll", "letter"), "plan": ("traps", "budget", "savings", "offers", "simulator"), "law": ("news", "pay", "notice", "changes", "map"), "smart": ("meaning", "learned")}
EXAMPLE = "Employee,Gross Salary,Income Tax\nE-101,150000,6000\nE-102,300000,38833\nE-103,95000,0\n"
SHOWN_EDITS = 5


def language():
    return st.session_state.language


def rs(n):
    return f"Rs {n:,}"


def amounts(typed):
    """{name: text} -> {name: rupees}, or None with a message if one is not an amount. Empty means 0."""
    try:
        return {name: parse_amount(text) if text.strip() else 0 for name, text in typed.items()}
    except ValueError:
        st.error(TOOLS_TEXT[language()]["bad_amount"], icon=":material/error:")
        return None


def this_year():
    return current_tax_year() if current_tax_year() in SLABS else max(SLABS)


def tax_year(key):
    years = sorted(SLABS, reverse=True)
    return st.radio(TOOLS_TEXT[language()]["tax_year"], years, years.index(this_year()), key=key, horizontal=True)


def start(name, given=None, page=None):
    """Opens a tool on its own page, or at the end of the chat. page: None stays where the user is now.
    given: a sentence, or {field: rupees}, that fills in its form."""
    state = st.session_state
    page = bool(state.page) if page is None else page
    state.page = name if page else None
    state.opened_tools = state.get("opened_tools", 0) + 1
    if page:
        state.tools.setdefault(name, None)                      # not in the chat
    else:
        state.tools.pop(name, None)
        state.tools[name] = len(state.messages)                 # how many messages stand above it
    if not (isinstance(given, dict) and "read" in given):       # papers from the chat: the answer above the form is read first
        state.opened = name
    if given:
        state[f"prefill-{name}"] = given
    st.rerun()


def close(name):
    state = st.session_state
    state.tools.pop(name, None)
    state.page = None if state.page == name else state.page
    for key in (f"result-{name}", f"filled-{name}", f"prefill-{name}", *{"traps": ("trap", "trap-messages"), "map": ("map-messages", "map-marked"), "return": ("papers",), "file": ("file-step",), "folder": ("folder", "papers")}.get(name, ())):
        state.pop(key, None)


def calculated(name, go):
    """True from the first press of Calculate on, so that the result stays on the screen while the chat goes on."""
    if go:
        st.session_state[f"result-{name}"] = True
    return f"result-{name}" in st.session_state


TRAP_YEARLY = ("bonus", "rent", "business", "zakat", "tuition")         # the trap finder asks for these by the year


def fill_in(t, name, fields, period="monthly", private=True, opened=True):
    """Fills a form from a sentence, a voice note or photos. fields: {what it is: (label, key of the widget)}. The user then checks the form."""
    state, note = st.session_state, f"filled-{name}"
    with st.expander(t["fill_title"], icon=":material/photo_camera:", expanded=opened and note not in state), st.form(f"fill-{name}", clear_on_submit=True, border=False):
        said = st.text_input(t["fill_say"], placeholder=t["fill_examples"].get(name, t["fill_examples"]["budget"]), key=f"fill-text-{name}")
        files = st.file_uploader(t["fill_files"], [s[1:] for s in SUPPORTED if s != ".csv"], accept_multiple_files=True, key=f"fill-files-{name}")
        audio = None if private else st.audio_input(t["fill_voice"], key=f"fill-voice-{name}")
        st.caption(t["fill_private"] if private else t["fill_note"])
        go = st.form_submit_button(t["fill_go"], icon=":material/edit:")
    given = state.pop(f"prefill-{name}", None)
    if go or given:
        with st.spinner(t["fill_reading"]):
            read = (given["read"] if isinstance(given, dict) and "read" in given else {"found": given, "unplaced": [], "failed": [], "heard": ""} if isinstance(given, dict)
                    else _read_into(t, name, set(fields), period, given or said, files, audio))
        for what, value in read["found"].items():
            state[fields[what][1]] = value if what == "children" else f"{value:,}"
        if name in ("return", "return-income") and read.get("year"):
            state["return-year"] = read["year"]
        state["fill-round"] = read["round"] = state.get("fill-round", 0) + 1       # an answer to an earlier question is not used again
        state[note] = read
        state.pop(f"result-{name}", None)
        if given and name == "return":                                      # papers from the chat: the ways to save are shown at once
            state["result-return"] = True
        st.rerun()
    if not (read := state.get(note)):
        return
    if read["heard"]:
        st.markdown(f"{t['fill_heard']} *{read['heard']}*")
    if read["found"]:
        st.success(t["fill_done"].format(items=", ".join(f"{fields[what][0]}: {value:,}" for what, value in read["found"].items())), icon=":material/check_circle:")
    for file in read["failed"]:
        st.warning(t["fill_failed"].format(file=file), icon=":material/warning:")
    income = next((f for f in ("rent", "other") if f in fields), None)
    for n, (words, value) in enumerate(read["unplaced"]):
        asked = f"{name}-{read['round']}-{len(read['unplaced'])}-{n}"
        if income and fill.is_rent(words):
            said = fill.period_of(words)
            choice = st.radio(t["rent_which"].format(n=value), [*([said] if said else ["monthly", "yearly"]), "paid"], None, format_func=t["rent_choices"].get, key=f"fill-rent-{asked}")
            if choice:
                read["unplaced"].pop(n)
                if what := income if choice != "paid" else "home" if "home" in fields else None:
                    read["found"][what] = read["found"].get(what, 0) + (value * 12 if "monthly" in (choice, said) else value)       # both forms ask for a year
                    state[fields[what][1]] = f"{read['found'][what]:,}"
                else:
                    read["household"] = [*read.get("household", []), (words, value)]
                st.rerun()
            continue
        choice = st.selectbox(t["fill_which"].format(n=value, words=words), [*(f for f in fields if f != "children"), "skip"], None,
                              format_func=lambda f: t["fill_skip"] if f == "skip" else fields[f][0], key=f"fill-which-{asked}")
        if choice == "skip":
            read["unplaced"].pop(n)
            st.rerun()
        if choice:
            read["unplaced"].pop(n)
            read["found"][choice] = read["found"].get(choice, 0) + value
            state[fields[choice][1]] = f"{read['found'][choice]:,}"
            if choice in fill.WORDS and memory.ready() and (word := learning.learn_word(words, choice)):
                st.toast(t["word_learned"].format(word=word, field=fields[choice][0]), icon=":material/school:")
            st.rerun()
    if read.get("household"):
        st.info(t["fill_household"].format(items=", ".join(words for words, _ in read["household"]), budget=t["return"]["spent_heading"] if name.startswith("return") else t["spending_heading"] if name.startswith("budget") else t["names"]["budget"][0]), icon=":material/info:")
    if read.get("slips"):
        st.caption(t["return_slips"].format(n=read["slips"]))
    if not read["found"] and not read["failed"] and not read["unplaced"] and not read.get("household"):
        st.warning(t["fill_nothing"], icon=":material/warning:")


def _read_into(t, name, fields, period, said, files, audio):
    read = {"found": {}, "unplaced": [], "failed": [], "heard": ""}
    if audio:
        try:
            read["heard"] = voice.transcribe(audio.getvalue(), language=language(), hint=voice.FORM_HINT)
        except Exception:                          # the online service refused or is offline; the photos and the sentence still count
            read["failed"].append(t["fill_voice"])

    def add(found, unplaced):
        for what, value in found.items():
            what = "other" if what in ("rent", "business") and "other" in fields else what              # one field of the trap finder holds both
            read["found"][what] = read["found"].get(what, 0) + value
        read["unplaced"] += unplaced

    slips = []
    sides = name == "offers"                       # two salaries: the first file or half of the sentence is the first one
    for n, file in enumerate(files or []):
        try:
            text = read_text(file.name, file.getvalue())
        except Exception:                          # a damaged or unreadable file
            read["failed"].append(file.name)
            continue
        found, unplaced = fill.read_paper(text, {"salary", "bonus"} if sides else fields, period, slip_model.read)
        if not found and not unplaced:
            read["failed"].append(file.name)
        if name in ("return", "return-income") and "salary" in found:                             # already turned into a year, so slips of several months are not added up
            slip = fill.read_slip(text, slip_model.read)
            slips.append(({**found}, slip["salary_period"] == "yearly", tax_year_of(*slip["month"]) if slip["month"] else None))
            continue
        add({f"{what}{min(n, 1)}": value for what, value in found.items()} if sides else found, unplaced)
    whole_year = [slip for slip in slips if slip[1]]                         # a certificate for the year says more than the slip of one month
    chosen = whole_year or slips
    years = {year for *_, year in chosen if year in SLABS}
    read["year"] = max(years) if years else None
    chosen = [slip for slip, _, year in chosen if year in (read["year"], None)]
    for what in ("salary", "tax"):
        if values := [slip[what] for slip in chosen if what in slip]:
            read["found"][what] = round(sum(values) / len(values))
    read["slips"] = 0 if whole_year else len(chosen)
    earned = [slip["salary"] for slip, *_ in slips]
    read["differ"] = bool(earned) and max(earned) > 1.3 * min(earned)
    for text in filter(None, (said, read["heard"])):
        if sides:
            for n, half in enumerate(fill.two_halves(text)):
                found, unplaced = fill.read_sentence(half, {"salary", "bonus"})
                if "salary" not in found and unplaced:
                    found["salary"] = unplaced.pop(0)[1]
                add({f"{what}{n}": value for what, value in found.items()}, unplaced)
        else:
            add(*fill.read_sentence(text, fields | {"rent", "business"}, period, TRAP_YEARLY) if name == "traps" else fill.read_sentence(text, fields, period))
        if "children" in fields and (m := fill.CHILDREN.search(text)):
            read["found"]["children"] = min(20, int(m[1]))
    if not {"food", "transport"} & fields:
        read["household"] = [item for item in read["unplaced"] if fill.is_household(item[0]) or (fill.is_rent(item[0]) and (fill.is_paid(item[0]) or not {"other", "rent"} & fields))]
        read["unplaced"] = [item for item in read["unplaced"] if item not in read["household"]]
    return read


def menu():
    """The tools as buttons on the start page."""
    t = TOOLS_TEXT[language()]

    def card(place, name):
        title, hint = t["names"][name]
        if place.button(f"**{title}**  \n{hint}", key=f"tool-{name}", icon=f":material/{ICONS[name]}:", width="stretch"):
            start(name, page=True)
    with st.container(key="tools-check"):
        st.subheader(t["groups"]["check"], anchor=False)
        card(st, "folder")
        card(st, "file")
        for column, name in zip([*st.columns(2), *st.columns(2)], ("return", "year", "payroll", "letter")):
            card(column, name)
    with st.container(key="tools-plan"):
        st.subheader(t["groups"]["plan"], anchor=False)
        card(st, "traps")
        for column, name in zip([*st.columns(2), *st.columns(2)], ("budget", "savings", "offers", "simulator")):
            card(column, name)
    with st.container(key="tools-law"):
        st.subheader(t["groups"]["law"], anchor=False)
        card(st, "news")
        for column, name in zip([*st.columns(2), *st.columns(2)], ("pay", "notice", "changes", "map")):
            card(column, name)
    with st.container(key="tools-smart"):
        st.subheader(t["groups"]["smart"], anchor=False)
        for column, name in zip(st.columns(2), ("meaning",) if os.environ.get("TAX_APP_ONLINE") else ("meaning", "learned")):
            card(column, name)


def picker():
    """The same tools as a short list, above the question box of a chat and at the top of a tool's page."""
    t = TOOLS_TEXT[language()]
    with st.popover(t["all_tools"], icon=":material/apps:", key=f"more-{st.session_state.get('opened_tools', 0)}"):        # a new key closes the list after a choice
        for group, names in GROUPS.items():
            st.caption(t["groups"][group])
            for name in names:
                if name != "learned" or not os.environ.get("TAX_APP_ONLINE"):
                    if st.button(t["names"][name][0], key=f"tool-{name}", icon=f":material/{ICONS[name]}:", width="stretch", type="tertiary"):
                        start(name, page=True)


def show(name, private):
    t = TOOLS_TEXT[language()]
    title, hint = t["names"][name]
    state = st.session_state
    if state.page == name:
        with st.container(horizontal=True):
            if st.button(t["back_to_chat"], key=f"back-{name}", icon=":material/arrow_back:", type="primary"):
                state.page = None                               # the figures stay for the next time
                st.rerun()
            if st.button(t["show_in_chat"], key=f"chat-{name}", icon=":material/forum:"):
                start(name, page=False)
            picker()
        st.header(title, anchor=False)
    else:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.header(title, anchor=False)
            if st.button(t["own_page"], key=f"page-{name}", icon=":material/open_in_full:"):
                start(name, page=True)
            if st.button(t["close"], key=f"close-{name}", icon=":material/close:"):
                close(name)
                st.rerun()
    st.markdown(hint)
    SCREENS[name](t, private)


# ---------- The law, with simple words above it ----------

def simple_words(said, title="simple"):
    """said: (english, roman urdu, urdu) lists of points. Always in two languages: the page's own, and English or Roman Urdu beside it."""
    shown = ("urdu", "english") if language() == "urdu" else ("english", "roman_urdu")
    st.html('<div class="simple">' + "".join(
        f'<div dir="{"rtl" if name == "urdu" else "ltr"}"><b>{TOOLS_TEXT[name][title]}</b><ul>{"".join(f"<li>{html.escape(point)}</li>" for point in said[pay_items.LANGUAGES.index(name)])}</ul></div>'
        for name in shown) + "</div>")


def law_words(passage, key, seen=None):
    """A part of the law: first what it means, then its own words. seen: points already shown nearby, which are not repeated."""
    t, state, seen = TOOLS_TEXT[language()], st.session_state, set() if seen is None else seen
    points = plain_words.points(passage)
    new = [point for point in points if point not in seen]
    seen.update(new)
    if new:
        simple_words(list(zip(*new)))
    elif not points and (said := state.get(f"simple-{passage['chunk_id']}")):
        simple_words(said)
        st.caption(t["simple_model"])
    elif not points:
        st.caption(t["simple_none"])
        if not state.get("private", True) and st.button(t["simple_ask"], key=f"explain-{key}", icon=":material/lightbulb:"):
            try:
                with st.spinner(""):
                    state[f"simple-{passage['chunk_id']}"] = explain_simply(passage)
            except Exception:                      # the online service refused or is offline; the law's own words are still there
                st.error(t["simple_failed"], icon=":material/error:")
            else:
                st.rerun()
    text = passage["text"].split("\n", 1)[-1]
    before, line, after = text.partition(passage["key_line"]) if passage.get("key_line") else (text, "", "")
    st.html(f'<p class="passage">{html.escape(before)}<mark>{html.escape(line)}</mark>{html.escape(after)}</p>')


def pay_law_words(item):
    """An item of pay: what it means for the tax, the words of the law around it, and what those words mean."""
    simple_words([[text] for text in item.text])
    passage = pay_items.passage(item)
    around = passage["text"].split("\n", 1)[-1]
    at = around.find(passage["key_line"])
    before, line, after = around[max(0, at - 200):at], passage["key_line"], around[at + len(passage["key_line"]):][:200]
    st.html(f'<p class="passage">... {html.escape(before)}<mark>{html.escape(line)}</mark>{html.escape(after)} ...</p>')
    simple_words([[text] for text in pay_law.SAYS[item.name]], "law_says")
    st.markdown(f"[{passage['section']}]({passage['url']}{'#page=' + str(passage['page']) if passage['page'] else ''})")


def _from_slip(t, private):
    """The allowances page, for the person's own slip: every line, is it taxed, and the law."""
    words, state = t["pay"], st.session_state
    with st.expander(words["slip_title"], icon=":material/photo_camera:", expanded=True), st.form("pay-slip", clear_on_submit=True, border=False):
        said = st.text_input(t["fill_say"], placeholder=words["slip_example"], key="pay-slip-text")
        files = st.file_uploader(words["slip_files"], [s[1:] for s in SUPPORTED if s != ".csv"], accept_multiple_files=True, key="pay-slip-files")
        audio = None if private else st.audio_input(t["fill_voice"], key="pay-slip-voice")
        st.caption(t["fill_private"] if private else t["fill_note"])
        go = st.form_submit_button(words["slip_go"], icon=":material/search:")
    if go:
        texts, failed = [("", said)] if said.strip() else [], []
        with st.spinner(t["fill_reading"]):
            if audio:
                try:
                    heard = voice.transcribe(audio.getvalue(), language=language(), hint=voice.FORM_HINT)
                    texts.append((heard, heard))
                except Exception:                      # the online service refused or is offline; the files and the sentence still count
                    failed.append(t["fill_voice"])
            for file in files or []:
                try:
                    texts.append((file.name, read_text(file.name, file.getvalue())))
                except Exception:                      # a damaged or unreadable file
                    failed.append(file.name)
        state["pay-slip-read"] = [(name, *slip_items.read(text)) for name, text in texts], failed
    read, failed = state.get("pay-slip-read", ([], []))
    for file in failed:
        st.warning(t["fill_failed"].format(file=_plain(file)), icon=":material/warning:")
    for n, (name, lines, unknown) in enumerate(read):
        with st.container(border=True, key=f"pay-slip-{n}"):
            if name:
                st.markdown(f"**{_plain(name)}**")
            _slip_lines(t, n, lines, unknown)


def _slip_lines(t, n, lines, unknown):
    words, place = t["pay"], pay_items.LANGUAGES.index(language())
    if not lines:
        st.info(words["slip_none"], icon=":material/info:")
    else:
        said = []
        for at, name in enumerate(pay_items.LANGUAGES):
            w = TOOLS_TEXT[name]["pay"]
            kinds = {kind: ", ".join(f"{line.item.title[at]} (Rs {line.amount:,})" for line in lines if line.item and line.item.kind == kind) for kind in ("taxed", "partly", "free")}
            points = [w["slip_kinds"][kind].format(items=items) for kind, items in kinds.items() if items]
            if split := slip_items.medical(lines):
                points.append(w["slip_medical"].format(free=split[0], taxed=split[1]))
            if taken := ", ".join(f"{w['taken'][line.taken][0]} (Rs {line.amount:,})" for line in lines if line.taken):
                points.append(w["slip_kinds"]["taken"].format(items=taken))
            said.append(points)
        simple_words(said)
        st.markdown(f"**{words['slip_each']}**")
    colours = {"taxed": "red", "partly": "orange", "free": "green"}
    for i, line in enumerate(lines):
        badge = f":{colours[line.item.kind]}-badge[{words['kinds'][line.item.kind]}]" if line.item else f":blue-badge[{words['slip_taken']}]"
        with st.expander(f"**{_plain(line.label)}**: {rs(line.amount)} {badge}"), st.container(key=f"ltr-pay-slip-{n}-{i}"):
            if line.item:
                st.markdown(f"**{line.item.title[place]}**")
                pay_law_words(line.item)
                continue
            simple_words([[TOOLS_TEXT[name]["pay"]["taken"][line.taken][1]] for name in pay_items.LANGUAGES])
            law = slip_items.LAW[line.taken]
            if passage := saving.law(law) if law else traps.law("later"):
                law_words(passage, f"slip-{n}-{i}")
                st.markdown(f"[{passage['section']}]({passage['url']}#page={passage['page']})")
    if unknown:
        st.warning(words["slip_unknown"].format(items=", ".join(f"{_plain(line.label)} (Rs {line.amount:,})" for line in unknown[:10])), icon=":material/help:")


def allowances(t, private):
    """Everything that can stand on a salary slip: is it taxed, in simple words, and the words of the law."""
    words, place = t["pay"], pay_items.LANGUAGES.index(language())
    _from_slip(t, private)
    typed = st.text_input(words["find"], placeholder=words["example"], key="pay-find", max_chars=100).strip()
    asked = pay_items.named(typed) or [i for items in pay_items.ITEMS.values() for i in items if typed and i.name in pay_items.found() and typed.lower() in " ".join(i.title).lower()]
    if typed and not asked:
        st.info(words["none"], icon=":material/info:")
    colours = {"taxed": "red", "partly": "orange", "free": "green"}

    def show_items(items):
        for item in items:
            with st.expander(f"**{item.title[place]}** :{colours[item.kind]}-badge[{words['kinds'][item.kind]}]", expanded=len(items) == 1), st.container(key=f"ltr-pay-{item.name}"):
                pay_law_words(item)
    if asked:
        show_items(asked)
    else:
        for tab, (group, items) in zip(st.tabs([title[place] for title in pay_items.GROUPS.values()]), pay_items.ITEMS.items()):
            with tab:
                show_items([i for i in items if i.name in pay_items.found()])
    st.caption(words["note"])


# ---------- Salaries ----------

def offers(t, private):
    fill_in(t, "offers", {f"{what}{n}": (f"{t[side]}, {t[label]}", f"offer-{what}-{n}") for n, side in enumerate(("first", "second")) for what, label in (("salary", "monthly_salary"), ("bonus", "yearly_bonus"))}, private=private)
    with st.form("offers"):
        year, typed = tax_year("offers-year"), {}
        for n, (column, name) in enumerate(zip(st.columns(2), ("first", "second"))):
            with column:
                st.markdown(f"**{t[name]}**")
                typed[f"salary{n}"] = st.text_input(t["monthly_salary"], key=f"offer-salary-{n}", placeholder="150,000")
                typed[f"bonus{n}"] = st.text_input(t["yearly_bonus"], key=f"offer-bonus-{n}", placeholder="0")
        go = st.form_submit_button(t["calculate"], type="primary")
    if not calculated("offers", go) or not (a := amounts(typed)):
        return
    if not a["salary0"] or not a["salary1"]:
        st.error(t["bad_amount"], icon=":material/error:")
        return
    both = [planner.offer(a[f"salary{n}"], a[f"bonus{n}"], year) for n in (0, 1)]
    gap = both[1].take_home - both[0].take_home
    st.success(t["offer_result"].format(better=t["order"][gap > 0], month=abs(gap), year=abs((both[1].yearly - both[1].tax) - (both[0].yearly - both[0].tax)))
               if gap else t["offer_same"], icon=":material/check_circle:")
    for column, name, o in zip(st.columns(2), ("first", "second"), both):
        with column, st.container(border=True):
            st.metric(f"{t[name]}: {t['take_home']}", rs(o.take_home))
            st.markdown(f"{t['tax_year_total']}: **{rs(o.tax)}**  \n{t['share']}: **{100 * o.tax / o.yearly:.1f}%**")


def savings(t, private):
    """Everything in the Ordinance that lowers the tax of a salaried person, with the amount it saves and the words of the law."""
    words, income = t["lower"], t["return"]["income"]
    parts = {"salary": {"yearly_salary": t["yearly_salary"], "basic": words["basic"], "medical": words["medical"]},
             "paid": {**{name: t[name] for name in planner.LOWERS_TAX}, "house_loan": words["house_loan"]},
             "other": {name: income[name] for name in ("rent", "rent_costs", "business", "business_costs")},
             "taken": {name: income[name] for name in ("tax", "other_tax")}}
    fill_in(t, "savings", {**{"salary" if name == "yearly_salary" else name: (label, f"saving-{name}") for part in parts.values() for name, label in part.items()},
                           "children": (t["children"], "saving-children")}, "yearly", private)
    year, typed = tax_year("savings-year"), {}
    for part, names in parts.items():
        with st.container(border=True, key=f"savings-part-{part}"):
            st.markdown(f"**{words['parts'][part]}**")
            columns = st.columns(2)
            for n, (name, label) in enumerate(names.items()):
                typed[name] = columns[n % 2].text_input(label, key=f"saving-{name}", placeholder="0")
            if part == "paid":
                children = columns[1].number_input(t["children"], 0, 20, key="saving-children")
            if part in words["part_notes"]:
                st.caption(words["part_notes"][part])
    go = st.button(t["calculate"], type="primary", key="savings-go")
    if calculated("savings", go) and (a := amounts(typed)):
        a["salary"] = a.pop("yearly_salary")
        if not a["salary"]:
            st.error(t["bad_amount"], icon=":material/error:")
            return
        s = saving.lowered(year, a, children)
        for column, label, value in zip(st.columns(3), ("before", "after", "saved"), (s.before, s.after, s.before - s.after)):
            column.metric(t[label], rs(value))
        if a["tax"] or a["other_tax"]:
            st.info(f"{t['refund'] if s.balance < 0 else t['figures']['balance']}: **{rs(abs(s.balance))}**", icon=":material/receipt_long:")
        if a["medical"] and not a["basic"]:
            st.warning(words["need_basic"], icon=":material/warning:")
        limits = {"zakat": t["no_limit"], "tuition": t["tuition_limit"], "rent": words["rent_limit"], "business": words["business_limit"], **{name: rs(n) for name, n in s.most.items()}}
        st.table([dict(zip(t["savings_table"], (words["rows"][name], rs(s.saved[name]), limits[name], rs(s.more[name]) if name in s.more else "–", words["law"][name]))) for name in saving.LOWERS], hide_index=True)
    if not planner.limits_are_current():
        st.warning(t["old_limits"], icon=":material/warning:")
    st.caption(t["savings_note"])
    st.subheader(words["law_title"], anchor=False)
    simple_words([TOOLS_TEXT[name]["lower"]["law_intro"] for name in pay_items.LANGUAGES])
    for name in (*saving.LOWERS, "withheld", "no_help"):
        if not (passage := saving.law(name)):
            continue
        title = f"**{words['rows'][name]}** ({words['law'][name]})"
        if name == "medical":
            with st.expander(title), st.container(key="ltr-law-savings-medical"):
                pay_law_words(next(i for i in pay_items.ITEMS["cash"] if i.name == "medical"))
        else:
            _passage(t, passage, f"savings-{name}", title)


# ---------- A monthly budget ----------

def budget(t, private):
    groups = {group: {name: (label, f"budget-{name}") for name, label in t[group].items()} for group in ("spending", "lowers_tax_items")}
    children = {"children": (t["children"], "budget-children")}
    fill_in(t, "budget", {"salary": (t["monthly_salary"], "budget-salary"), "goal": (t["goal"], "budget-goal"), **children, **groups["spending"], **groups["lowers_tax_items"]}, private=private)
    year = tax_year("budget-year")
    left, right = st.columns(2)
    typed = {"salary": left.text_input(t["monthly_salary"], key="budget-salary", placeholder="150,000"),
             "goal": right.text_input(t["goal"], key="budget-goal", placeholder="0")}
    for part, heading, group in (("spent", t["spending_heading"], "spending"), ("lowers", t["lowers_tax"], "lowers_tax_items")):
        with st.container(border=True, key=f"budget-part-{part}"):
            st.markdown(f"**{heading}**")
            fill_in(t, f"budget-{part}", groups[group] | (children if part == "lowers" else {}), private=private, opened=False)
            columns = st.columns(2)
            for n, (name, label) in enumerate(t[group].items()):
                typed[name] = columns[n % 2].text_input(label, key=f"budget-{name}", placeholder="0")
            if part == "lowers":
                number = st.number_input(t["children"], 0, 20, key="budget-children")
    go = st.button(t["calculate"], type="primary", key="budget-go")
    if calculated("budget", go) and (a := amounts(typed)):
        salary, goal = a.pop("salary"), a.pop("goal")
        if not salary:
            st.error(t["bad_amount"], icon=":material/error:")
            return
        b = planner.budget(salary, a, goal, year, number)
        for column, label, value in zip(st.columns(3), ("take_home", "spent", "left"), (b.take_home, b.spent, b.left)):
            column.metric(t[label], rs(value))
        if b.left >= goal:
            st.success(t["budget_fits"].format(n=b.left - goal), icon=":material/check_circle:")
        else:
            st.warning(t["budget_short"].format(n=goal - b.left, needed=b.needed), icon=":material/warning:")
        if lower := [t["lowers_tax_items"][name] for name in planner.LOWERS_TAX if getattr(b.saved, name)]:
            st.info(t["budget_tax"].format(n=b.saved.before - b.saved.after, items=", ".join(lower)), icon=":material/savings:")
        labels = {**t["spending"], **t["lowers_tax_items"]}
        _budget_chart(t, {t["tax_word"]: salary - b.take_home, **{labels[name]: value for name, value in a.items() if value}, t["left"]: max(0, b.left)}, salary)
        st.caption(t["budget_note"])


def _budget_chart(t, parts, salary):
    """Where the salary goes: the tax first, then the largest expense first, then what is left."""
    tax, *spending, left = parts.items()
    order = [tax, *sorted(spending, key=lambda p: -p[1]), left]
    data = pd.DataFrame([{"part": name, "rs": value, "text": f"{rs(value)} ({value / salary:.0%})", "tax": name == tax[0]} for name, value in order])
    bars = alt.Chart(data).encode(y=alt.Y("part:N", sort=list(data["part"]), title=None, axis=alt.Axis(labelLimit=220)),
                                  x=alt.X("rs:Q", title=None, axis=None, scale=alt.Scale(domain=[0, int(data["rs"].max() * 1.35) or 1])),
                                  tooltip=[alt.Tooltip("part:N", title=" "), alt.Tooltip("text:N", title="Rs")])
    st.altair_chart((bars.mark_bar(cornerRadiusEnd=4, size=18).encode(color=alt.condition("datum.tax", alt.value(COLOURS["tax"]), alt.value(COLOURS["kept"])))
                     + bars.mark_text(align="left", dx=6, color=COLOURS["text"], fontSize=13).encode(text="text:N")).properties(height=34 * len(data) + 10))


def simulator(t, private):
    """Change the slabs and see what happens to the tax."""
    st.info(t["sim_note"], icon=":material/science:")
    year = tax_year("sim-year")
    start = pd.DataFrame([(low, rate) for low, _, rate in SLABS[year]], columns=["above", "rate"])
    left, right = st.columns([2, 1])
    with left:
        table = st.data_editor(start, key=f"sim-slabs-{year}", num_rows="dynamic", hide_index=True, width="stretch", column_config={
            "above": st.column_config.NumberColumn(t["sim_above"], min_value=0, step=1, format="localized", required=True),
            "rate": st.column_config.NumberColumn(t["sim_rate"], min_value=0, max_value=100, step=0.5, format="%g%%", required=True)})
    with right:
        a = amounts({"salary": st.text_input(t["monthly_salary"], "200,000", key="sim-salary")})
    if a is None:
        return
    if not a["salary"]:
        st.error(t["bad_amount"], icon=":material/error:")
        return
    try:
        slabs = planner.check_slabs([(int(row.above), float(row.rate)) for row in table.dropna().itertuples()])
    except planner.SlabError as error:
        st.error(t["sim_errors"][error.args[0]], icon=":material/error:")
        return

    def both(monthly):
        return round(calculate_tax(monthly * 12, year).total_tax / 12), round(planner.tax_with(slabs, monthly * 12, year) / 12)

    now, then = both(a["salary"])
    for column, label, value in zip(st.columns(3), ("sim_now", "sim_then", "sim_change"), (rs(now), rs(then), f"Rs {then - now:+,}")):
        column.metric(t[label], value)
    points = sorted({*range(0, 1_000_001, 25_000), *([a["salary"]] if a["salary"] <= 1_000_000 else [])})
    data = pd.DataFrame([{"salary": m, "kind": t[kind], "rs": value} for m in points for kind, value in zip(("sim_now", "sim_then"), both(m))])
    kinds = [t["sim_now"], t["sim_then"]]
    st.altair_chart(alt.Chart(data).mark_line(strokeWidth=2).encode(
        x=alt.X("salary:Q", title=t["monthly_salary"], axis=alt.Axis(format=",.0f", tickCount=6)),
        y=alt.Y("rs:Q", title=t["sim_axis"], axis=alt.Axis(format=",.0f", tickCount=5)),
        color=alt.Color("kind:N", sort=kinds, title=None, legend=alt.Legend(orient="top", labelLimit=300), scale=alt.Scale(domain=kinds, range=[COLOURS["kept"], COLOURS["tax"]])),
        strokeDash=alt.StrokeDash("kind:N", sort=kinds, legend=None, scale=alt.Scale(domain=kinds, range=[[1, 0], [6, 4]])),
        tooltip=[alt.Tooltip("salary:Q", title=t["monthly_salary"], format=","), alt.Tooltip("kind:N", title=" "), alt.Tooltip("rs:Q", title="Rs", format=",")]).properties(height=300))
    st.table([dict(zip(t["sim_table"], (f"{m:,}", f"{x:,}", f"{y:,}", f"{y - x:+,}"))) for m in (50_000, 100_000, 150_000, 200_000, 300_000, 500_000, 1_000_000) for x, y in [both(m)]], hide_index=True)


# ---------- Traps in the law ----------

def trap_finder(t, private):
    """Leaves the report in session_state["trap"] for the chat below it (ask_about_traps in app.py)."""
    words, state = t["trap"], st.session_state
    fill_in(t, "traps", {"salary": (t["monthly_salary"], "trap-salary"), "bonus": (t["yearly_bonus"], "trap-bonus"), "children": (t["children"], "trap-children"),
                         **{name: (words[name], f"trap-{name}") for name in ("other", "zakat", "tuition")}}, private=private)
    with st.form("traps"):
        year = tax_year("trap-year")
        columns = st.columns(2)
        labels = {"salary": t["monthly_salary"], "bonus": t["yearly_bonus"], "other": words["other"], "zakat": words["zakat"], "tuition": words["tuition"]}
        typed = {name: columns[n % 2].text_input(label, key=f"trap-{name}", placeholder="0", help=words["other_help"] if name == "other" else None)
                 for n, (name, label) in enumerate(labels.items())}
        children = columns[1].number_input(t["children"], 0, 20, key="trap-children")
        go = st.form_submit_button(words["find"], type="primary")
    if go:
        state.pop("trap", None)
        if (a := amounts(typed)) and a["salary"]:
            bonus = a.pop("bonus")
            state["trap"] = traps.report(traps.Facts(year, **a | {"salary": a["salary"] * 12 + bonus}, children=children), bonus), bonus
        elif a:
            st.error(t["bad_amount"], icon=":material/error:")
    if "trap" not in state:
        st.caption(words["note"])
        return
    r, _ = state["trap"]
    ahead = {x.what: x for x in r.ahead}
    space = [rs(ahead[what].last - getattr(r.facts, what)) if what in ahead else words["no_trap"] for what in ("salary", "other")]
    for column, label, value in zip([*st.columns(2), *st.columns(2)], words["metrics"], (rs(r.tax.total), rs(r.in_hand), *space)):
        column.metric(label, value)
    (st.error if r.inside else st.success)(trap_chat.position(t, r), icon=":material/crisis_alert:" if r.inside else ":material/check_circle:")
    if not r.inside:
        st.markdown("\n".join(f"- {line}" for line in trap_chat.room(t, r)))
    st.subheader(words["steps_title"], anchor=False)
    simple_words(trap_chat.steps(r))
    if found := trap_chat.legal_ways(r):
        st.subheader(words["ways_title" if r.inside else "less_title"], anchor=False)
        if r.inside and not r.ways:
            st.markdown(words["no_way"])
        for name, said, passage in found:
            with st.container(border=True, key=f"trap-way-{name}"):
                st.markdown(f"**{words['way_names'][name]}**")
                for shown in ("urdu", "english") if language() == "urdu" else ("english", "roman_urdu"):
                    st.markdown(said[shown])
                if passage:
                    st.markdown(f":material/open_in_new: [{words['fbr_page'].format(section=passage['section'].split('.')[0], page=passage['page'])}]({passage['url']}#page={passage['page']})")
        st.caption(words["ways_note"])
    if shown := next(iter(r.inside or sorted(r.ahead, key=lambda x: x.last - getattr(r.facts, x.what))), None):
        _trap_chart(words, r, shown)
        st.markdown(words["rules"][shown.rule])
        if passage := traps.law(shown.rule):
            _passage(t, passage, "traps")
    st.subheader(words["lowest_title"], anchor=False)
    simple_words([[trap_chat.lowest(TOOLS_TEXT[name], r)] for name in pay_items.LANGUAGES])
    st.caption(words["note"])


def _trap_chart(words, r, trap):
    """What is left in hand around the trap, as one amount grows."""
    here, name = getattr(r.facts, trap.what), words["what"][trap.what]
    side = max(trap.until - trap.last, 1000)
    low, high = max(0, min(here, trap.last - side)), max(here, trap.until + side)
    points = sorted({*range(low, high + 1, max(1, (high - low) // 60)), trap.last, trap.last + 1, here})
    data = pd.DataFrame([{"x": x, "rs": traps.in_hand(replace(r.facts, **{trap.what: x}))} for x in points])
    axes = dict(x=alt.X("x:Q", title=f"{name}, {words['chart'][1]}", scale=alt.Scale(domain=[low, high], nice=False), axis=alt.Axis(format=",.0f", tickCount=5)),
                y=alt.Y("rs:Q", title=words["chart"][0], scale=alt.Scale(zero=False), axis=alt.Axis(format=",.0f", tickCount=5)),
                tooltip=[alt.Tooltip("x:Q", title=name, format=","), alt.Tooltip("rs:Q", title=words["chart"][0], format=",")])
    line = alt.Chart(data).mark_line(strokeWidth=2.5, color=COLOURS["kept"]).encode(**axes)
    drop = alt.Chart(data[data.x.isin([trap.last, trap.last + 1])]).mark_line(strokeWidth=4, color=COLOURS["removed"]).encode(**axes)
    you = alt.Chart(data[data.x == here].assign(you=words["chart"][2])).encode(**axes)
    st.altair_chart((line + drop + you.mark_point(size=110, filled=True, opacity=1, color=COLOURS["text"])
                     + you.mark_text(dy=-16, fontSize=14, fontWeight="bold", color=COLOURS["text"]).encode(text="you:N")).properties(height=300))
    st.caption(words["chart_note"].format(what=name))


def _passage(t, passage, where, title=None):
    with st.expander(title or t["notice_law"].format(section=passage["section"])), st.container(key=f"ltr-law-{where}-{passage['chunk_id']}"):
        law_words(passage, f"{where}-{passage['chunk_id']}")
        st.markdown(f"[{t['open_page'].format(n=passage['page'])}]({passage['url']}#page={passage['page']})")


# ---------- A letter to the employer ----------

def letter(t, private):
    fill_in(t, "letter", {"salary": (t["monthly_salary"], "letter-salary"), "tax": (t["letter_deducted"], "letter-tax")}, private=private)
    facts = st.session_state.get("facts")
    part = {"monthly": 1, "yearly": 12}
    known = lambda amount, period: f"{round(amount / part[period]):,}" if facts and amount is not None and period in part else ""
    year = tax_year("letter-year")
    names, columns = MONTHS[language()], st.columns(3)
    salary = columns[0].text_input(t["monthly_salary"], known(facts and facts.salary, facts and facts.salary_period), key="letter-salary", placeholder="300,000")
    deducted = columns[1].text_input(t["letter_deducted"], known(facts and facts.tax_deducted, facts and facts.tax_period), key="letter-tax", placeholder="45,000")
    month = columns[2].selectbox(t["letter_month"], range(12), ((facts and facts.month or date.today().month) - 7) % 12, format_func=names.__getitem__, key="letter-month")
    if not salary.strip() or not deducted.strip() or not (a := amounts({"salary": salary, "deducted": deducted})):
        return
    if not a["salary"]:
        st.error(t["bad_amount"], icon=":material/error:")
        return
    text = planner.employer_letter(a["salary"], a["deducted"], year, MONTHS["english"][month])
    if not text:
        st.success(t["letter_right"], icon=":material/check_circle:")
        return
    gap = a["deducted"] - calculate_tax(a["salary"] * 12, year).monthly_tax
    st.warning(_result(t, planner.verdict(gap), gap, planner.cause(a["salary"], a["deducted"], year)), icon=":material/warning:")
    with st.container(key="ltr-letter"):
        st.code(text, language=None, wrap_lines=True)
    st.download_button(t["letter_download"], text, "letter-to-employer.txt", "text/plain", icon=":material/download:")
    st.caption(t["letter_note"])


# ---------- A notice from FBR ----------

def _day(day, name):
    day = date.fromisoformat(day)
    return f"{day.day} {MONTHS[name][(day.month - 7) % 12]} {day.year}"


def _news_points(notice):
    """What a notice means and what the app did with it, as (english, roman urdu, urdu) points for simple_words."""
    said, kind = [], news.meaning(notice)
    for name in pay_items.LANGUAGES:
        words, new = TOOLS_TEXT[name]["news"], notice.get("deadline")
        latest = news.deadline(notice["tax_year"])["deadline"] if kind == "replaced" else None
        points = [words["says"][kind].format(year=notice.get("tax_year"), day=new and _day(new, name), latest=latest and _day(latest, name))]
        if kind == "update":
            points.append(words["passed" if date.fromisoformat(new) < date.today() else "open_until"].format(day=_day(new, name)))
        said.append(points)
    return tuple(said)


def filing_date():
    """The last date to file, if FBR has extended it: shown beside answers and steps that name 30 September."""
    if notice := news.deadline():
        words = TOOLS_TEXT[language()]["news"]
        st.info(words["filing"].format(year=notice["tax_year"], day=_day(notice["deadline"], language()), number=_plain(notice["number"]), url=quote(notice["url"], safe=":/%")), icon=":material/campaign:")


def news_banner():
    """On the start page: a notice that the app found in the last days."""
    state, words = st.session_state, TOOLS_TEXT[language()]["news"]
    if (notice := news.newest()) and state.get("news-closed") != notice["id"]:
        with st.container(border=True, key="news-banner"):
            st.markdown(f":material/campaign: **{words['banner']}** {_plain(notice['title'])}  \n{_news_points(notice)[pay_items.LANGUAGES.index(language())][0]}")
            with st.container(horizontal=True):
                if st.button(words["banner_go"], key="news-open", type="primary"):
                    start("news", page=True)
                if st.button(words["banner_close"], key="news-hide"):
                    state["news-closed"] = notice["id"]
                    st.rerun()


def fbr_news(t, private):
    """FBR's own notices for salaried people: a picture, what it means, and what the app checked before it changed anything."""
    words = t["news"]
    st.markdown(words["hint"])
    if st.button(words["check_now"], key="news-check", icon=":material/refresh:"):
        try:
            with st.spinner(words["checking"]):
                news.check()
        except Exception:                                  # offline, or FBR's site is down or has changed
            st.error(words["offline"], icon=":material/cloud_off:")
    found = news.saved()
    if "checked" in found:
        st.caption(words["checked"].format(when=f"{datetime.fromisoformat(found['checked']):%d.%m.%Y, %H:%M}"))
    if not found["notices"]:
        st.info(words["none"], icon=":material/info:")
    colours = {"update": "green", "known": "green", "draft": "orange", "unsure": "red"}
    for n, notice in enumerate(found["notices"]):
        kind = news.meaning(notice)
        with st.container(border=True, key=f"news-{notice['id']}"):
            st.markdown(f"**{_plain(notice['title'])}** :{colours.get(kind, 'gray')}-badge[{words['states'][kind]}]  \n{_plain(notice['number'])}, {_day(notice['date'], language())}")
            simple_words(_news_points(notice))
            if checks := notice.get("checks"):
                st.markdown(f"**{words['checks_title']}**\n" + "\n".join(f"- :material/{'check_circle' if passed else 'cancel'}: {words['checks'][name]}" for name, passed in checks.items()))
            if picture := news.picture(notice):
                with st.expander(words["picture"], icon=":material/image:", expanded=n == 0):
                    st.image(picture, caption=words["marked"] if notice.get("deadline") else None)
            st.link_button(words["open"], notice["url"], icon=":material/open_in_new:")
    st.caption(words["note"].format(circulars=news.PAGES["circular"], sros=news.PAGES["sro"]))


def fbr_notice(t, private):
    state, kinds = st.session_state, list(notice.KINDS)
    st.caption(":material/lock: " + t["notice_private"])
    files = st.file_uploader(t["notice_file"], [s[1:] for s in SUPPORTED if s != ".csv"], key="notice-file", accept_multiple_files=True)
    if files and state.get("notice_name") != (name := " ".join(f.file_id for f in files)):
        try:
            with st.spinner(""):
                state.notice = notice.read("\n".join(read_text(f.name, f.getvalue()) for f in files))
        except Exception:                                   # whatever is wrong with the file, the kind can still be chosen by hand
            state.notice = notice.Notice()
        state.notice_name = name
    found = state.get("notice") or notice.Notice()
    if files and not found.section:
        st.warning(t["notice_unknown"], icon=":material/warning:")
    elif files:
        st.markdown(t["notice_check"])
    key = state.get("notice_name", "")                      # a new notice fills the fields again
    left, right = st.columns(2)
    section = left.selectbox(t["notice_kind"], kinds, kinds.index(found.section) if found.section else None,
                             format_func=lambda s: f"{t['notice_kinds'][notice.KINDS[s][0]][0]} ({s})", key=f"notice-kind-{key}")
    if not section:
        return
    year = right.selectbox(t["tax_year"], range(date.today().year + 1, 2014, -1), None if not found.tax_year else date.today().year + 1 - found.tax_year, key=f"notice-year-{key}")
    dated = left.date_input(t["notice_dated"], found.dated, key=f"notice-dated-{key}", format="DD/MM/YYYY")
    deadline = right.date_input(t["notice_deadline"], found.deadline, key=f"notice-deadline-{key}", format="DD/MM/YYYY")
    n = replace(found, section=section, cited=found.cited if section == found.section else "", dated=dated, deadline=deadline, tax_year=year)
    _, meaning, to_do = t["notice_kinds"][notice.KINDS[section][0]]
    if deadline:
        days = (deadline - date.today()).days
        text = t["days_left"].format(n=days) if days > 0 else t["last_day"] if days == 0 else t["days_late"].format(n=-days)
        (st.info if days > 7 else st.warning if days >= 0 else st.error)(text + (" " + t["deadline_law"] if found.from_law and deadline == found.deadline else ""), icon=":material/event:")
    st.subheader(t["notice_meaning"], anchor=False)
    st.markdown(meaning)
    st.markdown("\n".join(f"- {step}" for step in to_do))
    if passage := notice.law(section):
        _passage(t, passage, "notice")
    st.subheader(t["notice_reply"], anchor=False)
    stance = st.radio(t["notice_stance"], notice.STANCES, format_func=lambda s: t["stances"][s], horizontal=True, key="notice-stance")
    reason = st.text_area(t["notice_reason"], key="notice-reason", placeholder=t["notice_reason_hint"])
    letter = notice.reply(n, stance, reason)
    with st.container(key="ltr-reply"):
        st.code(letter, language=None, wrap_lines=True)
    st.download_button(t["notice_download"], letter, "reply-to-notice.txt", "text/plain", icon=":material/download:")
    st.warning(t["notice_note"], icon=":material/warning:")


# ---------- A whole year ----------

def _reason(t, cause):
    return "" if cause is None else t["causes"]["none"] if cause == "none" else t["causes"]["old"].format(year=cause)


def _result(t, kind, difference, cause):
    text = t["verdicts"][kind].format(n=abs(difference))
    return f"{text} ({_reason(t, cause)})" if cause is not None else text


def _chart(t, months, names):
    """Deducted beside due, month by month."""
    data = pd.DataFrame([{"month": names[m.number], "kind": kind, "rs": value} for m in months for kind, value in ((t["deducted"], m.deducted), (t["due"], m.due))])
    st.altair_chart(alt.Chart(data).mark_bar(cornerRadiusEnd=4, size=14).encode(
        x=alt.X("month:N", sort=names, title=None, axis=alt.Axis(labelAngle=-40)), xOffset=alt.XOffset("kind:N", sort=[t["deducted"], t["due"]]),
        y=alt.Y("rs:Q", title="Rs", axis=alt.Axis(format=",.0f", tickCount=5)),
        color=alt.Color("kind:N", sort=[t["deducted"], t["due"]], title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=[t["deducted"], t["due"]], range=[COLOURS["tax"], COLOURS["kept"]])),
        tooltip=[alt.Tooltip("month:N", title=" "), alt.Tooltip("kind:N", title="  "), alt.Tooltip("rs:Q", title="Rs", format=",")]).properties(height=280))


def whole_year(t, private):
    state, names = st.session_state, MONTHS[language()]
    state.setdefault("year_rows", [[None, None, None] for _ in range(12)])
    state.setdefault("year_table", 0)
    year = tax_year("whole-year")
    with st.expander(t["same_every_month"]), st.form("fill"):
        left, right = st.columns(2)
        typed = {"salary": left.text_input(t["monthly_salary"], placeholder="150,000"), "tax": right.text_input(t["monthly_tax"], placeholder="6,000")}
        if st.form_submit_button(t["fill"]) and (a := amounts(typed)) and a["salary"]:
            state.year_rows, state.year_table, state.year_result = [[a["salary"], None, a["tax"]] for _ in range(12)], state.year_table + 1, None
            st.rerun()
    files = st.file_uploader(t["slips"], [s[1:] for s in SUPPORTED if s != ".csv"], accept_multiple_files=True, key=f"slips-{state.year_table}")
    if files:
        _read_slips(files, year, private)
    for problem in state.pop("slip_problems", []):
        st.warning(problem, icon=":material/warning:")
    st.markdown(t["year_hint"])
    table = pd.DataFrame(state.year_rows, columns=t["year_table"][1:], dtype="Int64")
    table.insert(0, t["year_table"][0], names)
    number = st.column_config.NumberColumn(min_value=0, max_value=10 ** 9, step=1, format="localized")
    edited = st.data_editor(table, hide_index=True, disabled=[t["year_table"][0]], num_rows="fixed", height=460, placeholder="", key=f"year-{state.year_table}-{language()}",
                            column_config={name: number for name in t["year_table"][1:]})
    if st.button(t["check_year"], type="primary"):
        rows = [[None if pd.isna(v) else int(v) for v in row] for row in edited[t["year_table"][1:]].itertuples(index=False)]
        state.year_result = planner.year_check([(s, b or 0, d or 0) if s else None for s, b, d in rows], year), year
    if state.get("year_result") and state.year_result[1] == year:
        _year_result(t, state.year_result[0], year, names)


def _read_slips(files, year, private):
    state, failed, other = st.session_state, [], []
    t = TOOLS_TEXT[language()]
    rows = [list(row) for row in state.year_rows]
    with st.spinner(", ".join(f.name for f in files)):
        for file in files:
            try:
                pay = read_pay_file(file.name, file.getvalue(), private)
            except Exception:                      # a damaged file, or the online service refused; the user types these in
                failed.append(file.name)
                continue
            if pay.tax_year and pay.tax_year != year:
                other.append(file.name)
            elif not pay.month or not pay.salary or pay.salary_period != "monthly":
                failed.append(file.name)
            else:
                rows[(pay.month - 7) % 12] = [pay.salary, None, pay.tax_deducted]
    state.slip_problems = [t[key].format(files=", ".join(names)) for key, names in (("slip_failed", failed), ("slip_year", other)) if names]
    state.year_rows, state.year_table, state.year_result = rows, state.year_table + 1, None
    st.rerun()


def _year_result(t, result, year, names):
    if not result.months:
        st.error(t["bad_amount"], icon=":material/error:")
        return
    gap = result.deducted - result.due
    if not result.complete:
        st.info(t["so_far"].format(due=result.due, deducted=result.deducted), icon=":material/info:")
    elif planner.verdict(gap) == "same":
        st.success(t["year_right"], icon=":material/check_circle:")
    else:
        st.warning(t[f"year_{planner.verdict(gap)}"].format(n=abs(gap)), icon=":material/warning:")
    _chart(t, result.months, names)
    st.table([dict(zip(t["month_table"], (names[m.number], f"{m.deducted:,}", f"{m.due:,}", _result(t, m.verdict, m.deducted - m.due, m.cause)))) for m in result.months], hide_index=True)
    st.caption(t["year_note"])
    if not result.complete:
        return
    if st.button(t["to_return"], icon=":material/assignment_turned_in:", type="primary"):
        start("return", {"year": year, "salary": sum(m.salary + m.bonus for m in result.months), "tax": result.deducted})


# ---------- The yearly return ----------

def _return_fields(t):
    return {**t["return"]["income"], "children": t["children"], **{name: t[name] for name in planner.LOWERS_TAX}, **{name: t["spending"][name] for name in tax_return.HOUSEHOLD}}


def read_papers(files, question, private):
    """All the papers from the chat at once -> (what was read, the answer to "how can I lower my tax?"). The return then opens with these figures."""
    speaks = local_mode.understand(question)[2]                               # the answer is in the language of the question
    t = TOOLS_TEXT[speaks]
    fields, words = _return_fields(t), t["papers"]
    read = _read_into(t, "return", set(fields), "yearly", question, files, None)
    a = {name: value for name, value in read["found"].items() if name != "children"}
    said = saving.answer(speaks, read["year"] or this_year(), a, read["found"].get("children", 0))
    about = [words["read"].format(n=len(files) - len(read["failed"]), items=", ".join(f"{fields[name]}: {value:,}" for name, value in read["found"].items())) + " " + words["check"]] if read["found"] else []
    about += [words["differ"]] if read["differ"] else []
    about += [words["unplaced"].format(n=len(read["unplaced"]))] if read["unplaced"] else []
    about += [words["failed"].format(files=", ".join(read["failed"]))] if read["failed"] else []
    text = "\n\n".join([*about, said["answer"]])
    return read, said | {"answer": text, "rules_answer": text}


def prepare_return(t, private):
    """Every kind of paper of the year has its own field here: salary slips, fees, rent, business, petrol, restaurants."""
    state, words = st.session_state, t["return"]
    given = state.get("prefill-return")
    if isinstance(given, dict) and "year" in given:
        state["return-year"] = given.pop("year")
    fields = _return_fields(t)
    st.markdown(words["hint"])
    places = {name: (label, f"return-{name}") for name, label in fields.items()}
    fill_in(t, "return", places, "yearly", private)
    filled = st.container()
    typed = {}
    for part, names in (("income", words["income"]), ("lowers", planner.LOWERS_TAX), ("spent", tax_return.HOUSEHOLD)):
        with st.container(border=True, key=f"return-part-{part}"):
            st.markdown(f"**{words[part + '_heading']}**")
            fill_in(t, f"return-{part}", {name: places[name] for name in [*names, *(["children"] if part == "lowers" else [])]}, "yearly", private, opened=False)
            columns = st.columns(2)
            for n, name in enumerate(names):
                typed[name] = columns[n % 2].text_input(fields[name], key=f"return-{name}", placeholder="0")
            if part == "lowers":
                children = st.number_input(t["children"], 0, 20, key="return-children")
    with filled:
        year = tax_year("return-year")                           # drawn last, because a slip can say which year it is
    st.caption(words["why"])
    go = st.button(t["prepare"], type="primary", key="return-go")
    if not calculated("return", go) or (a := amounts(typed)) is None:
        return
    if not a["salary"]:
        st.error(t["bad_amount"], icon=":material/error:")
        return
    r = tax_return.figures(year, a, children)
    balance = r.figures["balance"]
    (st.info if balance > 0 else st.success)(f"{t['refund'] if balance < 0 else t['figures']['balance']}: **{rs(abs(balance))}**", icon=":material/assignment_turned_in:")
    if not r.salary_table:
        st.warning(words["high_rates"], icon=":material/warning:")
    st.subheader(t["return_heading"], anchor=False)
    rows = [(t["refund"] if name == "balance" and value < 0 else t["figures"][name], abs(value)) for name, value in r.figures.items() if value or name not in ("rent_income", "business_income")]
    st.table([dict(zip(t["figure"], (name, f"{value:,}"))) for name, value in rows], hide_index=True)
    st.subheader(words["wealth_heading"], anchor=False)
    spent = [({**t["spending"], **t["lowers_tax_items"]}[name], value) for name, value in r.spent.items()]
    if spent:
        spent.append((words["spent_total"], sum(r.spent.values())))
        st.table([dict(zip(t["figure"], (name, f"{value:,}"))) for name, value in spent], hide_index=True)
    st.markdown(words["grew" if r.saved >= 0 else "overspent"].format(n=abs(r.saved)))
    st.download_button(t["download"], planner.to_csv(t["figure"], [*rows, *spent]), f"return-figures-{year}.csv", "text/csv", on_click="ignore")
    state.papers = (year, a, children)                         # a later question about lowering the tax is answered with these figures
    st.subheader(t["papers"]["heading"], anchor=False)
    ways = saving.answer(language(), year, a, children)
    st.markdown(ways["answer"].replace("$", "\\$"))
    for passage in ways["sources"]:
        _passage(t, passage, "return")
    st.caption(t["return_note"])


def my_folder(t, private):
    """All the papers of a year at once -> what each one is, what is missing, and a PDF to fill in the return from. No LLM, nothing is saved."""
    state, words = st.session_state, t["folder"]
    st.markdown(words["hint"])
    with st.form("folder-form", clear_on_submit=True, border=False):
        files = st.file_uploader(words["choose"], [s[1:] for s in SUPPORTED], accept_multiple_files="directory", key="folder-files")
        st.caption(words["private"])
        go = st.form_submit_button(words["go"], type="primary", icon=":material/folder_open:")
    if go and files:
        most, bar = tax_folder.MOST, st.progress(0.0)
        few = files[:most]
        names = [f.name.split("/", 1)[-1] for f in few]                          # without the name of the folder itself
        papers = tax_folder.read_all(list(zip(names, (f.getvalue() for f in few))), lambda n: bar.progress(n / len(few), words["reading"].format(n=n + 1, all=len(few), file=names[n])))
        state.folder = {"papers": papers, "files": len(files), "round": state.get("folder", {}).get("round", 0) + 1}
        state["folder-year"] = tax_folder.best_year(papers) or this_year()
        state.pop("result-folder", None)
        st.rerun()
    if not (folder := state.get("folder")):
        return
    papers = folder["papers"]
    if folder["files"] > len(papers):
        st.warning(words["too_many"].format(n=folder["files"], most=len(papers)), icon=":material/warning:")
    year = tax_year("folder-year")
    s = tax_folder.sort(papers, year)
    st.success(words["count"].format(used=s.state.count("used"), all=len(papers), year=year), icon=":material/check_circle:")
    with st.expander(words["each"], expanded=s.state.count("used") < len(papers)):
        st.dataframe([dict(zip(words["each_columns"], (p.file, words["states"][what]))) for p, what in zip(papers, s.state)], hide_index=True, width="stretch")

    st.subheader(words["check"], anchor=False)
    st.markdown(words["check_hint"])
    fields = {name: label for name, label in _return_fields(t).items() if name != "children"} | {"skip": words["skip"]}
    names = {label: name for name, label in fields.items()}
    table = pd.DataFrame([(files, fields.get(what), amount) for files, what, amount in s.rows], columns=words["columns"]).astype({words["columns"][2]: "Int64"})
    edited = st.data_editor(table, hide_index=True, num_rows="dynamic", width="stretch", placeholder="", key=f"folder-{folder['round']}-{year}-{language()}", column_config={
        words["columns"][1]: st.column_config.SelectboxColumn(options=list(names), width="medium"),
        words["columns"][2]: st.column_config.NumberColumn(min_value=0, max_value=10 ** 9, step=1, format="localized")})
    rows = [(None if pd.isna(file) else file, None if pd.isna(what) else names[what], 0 if pd.isna(amount) else int(amount)) for file, what, amount in edited.itertuples(index=False)]
    if unsure := sum(what is None and amount > 0 for _, what, amount in rows):
        st.warning(words["unsure"].format(n=unsure), icon=":material/help:")
    if s.guessed:
        st.warning(words["guessed"], icon=":material/warning:")
    if 0 < len(s.months) < 12:
        st.info(words["few"].format(n=len(s.months)), icon=":material/info:")
    rows = [row for row in rows if row[1] not in (None, "skip") and row[2]]
    a = tax_folder.totals(rows)
    children = st.number_input(t["children"], 0, 20, key="folder-children") if a.get("tuition") else 0

    st.subheader(words["missing"], anchor=False)
    for line in tax_folder.checklist_lines(language(), s, a):
        st.markdown(line)
    if not calculated("folder", st.button(words["prepare"], type="primary", key="folder-go")):
        return
    if not a.get("salary"):
        st.error(words["no_salary"], icon=":material/error:")
        return
    r = tax_return.figures(year, a, children)
    balance = r.figures["balance"]
    (st.info if balance > 0 else st.success)(f"{t['refund'] if balance < 0 else t['figures']['balance']}: **{rs(abs(balance))}**", icon=":material/assignment_turned_in:")
    if not r.salary_table:
        st.warning(t["return"]["high_rates"], icon=":material/warning:")
    filing_date()
    state.papers = (year, a, children)                         # the filing steps and a later question use these figures
    with st.container(horizontal=True):
        st.download_button(words["download"], tax_folder.pdf(language(), year, rows, children, s), f"tax-return-{year}.pdf", "application/pdf", on_click="ignore", type="primary", icon=":material/picture_as_pdf:")
        if st.button(words["steps"], key="folder-steps", icon=":material/checklist:"):
            start("file")
    st.caption(words["last"])
    st.subheader(t["papers"]["heading"], anchor=False)
    ways = saving.answer(language(), year, a, children)
    st.markdown(ways["answer"].replace("$", "\\$"))
    for passage in ways["sources"]:
        _passage(t, passage, "folder")
    st.caption(t["return_note"])


def file_return(t, private):
    """One step at a time: what to do on FBR's website, and the user's own figures for it. The user logs in and submits."""
    state, words, place = st.session_state, t["file"], pay_items.LANGUAGES.index(language())
    names = list(filing.STEPS)
    at = min(state.setdefault("file-step", 0), len(names))
    st.progress(at / len(names), words["progress"].format(done=at, all=len(names)))
    if at == len(names):
        st.success(words["finished"], icon=":material/check_circle:")
    else:
        name = names[at]
        title, todo = filing.STEPS[name][place + 1]
        st.subheader(f"{at + 1}. {title}", anchor=False)
        st.markdown(todo)
        if name in ("register", "login", "form", "submit"):
            st.link_button(words["open_iris"], filing.IRIS, icon=":material/open_in_new:")
        papers = state.get("papers")
        if name == "figures" and st.button(t["names"]["return"][0], icon=f":material/{ICONS['return']}:", key="file-return"):
            start("return")
        if name == "submit":
            filing_date()
        if name in ("income", "wealth", "pay"):
            if papers:
                r = tax_return.figures(*papers)
                rows = ([({**t["spending"], **t["lowers_tax_items"]}[what], value) for what, value in r.spent.items()] if name == "wealth" else
                        [(t["refund"] if what == "balance" and r.figures[what] < 0 else t["figures"][what], abs(r.figures[what])) for what in filing.FIGURES[name] if r.figures[what] or what in ("balance", "tax")])
                if rows:
                    st.markdown(f"**{words['yours'].format(year=papers[0])}**")
                    st.table([dict(zip(t["figure"], (label, f"{value:,}"))) for label, value in rows], hide_index=True)
                if name == "wealth":
                    st.markdown(t["return"]["grew" if r.saved >= 0 else "overspent"].format(n=abs(r.saved)))
            else:
                st.info(words["no_figures"], icon=":material/info:")
        if passage := filing.law(name):
            _passage(t, passage, "file")
    with st.container(horizontal=True):
        if at and st.button(words["back"], key="file-back", icon=":material/arrow_back:"):
            state["file-step"] = at - 1
            st.rerun()
        if at < len(names) and st.button(words["done"], key="file-done", type="primary", icon=":material/check:"):
            state["file-step"] = at + 1
            st.rerun()
    with st.expander(words["all_steps"]):
        st.markdown("\n".join(f"{n}. {'~~' if n <= at else ''}{filing.STEPS[step][place + 1][0]}{'~~' if n <= at else ''}" for n, step in enumerate(names, 1)))
    st.caption(words["note"])


# ---------- A payroll ----------

def _plain(text):
    """Text from a file, with nothing in it read as formatting."""
    return re.sub(r"([^\w\s])", r"\\\1", text)


def payroll(t, private):
    st.markdown(t["payroll_hint"])
    year = tax_year("payroll-year")
    files = st.file_uploader(t["payroll_file"], payroll_file.TYPES, accept_multiple_files=True)
    typed = st.text_area(t["payroll_paste"], placeholder=EXAMPLE)
    st.download_button(t["example"], EXAMPLE, "payroll-example.csv", "text/csv", on_click="ignore")
    if not files and not typed.strip():
        return
    source, state = (" ".join(f.file_id for f in files) or typed), st.session_state
    if state.get("payroll-read", ("",))[0] != source:                 # a scan takes a while, so it is not read again at every click
        try:
            with st.spinner(t["fill_reading"]):
                state["payroll-read"] = source, payroll_file.read_payrolls([(f.name, f.getvalue()) for f in files] or [("pasted.txt", typed.encode())])
        except Exception as error:
            st.error(t["payroll_errors"][error.args[0]] if isinstance(error, payroll_file.PayrollError)
                     else file_error(error.code if isinstance(error, FileError) else "damaged", language()), icon=":material/error:")
            return
    read = state["payroll-read"][1]
    found = planner.audit(read.people, year)
    wrong = [e for e in found if e.verdict != "same"]
    for column, label, value in zip(st.columns(4), ("people", "right", "wrong", "net"), (len(found), len(found) - len(wrong), len(wrong), f"Rs {sum(e.deducted - e.due for e in found):+,}")):
        column.metric(t[label], value)
    st.caption(t["payroll_read"].format(salary=_plain(read.columns[0]), tax=_plain(read.columns[1])))
    if read.unread:
        rows = "".join(f"\n- {_plain(row[:120])}" for row in read.unread[:20])
        st.warning(t["unread"].format(n=len(read.unread)) + rows + ("\n- ..." if len(read.unread) > 20 else ""), icon=":material/warning:")
    rows = [(e.name, e.salary, e.deducted, e.due, e.deducted - e.due, _result(t, e.verdict, e.deducted - e.due, None), _reason(t, e.cause))
            for e in (wrong if st.toggle(t["only_wrong"], value=bool(wrong)) else found)]
    st.dataframe(pd.DataFrame(rows, columns=t["payroll_table"]), hide_index=True,
                 column_config={name: st.column_config.NumberColumn(format="localized") for name in t["payroll_table"][1:5]})
    st.download_button(t["download"], planner.to_csv(t["payroll_table"], rows), f"payroll-check-{year}.csv", "text/csv", on_click="ignore")
    st.caption(t["payroll_note"])


# ---------- The law ----------

@st.cache_data(show_spinner=True)
def _changes(old, new):
    return law_changes.compare(old, new)


def _change(t, c, url):
    title = c.title.removeprefix(c.section).strip(" .") or c.section
    with st.expander(f"**{c.section}** {title[:70]} ({t['kinds'][c.kind]})"), st.container(key=f"ltr-change-{c.kind}-{c.section}"):
        if points := plain_words.about(c.section):
            simple_words(list(zip(*points)))
        for before, old, new, after in c.edits[:SHOWN_EDITS]:
            cut = lambda text: html.escape(text if len(text) < 700 else text[:700] + "...")
            st.html(f'<p class="edit">{cut(before)} {f"<del>{cut(old)}</del>" if old else ""} {f"<ins>{cut(new)}</ins>" if new else ""} {cut(after)}</p>')
        if len(c.edits) > SHOWN_EDITS:
            st.caption(t["more_edits"].format(n=len(c.edits) - SHOWN_EDITS))
        if url and c.kind != "removed":
            st.markdown(f"[{t['open_page'].format(n=c.page)}]({url}#page={c.page})")


def changes(t, private):
    (old, old_pdf), (new, new_pdf) = law_changes.versions()
    found = _changes(old_pdf, new_pdf)
    count = lambda kind: sum(c.kind == kind for c in found)
    st.info(t["changes_summary"].format(old=old, new=new, changed=count("changed"), added=count("new"), removed=count("removed")), icon=":material/difference:")
    st.subheader(t["changes_you"], anchor=False)
    typed = st.text_input(t["monthly_salary"], "300,000", key="changes-salary")
    if (a := amounts({"salary": typed})) and a["salary"]:
        first, second = sorted(SLABS)[-2:]
        before, after = (calculate_tax(a["salary"] * 12, y).total_tax for y in (first, second))
        st.markdown(t["changes_result"].format(a=first, b=second, old=before, new=after, n=abs(after - before), way=t["ways"][after > before])
                    if after != before else t["changes_same"].format(a=first, b=second, new=after))
    url = next((d["url"] for _, d in law_graph.law_graph().nodes(data=True) if d.get("url")), "")
    st.subheader(t["changes_mine"], anchor=False)
    for c in found:
        if c.personal:
            _change(t, c, url)
    if st.toggle(t["changes_rest"]):
        for c in found:
            if not c.personal:
                _change(t, c, url)
    st.caption(t["changes_note"])


def law_map(t, private):
    graph = law_graph.law_graph()
    sections = [n for n in graph if n.startswith(("Section", "First Schedule – Part I, Division I")) and graph.degree(n)]
    state = st.session_state
    if answered := state.pop("map-answered", None):                    # the sections of the last answer (map_chat in app.py)
        state["map-marked"] = answered
        state["map-section"] = next((s for s in answered if s in sections), state["map-section"])
    chosen = st.selectbox(t["map_choose"], sections, sections.index("Section 149") if "Section 149" in sections else 0,
                          format_func=lambda n: graph.nodes[n]["title"][:80], key="map-section")
    marked = state.get("map-marked", [])
    marked = marked if chosen in marked else [chosen]
    st.graphviz_chart(law_graph.drawing(marked, limit=10 // len(marked)))
    st.caption(t["map_note"])
    node = graph.nodes[chosen]
    if points := plain_words.about(chosen):
        simple_words(list(zip(*points)))
    st.markdown(f"[{t['open_page'].format(n=node['page'])}]({node['url']}#page={node['page']})")


def meaning(t, private):
    """The fine-tuned model finds the passages that mean the same as the question."""
    question = st.text_input(t["meaning_ask"], placeholder=t["meaning_example"], key="meaning-question", max_chars=300)
    st.caption(t["meaning_note"])
    if not search_model.available():
        st.warning(t["meaning_missing"], icon=":material/warning:")
    elif question.strip():
        with st.spinner(""):
            found = local_mode.by_meaning(question, 5)
        for n, passage in enumerate(found, 1):
            page = f"#page={passage['page']}" if passage["page"] else ""
            with st.expander(f"{n}. {passage['section']}", expanded=n == 1), st.container(key=f"ltr-meaning-{n}"):
                st.markdown(f"[{passage['title']}]({passage['url']}{page})")
                _, line = local_mode.key_line(passage, local_mode.in_english(question))
                law_words({**passage, "key_line": line}, f"meaning-{passage['chunk_id']}")


def learned(t, private):
    """Every mistake in MongoDB, with what the app learned from it."""
    if not memory.ready():
        st.warning(t["mongo_off"], icon=":material/database_off:")
        return
    mistakes = memory.every()
    st.success(t["mongo_on"], icon=":material/database:")
    st.caption(t["learned_note"])
    if not mistakes:
        st.info(t["learned_none"], icon=":material/school:")
    fields = {**t["spending"], **t["lowers_tax_items"], "salary": t["monthly_salary"], "goal": t["goal"], "bonus": t["yearly_bonus"], "tax": t["letter_deducted"], "other_tax": t["other_tax"]}
    for kind, heading in t["learned_kinds"].items():
        if not (rows := [m for m in mistakes if m["kind"] == kind]):
            continue
        st.subheader(f"{heading} ({len(rows)})", anchor=False)
        for m in rows:
            right = (t["topics"][m["right"]] if kind == "topic" else fields.get(m["right"], m["right"]) if kind == "word" else m["right"] if kind == "answer" else
                     ", ".join(f"{label} = {t['slip_kinds'][what]}" for label, _, what in m["right"] if what in t["slip_kinds"]))
            with st.container(border=True, horizontal=True, vertical_alignment="center"):
                said = "" if kind == "slip" else f"**{m['text']}** → "
                st.markdown(f"{said}{right}  \n:small[{m['at']:%d.%m.%Y}, {t['learned_used' if m['learned'] else 'learned_unused']}]".replace("$", "\\$"), width="stretch")
                if st.button(t["forget"], key=f"forget-{m['_id']}", icon=":material/delete:"):
                    with st.spinner(""):
                        learning.forget(m)
                    st.rerun()


SCREENS = {"folder": my_folder, "file": file_return, "pay": allowances, "traps": trap_finder, "meaning": meaning, "learned": learned, "letter": letter, "simulator": simulator, "notice": fbr_notice, "news": fbr_news, "budget": budget, "offers": offers, "savings": savings, "year": whole_year, "return": prepare_return, "payroll": payroll, "changes": changes, "map": law_map}
