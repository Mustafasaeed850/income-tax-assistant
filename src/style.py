"""The look of the app: colours for light and dark mode, and the CSS that Streamlit's own theme settings can't express."""

# Every text and background pair has a contrast of at least 4.5:1; tests/test_app.py checks it.
COLOURS = {
    "light": {"surface": "#FFFFFF", "text": "#17231F", "muted": "#4B5B54", "line": "#CBD8D1", "band": "#07382B", "on-band": "#FFFFFF",
              "on-band-muted": "#C5DDD3", "gold": "#F2B233", "on-gold": "#2B1D00", "user": "#D7E9E0", "tint": "#E4F0EA",
              "kept": "#0B7A5B", "tax": "#C77F00", "page": "#F2F6F3", "link": "#0A5C46", "button": "#0A5C46"},
    "dark": {"surface": "#14231D", "text": "#E8F0EC", "muted": "#A9BBB3", "line": "#2C4038", "band": "#062A20", "on-band": "#FFFFFF",
             "on-band-muted": "#B4D0C5", "gold": "#F2B233", "on-gold": "#2B1D00", "user": "#1D3B30", "tint": "#1A3027",
             "kept": "#2FA37C", "tax": "#C98A1B", "page": "#0C1713", "link": "#7FD1B2", "button": "#1B7D5D"},
}
WIDTH = {"start": "980px", "chat": "800px"}

URDU_FONT = "@import url('https://fonts.googleapis.com/css2?family=Noto+Nastaliq+Urdu:wght@400;700&display=swap');"
# a receipt with a per cent sign
LOGO = ("url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E%3Cpath d='M6 3h28v34l-4.7-3.4-4.6 3.4-4.7-3.4-4.7 3.4"
        "-4.6-3.4L6 37z' fill='%23F2B233'/%3E%3Cg fill='none' stroke='%232B1D00' stroke-width='2.6' stroke-linecap='round'%3E%3Cpath d='M13.5 24.5l13-13'/%3E"
        "%3Ccircle cx='14.6' cy='12.8' r='2.7'/%3E%3Ccircle cx='25.4' cy='23.2' r='2.7'/%3E%3C/g%3E%3C/svg%3E\")")

