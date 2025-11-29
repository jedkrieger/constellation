from django.urls import path

from . import views

app_name = 'blog'

urlpatterns = [
    # post views
    path('', views.post_list, name='post_list'),
    path('<int:year>/<int:month>/<int:day>/<slug:post>/', views.post_detail, name='post_detail'),
    path('links/', views.links_page, name='links_page'),
    path('inspo/', views.inspo_page, name='inspo_page'),
    path('favrourite/add/<int:id>/', views.add_favourite, name='add_favourite'),
    path('favourites/', views.favourites, name='favourites'),
]