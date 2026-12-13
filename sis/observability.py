import json
import logging
import time
import uuid

logger = logging.getLogger("sis.requests")


def metrics(get_response):
    def request_log(request):
        started = time.monotonic()
        request.rid = uuid.uuid4()
        request.get_host()
        response = get_response(request)
        response["X-Request-ID"] = str(request.rid)
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        match = request.resolver_match
        logger.info(
            json.dumps(
                {
                    "requestId": str(request.rid),
                    "route": match.url_name if match else "unmatched",
                    "status": response.status_code,
                    "durationMs": round((time.monotonic() - started) * 1000, 2),
                }
            )
        )
        return response

    return request_log
