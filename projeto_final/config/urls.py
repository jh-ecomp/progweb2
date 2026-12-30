from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.views import serve as staticfiles_serve
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("presentation.urls")),
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    re_path(r"^static/(?P<path>.*)$", staticfiles_serve, {"insecure": True}),
]

handler403 = "presentation.views.error_views.erro_403"
handler404 = "presentation.views.error_views.erro_404"
handler500 = "presentation.views.error_views.erro_500"
