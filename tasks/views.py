from django.db import transaction
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .ai import break_down_task, parse_task_text
from .errors import error_response, validation_details
from .idempotency import idempotent_create
from .models import Task
from .serializers import TaskSerializer


class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.all().order_by("id")
    serializer_class = TaskSerializer

    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["completed", "priority", "due_date", "parent"]
    search_fields = ["title", "description"]
    ordering_fields = ["id", "title", "due_date"]
    ordering = ["id"]

    @idempotent_create
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @action(detail=False, methods=["post"], url_path="from-text")
    @idempotent_create
    def from_text(self, request):
        data = request.data
        text = data.get("text") if isinstance(data, dict) else None

        if not isinstance(text, str) or not text.strip():
            raise serializers.ValidationError({
                "text": ["must be a non-empty string"]
            })

        try:
            parsed = parse_task_text(text.strip(), timezone.localdate())
        except Exception:
            return error_response(
                "PARSER_ERROR",
                "Could not parse task text",
                [],
                status.HTTP_502_BAD_GATEWAY,
            )

       
        if not isinstance(parsed, dict):
            return error_response(
                "PARSER_ERROR",
                "Parser returned invalid task data",
                [{"field": "parser", "issue": "expected a task object"}],
                status.HTTP_502_BAD_GATEWAY,
            )

        serializer = self.get_serializer(data=parsed)
        if not serializer.is_valid():
            return error_response(
                "PARSER_ERROR",
                "Parser returned invalid task data",
                validation_details(serializer.errors),
                status.HTTP_502_BAD_GATEWAY,
            )

        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def require_parent_task(self, task):
        if task.parent_id is not None:
            raise serializers.ValidationError({
                "parent": ["A subtask cannot have its own subtasks."]
            })

    @action(detail=True, methods=["get", "post"], url_path="subtasks")
    def subtasks(self, request, pk=None):
        task = self.get_object()

        if request.method == "GET":
            children = task.subtasks.order_by("id")
            serializer = self.get_serializer(children, many=True)
            return Response(serializer.data)

        self.require_parent_task(task)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(parent=task)

        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="breakdown")
    @idempotent_create
    def breakdown(self, request, pk=None):
        task = self.get_object()
        self.require_parent_task(task)

        try:
            generated = break_down_task(task)
        except Exception:
            return error_response(
                "BREAKDOWN_ERROR",
                "Could not generate subtasks",
                [],
                status.HTTP_502_BAD_GATEWAY,
            )


        serializer = self.get_serializer(
            data=generated,
            many=True,
            allow_empty=False,
        )

        if not serializer.is_valid():
            return error_response(
                "BREAKDOWN_ERROR",
                "Generated subtasks failed validation",
                validation_details(serializer.errors, field="subtasks"),
                status.HTTP_502_BAD_GATEWAY,
            )

        with transaction.atomic():
            serializer.save(parent=task)

        return Response(serializer.data, status=status.HTTP_201_CREATED)