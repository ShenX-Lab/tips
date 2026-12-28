from django.urls import path

from .views import record_visit, visit_stats

urlpatterns = [
    path('visit/', record_visit, name='record_visit'),
    path('stats/visits/', visit_stats, name='visit_stats'),
]
