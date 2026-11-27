# Airtribe Task API

A Django REST Framework API that turns reminders into tasks stored in PostgreSQL. For example, on November 27, 2026, “Remind me to pay rent on the 1st of every month” creates **Pay rent**, due **2026-12-01**, with monthly recurrence. The service stores the schedule as task data. A rule-based parser runs locally without an API key.

## Run locally on Windows

Use PowerShell with Python, Git, and Docker Desktop running. The project was tested with Python 3.14, Django 6.1.3, and PostgreSQL 16.

1. Clone the repository and install its Python dependencies.

```powershell
git clone https://github.com/prarahul/task-api.git
cd task-api
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

2. Set the database password in this PowerShell session. For a new database, choose a password. For an existing database, enter its current password.

```powershell
$env:POSTGRES_PASSWORD = (Get-Credential -UserName "taskuser" -Message "PostgreSQL password for taskuser").GetNetworkCredential().Password
```

3. On first setup, create the database container. Docker publishes PostgreSQL on local port 5433 and keeps its data in a named volume.

```powershell
docker run --name airtribe-task-db -e POSTGRES_DB=taskdb -e POSTGRES_USER=taskuser -e POSTGRES_PASSWORD -p 127.0.0.1:5433:5432 -v airtribe-task-data:/var/lib/postgresql/data -d postgres:16
docker exec airtribe-task-db pg_isready -U taskuser -d taskdb
```

On later runs, start a stopped container with `docker start airtribe-task-db`. Wait for `accepting connections`. A database client can connect to `127.0.0.1:5433` with database `taskdb`, user `taskuser`, and the same password.

4. In the terminal containing the password variable, apply migrations and start Django.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Open the API root at `http://127.0.0.1:8000/api/`. In a new PowerShell session, repeat the password step before running Django commands.

## Task fields

| Field | Input and behavior |
| --- | --- |
| `id` | Read-only database ID. |
| `title`, `description` | Required, nonblank text. Title limit is 200 characters. |
| `completed` | JSON boolean, defaults to `false`. |
| `due_date` | A real calendar date in `YYYY-MM-DD` format, or `null`. |
| `priority` | `low`, `medium`, or `high`. Defaults to `medium`. |
| `recurrence` | Optional text. The monthly parser rule sets `monthly`. |
| `parent` | Read-only parent ID. A top-level task has `null`. The subtask route assigns the parent. |

## Endpoint examples

Use `http://127.0.0.1:8000` before each path. Send JSON bodies with `Content-Type: application/json`. Examples illustrate individual requests; substitute IDs returned by your database. A DELETE example removes the indicated record.

### Create a task

`POST /api/tasks/`

```json
{
  "title": "Submit Airtribe project",
  "description": "Submit the GitHub repository link",
  "due_date": "2026-11-27",
  "priority": "high"
}
```

**Response · 201**

```json
{
  "id": 4,
  "title": "Submit Airtribe project",
  "description": "Submit the GitHub repository link",
  "completed": false,
  "due_date": "2026-11-27",
  "priority": "high",
  "recurrence": "",
  "parent": null
}
```

### List tasks with filtering, search, ordering, and pagination

`GET /api/tasks/?completed=false&priority=high&search=Submit&ordering=-id&page=1`

