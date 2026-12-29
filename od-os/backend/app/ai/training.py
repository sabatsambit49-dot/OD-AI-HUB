"""Finds a taught answer for a question. No model is involved, so the answer is exactly what was typed in."""
import re
from datetime import datetime
from difflib import SequenceMatcher

from app.ai.documents import basic
from app.models.od_training import Training, Untaught

# words that don't change what is being asked; who/when/where/how/why are kept on purpose
FILLER = set("a an the is are am was were be do does did i you we me my our your us it its of to for in on at and or "
             "please can could would will shall tell about what whats which give know want need there this that any "
             "hi hello hey sir madam".split())
SURE, MAYBE = 0.75, 0.4
# these answer a question, so a taught answer can be given word for word
DIRECT = {("trained", "ask"), ("general", "chat"), ("ciinzo", "question"), ("hr", "policy"), ("support", "reply"),
          ("academy", "learn")}


def words(text):
    out = []
    for w in re.findall(r"\w+", (text or "").casefold().replace("'", "")):
        if w in FILLER:
            continue
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out or re.findall(r"\w+", (text or "").casefold())


def _same(a, b):
    """Equal, or a small typing mistake in a longer word."""
    return a == b or (min(len(a), len(b)) >= 4 and not (a + b).isdigit() and SequenceMatcher(None, a, b).ratio() >= 0.83)


def score(asked, taught) -> float:
    a, b = words(asked), words(taught)
    if not a or not b or {w for w in a if w.isdigit()} != {w for w in b if w.isdigit()}:
        return 0.0          # 'class 10' is not 'class 12'
    left, hits = list(b), 0
    for w in a:
        match = next((x for x in left if _same(w, x)), None)
        if match:
            left.remove(match)
            hits += 1
    return 2 * hits / (len(a) + len(b))


def search(db, question, agent, kind="answer") -> tuple:
    """(best score, entry) among what was taught for this agent or for all."""
    best = (0.0, None)
    rows = db.query(Training).filter(Training.active.is_(True), Training.kind == kind, Training.agent.in_(("all", agent))).order_by(Training.id.desc())
    for row in rows:
        s = max(score(question, q) for q in [row.question, *row.other_ways.splitlines()] if q.strip())
        # an answer taught for this agent beats a general one that matches equally well
        if s > best[0] or (s == best[0] and s and row.agent == agent and best[1].agent == "all"):
            best = (s, row)
    return best


def note_untaught(db, question, user_id=None):
    key = " ".join(sorted(words(question)))[:500]
    if not key:
        return
    row = db.query(Untaught).filter(Untaught.key == key).first()
    if row:
        row.times, row.last_at = row.times + 1, datetime.utcnow()
        row.askers = sorted({*(row.askers or []), *([user_id] if user_id else [])})[:100]
    elif db.query(Untaught).count() < 500:
        db.add(Untaught(key=key, question=question[:500], times=1, askers=[user_id] if user_id else []))


def reply(db, agent, skill, question, user_id=None):
    """(answer, sources) when no model is needed, otherwise None."""
    if (agent, skill) not in DIRECT:
        return None
    best, row = search(db, question, agent)
    if row is not None and best >= SURE:
        row.used += 1
        return row.answer, ["Taught by your team"]
    exact = basic(question)
    if exact:
        return exact, ["Calculated"]
    if agent == "trained" and search(db, question, agent, "task")[0] >= SURE:
        return "Attach the PDF or document with the paperclip button, then send this again.", ["Needs a document"]
    # only questions go to the trainer: not pasted text or long requests
    if len(question) <= 300 and "\n" not in question.strip():
        note_untaught(db, question, user_id)
    if agent != "trained":
        return None             # the model still answers in the other chats
    text = "I haven't been taught that yet. It has gone to the trainer, and you'll be told when there's an answer."
    if row is not None and best >= MAYBE:
        text = f"I haven't been taught that exactly. Did you mean: “{row.question}”? Ask it that way and I can answer."
    return text, ["Not taught yet"]
