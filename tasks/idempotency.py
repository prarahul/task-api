import json
from copy import deepcopy
from functools import wraps
from threading import Lock

from rest_framework.response import Response

from .errors import error_response


_store = {}
_lock = Lock()


def idempotent_create(view_method):
    @wraps(view_method)
    def wrapped(self, request, *args, **kwargs):
        key = request.headers.get("Idempotency-Key")
        if not key:
            return view_method(self, request, *args, **kwargs)

        # Include the path so each task's breakdown has its own keys.
        scope = (request.method, request.path, key)
        body = json.dumps(request.data, sort_keys=True, separators=(",", ":"))

        # A simultaneous retry must wait until the first response is stored.
        with _lock:
            previous = _store.get(scope)
            if previous is not None:
                if previous["body"] != body:
                    return error_response(
                        "IDEMPOTENCY_CONFLICT",
                        "This key was already used with a different request body",
                        [{"field": "Idempotency-Key", "issue": "request body changed"}],
                        422,
                    )

                return Response(
                    deepcopy(previous["response"]),
                    status=previous["status"],
                    headers=previous["headers"],
                )

            response = view_method(self, request, *args, **kwargs)

            if 200 <= response.status_code < 300:
                _store[scope] = {
                    "body": body,
                    "response": deepcopy(response.data),
                    "status": response.status_code,
                    "headers": dict(response.items()),
                }

            return response

    return wrapped