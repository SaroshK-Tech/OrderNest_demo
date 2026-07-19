from django.urls import path
from . import views

app_name = "menu"

urlpatterns = [
    path("categories/", views.category_list, name="category_list"),
    path("items/", views.item_list, name="item_list"),
    path("items/del/<int:item_id>/", views.itemDel, name="itemDel"),
    path("items/recipe/<int:item_id>/", views.recipe, name="recipe"),

]
