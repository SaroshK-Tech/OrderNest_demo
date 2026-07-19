# apps/POS/urls.py
from django.urls import path
from . import one1views

app_name = "POS"

urlpatterns = [
    path("pos/",one1views.pos_entry,name="pos_entry"),
    path("<int:outlet_id>/dinein/", one1views.pos_screen, name="dinein"),
    path("<int:outlet_id>/takeaway/", one1views.pos_screen, name="takeaway"),
    path("<int:outlet_id>/delivery/", one1views.pos_screen, name="delivery"),

    path("start-order/", one1views.start_order, name="start_order"),
    path("complete-order/", one1views.complete_order, name="complete_order"),
    path("get-product/<int:pk>/", one1views.get_product, name="get_product"),
]
