# eCommerce/urls.py
"""
URL configuration for eCommerce project.
"""

from django.contrib import admin
from django.urls import path
from django.urls import include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('stores.urls')),
]
