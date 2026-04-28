from django.urls import path

from . import views

app_name = 'conferences'

urlpatterns = [
    path('', views.conference_list, name='list'),
    path('create/', views.conference_create, name='create'),
    path('<int:pk>/', views.conference_detail, name='detail'),
    path('<int:pk>/edit/', views.conference_edit, name='edit'),
    path('<int:pk>/template/', views.template_edit, name='template_edit'),
]
