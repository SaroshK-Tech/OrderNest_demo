# apps/POS/urls.py
from django.urls import path
from . import views

app_name = "POS"

urlpatterns = [
    # -------------------------
    # POS Entry
    # -------------------------
    path("pos/", views.pos_entry, name="pos_entry"),

    # -------------------------
    # POS Main with tabs
    # -------------------------
    path("pos/<int:outlet_id>/", views.POS, name="POS"),  # default tab = dinein
    path("pos/<int:outlet_id>/<str:tab>/", views.POS, name="POS"),  # optional tab: dinein/takeaway/delivery

    # -------------------------
    # Dine-In
    # -------------------------
    path("pos/dinein/<int:table_id>/", views.dinein_table, name="TableDine"),

    # -------------------------
    # Open any order (DineIn/Takeaway/Delivery)
    # -------------------------
    path("pos/order/<int:order_id>/", views.open_order, name="open_order"),

    # -------------------------
    # Takeaway
    # -------------------------
    path("pos/takeaway/new/<int:outlet_id>/", views.create_takeaway_order, name="new_takeaway_order"),

    # -------------------------
    # Delivery
    # -------------------------
    path("pos/delivery/new/<int:outlet_id>/", views.create_delivery_order, name="new_delivery_order"),

    # -------------------------
    # Order actions (HOLD, TICKET, COMPLETE)
    # -------------------------
    path("pos/order-action/", views.order_action, name="order_action"),

    path('pos/order/<int:order_id>/', views.open_order, name='open_order'),
    path('pos/takeaway/new/<int:outlet_id>/', views.create_takeaway_order, name='new_takeaway_order'),
    path('pos/delivery/new/<int:outlet_id>/', views.create_delivery_order, name='new_delivery_order'),
]
