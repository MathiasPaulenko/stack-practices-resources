# metrics.py — drop-in Django instrumentation without django-prometheus.
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST
from django.http import HttpResponse

REQUEST_COUNT = Counter(
    "django_requests_total",
    "Total Django requests",
    ["method", "route"],
)


class MetricsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # resolver_match.route is the URL pattern ("/users/<int:pk>/"), not the
        # resolved path — label with it or every object ID becomes a series.
        route = (
            request.resolver_match.route if request.resolver_match else "unmatched"
        )
        REQUEST_COUNT.labels(method=request.method, route=route).inc()
        return response


def metrics_view(request):
    return HttpResponse(generate_latest(), content_type=CONTENT_TYPE_LATEST)
