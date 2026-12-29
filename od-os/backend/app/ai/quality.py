"""What a small model gets wrong is done in code here: numbers, workloads and formats, plus checks on its wording."""
import re
from datetime import datetime, timedelta

from app.models.od import Project, Record
from app.models.user import User
from app.models.work import WorkBug, WorkMember, WorkTask

# these are calculated from OD OS records; the model is not asked
COMPUTED = {("management", "daily"), ("management", "weekly"), ("project", "progress"), ("project", "assign"), ("founder", "brief")}
# factual work gets a low temperature
CAREFUL = {"tasks", "rewrite", "repurpose", "question", "documentation", "summarize", "analyze", "policy", "reply", "brief", "ad", "reel"}


def _team_ids(who):
    from app.services.work_access import Access
    return Access(who.db, who.user).teams_with("tasks.view_team")


def _tasks(who):
    query = who.db.query(WorkTask)
    return query if who.admin else query.filter(WorkTask.team_id.in_(_team_ids(who)) | (WorkTask.assignee_id == who.user.id))


def _named(task):
    due = f", due {task.due_date.isoformat()}" if task.due_date else ""
    return f"- {task.title} ({task.assignee.username if task.assignee else 'nobody'}{due})"


def _section(title, lines, limit=10):
    more = [f"- and {len(lines) - limit} more"] if len(lines) > limit else []
    return [f"{title}: {len(lines)}"] + lines[:limit] + more


def _projects(who):
    from app.routers.od_projects import involved
    return [p for p in who.db.query(Project) if involved(who, p)]


def _late(task, today):
    return bool(task.due_date and task.due_date < today and task.status != "done")


def activity(who, days):
    today = datetime.now().date()
    since = datetime.utcnow() - timedelta(days=days)
    tasks = _tasks(who)
    still = tasks.filter(WorkTask.status != "done").order_by(WorkTask.due_date).all()
    lines = _section("Completed in this period", [_named(t) for t in tasks.filter(WorkTask.completed_at >= since)])
    lines += [f"Still open: {len(still)}"]
    lines += _section("Overdue", [_named(t) for t in still if _late(t, today)])
    lines += _section("Due in the next 7 days", [_named(t) for t in still if t.due_date and today <= t.due_date <= today + timedelta(days=7)])
    if who.admin:
        bugs = who.db.query(WorkBug)
        lines += [f"New bugs in this period: {bugs.filter(WorkBug.created_at >= since).count()}",
                  f"Bugs not yet closed: {bugs.filter(WorkBug.status != 'closed').count()}"]
    return "\n".join(lines)


def progress(who, scope):
    today, lines = datetime.now().date(), []
    for p in _projects(who):
        if scope != f"project:{p.id}":
            continue
        cards = list(p.cards)
        by = lambda column: [c for c in cards if c.board_column == column]
        lines.append(f"Project {p.name}: {len(by('completed'))} of {len(cards)} tasks done.")
        lines += _section("In progress", [_named(c.task) for c in by("in_progress")])
        lines += _section("Waiting for review", [_named(c.task) for c in by("review")])
        lines += _section("At risk (past the due date)", [_named(c.task) for c in cards
                                                          if c.board_column != "completed" and c.task.due_date and c.task.due_date < today])
        lines += _section("Not started", [_named(c.task) for c in cards if c.board_column not in ("completed", "in_progress", "review")])
    return "\n".join(lines) or "No project chosen."


