from django.conf import settings
from django.urls import path
from. import views
from django.conf.urls.static import static
app_name = 'corosolus'

urlpatterns = [
    path('', views.upload_lines_view, name='upload_lines'),
    path('display/', views.display_lines_view, name='display_lines'),
    path('statistics/', views.statistics_view, name='statistics'),
    path('api/random-line/', views.get_random_line, name='get_random_line'),
    path('api/edit-line/<int:line_id>/', views.edit_line, name='edit_line'),
]