import requests
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.http import HttpResponse
from .models import Route, APIClient
from .throttles import throttle_check
from django.conf import settings

# Helper: forward request to upstream
def forward_request(method, upstream_url, path_suffix, headers, params, body, timeout=10):
    url = upstream_url.rstrip('/') + '/' + path_suffix.lstrip('/')
    # remove hop-by-hop headers
    headers = {k: v for k, v in headers.items() if k.lower() not in (
        'host', 'content-length', 'connection', 'keep-alive', 'proxy-authenticate',
        'proxy-authorization', 'te', 'trailers', 'transfer-encoding', 'upgrade')}
    resp = requests.request(method, url, headers=headers, params=params, data=body, timeout=timeout)
    return resp

class GatewayProxy(APIView):
    authentication_classes = []  # custom API key logic below
    permission_classes = []

    def dispatch(self, request, route_key, path='', *args, **kwargs):
        # wrapper so get/post/... all handled
        self.route_key = route_key
        self.path_suffix = path or ''
        return super().dispatch(request, *args, **kwargs)

    def _get_client(self, request):
        api_key = request.headers.get('X-API-KEY') or request.GET.get('api_key')
        if not api_key:
            return None, None
        try:
            client = APIClient.objects.get(api_key=api_key, is_active=True)
            return api_key, client
        except APIClient.DoesNotExist:
            return api_key, None

    def _route(self):
        route = get_object_or_404(Route, key=self.route_key, enabled=True)
        return route

    def handle_forward(self, request):
        route = self._route()
        # check allowed method
        if request.method.upper() not in route.allowed_methods_list():
            return Response({"detail": "Method not allowed for this route"}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

        # auth & throttle
        api_key, client = self._get_client(request)
        if route.requires_api_key:
            if not client:
                return Response({"detail": "Invalid or missing API key"}, status=status.HTTP_401_UNAUTHORIZED)
            try:
                remaining, reset = throttle_check(api_key, client.rate_limit_per_min)
            except Exception as e:
                # DRF Throttled exception may be raised
                return Response({"detail": str(e)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        else:
            client = None  # anonymous

        # build upstream headers (forward useful headers)
        upstream_headers = {
            "X-Forwarded-For": request.META.get('REMOTE_ADDR', ''),
            "Content-Type": request.content_type or 'application/json',
            # copy authorization if you want
        }
        # include original headers (careful with Host)
        for k, v in request.headers.items():
            upstream_headers[k] = v

        # forward
        try:
            resp = forward_request(
                method=request.method,
                upstream_url=route.upstream,
                path_suffix=self.path_suffix,
                headers=upstream_headers,
                params=request.GET.dict(),
                body=request.body
            )
        except requests.exceptions.RequestException as e:
            return Response({"detail": "Upstream error", "error": str(e)}, status=status.HTTP_502_BAD_GATEWAY)

        # build response back to client, copy status, headers, body
        response = HttpResponse(resp.content, status=resp.status_code)
        # copy some headers
        for h, val in resp.headers.items():
            if h.lower() not in ['content-encoding', 'transfer-encoding', 'connection', 'keep-alive']:
                response[h] = val
        # attach rate-limit headers if client
        if client:
            response['X-RateLimit-Limit'] = str(client.rate_limit_per_min)
            response['X-RateLimit-Remaining'] = str(remaining)
            response['X-RateLimit-Reset'] = str(reset)
        return response

    # route all methods to handle_forward
    def get(self, request, route_key, path=''):
        return self.handle_forward(request)
    def post(self, request, route_key, path=''):
        return self.handle_forward(request)
    def put(self, request, route_key, path=''):
        return self.handle_forward(request)
    def patch(self, request, route_key, path=''):
        return self.handle_forward(request)
    def delete(self, request, route_key, path=''):
        return self.handle_forward(request)