def assign(who, scope, text):
    """Each task goes to whoever has the fewest open tasks, counting the ones just handed out."""
    wanted = [t.strip(" -*•\t") for t in re.split(r"\n|;" if "\n" in text or ";" in text else ",", text)]
    wanted = [re.sub(r"^\d+[.)]\s*", "", t) for t in wanted if t][:20]
    ids = {m.user_id for p in _projects(who) if scope == f"project:{p.id}" for m in p.members}
    if not ids:
        ids = {m.user_id for m in who.db.query(WorkMember).filter(WorkMember.team_id.in_(_team_ids(who)))} or {who.user.id}
    people = who.db.query(User).filter(User.id.in_(ids), User.is_approved.is_(True)).order_by(User.username).all()
    load = {u.username: who.db.query(WorkTask).filter(WorkTask.assignee_id == u.id, WorkTask.status != "done").count() for u in people}
    if not load or not wanted:
        return "No one to assign to, or no tasks listed."
    before, lines = dict(load), []
    for task in wanted:
        name = min(load, key=lambda n: (load[n], n))
        load[name] += 1
        lines.append(f"- {task} | {name}")
    counts = ", ".join(f"{n} {c}" for n, c in sorted(before.items(), key=lambda x: x[1]))
    return "\n".join(lines) + f"\n\nOpen tasks before this: {counts}."


def focus(who):
    today = datetime.now().date()
    open_tasks = _tasks(who).filter(WorkTask.status != "done").order_by(WorkTask.due_date).all()
    items = []
    late = [t for t in open_tasks if _late(t, today)]
    if late:
        items.append(f"{len(late)} overdue task(s), oldest: {late[0].title} (due {late[0].due_date.isoformat()})")
    bugs = who.db.query(WorkBug).filter(WorkBug.status != "closed").count() if who.admin else 0
    if bugs:
        items.append(f"{bugs} bug(s) not yet closed")
    for r in who.db.query(Record).filter(Record.kind == "decision", Record.status == "open"):
        if r.data.get("date") and r.data["date"] <= today.isoformat():
            items.append(f"Follow up on the decision: {r.title}")
    soon = [t for t in open_tasks if t.due_date and today <= t.due_date <= today + timedelta(days=7)]
    if soon:
        items.append(f"{len(soon)} task(s) due within 7 days, first: {soon[0].title} ({soon[0].due_date.isoformat()})")
    unowned = [t for t in open_tasks if not t.assignee_id]
    if unowned:
        items.append(f"{len(unowned)} open task(s) with nobody assigned")
    if not items:
        return "Nothing is overdue, due this week or waiting on a decision."
    return "\n".join(f"{n}. {text}" for n, text in enumerate(items[:3], 1))


def report(who, job) -> str:
    skill = (job.agent, job.skill)
    if skill == ("project", "assign"):
        return assign(who, job.scope, job.input)
    if skill == ("project", "progress"):
        body = progress(who, job.scope)
    elif skill == ("founder", "brief"):
        body = focus(who)
    else:
        body = activity(who, 7 if job.skill == "weekly" else 1)
    note = (getattr(job, "input", "") or "").strip()
    return body + (f"\n\nYour note: {note}" if note else "")


# ---------------------------------------------------------------- checking the model's wording

HEADING = re.compile(r"\**\s*(task( title| details| name)?|tasks|description|priority)\s*\**\s*(\d+\s*)?(:.*)?$", re.I)


def task_lines(text):
    """'- task | priority' for each different task, at most six."""
    out, seen = [], set()
    for line in text.splitlines():
        m = re.match(r"\s*(?:[-*•]|\d+[.)])\s*(.+?)\s*(?:\|\s*(low|medium|high)\b.*)?$", line, re.I)
        if not m:
            continue
        title = re.sub(r"^\**\s*task\s*\d+\s*\**\s*[:.)-]\s*", "", m.group(1), flags=re.I).strip("* ")
        same = " ".join(re.findall(r"\w+", title.casefold()))
        if same and same not in seen and not HEADING.match(title):
            seen.add(same)
            out.append(f"- {title} | {(m.group(2) or 'medium').lower()}")
    return out[:6]


LABEL = re.compile(r"(?im)^[ \t]*\**[ \t]*(headline|text|call to action)[ \t]*\**[ \t]*:\**")
PLACEHOLDER = re.compile(r"\.{2,}|…|\[.*\]|\(.*(?:write|insert|add)\b.*\)|tbd|todo|.{0,2}", re.I)


