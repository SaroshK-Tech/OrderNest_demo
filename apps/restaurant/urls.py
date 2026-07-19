from django.urls import path
from apps.restaurant import views

app_name = "restaurant"


urlpatterns = [
    path("restaurant/", views.restaurant_list, name="restaurant"),
    path("restaurant/My/<int:restaurant_id>", views.restaurant_settings, name="rest_my"),
    path("restaurant/Add/",views.restaurant_add,name="restaurant_add"),
    path("restaurant/<int:id>/",views.restaurant_view,name="rest_view"),
    path("restaurant/delete/<int:id>/",views.rest_delete,name="rest_delete"),
    path("restaurant/Edit/<int:id>/",views.rest_edit,name="rest_edit"),
    


]