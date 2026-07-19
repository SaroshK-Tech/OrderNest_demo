from django.urls import path
from . import one1views

app_name = "POS"

urlpatterns = [
    path("", one1views.pos_entry, name="pos_entry"),
    path("<int:outlet_id>/", one1views.pos_dashboard, name="pos_dashboard"),
    
   

    path("get-order-items/<int:order_id>/", one1views.get_order_items, name="get_order_items"),
    path("get-product/<int:pk>/", one1views.get_product, name="get_product"),

    path("complete-order/", one1views.complete_order, name="complete_order"),

]