CSS = """
[data-testid="stMainBlockContainer"], [data-testid="stBottomBlockContainer"] {max-width: var(--width);}
[data-testid="stMainBlockContainer"] {padding-top: 0;}
[data-testid="stHeader"] {background: transparent;}
[data-testid="stBottom"] > div {background: linear-gradient(transparent, var(--page) 24px);}

/* header band, as wide as the window */
.st-key-band {background: var(--band); box-shadow: 0 0 0 100vmax var(--band); clip-path: inset(0 -100vmax); padding: 1.1rem 0 1.3rem;
  position: relative;}
.st-key-band::after {content: ""; position: absolute; inset: auto 0 0; height: 4px; background: var(--gold); box-shadow: 0 0 0 100vmax var(--gold);
  clip-path: inset(0 -100vmax);}
.brand {display: flex; align-items: center; gap: .75rem; color: var(--on-band); font-weight: 700; font-size: 1.08rem; line-height: 1.35;}
.brand::before {content: ""; flex: none; width: 38px; height: 38px; background: var(--logo) center / contain no-repeat;}
.hero {color: var(--on-band); padding: 1.4rem 0 1.2rem;}
.hero h1 {color: var(--on-band); font-size: 2.35rem; font-weight: 800; line-height: 1.2; letter-spacing: -.02em; margin: 0; padding: 0;}
.hero p {color: var(--on-band-muted); font-size: 1.08rem; margin: .7rem 0 0;}
.st-key-band button {background: transparent; color: var(--on-band); border-color: rgb(255 255 255 / 40%);}
.st-key-band button:hover {background: rgb(255 255 255 / 12%); color: var(--on-band); border-color: var(--on-band);}
.st-key-band button[aria-checked="true"] {background: var(--gold) !important; border-color: var(--gold) !important; color: var(--on-gold) !important; font-weight: 700;}
.st-key-band button p {color: inherit;}
:is(.st-key-band, .st-key-page) button:focus-visible {outline: 3px solid var(--gold); outline-offset: 2px;}

/* start page */
.st-key-page {padding-top: .75rem;}
[data-testid="stColumn"]:has(> div > .st-key-ask-card, .st-key-ask-card, .st-key-file-card) > div, .st-key-ask-card, .st-key-file-card {height: 100%;}
[class*="st-key-example"] button::after {content: "\\2192"; margin-inline-start: 1rem; font-weight: 700;}
.st-key-file-card [data-testid="stFileUploaderDropzone"] button {background: var(--band); color: var(--on-band); border-color: var(--band);}
.st-key-ask-card, .st-key-file-card, [data-testid="stForm"] {background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 1.4rem 1.5rem;}
.st-key-file-card {background: var(--tint);}
[class*="st-key-example"] button {justify-content: flex-start; min-height: 3.1rem; border-radius: 0; border: 0; border-top: 1px solid var(--line);
  background: transparent; padding-inline: 0;}
[class*="st-key-example"] button:hover p {text-decoration: underline; text-underline-offset: 3px;}
[class*="st-key-example"] button > div {width: 100%; justify-content: space-between;}
[class*="st-key-suggest"] button {background: var(--tint); border-color: transparent;}
:is([class*="st-key-suggest"], [class*="st-key-example"]) button {height: auto; text-align: start; color: var(--link);}
:is([class*="st-key-suggest"], [class*="st-key-example"]) button p {white-space: normal; overflow: visible; font-weight: 600;}
.st-key-page button[kind^="primary"] {background: var(--button); border-color: var(--button); color: var(--on-band);}

/* conversation */
[data-testid="stChatMessage"] {background: transparent; padding: 0;}
[class*="st-key-user"] [data-testid="stChatMessage"] {width: fit-content; max-width: 85%; margin-inline-start: auto; background: var(--user);
  border-radius: 14px 14px 4px 14px; padding: .7rem 1.1rem;}
[class*="st-key-user"] [data-testid^="stChatMessageAvatar"] {display: none;}
[class*="st-key-assistant"] [data-testid^="stChatMessageAvatar"] {background: var(--band); color: var(--gold); border: 0;}
[class*="st-key-assistant"] [data-testid^="stChatMessageAvatar"] * {color: var(--gold) !important;}
[class*="st-key-assistant"] [data-testid="stChatMessageContent"] {background: var(--surface); border: 1px solid var(--line); border-radius: 4px 14px 14px 14px;
  padding: 1.1rem 1.25rem;}
[data-testid="stCaptionContainer"] {opacity: 1; color: var(--muted);}
[data-testid="stCaptionContainer"] p {color: var(--muted);}

/* while a question is being answered, and after the user stops it */
.stApp:not([data-test-script-state="notRunning"]) .st-key-stopped, .stApp[data-test-script-state="notRunning"] .st-key-working {display: none;}

/* tax computation slip */
.slip {border: 1px solid var(--line); border-radius: 10px; overflow: hidden; color: var(--text); font-variant-numeric: tabular-nums;}
.slip-head {display: flex; flex-wrap: wrap; justify-content: space-between; gap: .2rem 1.5rem; background: var(--band); color: var(--on-band);
  padding: .65rem 1.1rem; font-size: .92rem;}
.slip-head b {color: var(--gold);}
.slip-body {display: grid; grid-template-columns: minmax(max-content, 1fr) 1.15fr; background: var(--surface);}
.slip-main {display: flex; flex-direction: column; justify-content: center; padding: 1.1rem; background: var(--tint);}
.slip-main strong {display: block; white-space: nowrap; font-size: 2.3rem; font-weight: 800; letter-spacing: -.02em; line-height: 1.25;}
.slip-rows {display: flex; flex-direction: column; justify-content: center; padding: .4rem 1.1rem;}
.slip-rows div {display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; padding: .55rem 0;}
.slip-rows div + div {border-top: 1px solid var(--line);}
.slip span {color: var(--muted);}
.slip-head span {color: var(--on-band-muted);}
.slip-rows b {font-size: 1.08rem; white-space: nowrap;}
.share {padding: .9rem 1.1rem 1rem; border-top: 1px solid var(--line); background: var(--surface);}
.share-bar {display: flex; gap: 2px; height: 12px; margin-bottom: .5rem;}
.share-bar i {display: block; border-radius: 3px; min-width: 3px;}
.share-key {display: flex; flex-wrap: wrap; gap: .2rem 1.4rem; font-size: .92rem;}
.share-key i {display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-inline-end: .45rem;}
.kept {background: var(--kept);} .tax {background: var(--tax);}
.st-key-file-in-use {background: var(--tint); border-radius: 10px; padding: .7rem 1rem;}
.st-key-file-in-use > :first-child {flex: 1 1 16rem; width: auto; min-width: 0;}
.st-key-file-in-use p {font-size: .92rem;}

/* Urdu runs right to left wherever it appears */
[class*="st-key-rtl"] {direction: rtl; text-align: right;}
[class*="st-key-ltr"] {direction: ltr; text-align: left;}
.stApp :is(p, li, label, h1, h2, h3, button, input, textarea, .brand, .hero, .slip) {font-family: "Public Sans", "Noto Nastaliq Urdu", sans-serif;}
[class*="st-key-rtl"] .slip :is(span, b) {line-height: 2;}
[class*="st-key-rtl"] :is(p, li) {line-height: 2.3;}

@media (max-width: 640px) {
  .hero h1 {font-size: 1.75rem;}
  .slip-body {grid-template-columns: 1fr;}
  .st-key-ask-card, .st-key-file-card, [data-testid="stForm"] {padding: 1.1rem;}
}
"""
URDU_PAGE = """
[data-testid="stMainBlockContainer"], [data-testid="stBottom"] {direction: rtl; text-align: right;}
:is(input, textarea) {text-align: right !important;}
.hero h1 {line-height: 2; letter-spacing: 0; font-size: 2rem;} .brand {line-height: 2.2;}
.st-key-page :is(p, li, h2, h3, label), .hero p {line-height: 2.2 !important; text-align: right !important;}
.st-key-page [class*="st-key-ltr"] :is(p, li) {line-height: 1.6 !important; text-align: left !important;}
[class*="st-key-example"] button::after {content: "\\2190";}
"""


