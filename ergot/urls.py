from django.conf import settings
from django.urls import path
from. import views
from django.conf.urls.static import static
app_name = 'ergot'
urlpatterns = [
    path('', views.generate_image_view, name='generate_image'),
    path('save/', views.save_image_view, name='save_image'),
]
# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)