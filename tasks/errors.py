from rest_framework.response import Response
from rest_framework.views import exception_handler


def error_response(code, message, details, status):
    return Response(
        {
            "error": {
                "code": str(code),
                "message": str(message),
                "details": details,
            }
        },
        status=status,
    )


def validation_details(errors, field=""):
    """Convert DRF errors into a list of field and issue pairs."""
    details = []

    if isinstance(errors, dict):
        for name, value in errors.items():
            path = f"{field}.{name}" if field else str(name)
            details.extend(validation_details(value, path))

    elif isinstance(errors, list):
        for index, value in enumerate(errors):
            path = field
            if isinstance(value, (dict, list)):
                path = f"{field}[{index}]"
            details.extend(validation_details(value, path))

    else:
        issue = str(errors)
        if getattr(errors, "code", None) == "blank":
            issue = "must not be empty"

        details.append({
            "field": field or "non_field_errors",
            "issue": issue,
        })

    return details


def task_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is None:
        return None

    if response.status_code == 400:
        return error_response(
            code="VALIDATION_ERROR",
            message="Validation failed",
            details=validation_details(response.data),
            status=400,
        )

    if response.status_code == 404:
        return error_response(
            code="NOT_FOUND",
            message=response.data.get("detail", "Not found."),
            details=[],
            status=404,
        )

    return response