def ads_in(text):
    """Each advert's fields; a new advert starts at every 'Headline:'."""
    parts, ads = LABEL.split(text), []
    for label, value in zip(parts[1::2], parts[2::2]):
        label = label.lower()
        if label == "headline":
            ads.append({})
        if ads:
            value = re.split(r"(?im)^\s*ad\s*\d+\s*$", value)[0]
            ads[-1][label] = value.strip().strip("*").strip()
    return ads


def ad_gaps(ad):
    return [name for name in ("headline", "text", "call to action") if PLACEHOLDER.fullmatch(ad.get(name, ""))]


def shape_problem(skill, text) -> str:
    if skill == "tasks" and len(task_lines(text)) < 3:
        return "Give at least 3 different tasks, each on its own line starting with '- '."
    if skill == "ad":
        ads = ads_in(text)
        wrong = [f"Ad {n} has no {' or '.join(ad_gaps(ad))}" for n, ad in enumerate(ads, 1) if ad_gaps(ad)]
        if len(ads) < 3:
            wrong.append(f"only {len(ads)} of 3 adverts")
        if wrong:
            return "; ".join(wrong) + ". Each advert needs a 'Headline:', a 'Text:' and a 'Call to action:' line."
    if skill == "reel" and not re.search(r"call to action", text, re.I):
        return "Start with a 'Hook:' line and end with a 'Call to action:' line."
    return ""


FACTUAL = {"marketing", "content", "ciinzo", "support", "hr", "research", "design", "founder"}
DETAIL = re.compile(r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|march|april|june|july|"
                    r"august|september|october|november|december|free|guarantee[ds]?|online|in-person|certificate|discount|"
                    r"experts?(?:[- ]led)?|attached)\b|(?:(?:₹|\$|\brs\.?)\s?)?\d+(?:[.,:]\d+)*(?:\s?%|[\s-]?(?:am|pm|hours?|days?|weeks?)\b)?", re.I)


def _same(detail):
    """One spelling per detail, so '2-hours' is '2 hour' and 'Rs 1,500' is '₹1500'."""
    d = re.sub(r"^rs\.?\s?", "₹", detail.lower()).replace(",", "")
    d = re.sub(r"^([₹$])\s", r"\1", d)
    d = re.sub(r"[\s-]?(am|pm|hour|day|week)s?$", r" \1", d) if d[:1].isdigit() or d[:1] in "₹$" else d
    d = d.replace(" %", "%")
    return re.sub(r"^(guarantee|expert)[ds]?(?=$|[- ])", r"\1", d)


def warnings(agent, skill, given, text) -> list:
    """Things for the person to check before using the answer."""
    out = []
    if agent in FACTUAL:
        body = re.sub(r"(?m)^\s*(?:\d+[.)]|#+)\s*|\b(?:scene|option|ad|caption|week|day|step)\s*\d+\b", "", text, flags=re.I)
        known = {_same(m.group(0)) for m in DETAIL.finditer(given)}
        known |= {k.split(" ")[0] for k in known if k[:1].isdigit()}       # "450" is known if "450 days" was given
        added = []
        for m in DETAIL.finditer(body):
            word = m.group(0).strip()
            if _same(word) not in known and word not in added:
                added.append(word)
        if added and agent != "design":
            out.append("Not in what you gave it, so check: " + ", ".join(added[:6]))
    limit = re.search(r"(?:under|below|at most|max(?:imum)?|within|less than)\s+(\d+)\s+words", given, re.I)
    if limit and len(text.split()) > int(limit.group(1)):
        out.append(f"Longer than asked: {len(text.split())} words, limit {limit.group(1)}")
    seconds = re.search(r"(\d+)[- ]?sec", given, re.I)
    if skill == "reel" and seconds and len(text.split()) > int(seconds.group(1)) * 5:
        out.append(f"Probably too long for a {seconds.group(1)}-second video")
    return out
