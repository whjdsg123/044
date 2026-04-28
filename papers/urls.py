from django.urls import path

from . import views

app_name = 'papers'

urlpatterns = [
    path('', views.paper_list, name='list'),
    path('submit/', views.paper_submit, name='submit'),
    path('<int:pk>/', views.paper_detail, name='detail'),
    path('<int:pk>/edit/', views.paper_edit, name='edit'),
    path('<int:pk>/version/', views.version_create, name='version_create'),
    path('<int:pk>/versions/', views.version_list, name='version_list'),
    path('version/<int:pk>/download/', views.version_download, name='version_download'),
]