**Response · 200**

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 4,
      "title": "Submit Airtribe project",
      "description": "Submit the GitHub repository link",
      "completed": false,
      "due_date": "2026-11-27",
      "priority": "high",
      "recurrence": "",
      "parent": null
    }
  ]
}
```

The list example assumes one matching record. Pages hold two tasks. Exact filters are `completed`, `priority`, `due_date`, and `parent`. `search` checks the title and description. Order by `id`, `title`, or `due_date`, prefixing the field with `-` for descending order. Follow `next` and `previous` to navigate.

### Read a task

`GET /api/tasks/4/`

**Response · 200**

```json
{
  "id": 4,
  "title": "Submit Airtribe project",
  "description": "Submit the GitHub repository link",
  "completed": false,
  "due_date": "2026-11-27",
  "priority": "high",
  "recurrence": "",
  "parent": null
}
```

### Replace a task

`PUT /api/tasks/4/`

```json
{
  "title": "Submit Airtribe project",
  "description": "Submit the reviewed repository",
  "completed": false,
  "due_date": "2026-11-27",
  "priority": "high",
  "recurrence": ""
}
```

**Response · 200**

```json
{
  "id": 4,
  "title": "Submit Airtribe project",
  "description": "Submit the reviewed repository",
  "completed": false,
  "due_date": "2026-11-27",
  "priority": "high",
  "recurrence": "",
  "parent": null
}
```

### Update a single field

`PATCH /api/tasks/6/`

```json
{
  "completed": true
}
```

**Response · 200**

```json
{
  "id": 6,
  "title": "Review README",
  "description": "Check the project setup instructions",
  "completed": true,
  "due_date": null,
  "priority": "medium",
  "recurrence": "",
  "parent": 4
}
```

### Delete a task

`DELETE /api/tasks/4/`

**Response · 204**

Empty body.

Deleting a parent through the API also deletes its children.

### Create from plain English

`POST /api/tasks/from-text/`

```json
{
  "text": "Remind me to pay rent on the 1st of every month"
}
```

**Response · 201**

```json
{
  "id": 5,
  "title": "Pay rent",
  "description": "Remind me to pay rent on the 1st of every month",
  "completed": false,
  "due_date": "2026-12-01",
  "priority": "medium",
  "recurrence": "monthly",
  "parent": null
}
```

### Create a subtask

`POST /api/tasks/4/subtasks/`

```json
{
  "title": "Review README",
  "description": "Check the project setup instructions"
}
```

**Response · 201**

```json
{
  "id": 6,
  "title": "Review README",
  "description": "Check the project setup instructions",
  "completed": false,
  "due_date": null,
  "priority": "medium",
  "recurrence": "",
  "parent": 4
}
```

### List a parent’s subtasks

`GET /api/tasks/4/subtasks/`

**Response · 200**

```json
[
  {
    "id": 6,
    "title": "Review README",
    "description": "Check the project setup instructions",
    "completed": true,
    "due_date": null,
    "priority": "medium",
    "recurrence": "",
    "parent": 4
  }
]
```

### Generate a breakdown

`POST /api/tasks/4/breakdown/`

**Response · 201**

```json
[
  {
    "id": 7,
    "title": "Prepare the task",
    "description": "Prepare the task as part of: Submit Airtribe project",
    "completed": false,
    "due_date": null,
    "priority": "high",
    "recurrence": "",
    "parent": 4
  },
  {
    "id": 8,
    "title": "Carry out the task",
    "description": "Carry out the task as part of: Submit Airtribe project",
    "completed": false,
    "due_date": null,
    "priority": "high",
    "recurrence": "",
    "parent": 4
  }
]
```

Breakdown splits a compound title on commas or the word “and”. For a simple title it generates two template steps. Every child is validated before the batch is saved in a transaction. Creating children under a subtask or breaking down a subtask returns 400.

## Parser contract

`tasks/ai.py` exposes `parse_task_text(text, today)`. Pass a nonblank string and a Python `datetime.date`. The endpoint supplies Django’s local date. Return a dictionary with `title`, `description`, and `due_date` (ISO date string or `None`), with optional `recurrence`. The original reminder becomes the description.

| Phrase | Result |
| --- | --- |
| `Review the README tomorrow` | Due the day after `today`. |
| `Pay rent on the 1st of every month` | Monthly, due on the next first, including today if today is the first. |
| `Review expenses every month` | Monthly, with an unspecified due date. |

To substitute an LLM, preserve the function signature and return structure. The view validates the result using `TaskSerializer` before saving. A parser exception or rejected output returns 502. The current rule-based implementation needs no `LLM_API_KEY`.

## Safe retries

Send an optional `Idempotency-Key` header on task creation, from-text creation, or breakdown. For example, send `Idempotency-Key: rent-check-002` twice to `POST /api/tasks/from-text/` with the same JSON. Both successful responses carry the original status and ID. For a breakdown, the same list of child IDs is replayed.

Keys are scoped to the HTTP method and path. JSON object field order is ignored. Reusing a successful key with a changed body returns 422. Failed requests leave the key available for a corrected retry. The dictionary and lock live in one server process; restarting Django or triggering auto-reload clears the cache.

## Error examples

A blank title in `POST /api/tasks/` with body `{"title":"","description":"Pay rent"}` returns **400**.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Validation failed",
    "details": [
      {
        "field": "title",
        "issue": "must not be empty"
      }
    ]
  }
}
```

| Example | Status | Error code |
| --- | --- | --- |
| Read an unknown task ID on the registered detail endpoint | 404 | `NOT_FOUND` |
| Change the body while reusing a successful idempotency key on the same path | 422 | `IDEMPOTENCY_CONFLICT` |
| Parser fails or returns invalid task data | 502 | `PARSER_ERROR` |
| Breakdown fails or generates an invalid child | 502 | `BREAKDOWN_ERROR` |

The exception handler formats errors raised within the API views. An unmatched URL can still return Django’s HTML 404 in development.

## Testing

```powershell
.\.venv\Scripts\python.exe manage.py test tasks -v 2
```

Django creates a temporary PostgreSQL test database. The configured user needs permission to create it. The reported run discovered **six tests and all six passed**.

The initial checklist covered basic CRUD and status codes. It missed cases where the status alone could hide a repeated parser call or a partly saved breakdown. The hardened suite compares task IDs and row counts, checks that replay calls the parser or generator only once, retries corrected input after a failure, and injects a valid child followed by an invalid one to verify that zero children are saved.

Manual Postman and PostgreSQL checks also confirmed cascade deletion (two rows before deleting the parent, zero afterward), rejection of nested subtasks, and a 422 conflict with only the original rent row in the database. A combined list query returned four matching tasks across two pages in descending ID order.
