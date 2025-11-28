import logging, time
logger = logging.getLogger('gateway')

class RequestLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.time()
        resp = self.get_response(request)
        dur = round((time.time() - start)*1000, 2)
        logger.info(f"{request.method} {request.get_full_path()} {resp.status_code} {dur}ms")
        return resp
