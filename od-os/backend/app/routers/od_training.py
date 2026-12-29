"""The training dashboard: teach answers, try them, and see what nobody has taught yet."""
import csv
import io

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.ai import training
from app.ai.agents import AGENTS
from app.models.od_training import Training, Untaught
from app.routers.od_records import current
from app.services.od_access import Who, audit, notify

router = APIRouter(prefix="/os/training", tags=["OD OS training"])


def trainer(who: Who = Depends(current)) -> Who:
    if not who.has("ai.train"):
        raise HTTPException(status_code=403, detail="Only a trainer can do that.")
    return who


class EntryIn(BaseModel):
    kind: str = Field("answer", pattern="^(answer|task)$")
    question: str = Field(min_length=2, max_length=500)
    other_ways: str = Field("", max_length=4000)
    answer: str = Field(min_length=1, max_length=6000)
    agent: str = "all"
    active: bool = True


def _row(t):
    return {"id": t.id, "kind": t.kind, "question": t.question, "other_ways": t.other_ways, "answer": t.answer, "agent": t.agent,
            "active": t.active, "used": t.used}


def _save(who, body: EntryIn, row: Training):
    if body.agent != "all" and body.agent not in AGENTS:
        raise HTTPException(status_code=400, detail="No such agent.")
    if not training.words(body.question) or not body.answer.strip():
        raise HTTPException(status_code=400, detail="Write a question and its answer.")
    row.question, row.answer = body.question.strip(), body.answer.strip()
    row.other_ways, row.agent, row.active = body.other_ways.strip(), body.agent, body.active
    row.kind = body.kind
    if row.kind == "task":
        row.agent = "trained"
    who.db.add(row)
    who.db.flush()
    # anything now answered leaves the "not taught" list
    if row.active and row.kind == "answer" and row.agent in ("all", "trained"):
        for missed in who.db.query(Untaught):
            if training.search(who.db, missed.question, "trained")[0] >= training.SURE:
                notify(who.db, who.user, missed.askers or [], f"answered your question: {missed.question}"[:200], "/os/ai")
                who.db.delete(missed)


@router.get("")
def overview(who: Who = Depends(trainer)):
    db = who.db
    return {
        "entries": [_row(t) for t in db.query(Training).order_by(Training.id.desc())],
        "untaught": [{"id": m.id, "question": m.question, "times": m.times}
                     for m in db.query(Untaught).order_by(Untaught.times.desc(), Untaught.last_at.desc()).limit(100)],
        "agents": [["all", "Every chat"]] + [[k, a["name"]] for k, a in AGENTS.items()],
    }


@router.post("", status_code=201)
def teach(body: EntryIn, who: Who = Depends(trainer)):
    row = Training(created_by_id=who.user.id, used=0)
    _save(who, body, row)
    audit(who.db, who.user, f"Taught the assistant: {row.question}"[:200], "training", row.id)
    who.db.commit()
    return _row(row)


@router.put("/{entry_id}")
def change(entry_id: int, body: EntryIn, who: Who = Depends(trainer)):
    row = who.db.get(Training, entry_id)
    if not row:
        raise HTTPException(status_code=404, detail="Not found")
    _save(who, body, row)
    audit(who.db, who.user, f"Changed a taught answer: {row.question}"[:200], "training", row.id)
    who.db.commit()
    return _row(row)


@router.delete("/{entry_id}", status_code=204)
def forget(entry_id: int, who: Who = Depends(trainer)):
    row = who.db.get(Training, entry_id)
    if row:
        audit(who.db, who.user, f"Removed a taught answer: {row.question}"[:200], "training", row.id)
        who.db.delete(row)
        who.db.commit()


@router.delete("/untaught/{item_id}", status_code=204)
def dismiss(item_id: int, who: Who = Depends(trainer)):
    row = who.db.get(Untaught, item_id)
    if row:
        who.db.delete(row)
        who.db.commit()


class TryIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    agent: str = "trained"


@router.post("/try")
def try_it(body: TryIn, who: Who = Depends(trainer)):
    """What a chat would find. Nothing is counted or noted."""
    best, row = training.search(who.db, body.question, body.agent)
    return {"match": round(best * 100), "would_answer": best >= training.SURE,
            "question": row.question if row else None, "answer": row.answer if row else None}


@router.post("/import")
def import_csv(file: UploadFile = File(...), who: Who = Depends(trainer)):
    """CSV with the header: question, answer (optional: other_ways separated by |, agent)."""
    raw = file.file.read(1_000_001)
    if len(raw) > 1_000_000:
        raise HTTPException(status_code=400, detail="The file is too large.")
    done, skipped = 0, []
    for number, line in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8-sig", "replace"))), start=2):
        line = {(k or "").strip().lower(): v.strip() for k, v in line.items() if isinstance(v, str)}
        try:
            body = EntryIn(question=line.get("question", ""), answer=line.get("answer", ""),
                           other_ways=line.get("other_ways", "").replace("|", "\n"), agent=line.get("agent") or "all")
            row = who.db.query(Training).filter(Training.question == body.question.strip(), Training.agent == body.agent).first()
            _save(who, body, row or Training(created_by_id=who.user.id, used=0))
            done += 1
        except (ValueError, HTTPException):
            skipped.append(number)
    audit(who.db, who.user, f"Imported {done} taught answers", "training")
    who.db.commit()
    return {"imported": done, "skipped_lines": skipped[:50]}
