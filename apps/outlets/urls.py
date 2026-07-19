from django.urls import path
from . import views

app_name = "outlets"

urlpatterns = [
    path("outlets/<int:id>/", views.outlet, name="outlet"),
    path("outlets/Tab/", views.deleteTable, name="deleteTable"),
    path("outlets/del/<int:id>/", views.del_outlet, name="del_outlet"),
    
]
