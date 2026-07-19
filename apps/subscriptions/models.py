from django.db import models
from apps.outlets.models import Outlet
from apps.restaurant.models import Restaurant


class SubscriptionPlan(models.Model):
    name = models.CharField(max_length=50, unique=True)

    price_monthly = models.DecimalField(max_digits=10, decimal_places=2)
    price_yearly = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )

    max_outlets = models.PositiveIntegerField(default=1)
    max_users = models.PositiveIntegerField(default=5)

    cloud_sync_enabled = models.BooleanField(default=False)
    advanced_reports = models.BooleanField(default=False)
    inventory_management = models.BooleanField(default=True)
    kitchen_module = models.BooleanField(default=True)
    finance_module = models.BooleanField(default=True)

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name



class Subscription(models.Model):
    BILLING_CYCLE = (
        ("monthly", "Monthly"),
        ("yearly", "Yearly"),
    )

    STATUS = (
        ("active", "Active"),
        ("expired", "Expired"),
        ("cancelled", "Cancelled"),
        ("suspended", "Suspended"),
    )

    restaurant = models.OneToOneField(
        Restaurant,
        on_delete=models.CASCADE,
        related_name="subscription",
        null=True
    )

    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT
    )

    billing_cycle = models.CharField(
        max_length=10,
        choices=BILLING_CYCLE,
        default="monthly"
    )

    start_date = models.DateField()
    end_date = models.DateField()

    status = models.CharField(
        max_length=20,
        choices=STATUS,
        default="active"
    )

    auto_renew = models.BooleanField(default=True)

    last_synced_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.restaurant.name} - {self.plan.name}"



class SubscriptionPayment(models.Model):
    PAYMENT_METHODS = (
        ("bank", "Bank Transfer"),
        ("card", "Card"),
        ("cash", "Cash"),
        ("wallet", "Wallet"),
    )

    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.CASCADE,
        related_name="payments"
    )

    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS)

    reference = models.CharField(max_length=100, blank=True, null=True)
    paid_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.subscription.restaurant.name} - {self.amount}"



def has_feature(user_or_outlet, feature_name):
    """
    Feature check works for:
    - owner
    - accountant
    - outlet users
    """

    restaurant = None

    if hasattr(user_or_outlet, "restaurant"):
        restaurant = user_or_outlet.restaurant
    elif hasattr(user_or_outlet, "outlet") and user_or_outlet.outlet:
        restaurant = user_or_outlet.outlet.restaurant

    if not restaurant:
        return False

    subscription = getattr(restaurant, "subscription", None)

    if not subscription or subscription.status != "active":
        return False

    return getattr(subscription.plan, feature_name, False)

