from datetime import date
from dateutil.relativedelta import relativedelta
from math import floor
from django.core.exceptions import ValidationError
from .models import Subscription, SubscriptionPayment


def create_subscription_from_payment(
    *,
    restaurant,
    plan,
    billing_cycle,
    amount_paid,
    payment_method,
    reference=""
):
    # 🔹 Calculate months
    if billing_cycle == "monthly":
        months = floor(amount_paid / float(plan.price_monthly))
    else:
        months = floor(amount_paid / float(plan.price_yearly)) * 12

    if months <= 0:
        raise ValidationError("Payment amount is insufficient for this plan")

    # 🔹 Determine start date
    last_sub = (
        Subscription.objects
        .filter(restaurant=restaurant)
        .order_by("-end_date")
        .first()
    )

    if last_sub and last_sub.end_date >= date.today():
        start_date = last_sub.end_date + relativedelta(days=1)
    else:
        start_date = date.today()

    # 🔹 End date (CORRECT month handling)
    end_date = start_date + relativedelta(months=months)

    # 🔹 Create subscription
    subscription = Subscription.objects.create(
        restaurant=restaurant,
        plan=plan,
        billing_cycle=billing_cycle,
        start_date=start_date,
        end_date=end_date,
        status="active",
        auto_renew=True
    )

    # 🔹 Create payment (1 payment → 1 subscription)
    SubscriptionPayment.objects.create(
        subscription=subscription,
        amount=amount_paid,
        payment_method=payment_method,
        reference=reference
    )

    return subscription
