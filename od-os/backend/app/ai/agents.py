"""The five agents. All share one model; they differ in instructions, data and who may use them."""

# agent: (name, permissions that may use it, permissions that may approve its work, needs-scope)
# A permission of "staff" means any team member.


def S(name, hint, instruction):
    return {"name": name, "hint": hint, "instruction": instruction}


AGENTS = {
    "marketing": {
        "name": "Marketing Agent", "use": ("marketing.create", "marketing.approve", "marketing.manage"),
        "review": ("marketing.approve",), "scope": "brand",
        "skills": {
            "caption": S("Caption generator", "What is the post about?",
                         "Write three different social media captions. Number them 1 to 3."),
            "hashtags": S("Hashtag generator", "What is the post about?",
                          "Write 12 to 15 relevant hashtags on one line, nothing else."),
            "reel": S("Reel script writer", "Topic and length",
                      "Write a short reel script: hook, scenes with on-screen text and voiceover, call to action. "
                      "Fit the length asked: 15 seconds means 3 scenes and about 40 spoken words in total. Invent no details."),
            "plan": S("Content planner", "Goal and period, e.g. 'course launch, next week'",
                      "Plan posts day by day: day, platform, content type and topic. One line each."),
            "linkedin": S("LinkedIn post", "What should the post say?",
                          "Write a professional LinkedIn post with a short opening line and a call to action."),
            "ad": S("Advertisement writer", "Product, offer and audience",
                    "Write a short advertisement as exactly these lines:\nHeadline: ...\nText: one sentence\nCall to action: ..."),
            "repurpose": S("Repurpose content", "Paste the content and name the new format",
                           "Turn the content into the format asked for. Keep the facts exactly as given."),
            "rewrite": S("Rewrite content", "Paste the text and say how to change it",
                         "Rewrite the text as asked. Keep every name, date and request. A request stays a request: "
                         "never say something was done or attached unless the text says so."),
        },
    },
    "development": {
        "name": "Development Agent", "use": ("staff",), "review": ("projects.manage",), "scope": "project",
        "skills": {
            "code": S("Basic code assistant", "Describe the small piece of code you need",
                      "Write short, correct code and explain it in two sentences. Say if you are unsure."),
            "review": S("Review changes", "Paste the code or the change",
                        "Review the code: likely bugs first, then improvements. Say if you are unsure."),
            "docs": S("Documentation writer", "Paste the code or describe the feature",
                      "Write clear documentation: purpose, how to use it, things to watch for."),
            "bug": S("Bug explanation", "Paste the error and what you were doing",
                     "Explain the likely cause in plain words and list steps to check, most likely first."),
        },
    },
    "academy": {
        "name": "Teaching Agent", "use": ("learning.manage",), "review": ("learning.manage",), "scope": "",
        "skills": {
            "assignment": S("Assignment generator", "Topic and level",
                            "Write one practical assignment: objective, tasks, what to submit, marking points."),
            "quiz": S("Quiz generator", "Topic, level and number of questions",
                      "Write multiple choice questions with four options each. Give the answer key at the end."),
            "roadmap": S("Learning roadmap", "Subject, level and time available",
                         "Write a learning roadmap week by week: topic, practice and a small project."),
            "learn": S("Learning assistant", "Ask your question",
                       "Explain simply, with one example. Say if you are unsure."),
        },
    },
    "project": {
        "name": "Project Agent", "use": ("staff",), "review": ("projects.manage",), "scope": "project",
        "skills": {
            "tasks": S("Task creator", "Describe the work to be split into tasks",
                       "Split the work into 3 to 6 short tasks. Reply with the list only: one task per line, a dash, "
                       "the task, a | sign and its priority. No descriptions and no other text. The layout, "
                       "shown for a different job:\n- Book the meeting room | low\n- Send the invitations | high"),
            "assign": S("Suggest assignments", "List the tasks to hand out",
                        "Suggest who should take each task, preferring people with fewer open tasks. Use only the names given. "
                        "Reply with one task per line: a dash, the task, a | sign and the person's name."),
            "progress": S("Progress summarizer", "Anything to focus on? (optional)",
                          "Summarize the progress using only the facts given: done, in progress, at risk, next steps."),
        },
    },
    "management": {
        "name": "Management Agent", "use": ("projects.manage", "tasks.view_team"), "review": ("projects.manage",),
        "scope": "",
        "skills": {
            "daily": S("Daily report", "Anything to add? (optional)",
                       "Write today's report using only the facts given. Do not invent numbers or names."),
            "weekly": S("Weekly report", "Anything to add? (optional)",
                        "Write the weekly report using only the facts given. Do not invent numbers or names."),
        },
    },
}

