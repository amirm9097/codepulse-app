from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    """Return every API error in one predictable shape.

    {"detail": "...", "errors": {"field": ["message"]}}
    """
    response = exception_handler(exc, context)
    if response is None:
        return None
    data = response.data
    if isinstance(data, dict):
        if "detail" in data and len(data) == 1:
            response.data = {"detail": str(data["detail"]), "errors": {}}
        elif "detail" not in data:
            response.data = {"detail": "Please check the highlighted fields.", "errors": data}
    elif isinstance(data, list):
        response.data = {"detail": " ".join(str(item) for item in data), "errors": {"non_field_errors": data}}
    return response
