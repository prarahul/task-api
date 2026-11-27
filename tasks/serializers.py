import re

from rest_framework import serializers

from .models import Task


class StrictBooleanField(serializers.BooleanField):
    def to_internal_value(self, data):
        if type(data) is not bool:
            raise serializers.ValidationError("must be a boolean")
        return data


class StrictDateField(serializers.DateField):
    def to_internal_value(self, data):
        if not isinstance(data, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}", data
        ):
            raise serializers.ValidationError("must use YYYY-MM-DD")

        # Also check whether the date exists on the calendar.
        return super().to_internal_value(data)


class TaskSerializer(serializers.ModelSerializer):
    completed = StrictBooleanField(required=False)
    due_date = StrictDateField(
        required=False,
        allow_null=True,
        input_formats=["%Y-%m-%d"],
        error_messages={"invalid": "must be a real YYYY-MM-DD date"},
    )

    class Meta:
        model = Task
        fields = (
            "id",
            "title",
            "description",
            "completed",
            "due_date",
            "priority",
            "recurrence",
            "parent",
        )
        read_only_fields = ("id", "parent")