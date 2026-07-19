# apps/POS/urls.py
from django.urls import path
from . import one1views

app_name = "POS"

urlpatterns = [

    path("pos/",one1views.pos_entry,name="pos_entry"),
    path("pos/<int:outlet_id>",one1views.POS,name="POS"),
    path("pos/dinein/<int:table_id>/",one1views.dineIn,name="TableDine"),
    path("pos/dineinOrder/<int:order_id>/",one1views.dineInOrder,name="dineINOrder"),
    
    path("order-action/", one1views.order_action, name="order_action"),

    
]