def css(view, urdu):
    """light-dark() picks the colour that fits the theme Streamlit is showing, also when it changes while the app is open."""
    colours = {name: f"light-dark({value}, {COLOURS['dark'][name]})" for name, value in COLOURS["light"].items()}
    names = {**colours, "logo": LOGO, "width": WIDTH[view]}
    return f"<style>{URDU_FONT}:root {{{' '.join(f'--{k}: {v};' for k, v in names.items())}}}{CSS}{URDU_PAGE if urdu else ''}</style>"


def slip(head, main, rows, share=None):
    """One tax computation. head: (year, salary used); main and rows: (label, amount); share: (tax %, tax label, label for the rest)."""
    lines = "".join(f"<div><span>{label}</span><b>{amount}</b></div>" for label, amount in rows)
    bar = ""
    if share:
        percent, tax_label, rest_label = share
        bar = f"""<div class="share"><div class="share-bar"><i class="tax" style="flex:{percent}"></i><i class="kept" style="flex:{100 - percent}"></i></div>
<div class="share-key"><span><i class="tax"></i>{tax_label} {percent:.1f}%</span><span><i class="kept"></i>{rest_label} {100 - percent:.1f}%</span></div></div>"""
    return f"""<div class="slip"><div class="slip-head"><b>{head[0]}</b><span>{head[1]}</span></div>
<div class="slip-body"><div class="slip-main"><span>{main[0]}</span><strong>{main[1]}</strong></div><div class="slip-rows">{lines}</div></div>{bar}</div>"""
