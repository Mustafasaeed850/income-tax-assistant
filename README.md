# Agentic Income-Tax Assistant for Salaried Taxpayers in Pakistan

Ask how much income tax you owe on your salary, or upload a salary slip and see whether your employer deducted the right amount. It works in English, Urdu and Roman Urdu, and every answer links to the official FBR document.

![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat&logo=langgraph&logoColor=white)
![OpenAI API](https://img.shields.io/badge/OpenAI%20API-412991?style=flat)
![Chroma](https://img.shields.io/badge/Chroma-FC521F?style=flat)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat&logo=pytest&logoColor=white)

![The app: ask a question or check a salary slip](report/images/start.jpg)

**Results**

- **New questions:** 13 of 14 right. A plain RAG system gets 8 of 14.
- **Calculations:** 25 of 25 right, because Python works out the tax and not the language model.
- **60 questions used while building it:** 60 right. That number is optimistic, see [Results](#results).

Final project of the atomcamp AI Bootcamp (NLP / LLM track), December 2026. The full report is in [`report/Final_Project_Report.pdf`](report/Final_Project_Report.pdf).

## Set up

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
```

The agent needs `OPENAI_API_KEY` in your environment. This asks for the key and keeps it out of your command history; open a new terminal afterwards:

```powershell
[Environment]::SetEnvironmentVariable('OPENAI_API_KEY', (Read-Host 'Paste your OpenAI key'), 'User')
```

Create the embeddings once, then start the app. It opens in your browser:

```powershell
.venv\Scripts\python -m src.retrieval
.venv\Scripts\python -m streamlit run app.py
```

You can also use the agent from the command line:

```powershell
.venv\Scripts\python -m src.agent "My salary is 1.5 lakh a month. How much tax will I pay?"
```

Ask about your own file (`.eml`, `.docx`, `.pdf`, `.csv`, `.png`, `.jpg`). It shows what it read and lets you correct it first:

```powershell
.venv\Scripts\python -m src.file_intake evaluation\files\image_2_photo.jpg "Did my employer deduct the right tax?"
```

## How the agent works

```mermaid
graph LR
  Q[Question] --> R{route}
  R -->|calculation| C[calculate: LLM copies the salary, Python works out the tax]
  R -->|rules| S[search]
  R -->|both| C
  C -->|both| S
  S --> G{grade}
  G -->|enough| A[answer]
  G -->|not enough| W[rewrite, max 2 times] --> S
  A --> K{check}
  K -->|ok| F[finish with citations]
  K -->|incomplete, once| A
  K -->|wrong| W
  R -->|greeting| H[chat]
  R -->|out of scope| D[decline]
```

- The router also detects the language and writes the question in English, because the documents are in English.
- The first search uses the user's words, plus one search in the wording of the law for each section the answer needs, because people say "sell my flat" and the Ordinance says "transfer of immovable property". The two best passages of every search are kept.
- The passages before and after a relevant one in the same section are added, because one rule is often split over two.
- Every draft is checked against its passages, and the objection is given to the next draft. An answer that is still wrong after the last search is replaced by "I can't answer that".
- Tax figures and their wording come from code (`src/messages.py`), not from the LLM.
- If the salary or its period is missing or unclear, the agent asks instead of guessing. If no tax year is named, it uses the current one and says so.

## How files are read

1. **Read.** Text comes straight from emails (with attachments), Word files and PDFs. Scanned PDFs and photos go through OCR on this computer; a tilted photo is straightened.
2. **Hide.** Only lines about pay, dates or amounts are sent to the LLM. CNIC, account, NTN and phone numbers, names and emails are removed first, and so are lines that try to give the LLM instructions. The app shows exactly what was sent.
3. **Find.** The LLM copies out the salary, the tax deducted and the month. Code drops any amount that is not printed in the file. Bank statements are read by code alone and are not sent to the LLM.
4. **Confirm.** The user checks or corrects every value.
5. **Compare.** The calculator works out the tax due, and code writes the difference. If the file does not show its tax year, the agent asks, because the rates differ.

A bank statement shows take-home pay, so the salary before tax is an estimate that assumes income tax was the only deduction. The answer says so.

OCR uses RapidOCR instead of the Tesseract named in the proposal: it installs with `pip`, so there is no separate program to set up.

## Your data

- **Nothing is stored.** There is no database. Chats, files and salaries stay in memory and are gone when the browser tab closes, so there is no stored data to encrypt.
- **What goes to OpenAI**, over HTTPS: your questions, earlier messages in the chat (including salary amounts) and the pay lines of a file. Bank statements are not sent. Private numbers typed in the chat are hidden too. OpenAI does not train on API data by default and keeps abuse logs for up to 30 days ([source](https://developers.openai.com/api/docs/guides/your-data)).
- **Who can open the app:** only this computer (`address = "localhost"` in `.streamlit/config.toml`).
- **Fonts** load from Google Fonts, so Google sees the computer's IP address.
- **Known gap:** names are found by pattern, so a name inside a pay line can be missed. Look at "What was sent to OpenAI".
- **Before putting it online:** add accounts and HTTPS. If you ever store anything, encrypt it, keep the encryption key elsewhere and set a deletion date.

## What is here

- `app.py`: the Streamlit app. Ask a question, or upload a file, check the values and get the comparison. Every result links to the FBR page it came from.
- `src/ui_text.py`: every word of the interface in English, Urdu and Roman Urdu. `src/style.py`: colours and layout.
- `src/tax_calculator.py`: salary tax for tax years 2026 and 2027, with a slab-by-slab breakdown. No LLM.
- `src/build_knowledge_base.py`: turns the FBR documents in `data/raw` into cited chunks in `data/processed/chunks.jsonl`.
- `src/agent.py`: the LangGraph agent. `src/baselines.py`: the two systems it is compared with (LLM alone, plain RAG).
- `evaluation/build_test_set.py`: the 60 test questions with gold answers, written to `evaluation/test_set.json`.
- `evaluation/run_evaluation.py`: runs all three systems on the test set and scores them. Every answer is saved in `evaluation/results.json`.
- `evaluation/fresh_set.json` and `final_set.json`: 40 questions written later (see Results); answers in `new_question_results.json`.
- `src/file_intake.py`: reads the user's own files. `evaluation/make_files.py` writes the 10 made-up test files, and `evaluation/run_file_test.py` checks them.
- `src/retrieval.py`: hybrid search (BM25 + `text-embedding-3-small`, merged by reciprocal rank fusion).
- `tests/`: hand-worked tax cases, checks that the documents hold current rules, and every path through the agent with a scripted LLM.

## Data decisions

1. **Repealed law is removed.** Much of the Ordinance PDF is footnotes quoting old wording, including last year's tax slabs. They are printed smaller, so they are filtered out by font size. The penalty table in section 182 is current law printed at the same small size, so its rows for salaried people are kept in `data/processed/ordinance_penalties.md`.
2. **The circulars are transcribed by hand.** They are scans whose hidden text has errors: 345,000 where the page prints 346,000. A test checks that the slabs in the circulars match the calculator.
3. **Some FBR web pages are left out** because they contradict the current Ordinance: the 120-day residence rule (omitted in 2021) and a two-year limit on refund claims (now three).

## Results

60 questions, 22 December 2026. All three systems use `gpt-4.1`, set by `CHAT_MODEL` in `src/agent.py`. `gpt-4.1` also grades the answers, and code checks every tax figure.

| Measure | llm_alone | plain_rag | agent |
| --- | --- | --- | --- |
| Calculations correct | 0/25 | 18/25 | 25/25 |
| Rules answers correct | 8/22 | 19/22 | 22/22 |
| Two-part questions correct | 0/2 | 2/2 | 2/2 |
| Asks for a missing detail | 3/5 | 3/5 | 5/5 |
| Declines out-of-scope questions | 1/6 | 4/6 | 6/6 |
| **All questions correct** | **12/60** | **46/60** | **60/60** |
| Correct in English | 6/39 | 34/39 | 39/39 |
| Correct in Roman Urdu | 3/12 | 9/12 | 12/12 |
| Correct in Urdu | 3/9 | 3/9 | 9/9 |
| Answer uses the gold FBR section | – | 23/24 | 24/24 |
| Median seconds per question | 1.6 | 1.9 | 2.6 |
| Cost per 100 questions (US$) | 0.16 | 0.57 | 0.75 |

How to read this:

- **The agent's score is optimistic.** Its prompts were improved while looking at these questions.
- **On new questions it scores lower.** `fresh_set` (26 questions in users' own words) found faults in search: 18 right before the fixes, 22 and 23 after. Those runs used `gpt-4.1-mini`. `final_set` (14 questions) was asked only after all changes: **13 right** with `gpt-4.1`, 11 with `gpt-4.1-mini`, 8 for plain RAG with either. That is the fairest number, but the sample is small and the model was chosen after seeing it.
- **Why `gpt-4.1`:** `gpt-4.1-mini` read the wrong row of the bank-profit rate table. On the same 60 questions `gpt-4.1` costs about 5 times as much ($0.75 against $0.15 per 100) and is no slower. The earlier run is in `evaluation/results_gpt-4.1-mini.json` (59/60).
- **These scores are from before the last fix.** The agent used to say that the owner of a 1300cc car with a low salary need not file (`F03`), because search found section 115 and not section 114. After the fix, six questions like it, asked four times each, were all correct. The full question sets have not been run again since.
- The grader is the same model as the systems it grades, so it may miss mistakes they share.
- Scores change between runs. With `gpt-4.1-mini` the agent scored 57 to 59 on the 60 questions; calculations were 25/25 every time.
- The agent's own check sometimes makes a right answer worse. In the run that scored 57, it changed "a wealth statement is required" (R19) to "only if a notice is sent".
- The judge makes small mistakes. In an earlier run it marked two answers "partial" for adding correct detail.
- The LLM alone answers English questions in Urdu. The judge does not take marks off for this.
- Cost is an estimate from token counts, without embeddings or grading.

Run it again with `.venv\Scripts\python -m evaluation.run_evaluation`, or add `agent final_set` for the new questions.

## Limits

The 10 test files are clean, made-up samples in English. Automatic tests also cover sideways photos, scans with a printed footer, forwarded emails and several bank layouts. Real slips vary more, so check the values shown. One file is used at a time.

The calculator uses the salary table, which applies when salary is more than 75% of taxable income. It treats the amount entered as taxable income and does not apply tax credits. This is general information, not professional tax advice.

## License

The code is under the [MIT License](LICENSE). The FBR documents in `data/raw` belong to their publishers.
