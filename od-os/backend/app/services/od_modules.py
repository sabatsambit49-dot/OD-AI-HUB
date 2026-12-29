"""What each OD OS module holds and who may do what with it.

see/add/manage are "staff" (any team member) or a permission name. A record is also visible to whoever
made it and to anyone named in one of its person fields. `moves` is status -> (from statuses, who).
"""

LONG = "long"


def F(key, label, type="text", required=False, options=None):
    return {"key": key, "label": label, "type": type, "required": required, "options": options}


def _approval(manage, extra=None):
    moves = {"approved": (("pending",), "decide"), "rejected": (("pending",), "decide"),
             "changes": (("pending",), "decide"), "pending": (("changes",), "owner")}
    moves.update(extra or {})
    return {"statuses": ["pending", "changes", "approved", "rejected", *(extra or {})], "initial": "pending",
            "pending": "pending", "moves": moves, "manage": manage}


def _simple(statuses, who="manage"):
    """Any status can be set from any other."""
    return {"statuses": list(statuses), "initial": statuses[0],
            "moves": {s: (tuple(x for x in statuses if x != s), who) for s in statuses}}


def M(section, label, fields, see="staff", add="staff", manage="hr.manage", **extra):
    base = {"section": section, "label": label, "fields": fields, "see": see, "add": add, "manage": manage,
            "statuses": [], "initial": "", "moves": {}, "pending": None, "notify_all": False}
    base.update(extra)
    return base


TITLE = F("title", "Title", required=True)
PERSON = F("person", "Person", "person", True)

