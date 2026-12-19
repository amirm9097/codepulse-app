from django.http import JsonResponse

from .modules import DEFAULT_DISABLED_MESSAGE, get_module_state, module_for_api_path


class ModuleAccessMiddleware:
    """Block API requests for website sections that the admin turned off."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        key = module_for_api_path(request.path_info)
        if key:
            state = get_module_state(key)
            if state and not state["enabled"]:
                message = (state["disabled_message"] or "").strip() or DEFAULT_DISABLED_MESSAGE
                return JsonResponse(
                    {
                        "detail": message,
                        "code": "module_disabled",
                        "module": key,
                    },
                    status=403,
                )
        return self.get_response(request)
