from django.urls import path
from apps.subscriptions import views

app_name = "subscriptions"


urlpatterns = [
    path("subscriptions/", views.subscription_list, name="subscriptions"),
    path("subscriptions/Assign/", views.assign_subscription, name="assign_subs"),
    path("subscriptions/Del/<int:id>/", views.subscription_del, name="subscription_del"),
    path("expired/", views.subscription_expired, name="expired"),
    path("none/", views.no_subscription, name="no_subscription"),
    


]