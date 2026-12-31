# Agentic Income-Tax Assistant for Salaried Taxpayers in Pakistan

Ask how much income tax you owe on your salary, or upload a salary slip and see whether your employer deducted the right amount. It works in English, Urdu and Roman Urdu, and every answer links to the official FBR document.

It can also explain a section of the law, check a whole year of slips, write to your employer about a wrong deduction, plan a budget from photos of your bills, show what other tax slabs would cost, explain an FBR notice, find a rule from your own words and learn from its mistakes. It also finds traps in the law, where one more rupee of income costs lakhs of rupees in tax. Small models trained for this project let it work without an online AI service.

![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat&logo=langgraph&logoColor=white)
![Chroma](https://img.shields.io/badge/Chroma-FC521F?style=flat)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat&logo=streamlit&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat&logo=pytest&logoColor=white)

**[Problem](#the-problem) · [Pictures](#what-it-looks-like) · [How it differs](#how-it-differs) · [Set up](#set-up) · [Try it](#try-it) · [Agent](#how-the-agent-works) · [Features](#tools) · [Models and data](#models-and-data-at-a-glance) · [Results](#results) · [Your data](#your-data) · [Limits](#limits)**

![The app: ask a question or check a salary slip](report/images/start.jpg)

**Watch it:** [44-second introduction](presentation/introduction_44s.mp4) · [44-second tour of the features](presentation/features_44s.mp4) · [Slides](presentation/slides.pdf)

**Results**

- **New questions:** 13 of 14 right. A plain RAG system gets 8 of 14.
- **Calculations:** 25 of 25 right, because Python works out the tax and not the language model.
- **60 questions used while building it:** 60 right. That number is optimistic, see [Results](#results).

Final project of the atomcamp AI Bootcamp (NLP / LLM track), December 2026. The full report is in [`report/Final_Project_Report.pdf`](report/Final_Project_Report.pdf).

## The problem

In Pakistan the employer takes income tax out of a salary before it is paid. The rules are in an Ordinance of 839 pages in legal English.

| What a salaried person asks | What the app does |
| --- | --- |
| Was the right tax taken from my pay? | Reads the slip, works out the tax due and shows the difference in rupees. If it is wrong, it drafts a letter to HR |
| What does the law say, in my language? | Answers in English, Urdu or Roman Urdu, with the section and a link to FBR's page |
| Is this allowance taxed? | Names every line of the slip and says whether it is taxed, partly taxed or tax-free |
| How can I pay less, legally? | Lists the legal ways with the saving in rupees, the limit and the section |
| Can earning more leave me with less? | Finds the exact rupee where it does, and the legal ways out |
| How do I file my return? | Reads one folder with all your papers, says what is missing, makes a PDF with every figure, and goes through ten steps |
| Has FBR changed something? | Looks at FBR's website once a day, and shows and checks new notices |

## What it looks like

All names, slips and figures in the pictures are made up. The FBR notice is a real, public one.

| Tax trap finder | Lower my tax |
| --- | --- |
| ![A person in a tax trap: with less rent they would have Rs 423,999 more in hand](report/images/tax_trap.jpg) | ![A table of legal ways with the tax saved, the limit and the section of the law](report/images/lower_tax.jpg) |
| **Is my allowance taxed?** | **New from FBR** |
| ![Every line of a salary slip marked as taxed, partly taxed or taken off](report/images/slip_lines.jpg) | ![An FBR circular that extends the date to file, with the new date framed and six checks passed](report/images/fbr_news.jpg) |

## How it differs

| | What it is good at | What this app adds |
| --- | --- | --- |
| **Salary tax calculators** | A quick figure for a salary you type in | Reads the slip itself, compares it with the tax due, and shows the law |
| **General chatbots** | Any question on any subject | Uses the current Ordinance, lets code do the sums, and looks for a quote from the law behind each sentence |
| **FBR's own assistant** | Explaining the law when asked | Works on your own case: your slip, your allowances, your savings, your return |
| **A plain RAG system** | One search, one answer | Searches again when the first search is weak, and checks its answer before showing it: 13 of 14 new questions right, against 8 |

## Set up

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
```

The agent needs `OPENAI_API_KEY` in your environment. This asks for the key and keeps it out of your command history; open a new terminal afterwards:

```powershell
[Environment]::SetEnvironmentVariable('OPENAI_API_KEY', (Read-Host 'Paste your API key'), 'User')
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

**No key?** Skip the key and the embeddings. The app then uses its own small models and sends nothing to an online AI service, see [below](#without-an-api-key).

## Try it

These use made-up figures and the sample files in this repository.

| Where | What to enter | What you should see (tax year 2027) |
| --- | --- | --- |
| Chat | "My salary is 2.5 lakh a month. How much tax will I pay?" | Rs 23,000 a month |
| Chat | "Explain section 149" or "Section 149 samjhao" | What the section means, with FBR's page |
| Chat, attach a file | `evaluation/files/image_2_photo.jpg` | The employer took Rs 3,083 a month too much |
| Is my allowance taxed? | "Basic 1 lakh, house rent 45,000, medical 15,000, income tax 7,100, EOBI 400" | Rs 10,000 of the medical allowance is tax-free, Rs 5,000 is taxed |
| Tax trap finder | "Salary 250,000 a month, rent income 1,050,000 a year" | You are in a trap: with Rs 999,999 of rent you would have Rs 423,999 more in hand |
| Plan my budget | "Salary 2.5 lakh, rent 60,000, food 45 hazar, petrol 15,000, bijli 12,000, savings 30,000" | Rs 95,000 left over a month |
| My tax folder | The folder `evaluation/sample_tax_folder` | A refund of Rs 56,000 for tax year 2026, and a question about the rent |
| Reply to an FBR notice | `evaluation/sample_notice.png` | Its section, the last day to reply and a draft reply |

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
- Then a second agent step looks for the proof of each sentence: a quote from the documents. Code checks that the quote is really printed there, so it can't be made up. A sentence without proof is marked ⚠, and an answer without any proof is not shown. "Behind this answer" lists the quotes. It ran on 40 real questions on 31 December 2026; three of five section explanations had one sentence marked ⚠.
- Tax figures and their wording come from code (`src/messages.py`), not from the LLM.
- If the salary or its period is missing or unclear, the agent asks instead of guessing. If no tax year is named, it uses the current one and says so.

## Explaining a section

Ask "Explain section 149", "Section 149 samjhao" or "سیکشن 149 سمجھائیں".

- **With an API key**, the passages of that section go to the agent first, and it explains them with citations. Tried with the real model on five sections (60D, 63, 114, 149, 182A): each answer cited the right section.
- **Without an API key**, 17 sections that matter to salaried people (12, 60, 60D, 61, 63, 111, 114, 116, 119, 120, 122, 137, 149, 170, 177, 181A and 182) have a short explanation written in advance in all three languages. Each point rests on words of the law: if a newer Ordinance no longer has those words, the point is left out. For any other section it shows the law's own text.

**In simple words.** Under a passage of the law the app explains it in simple English and Roman Urdu (and in Urdu on the Urdu page). These explanations were written in advance for the parts that matter most to salaried people, and each point rests on words of the law. Where there is none yet, the app says so; with an API key a button writes one, which can be wrong.

## Tools

All sums are done by code, without an LLM.

**One chat for everything.** A tool chosen from the start page or from "More features" opens on its own page, and "Back to chat" returns to the chat with every figure kept. "Show in chat" puts it below the last message instead, where several can be open together. Typing what you want opens it in the chat too: "budget banao, salary 2 lakh, rent 60,000". Questions go on below, and only "New chat" clears the page.

- **Tax trap finder.** Finds places in the law where one more rupee of income costs far more than a rupee, tells you whether you are in one, and shows legal ways out. See [below](#the-tax-trap-finder).
- **Fill in a form without typing.** The forms for a budget, tax savings, two salaries, the letter and the return take photos or files, a recording, or one sentence such as "Salary 2 lakh, rent 60,000, petrol 15 hazar". Photos are read on this computer. A bill or receipt counts with its total. If it is not clear what an amount is for, the app asks, and you check every figure before it calculates. Rent can be earned or paid, so it asks which. Each part of the tax return has this option of its own. It read four made-up papers (such as `evaluation/sample_bill.png`) correctly, both clear and blurred. Handwriting, Urdu print and real bills have not been tested. A recording needs an API key.
- **Letter to my employer.** When a slip shows a wrong deduction, it drafts a letter to HR with the figures and section 149.
- **What if the slabs change?** Change the rates, and see the tax for your salary and for every salary up to Rs 10 lakh a month. This is a what-if and does not change the calculator.
- **Check a whole year.** Each month's deduction against section 149: the tax on the year's estimated income, less what was already deducted, spread over the months left. Slips fill in their own month. It passes its figures on to the return.
- **Prepare my tax return.** Every slip has its place: salary, rent received, business income and its expenses, other tax paid, Zakat, donations, school fees, pension payments, and household expenses such as petrol, restaurants and bills. Household expenses do not lower the tax on a salary (section 12(4)), but the wealth statement asks for them (section 116).
- **How can I lower my tax?** Add all your papers to the chat at once and ask. The app reads them on this computer, fills in the return and lists the legal ways with the saving in rupees, each with its section, and also what does not help. A certificate for the whole year counts before a monthly slip, and the papers decide the tax year. A bank CSV can only be read on its own.
- **My tax folder.** Put all the papers of a year in one folder and choose it. The app sorts them on this computer, counts a salary certificate before monthly slips, leaves out copies and papers of another year, and finds the income tax inside a phone or electricity bill. It lists what is missing, such as slips for some months or the bank balance for the wealth statement, and asks when it is not sure what an amount is. After you have checked the table it writes a PDF: every figure of the return with its section and the paper it came from, the wealth statement, legal ways to pay less, and the steps on Iris. You log in and submit yourself. Try it with `evaluation/sample_tax_folder`; real papers have not been tested.
- **File my return, step by step.** Ten steps from collecting the papers to the Active Taxpayers List, from FBR's own guide and the Ordinance, with your own figures at the steps that need them. You log in to Iris and submit yourself; the app is not connected to Iris.
- **Allowances and benefits.** 43 parts of a pay package, such as medical allowance, provident fund, gratuity, house rent and a company car: taxed, partly taxed or tax-free, with the words of the law. Questions about them in the chat get the same answer. A photo, PDF or Word file of a salary slip, a voice recording or one sentence works too: every line is named as an allowance or a deduction, with its law, and a line the app does not recognise is said to be unknown.
- **Plan my budget.** Tax, expenses and a savings goal together. School fees, Zakat, donations and pension payments also change the tax, and so the take-home pay. If the salary does not cover the budget, it works out the salary before tax that would.
- **Lower my tax.** What Zakat (section 60), school fees (60D), donations (61) and an approved pension fund (63) save, with their limits and what paying up to the limit would still save. Also the interest on a home loan (63A), a medical allowance (Second Schedule, clause 139), the costs of rent (15A) and business income (20), and tax already deducted (168). Under the form is the law behind each one, explained in two languages. It shows the tax only and gives no investment advice.
- **Compare two salaries.** Take-home pay of two offers, or before and after a raise.
- **Check a payroll.** A table of employees in a PDF, Word, text or CSV file, in photos of its pages, or pasted from Excel: who had too much or too little deducted, and whether an old year's rates or no deduction explains it. A row that does not fit the columns is listed, not guessed. In photos a lone "-" for no tax is often missed, so that row is listed too.
- **New from FBR.** Circulars and SROs that concern salaried people: a picture of each, what it means, and what was checked. If FBR extends the date to file, the app uses the new date. See [below](#how-the-law-stays-current).
- **Reply to an FBR notice.** Reads a file of a notice, or a photo of each page, on this computer: its section, the last day to reply, the tax year and the amount. It explains nine kinds of notice (sections 111, 114, 116, 120, 122, 137, 138, 176 and 177) with the words of the law, and drafts a reply with [brackets] for what only you know. Tested on made-up notices, such as `evaluation/sample_notice.png`, not on real ones.
- **Find a rule in your own words.** Type a question in Urdu, Roman Urdu or English and get the passages of the law that match its meaning, on this computer.
- **What the app has learned.** Every correction you gave, whether it is in use, and a button to forget it.
- **What changed in the law.** Compares the two newest Ordinances word by word. Between February and June 2026, 66 parts changed, 14 are new and 4 were removed.
- **Map of the law.** 446 parts of the Ordinance and the 792 references between them. If a first search is not enough, the agent also reads what the passages it found refer to. In a small test this did not find clearly more of the right sections, so it is not used in the first search. Under the map you can ask about the sections, or add a picture that names some, such as a notice: "Explain this section", "149 ka 61 se kya taluq hai?". The small models on this computer answer with the law's own words, also when there is an API key, and the map moves to the sections in the answer. They write no new text, so they cannot reason about a personal case.

## The tax trap finder

The rules are code: both rate tables, the 75% rule that chooses between them, the surcharge, and the allowances and credits for Zakat, school fees, donations and pension payments. The finder is not told where the traps are. It works out the tax for thousands of incomes, looks for jumps, and narrows each one down to the exact rupee. It found these:

| Trap | Example | What one more rupee costs |
| --- | --- | --- |
| **The 75% rule** (First Schedule, Part I, Division I). The lower salary rates need a salary above 75% of taxable income. | Tax year 2027, salary Rs 30 lakh a year, rent growing to Rs 10 lakh | Rs 453,999 |
| **The surcharge** (section 4AB). 9% of the whole tax once taxable income passes Rs 1 crore. Ended for salaried people in tax year 2027. | Tax year 2026, salary growing past Rs 1 crore | Rs 241,289 |
| **School fees** (section 60D). The allowance ends at a taxable income of Rs 15 lakh. | Tax year 2027, fees of Rs 6 lakh, 2 children | Rs 3,299 |

For each person it shows how much room is left before the next trap, a chart of the drop, the words of the law, and the smallest change that gets them out: more Zakat, a higher salary, or part of a bonus paid after 30 June. It also shows the lowest tax the pension and donation credits allow. Under the result it explains the calculation step by step in simple words, and every legal way out links to its page in FBR's Ordinance.

**Its chat** answers questions such as "agar rent 2 lakh aur barhe?". A model trained for it reads the question on this computer: what is asked, the language, and what each amount is. The calculator then works out the figures, so the model never makes up a number. The training questions are in `data/training/trap_questions.txt`; on 64 test questions written before them:

| Measure | Right |
| --- | --- |
| What is asked | 61/64 |
| Language | 64/64 |
| Amounts named correctly | 20/21 |

The training and the test questions have the same author, so expect less on other people's questions; in five-fold cross-validation on the training questions 83% were understood. Train it with `.venv\Scripts\python -m training.traps`, and add `test` to score it.

**Limits.** It knows only the rules listed above, and other income that is taxed together with the salary. Bank profit, dividends, capital gains and exports taxed separately are left out. Drops below about Rs 600 can be missed. It is a calculation, not tax advice.

## Models and data at a glance

| Model | Its job | What it learned from | Test |
| --- | --- | --- | --- |
| **Topic model**, softmax regression | Sorts a question into 34 topics | 397 questions in three languages | Right part of the law for 60 of 62 |
| **Slip network**, 48 hidden units | Finds the salary and the tax on a slip | 6,000 made-up slips with reading mistakes added | Salary 74 of 90, tax 61 of 90 |
| **Search model**, fine-tuned multilingual-e5-small | Finds the English law for a question in Urdu or Roman Urdu | 1,756 questions about the Ordinance, 276 user questions, 44 FAQs, 150 explanations and 1,039 titles | 53 of 62, before 29 |
| **Trap chat model**, four softmax layers | Understands "agar rent 2 lakh kam ho?" | 331 questions with the amounts marked | 61 of 64 |

These four were trained on a laptop without a graphics card. With an API key the agent also uses ready-made models: `gpt-4.1` to understand and write, `text-embedding-3-small` to search, and `gpt-4o-mini-transcribe` for voice. RapidOCR reads photos.

**How the data goes in.** The questions are plain text: a topic, then its questions (`e` English, `r` Roman Urdu, `u` Urdu). For the trap chat each amount is marked with what it is.

```text
[calculation]                                 the topic to learn
e how much tax on 120000 per month
r Salary par kitna tax lagta hai?

[what_if]
e what if my salary goes up by <salary+ 1 lakh>
```

Code turns the text into numbers, the model guesses, and the mistake moves its weights a little. This repeats, for the topic model 150 times. The result is a small file of weights, which the app loads. The tables each model learned from are in [`datasets/`](datasets/README.md).

**Built with**

| Part | Tools |
| --- | --- |
| Agent | LangGraph, 11 steps with a search again when the first is weak |
| Search | Chroma, BM25, reciprocal rank fusion, 1,223 passages of FBR documents |
| Own models | NumPy in the app; PyTorch and Hugging Face for the fine-tuning |
| Reading files | PyMuPDF, RapidOCR, python-docx |
| Corrections | MongoDB |
| App | Streamlit, in English, Urdu and Roman Urdu |
| Tests | pytest, 922 tests, run on GitHub at every push |

## Without an API key

Three small models on this computer do the work, and nothing goes to an online AI service.

A model trained for this project (softmax regression on letter groups, words and a small three-language glossary, written in NumPy) sorts a question into 34 topics. A salary, with or without a bonus, goes to the calculator. A question about the rules gets the passages of the law on its topic, word for word, with the sentence that fits best highlighted, because the model writes no text of its own.

It was trained on 397 questions in `data/training`: 334 written for this project and 63 in Roman Urdu from an open dataset about FBR, [fbr-tax-qna-30](https://huggingface.co/datasets/fbr-tax-dataset-pk/fbr-tax-qna-30) (MIT; only its questions are used). On the 100 questions in `evaluation/`, which are not in the training data:

| Measure | Topic model |
| --- | --- |
| Kind of question recognised | 92/100 |
| Language recognised | 100/100 |
| Right part of the law shown | 60/62 (keyword search alone: 27/62) |

These scores were looked at while the model was being built, so they are somewhat optimistic. In five-fold cross-validation on the 334 questions, 85% got the right topic.

Train and score it with `.venv\Scripts\python -m src.local_mode`.

**It reads slips too.** A second model, a small neural network (one hidden layer, NumPy), finds the salary and the tax on a slip. Real slips are private, so it was trained on 6,000 made-up ones, with the mistakes that OCR makes in a poor photo added on purpose. Half of them have the pay of a real job, from 514 job ads in Pakistan ([SkillzDunya](https://huggingface.co/datasets/skillzdunya/pakistan-government-and-private-job-ads), CC BY 4.0). The scores were the same without the ads. Rules cover what it does not find, such as a sentence in an email. The test uses 90 new photos, blurred and tilted, with labels that are not in the training data:

| 90 slip photos | Rules alone | With the network |
| --- | --- | --- |
| Salary right | 50/90 | 74/90 |
| Tax right | 50/90 | 61/90 |

The test slips are made up as well, so expect other results on real ones. That is why you confirm every figure. Train it with `.venv\Scripts\python -m src.slip_model` (10 seconds) and test it with `.venv\Scripts\python -m evaluation.run_slip_test`.

**It searches by meaning.** The law is in English, but questions come in Urdu and Roman Urdu. For this, [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT) was fine-tuned to match a question with the passage that answers it. "Find a rule in your own words" uses it, and so does a question whose topic is unclear. The numbers show how often the right section was among the first three passages, on the 62 rule questions in `evaluation/`, which were not used for training:

| Search | All | English | Roman Urdu | Urdu |
| --- | --- | --- | --- | --- |
| Keywords (BM25) | 27/62 | 19/32 | 8/15 | 0/15 |
| The model as downloaded | 29/62 | 21/32 | 5/15 | 3/15 |
| **After fine-tuning** | **53/62** | 29/32 | 12/15 | 12/15 |
| With the English words of the glossary added to the question | 54/62 | 28/32 | 13/15 | 13/15 |

- **Data about Pakistan's tax:** 1,756 questions from the open dataset [tax_ordinance_2024_qa_dataset](https://huggingface.co/datasets/HolyMorphsim/tax_ordinance_2024_qa_dataset), 276 user questions (216 written for this project, 60 from fbr-tax-qna-30), 44 questions and answers from FBR's [Iris FAQs](https://e.fbr.gov.pk/SOP/IRIS/Iris_FAQs.pdf), 1,039 section titles and 150 sentences that explain a section. Another 53 questions were held out to decide when to stop.
- **The open questions about the Ordinance** come without their place in the law, so `training/data.py` finds the passage by the words an answer shares with it. Of 7,800 questions, those without a clear passage were left out. The dataset names no licence, so it is downloaded for training and is not in this repository.
- **Training:** contrastive, on a laptop processor, in two rounds: 200 steps, then up to 150 steps on the passages that the model itself confused with the right ones. The second round raised the held-out score from 36 to 40 of 53.
- **Formal questions gained nothing:** on 321 questions about the Ordinance that were kept out of the training, the right section was in the first three for 278/321 before and 279/321 after. The training helps with everyday questions, above all in Urdu and Roman Urdu.
- **In the app:** the vocabulary is cut from 250,000 to 47,352 word pieces and the numbers are stored in 8 bits, so the file is 37 MB instead of 471 MB. It runs on NumPy, without PyTorch, in about 0.05 seconds a question.
- **Limits:** the topics and the glossary were written by someone who had seen the test questions, so the scores are somewhat optimistic. The agent still searches with online embeddings, because the two have not been compared there.

Train it again with the steps in `training/finetune.py` (it needs PyTorch, and results can differ a little), and test it with `.venv\Scripts\python -m evaluation.run_search_test`.

## Learning from mistakes

Corrections are kept in [MongoDB](https://www.mongodb.com/try/download/community) (database `income_tax_assistant`, collection `mistakes`). The app uses `mongodb://localhost:27017`, or the address in `MONGODB_URI`. Without MongoDB it works the same but learns nothing new.

| Mistake | What you do | What it learns |
| --- | --- | --- |
| A question is misunderstood (without a key) | Pick the right topic | The topic model is trained again with your question |
| A slip is read wrongly | Correct the figures | The slip network is trained a little more with that layout |
| A form does not know a word ("7,500 for Ali") | Say which field it belongs to | The word is known from then on |
| An answer is wrong or incomplete (with a key) | Write what is wrong | The question is answered again with your note as a hint. The note also comes back when the same question is asked in other words |

A new model is used only if it scores at least as well as the old one on the 100 questions or the 90 slip photos. A note never overrides the law: the answer still needs a passage that proves it. "What the app has learned" lists every correction and can forget it, which also trains the model again without it.

## Voice

Press the microphone in the question box. An online speech model writes down what you said, and you correct it before it is answered.

Spoken Urdu first came back in Hindi script in 2 of 3 recordings. The app now gives the speech model a hint in the language of the page and rewrites any Hindi script as Urdu. After that, 24 of 24 tries with 3 Urdu and 3 English recordings were right. The recordings were spoken by a computer. Real voices, accents and noise have not been tested.

## Put it online for free

`online/streamlit_app.py` starts the app without an online AI service: it ignores any API key, so visitors can't spend your credit, and it saves nothing. [Streamlit Community Cloud](https://share.streamlit.io) hosts it for free: sign in with GitHub, choose this repository, set the main file to `online/streamlit_app.py`, and choose Python 3.13 under Advanced settings. Vercel and Netlify can't run it, because Streamlit needs a server that keeps running.

## How files are read

1. **Read.** Text comes straight from emails (with attachments), Word files and PDFs. Scanned PDFs and photos go through OCR on this computer; a tilted photo is straightened.
2. **Hide.** Only lines about pay, dates or amounts are sent to the LLM. CNIC, account, NTN and phone numbers, names and emails are removed first, and so are lines that try to give the LLM instructions. The app shows exactly what was sent.
3. **Find.** The LLM copies out the salary, the tax deducted and the month. Code drops any amount that is not printed in the file. Bank statements are read by code alone and are not sent to the LLM.
4. **Confirm.** The user checks or corrects every value.
5. **Compare.** The calculator works out the tax due, and code writes the difference. If the file does not show its tax year, the agent asks, because the rates differ.

A bank statement shows take-home pay, so the salary before tax is an estimate that assumes income tax was the only deduction. The answer says so.

OCR uses RapidOCR instead of the Tesseract named in the proposal: it installs with `pip`, so there is no separate program to set up.

## How the law stays current

Once a day, while the app is open, it looks at [FBR's Ordinance page](https://www.fbr.gov.pk/categ/income-tax-ordinance/326). If there is a newer Income Tax Ordinance, it:

1. **Downloads** it, from `fbr.gov.pk` only.
2. **Reads** the salary slabs and the surcharge with code, not with the LLM.
3. **Checks** them. The new Finance Act must be included, every slab must follow the one before it, and each fixed amount must equal the tax on the slabs below it.
4. **Uses** it: the new tax year appears in the calculator, and the search is rebuilt (about a minute, and less than one US cent of embeddings).

If a check fails, the app keeps the old law and shows a warning with a link to the new one. Each update is a folder in `data/updates`; delete the folder to undo it.

**FBR's notices.** Once a day, with or without an API key, the app also reads FBR's own lists of circulars and SROs. It keeps those whose title concerns salaried people and that came out since 1 July, takes a picture of the first page, and reads that picture on this computer.

Only one thing is updated from a notice: the last date to file a return. All six checks must pass: the number is the one in FBR's list, the notice names section 214A, the tax year is the same in both, it is for people who file by 30 September, the new date is the latest one in the notice, and it is within six months. A draft, or a notice that fails a check, changes nothing: the app shows it and says why. Tax rates come only from the Ordinance. The five extension circulars of 2024 to 2026 that were tried were all read correctly.

Still done by hand: the circulars, the penalty table of section 182, the FBR web pages and the withholding rate card. The 2027 rate card is left out of the search once a later tax year is added.

## Your data

- **Only your corrections are stored**, in MongoDB on this computer. Chats, files and salaries stay in memory and are gone when the browser tab closes.
- **What a correction contains:** your question without its amounts, your note, a word, or the row labels of a slip with the amounts scaled so that the largest is 100,000. CNIC, account and phone numbers are removed. Your salary is not in it, but a name you type in a note or a form can be. The database is not encrypted and has no password; MongoDB accepts connections from this computer only, which is its default.
- **What goes to the online AI service**, over HTTPS: your questions, earlier messages in the chat (including salary amounts) and the pay lines of a file. Bank statements are not sent. Private numbers typed in the chat are hidden too. The provider does not train on API data by default and keeps abuse logs for up to 30 days ([source](https://developers.openai.com/api/docs/guides/your-data)).
- **Who can open the app:** only this computer (`address = "localhost"` in `.streamlit/config.toml`).
- **FBR's website:** once a day the app opens FBR's Ordinance page to look for a newer law. Nothing about you is sent.
- **Fonts** load from Google Fonts, so Google sees the computer's IP address.
- **Known gap:** names are found by pattern, so a name inside a pay line can be missed. Look at "What was sent to an online AI service".
- **Voice** recordings go to the online AI service.
- **Online version:** what visitors type is handled in the memory of the host. It is not saved or sent to the online AI service.
- **Before putting the full version online:** add accounts and HTTPS, and a password and encryption for the database.

## What is here

- `app.py`: the Streamlit app. Ask a question, or upload a file, check the values and get the comparison. Every result links to the FBR page it came from.
- `src/tools.py`: the screens of the tools. `src/planner.py`: their sums. `src/law_changes.py` and `src/law_graph.py`: the comparison and the map of the law. `src/tools_text.py`: their words in the three languages.
- `src/traps.py`: finds the traps in the law. `src/trap_model.py` and `src/trap_chat.py`: its chat. `training/traps.py`: how the chat's model was trained.
- `src/payroll_file.py`: reading a payroll. `src/map_chat.py`: the questions under the map.
- `src/notice.py`: reading an FBR notice and drafting the reply. `src/slip_model.py` and `src/slip_rules.py`: reading a slip without the LLM.
- `src/local_mode.py`: the topic model and answers without an online model. `data/training`: its questions and glossary, and the pay in the job ads.
- `src/memory.py`: the corrections in MongoDB. `src/learning.py`: how the models learn from them.
- `src/search_model.py`: search by meaning, with the fine-tuned model in `data/search_model`. `training/`: how it was fine-tuned.
- `datasets/`: what each model was trained on, as tables, with a short guide. `presentation/`: the slides, a 44-second introduction (the problem, the app and how it differs) and a 44-second video of the features.
- `src/sections.py`: the explanations of sections. `src/fill.py`: reads a sentence, bill or list into a form.
- `src/voice.py`, `online/`: spoken questions, and the online version.
- `src/ui_text.py`: every word of the interface in English, Urdu and Roman Urdu. `src/style.py`: colours and layout.
- `src/tax_calculator.py`: salary tax for tax years 2026 and 2027, with a slab-by-slab breakdown. No LLM.
- `src/news.py`: FBR's circulars and SROs. `src/pay_law.py`: what the law's words under each allowance mean. `src/slip_items.py`: the lines of a salary slip.
- `src/updates.py`: finds, checks and adds a newer Ordinance.
- `src/build_knowledge_base.py`: turns the FBR documents in `data/raw` into cited chunks in `data/processed/chunks.jsonl`.
- `src/agent.py`: the LangGraph agent. `src/baselines.py`: the two systems it is compared with (LLM alone, plain RAG).
- `evaluation/build_test_set.py`: the 60 test questions with gold answers, written to `evaluation/test_set.json`.
- `evaluation/run_evaluation.py`: runs all three systems on the test set and scores them. Every answer is saved in `evaluation/results.json`.
- `evaluation/fresh_set.json` and `final_set.json`: 40 questions written later (see Results); answers in `new_question_results.json`.
- `src/tax_folder.py`: sorts a folder of papers and writes the PDF for the return. `evaluation/make_tax_folder.py` makes the sample folder.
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
| Calculations correct | 1/25 | 19/25 | 25/25 |
| Rules answers correct | 8/22 | 19/22 | 22/22 |
| Two-part questions correct | 0/2 | 2/2 | 2/2 |
| Asks for a missing detail | 3/5 | 3/5 | 5/5 |
| Declines out-of-scope questions | 1/6 | 4/6 | 6/6 |
| **All questions correct** | **13/60** | **47/60** | **60/60** |
| Correct in English | 7/39 | 35/39 | 39/39 |
| Correct in Roman Urdu | 3/12 | 9/12 | 12/12 |
| Correct in Urdu | 3/9 | 3/9 | 9/9 |
| Answer uses the gold FBR section | – | 23/24 | 24/24 |
| Median seconds per question | 1.6 | 1.9 | 2.6 |
| Cost per 100 questions (US$) | 0.16 | 0.57 | 0.75 |

How to read this:

- **One score was corrected on 31 December 2026.** The code marked "you owe no tax" as wrong because the figure 0 was missing (question C09). That gave the LLM alone and plain RAG one point too few each.
- **The agent's score is optimistic.** Its prompts were improved while looking at these questions.
- **On new questions it scores lower.** `fresh_set` (26 questions in users' own words) found faults in search: 18 right before the fixes, 22 and 23 after. Those runs used `gpt-4.1-mini`. `final_set` (14 questions) was asked only after all changes: **13 right** with `gpt-4.1`, 11 with `gpt-4.1-mini`, 8 for plain RAG with either. That is the fairest number, but the sample is small and the model was chosen after seeing it.
- **Why `gpt-4.1`:** `gpt-4.1-mini` read the wrong row of the bank-profit rate table. On the same 60 questions `gpt-4.1` costs about 5 times as much ($0.75 against $0.15 per 100) and is no slower. The earlier run is in `evaluation/results_gpt-4.1-mini.json` (59/60).
- **These scores are from before the last fix.** The agent used to say that the owner of a 1300cc car with a low salary need not file (`F03`), because search found section 115 and not section 114. After the fix, six questions like it, asked four times each, were all correct. On 31 December 2026 the 40 new questions were run again with the finished app: 26 of 26 and **13 of 14** right (`evaluation/new_questions_31_december.json`). The miss (`H07`) gave the car tax for filers and left out the rate for non-filers. All 10 test files were read and answered correctly. The 60 questions have not been run again.
- The grader is the same model as the systems it grades, so it may miss mistakes they share.
- Scores change between runs. With `gpt-4.1-mini` the agent scored 57 to 59 on the 60 questions; calculations were 25/25 every time.
- The agent's own check sometimes makes a right answer worse. In the run that scored 57, it changed "a wealth statement is required" (R19) to "only if a notice is sent".
- The judge makes small mistakes. In an earlier run it marked two answers "partial" for adding correct detail.
- The LLM alone answers English questions in Urdu. The judge does not take marks off for this.
- Cost is an estimate from token counts, without embeddings or grading. Looking for a quote for each sentence was added later; with it, 100 questions about the rules cost about $2.

Run it again with `.venv\Scripts\python -m evaluation.run_evaluation`, or add `agent final_set` for the new questions.

## Limits

The 10 test files are clean, made-up samples in English. Automatic tests also cover sideways photos, scans with a printed footer, forwarded emails and several bank layouts. Real slips vary more, so check the values shown. In the chat, one file is checked as a salary slip; several files together are read for ways to lower the tax.

The calculator uses the salary table, which applies when salary is more than 75% of taxable income. It treats the amount entered as taxable income and does not apply tax credits; the budget, tax savings and return tools do. This is general information, not professional tax advice.

## License

The code is under the [MIT License](LICENSE). The FBR documents in `data/raw` belong to their publishers.
