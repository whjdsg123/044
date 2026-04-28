from django.urls import path

from . import views

app_name = 'assignments'

urlpatterns = [
    path('', views.assignment_list, name='list'),
    path('<int:pk>/', views.assignment_detail, name='detail'),
    path('<int:pk>/accept/', views.assignment_accept, name='accept'),
    path('<int:pk>/decline/', views.assignment_decline, name='decline'),
    path('<int:paper_pk>/assign/area-chair/', views.assign_area_chair, name='assign_area_chair'),
    path('<int:paper_pk>/assign/reviewer/', views.assign_reviewer, name='assign_reviewer'),
    path('conflicts/', views.conflict_list, name='conflict_list'),
    path('conflicts/<int:pk>/', views.conflict_detail, name='conflict_detail'),
    path('conflicts/<int:pk>/resolve/', views.conflict_resolve, name='conflict_resolve'),
]
