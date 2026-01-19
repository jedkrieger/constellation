from django.conf import settings
from django.urls import path
from. import views
from django.conf.urls.static import static
app_name = 'ergot'
urlpatterns = [
    path('', views.generate_image_view, name='generate_image'),
    path('dynamic/', views.dynamic_generate_view, name='dynamic_generate'),
    path('api/preview/', views.generate_preview_api, name='preview_api'),
    path('api/generate-hq/', views.generate_hq_api, name='generate_hq_api'),
    path('api/generate-and-view/', views.generate_and_view, name='generate_and_view'),
    path('results/', views.results_view, name='results'),
    path('api/save-generated/', views.save_generated_image, name='save_generated_image'),
    path('save/', views.save_image_view, name='save_image'),
    # Upload/Management URLs
    path('upload/image/', views.upload_image_view, name='upload_image'),
    path('upload/text/', views.upload_text_view, name='upload_text'),
    path('manage/images/', views.manage_images_view, name='manage_images'),
    path('manage/texts/', views.manage_texts_view, name='manage_texts'),
    path('delete/image/<int:image_id>/', views.delete_image_view, name='delete_image'),
    path('delete/text/<int:text_id>/', views.delete_text_view, name='delete_text'),
    path('gallery/', views.gallery_view, name='gallery'),
]
# Serve media files during development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)