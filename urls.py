from django.urls import path, re_path
from .views import GatewayProxy

urlpatterns = [
    # proxy route: /proxy/<route_key>/...any-path...
    re_path(r'^proxy/(?P<route_key>[\w-]+)(?:/(?P<path>.*))?$', GatewayProxy.as_view()),
]
