from django.conf import settings
from django.http import HttpResponse


class RequestBodyLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in {"POST", "PUT", "PATCH"}:
            content_length = request.META.get("CONTENT_LENGTH")
            if content_length:
                try:
                    request_size = int(content_length)
                except ValueError:
                    return HttpResponse("Tamanho da requisição inválido.", status=400)
                if request_size > settings.MAX_REQUEST_BODY_SIZE:
                    return HttpResponse(
                        "O arquivo enviado excede o limite permitido.",
                        status=413,
                    )
        return self.get_response(request)
