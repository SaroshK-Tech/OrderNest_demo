from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.shortcuts import redirect
from django.urls import path, include
from . import views


urlpatterns = [

    #template for code syntax
    #path('', include('core.urls', namespace='core'))
    #path('login/', views.login_view, name='login_view')

    #admin urls
    path('admin/', admin.site.urls),

    #non app urls
    # Root URL, redirect to login page
    path('', lambda request: redirect('accounts:login')),  

    #application urls
    path('accounts/', include('apps.accounts.urls')),  # include accounts URLs
    path('Restaurant/', include('apps.restaurant.urls')),  # include restaurant URLs
    path('outlets/', include('apps.outlets.urls')),  # include restaurant URLs
    path('subscriptions/', include('apps.subscriptions.urls')),  # include restaurant URLs
    path('inventory/', include('apps.inventory.urls')),  # include restaurant URLs
    path("pos/", include("apps.POS.urls")), 
    path("menu/", include("apps.menu.urls")), 



]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