def _agent(name, use, skills, review=("projects.manage",), scope=""):
    return {"name": name, "use": use, "review": review, "scope": scope, "skills": skills}


AGENTS = {
    "general": _agent("General AI", ("staff",), {
        "chat": S("Ask anything", "Ask OD Intelligence…", "Answer helpfully and briefly. Say if you are unsure.")}),
    **AGENTS,
    "content": _agent("Content Writing Agent", ("staff",), {
        "article": S("Blog or article", "Topic and main points", "Write a clear article with a title and short headings."),
        "email": S("Email writer", "Who it is for and what it should say", "Write a polite email with a subject line."),
        "proofread": S("Proofread", "Paste the text", "Correct spelling and grammar. Keep the meaning.")},
        review=("marketing.approve",)),
    "design": _agent("Graphic Design Assistant", ("staff",), {
        "brief": S("Design brief", "What needs designing?",
                   "Write a design brief: goal, size, headline, visual idea, colours and layout. Give one size only: A4 is 210x297 mm, "
                   "A3 is 297x420 mm, a square post is 1080x1080 px. You cannot make images."),
        "ideas": S("Visual ideas", "Topic of the creative", "Suggest five visual ideas with on-image text.")},
        review=("marketing.approve",)),
    "ciinzo": _agent("Ciinzo Agent", ("staff",), {
        "question": S("Product question", "Ask about Ciinzo",
                      "Answer only from the reference material. If it is not there, say you don't know."),
        "documentation": S("Product documentation", "Which feature should be documented?",
                           "Write documentation using only what the reference material says. Add no settings, options or steps "
                           "of your own. Write 'to be confirmed' for anything it does not say.")}),
    "research": _agent("Research Agent", ("staff",), {
        "summarize": S("Summarize documents", "What should be summarized?",
                       "Summarize the findings in the reference material as short bullet points. Add nothing of your own."),
        "analyze": S("Analyze text", "Paste the text and your question",
                     "Answer the question about the text, then list what is uncertain.")}),
    "hr": _agent("HR Assistant", ("staff",), {
        "policy": S("Policy question", "Ask about a company policy",
                    "Answer only from the reference material. If the policy is not there, say to ask HR."),
        "onboarding": S("Onboarding document", "Role and first-week goals",
                        "Write an onboarding plan: first day, first week, people to meet, things to read.")},
        review=("hr.manage",)),
    "support": _agent("Student Support Agent", ("learning.manage",), {
        "reply": S("Reply to a student", "Paste the student's question",
                   "Draft a kind, clear reply. Use the reference material. Do not promise anything not written there.")},
        review=("learning.manage",)),
    # no role grants this, so only the administrator has it
    "founder": _agent("Founder Assistant", ("founder.assistant",), {
        "plan": S("Plan and decide", "What are you deciding?",
                  "Lay out options, risks and a recommendation, briefly."),
        "brief": S("Weekly focus", "Anything on your mind? (optional)",
                   "Using only the facts given, list the three things that need the founder's attention.")}),
}

# a blank assistant: it knows only what is typed into the Training page
AGENTS["trained"] = _agent("OD Assistant (trained by us)", ("staff",), {
    "ask": S("Ask", "Ask a question. Ones it can't answer are shown to the trainer, without your name.",
             "Answer only with what you were taught.")})

# these can run with an empty box, because the facts come from OD OS
OPTIONAL_INPUT = {"progress", "daily", "weekly", "brief:founder"}
