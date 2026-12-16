from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


from core.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/", include("recipes.urls")),
    path("api/auth/", include("accounts.urls")),
    path("api/shopping-list/", include("shopping.urls")),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)