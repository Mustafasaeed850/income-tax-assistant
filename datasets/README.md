# Datasets

What the four models of this project learned from, as tables that open in Excel.

| Folder | What is in it | Where it came from | Training code | Trained model |
| --- | --- | --- | --- | --- |
| `1_Topic_model` | 397 questions on 34 topics: 334 in English, Roman Urdu and Urdu, and 63 in Roman Urdu | 334 written for this project; 63 from [fbr-tax-qna-30](https://huggingface.co/datasets/fbr-tax-dataset-pk/fbr-tax-qna-30), each put under its topic here | `src/local_mode.py` | `data/training/model.npz` |
| `2_Slip_network` | 6,000 salary slips as text with the right figures, the pay in 514 job ads in Pakistan, and the text of 90 test photos | Slips made up by code, because real ones are private. Half of them have the pay of a job from [SkillzDunya's ads](https://huggingface.co/datasets/skillzdunya/pakistan-government-and-private-job-ads) | `src/slip_model.py` | `data/training/slip_model.npz` |
| `3_Search_model_fine_tuned` | 1,756 questions about the Income Tax Ordinance, 276 user questions, 44 questions from FBR's Iris FAQs, 150 explaining sentences and 1,039 section titles, each with the passage that answers it; 53 questions held out | [tax_ordinance_2024_qa_dataset](https://huggingface.co/datasets/HolyMorphsim/tax_ordinance_2024_qa_dataset), fbr-tax-qna-30, [FBR](https://e.fbr.gov.pk/SOP/IRIS/Iris_FAQs.pdf); 216 user questions and the explanations written for this project | `training/data.py`, `training/finetune.py` | `data/search_model` |
| `4_Trap_chat_model` | 204 questions with the amounts marked, and 64 test questions. 127 more come from the topic questions, 331 in all | Written for this project | `training/traps.py` | `data/training/trap_model.npz` |

The 1,756 questions about the Ordinance are not in this folder, because their dataset names no licence. `python -m training.data` downloads them and finds the passage for each.

`test_questions_100.csv` holds the 100 questions the whole assistant was tested on. The FBR documents are in `data/raw`, and the 1,223 passages cut from them in `data/processed/chunks.jsonl`.

## How each model was trained

1. **Topic model.** Softmax regression on words, groups of 2 to 5 letters and a glossary. `python -m src.local_mode`
2. **Slip network.** A neural network with one hidden layer of 48 units, 6 times through the slips. The mistakes of reading a poor photo are added on purpose. `python -m src.slip_model`
3. **Search model.** [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), fine-tuned in two contrastive rounds. In the second, the wrong answers are the passages the model itself confused with the right ones. The steps are in `training/finetune.py`.
4. **Trap chat model.** Four softmax layers on letters, words and the search model's view of the meaning. `python -m training.traps`

The scores and their limits are in the [main README](../README.md#without-an-api-key). The output of each training is in `training_result.txt`.

## Licences

- fbr-tax-qna-30: MIT. Only its questions are used, not its answers.
- Job ads: SkillzDunya, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Only the job and the pay are kept, and ads with an unclear pay are left out.
- The passages of the law and the Iris FAQs come from documents published by FBR.
