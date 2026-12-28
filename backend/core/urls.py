"""Root URL configuration for TIPS."""
from django.urls import path, include
from django.http import HttpResponse

urlpatterns = [
    path('tips_api/', include('tips.urls')),
    path('tips_api/', include('analytics.urls')),
]

def custom_404_view(request, exception):
    return HttpResponse('Not Found', status=404)

handler404 = custom_404_view