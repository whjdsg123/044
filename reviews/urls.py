from django.urls import path

from . import views

app_name = 'reviews'

urlpatterns = [
    path('', views.review_list, name='list'),
    path('<int:pk>/', views.review_detail, name='detail'),
    path('<int:pk>/edit/', views.review_edit, name='edit'),
    path('<int:pk>/submit/', views.review_submit, name='submit'),
    path('decisions/', views.decision_list, name='decision_list'),
    path('decisions/<int:pk>/', views.decision_detail, name='decision_detail'),
    path('decisions/<int:paper_pk>/create/', views.decision_create, name='decision_create'),
    path('notifications/', views.notification_list, name='notification_list'),
    path('notifications/<int:pk>/', views.notification_detail, name='notification_detail'),
    path('notifications/<int:pk>/mark-read/', views.notification_mark_read, name='notification_mark_read'),
    path('export/', views.export_reviews, name='export_reviews'),
]
