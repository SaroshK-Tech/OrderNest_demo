from apps.outlets.models import Outlet
from .models import Subscription
from apps.accounts.models import User


def can_create_user_for_outlet(outlet):
    """
    Checks if a new user can be created for this outlet
    based on the subscription limits.
    """

    subscription = outlet.restaurant.subscription

    if not subscription or not subscription.plan:
        return False, "No active subscription found"

    max_users = subscription.plan.max_users

    # Count users for this outlet
    # current_users = outlet.user_set.count()  # <-- if no related_name
    current_users = outlet.users.count()  # <-- if you set related_name="users"

    if current_users >= max_users:
        return False, f"User limit reached for this outlet ({current_users}/{max_users})"

    return True, None


from datetime import date
from .models import Subscription

def expire_subscriptions():
    """Expire all subscriptions whose end date has passed."""
    today = date.today()
    expired_count = Subscription.objects.filter(status="active", end_date__lt=today).update(status="expired")
    return expired_count
