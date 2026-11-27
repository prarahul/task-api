from unittest.mock import patch

from rest_framework.test import APITestCase

from .idempotency import _store
from .models import Task


class TaskAPITests(APITestCase):
    def setUp(self):
        _store.clear()
        self.addCleanup(_store.clear)
        self.tasks_url = "/api/tasks/"
        self.text_url = "/api/tasks/from-text/"
        self.payload = {
            "title": "Review README",
            "description": "Check the setup instructions",
        }

    def post(self, url, body, key):
        return self.client.post(
            url,
            body,
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

    def test_create_retry_returns_same_id_and_changed_body_returns_422(self):
        first = self.post(self.tasks_url, self.payload, "create-1")
        retry = self.post(self.tasks_url, self.payload, "create-1")
        changed = self.post(
            self.tasks_url,
            {**self.payload, "title": "Changed title"},
            "create-1",
        )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(retry.status_code, 201)
        self.assertEqual(retry.data["id"], first.data["id"])
        self.assertEqual(changed.status_code, 422)
        self.assertEqual(changed.data["error"]["code"], "IDEMPOTENCY_CONFLICT")
        self.assertEqual(Task.objects.count(), 1)

    def test_corrected_request_can_reuse_key_after_validation_failure(self):
        invalid = self.post(
            self.tasks_url, {**self.payload, "title": ""}, "fix-1"
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(Task.objects.count(), 0)

        corrected = self.post(self.tasks_url, self.payload, "fix-1")
        self.assertEqual(corrected.status_code, 201)
        self.assertEqual(Task.objects.count(), 1)

    @patch("tasks.views.parse_task_text")
    def test_from_text_retry_calls_parser_once(self, parser):
        parser.return_value = self.payload
        body = {"text": "Review README tomorrow"}

        first = self.post(self.text_url, body, "text-1")
        retry = self.post(self.text_url, body, "text-1")

        self.assertEqual(first.status_code, 201)
        self.assertEqual(retry.status_code, 201)
        self.assertEqual(retry.data, first.data)
        parser.assert_called_once()
        self.assertEqual(Task.objects.count(), 1)

    @patch("tasks.views.parse_task_text")
    def test_parser_failure_or_invalid_output_saves_nothing(self, parser):
        body = {"text": "Review README tomorrow"}

        for output in ["wrong type", {**self.payload, "title": ""}]:
            with self.subTest(output=output):
                parser.return_value = output
                response = self.post(self.text_url, body, "bad-parser")
                self.assertEqual(response.status_code, 502)
                self.assertEqual(response.data["error"]["code"], "PARSER_ERROR")
                self.assertEqual(Task.objects.count(), 0)

        parser.side_effect = RuntimeError("Simulated parser failure")
        response = self.post(self.text_url, body, "bad-parser")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(Task.objects.count(), 0)

    @patch("tasks.views.break_down_task")
    def test_breakdown_retry_creates_children_once(self, generate):
        parent = Task.objects.create(**self.payload)
        generate.return_value = [
            {"title": "Read", "description": "Read the setup section"},
            {"title": "Verify", "description": "Run the setup commands"},
        ]
        url = f"/api/tasks/{parent.id}/breakdown/"

        first = self.post(url, {}, "breakdown-1")
        retry = self.post(url, {}, "breakdown-1")

        self.assertEqual(first.status_code, 201)
        self.assertEqual(retry.status_code, 201)
        self.assertEqual(retry.data, first.data)
        generate.assert_called_once()
        self.assertEqual(parent.subtasks.count(), 2)

    @patch("tasks.views.break_down_task")
    def test_one_invalid_generated_child_saves_no_children(self, generate):
        parent = Task.objects.create(**self.payload)
        generate.return_value = [
            {"title": "Valid child", "description": "This item is valid"},
            {"title": "", "description": "This item has a blank title"},
        ]

        response = self.post(
            f"/api/tasks/{parent.id}/breakdown/", {}, "bad-breakdown"
        )

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.data["error"]["code"], "BREAKDOWN_ERROR")
        self.assertEqual(parent.subtasks.count(), 0)