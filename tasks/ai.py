import re
from datetime import timedelta


def parse_task_text(text, today):
    """Convert a reminder into task fields using today as the reference date."""
    description = text.strip()
    title = re.sub(
        r"^remind me to\s+", "", description, flags=re.IGNORECASE
    ).rstrip(" .!?")

    due_date = None
    recurrence = ""

    monthly_first = re.search(
        r"\s+on the 1st of every month$", title, flags=re.IGNORECASE
    )
    if monthly_first:
        title = title[:monthly_first.start()]
        recurrence = "monthly"

        # On the first, the reminder is due today. Otherwise use next month.
        if today.day == 1:
            due_date = today
        else:
            due_date = (today.replace(day=28) + timedelta(days=4)).replace(day=1)

    elif re.search(r"\s+tomorrow$", title, flags=re.IGNORECASE):
        title = re.sub(r"\s+tomorrow$", "", title, flags=re.IGNORECASE)
        due_date = today + timedelta(days=1)

    elif re.search(r"\s+every month$", title, flags=re.IGNORECASE):
        title = re.sub(r"\s+every month$", "", title, flags=re.IGNORECASE)
        recurrence = "monthly"

    title = title.strip()
    return {
        "title": title[:1].upper() + title[1:],
        "description": description,
        "due_date": due_date.isoformat() if due_date else None,
        "recurrence": recurrence,
    }
def break_down_task(task):
    """Split a compound title into steps, or use two steps for a simple title."""
    parts = [
        part.strip()
        for part in re.split(r"\band\b|,", task.title, flags=re.IGNORECASE)
        if part.strip()
    ]

    if len(parts) < 2:
        parts = ["Prepare the task", "Carry out the task"]

    return [
        {
            "title": part,
            "description": f"{part} as part of: {task.title}",
            "priority": task.priority,
        }
        for part in parts
    ]