MODULES = {
    # ---- workspace
    "announcement": M("Workspace", "Announcements", [TITLE, F("body", "Message", LONG, True)],
                      add="announce.post", manage="announce.post", notify_all=True),
    "meeting": M("Workspace", "Meetings", [
        TITLE, F("date", "Date and time", "datetime", True), F("link", "Meet / Zoom link", "link"),
        F("attendees", "Who attends"), F("agenda", "Agenda", LONG), F("minutes", "Minutes", LONG),
        F("actions", "Action items", LONG)], manage="announce.post", **_simple(("planned", "done", "cancelled"), "owner")),
    "document": M("Workspace", "Documents", [
        TITLE, F("folder", "Folder"), F("tags", "Tags"), F("file", "File", "file"), F("link", "Link", "link"),
        F("notes", "Notes", LONG), F("access", "Who can open it", "select", False, ["All staff", "Only selected people"]),
        F("shared", "Shared with", "people"), F("batch", "Class batch (its students can open it)", "record:batch")],
        manage="docs.manage"),
    "release": M("Workspace", "Product releases", [
        F("title", "Version", required=True), F("date", "Released on", "date", True), F("notes", "What changed", LONG)],
        add="announce.post", manage="announce.post"),
    "decision": M("Workspace", "Decisions", [
        TITLE, F("person", "Owner", "person"), F("date", "Follow up on", "date"), F("notes", "Notes and outcome", LONG)],
        see="founder.assistant", add="founder.assistant", manage="founder.assistant", **_simple(("open", "done"), "people")),
    "summary": M("Workspace", "Weekly summaries", [TITLE, F("person", "For", "person"), F("body", "Summary", LONG)],
        see="nobody", add="nobody", manage="nobody"),
    "request": M("Workspace", "Requests", [
        TITLE, F("type", "Type", "select", True, ["Purchase", "Software subscription", "Role change",
                                                  "Course publication", "Task completion", "Other"]),
        F("details", "Details", LONG, True)], see="approvals.decide", **_approval("approvals.decide")),
    # ---- people
    "profile": M("People", "Employee profiles", [
        F("title", "Full name", required=True), F("person", "Account", "person", True), F("employee_id", "Employee ID"),
        F("designation", "Designation"), F("department", "Department"), F("manager", "Reporting manager", "person"),
        F("joined", "Joining date", "date"), F("phone", "Phone"), F("skills", "Skills", LONG)],
        see="hr.manage", add="hr.manage"),
    "leave": M("People", "Leave", [
        F("title", "Reason", required=True), F("type", "Leave type", "select", True, ["Casual", "Sick", "Earned", "Unpaid"]),
        F("date", "From", "date", True), F("end", "To", "date", True), F("details", "Details", LONG)],
        see="hr.manage", **_approval("hr.manage")),
    "holiday": M("People", "Holidays", [TITLE, F("date", "Date", "date", True)], add="hr.manage"),
    "review": M("People", "Performance reviews", [
        F("title", "Review period", required=True), PERSON, F("rating", "Rating (1-5)", "number"),
        F("strengths", "Strengths", LONG), F("improve", "To improve", LONG)], see="hr.manage", add="hr.manage"),
    "goal": M("People", "Goals", [TITLE, PERSON, F("date", "Target date", "date"), F("progress", "Progress notes", LONG)],
              see="hr.manage", **_simple(("open", "achieved", "dropped"), "people")),
    "onboarding": M("People", "Onboarding and offboarding", [
        TITLE, PERSON, F("type", "Type", "select", True, ["Onboarding", "Offboarding"]),
        F("checklist", "Checklist (blank for the standard one)", LONG)],
        see="hr.manage", add="hr.manage", **_simple(("open", "done"), "people")),
    # ---- learning
    "course": M("Learning", "Courses", [
        TITLE, F("duration", "Duration"), F("description", "Description", LONG), F("modules", "Modules and lessons", LONG),
        F("roadmap", "Roadmap", LONG)], add="learning.manage", manage="learning.manage",
        statuses=["draft", "pending", "published", "archived"], initial="draft", pending="pending",
        moves={"pending": (("draft",), "manage"), "published": (("pending",), "decide"),
               "draft": (("pending", "published", "archived"), "manage"), "archived": (("published",), "manage")}),
    "batch": M("Learning", "Batches and schedule", [
        TITLE, F("course", "Course", "record:course", True), F("instructor", "Instructor", "person"),
        F("date", "Starts", "date"), F("end", "Ends", "date"), F("schedule", "Class timings"),
        F("link", "Class link", "link")], add="learning.manage", manage="learning.manage"),
    "enrolment": M("Learning", "Students and enrolment", [
        F("title", "Student name", required=True), F("person", "Login account (if any)", "person"),
        F("batch", "Batch", "record:batch", True), F("email", "Email"), F("phone", "Phone"),
        F("attendance", "Classes attended", "number"), F("classes", "Classes held", "number"),
        F("feedback", "Mentor feedback", LONG)], see="learning.manage", add="learning.manage", manage="learning.manage",
        **_simple(("enrolled", "completed", "dropped"))),
    "assignment": M("Learning", "Assignments, quizzes and exams", [
        TITLE, F("type", "Type", "select", True, ["Assignment", "Quiz", "Exam"]), F("batch", "Batch", "record:batch", True),
        F("date", "Due date", "date"), F("link", "Question paper / form link", "link"), F("details", "Instructions", LONG)],
        add="learning.manage", manage="learning.manage"),
    "grade": M("Learning", "Grades", [
        F("title", "Assignment or exam", required=True), F("enrolment", "Student", "record:enrolment", True),
        F("person", "Student's login account", "person"), F("score", "Score", "number", True),
        F("out_of", "Out of", "number"), F("feedback", "Feedback", LONG)],
        see="learning.manage", add="learning.manage", manage="learning.manage"),
    "certificate": M("Learning", "Certificates", [
        F("title", "Certificate number", required=True), F("student", "Student name", required=True),
        F("person", "Student's login account", "person"), F("course", "Course", "record:course", True),
        F("date", "Issued on", "date", True)], see="learning.manage", add="learning.manage", manage="learning.manage"),
    "submission": M("Learning", "Submitted work", [
        TITLE, F("assignment", "Assignment", "record:assignment", True), F("answer", "Answer", LONG), F("file", "File", "file"),
        F("link", "Link", "link"), dict(F("score", "Score", "number"), manage=True),
        dict(F("feedback", "Feedback", LONG), manage=True)], see="learning.manage", add="student", manage="learning.manage",
        statuses=["submitted", "graded", "returned"], initial="submitted",
        moves={"graded": (("submitted",), "manage"), "returned": (("submitted", "graded"), "manage"),
               "submitted": (("returned",), "owner")}),
    "ticket": M("Learning", "Student questions", [
        TITLE, F("question", "Question", LONG, True), dict(F("reply", "Reply", LONG), manage=True)],
        see="learning.manage", add="anyone", manage="learning.manage", statuses=["open", "answered", "closed"], initial="open",
        moves={"answered": (("open",), "manage"), "closed": (("open", "answered"), "owner"), "open": (("answered", "closed"), "owner")}),
    # ---- internships
    "application": M("Internships", "Applications", [
        F("title", "Applicant name", required=True), F("email", "Email", required=True), F("phone", "Phone"),
        F("domain", "Domain"), F("education", "Education"), F("resume", "Resume", "file"), F("notes", "Eligibility notes", LONG)],
        see="learning.manage", add="learning.manage", manage="learning.manage",
        **_simple(("applied", "shortlisted", "selected", "rejected"))),
    "internship": M("Internships", "Interns", [
        F("title", "Intern name", required=True), F("person", "Login account", "person"), F("mentor", "Mentor", "person"),
        F("project", "Assigned project"), F("date", "Starts", "date"), F("end", "Ends", "date"),
        F("evaluation", "Evaluation", LONG), F("certificate", "Certificate number")],
        see="learning.manage", add="learning.manage", manage="learning.manage", **_simple(("active", "completed", "left"))),
    # ---- finance
    "expense": M("Finance", "Expenses", [
        TITLE, F("amount", "Amount (₹)", "number", True), F("date", "Date", "date", True), F("category", "Category"),
        F("project", "Project"), F("file", "Bill / receipt", "file"), F("details", "Details", LONG)],
        see="finance.manage", **_approval("finance.manage", {"paid": (("approved",), "manage")})),
    "revenue": M("Finance", "Revenue", [
        TITLE, F("amount", "Amount (₹)", "number", True), F("date", "Date", "date", True), F("source", "Source"),
        F("details", "Details", LONG)], see="finance.manage", add="finance.manage", manage="finance.manage"),
    "fee": M("Finance", "Student fees", [
        F("title", "Student name", required=True), F("person", "Student's login account", "person"),
        F("amount", "Amount (₹)", "number", True), F("date", "Due date", "date", True), F("details", "Notes", LONG)],
        see="finance.manage", add="finance.manage", manage="finance.manage", **_simple(("due", "paid", "waived"))),
    "vendor": M("Finance", "Vendors", [
        F("title", "Vendor name", required=True), F("contact", "Contact"), F("details", "Notes", LONG)],
        see="finance.manage", add="finance.manage", manage="finance.manage"),
    "subscription": M("Finance", "Software subscriptions", [
        F("title", "Software", required=True), F("amount", "Cost (₹)", "number"), F("date", "Renews on", "date"),
        F("cycle", "Billing", "select", False, ["Monthly", "Yearly", "One time"]), F("details", "Notes", LONG)],
        see="finance.manage", add="finance.manage", manage="finance.manage", **_simple(("active", "cancelled"))),
    "budget": M("Finance", "Budgets", [
        F("title", "Project or team", required=True), F("amount", "Budget (₹)", "number", True),
        F("date", "From", "date"), F("end", "To", "date"), F("details", "Notes", LONG)],
        see="finance.manage", add="finance.manage", manage="finance.manage"),
}

ONBOARDING = """[ ] Create the login account and add to a team
[ ] Choose the role
[ ] Fill in the employee profile
[ ] Share the tools and documents
[ ] First week tasks assigned"""
OFFBOARDING = """[ ] Hand over open tasks
[ ] Collect documents and equipment
[ ] Remove from teams
[ ] Delete or disable the login account"""
