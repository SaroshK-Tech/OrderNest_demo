# apps/inventory/urls.py
from django.urls import path
from . import views

app_name = "inventory"

urlpatterns = [
    path('ingredients/', views.ingredient_list, name='ingredient_list'),
    path('ingredients/add/', views.ingredient_create, name='ingredient_create'),
    path('ingredients/<int:ingredient_id>/add-stock/', views.add_stock, name='add_stock'),
    path('ingredients/edit/<int:pk>/', views.ingredient_edit, name='ingredient_edit'),
    path('transactions/', views.transaction_list, name='transaction_list'),
    path('transactions/add/', views.transaction_create, name='transaction_create'),
    path('ingredients/<int:ingredient_id>/stock/', views.stock_update, name='stock_update'),
    path('ingredients/<int:ingredient_id>/transaction/', views.inventory_transaction, name='inventory_transaction'),
]
