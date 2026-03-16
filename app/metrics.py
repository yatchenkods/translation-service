from prometheus_client import Counter, Histogram, Gauge, make_asgi_app

REQUEST_COUNT = Counter(
    "translation_requests_total",
    "Total translation requests",
    ["endpoint", "source_lang", "target_lang"],
)

REQUEST_LATENCY = Histogram(
    "translation_request_duration_seconds",
    "Translation request latency in seconds",
    ["endpoint"],
)

ACTIVE_TRANSLATIONS = Gauge(
    "translation_active_requests",
    "Number of active translation requests",
)


def create_metrics_app():
    return make_asgi_app()
