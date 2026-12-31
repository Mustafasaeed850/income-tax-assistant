"""The app's mistakes and their corrections, kept in MongoDB. src/learning.py trains the models with them.

MongoDB runs on this computer unless MONGODB_URI names another server. Without it the app works as usual, but learns nothing new.
Each mistake is one document in income_tax_assistant.mistakes: {kind, text, right, language, learned, at}. Four kinds:
- topic: a question that was understood wrongly, and its right topic
- answer: a question that was answered wrongly, and what the user said about it
- slip: the labels of a slip, its amounts scaled so that the largest is 100,000, and what each row really is
- word: a word the forms did not know, and the field it belongs to
"""
import logging
import os
import re
import time
from datetime import datetime, timezone
from functools import lru_cache

from src import search_model
from src.file_intake import mask_private_numbers

DATABASE = "income_tax_assistant"
SAME = 0.72            # how alike two questions must be to count as the same one; 1 or 2 in 1,000 pairs about different topics are above it
_down = {"until": 0.0}


@lru_cache
def _connect(uri):
    import pymongo
    return pymongo.MongoClient(uri, serverSelectionTimeoutMS=1000)[DATABASE]["mistakes"]


def _mistakes():
    """The collection, or None if MongoDB is off. The online version is open to everyone, so it saves nothing."""
    if os.environ.get("TAX_APP_ONLINE") or time.time() < _down["until"]:
        return None
    try:
        found = _connect(os.environ.get("MONGODB_URI", "mongodb://localhost:27017"))
        found.database.client.admin.command("ping")
        return found
    except Exception:                                # not installed, not running, or a wrong address
        logging.warning("MongoDB can't be reached, so nothing new is learned")
        _down["until"] = time.time() + 30            # not tried again at every click
        return None


def ready():
    return _mistakes() is not None


def add(kind, text, right, language=None, learned=True):
    """The same mistake again replaces the earlier one."""
    if (found := _mistakes()) is not None:
        found.replace_one({"kind": kind, "text": text}, {"kind": kind, "text": text, "right": right, "language": language, "learned": learned,
                                                         "at": datetime.now(timezone.utc)}, upsert=True)


def every(kind=None, learned=None):
    """Newest first."""
    if (found := _mistakes()) is None:
        return []
    return list(found.find({k: v for k, v in (("kind", kind), ("learned", learned)) if v is not None}).sort("at", -1))


def remove(mistake):
    if (found := _mistakes()) is not None:
        found.delete_one({"_id": mistake["_id"]})


def without_amounts(question):
    return re.sub(r"\d[\d,.]*", "0", mask_private_numbers(" ".join(question.split())[:300], typed=True))


def notes(question):
    """What users said about wrong answers to this question, asked in the same or other words."""
    question, found = without_amounts(question), every("answer")
    if not found:
        return []
    if not search_model.available():
        return [m["right"] for m in found if m["text"].lower() == question.lower()]
    asked = search_model.embed("query: " + question)
    return [m["right"] for m in found if float(asked @ search_model.embed("query: " + m["text"])) >= SAME][:2]


def words():
    """{word: field} the forms have learned."""
    return {m["text"]: m["right"] for m in every("word")}
