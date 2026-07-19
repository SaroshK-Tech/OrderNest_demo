from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from datetime import date, timedelta
from math import floor
from apps.restaurant.models import Restaurant
from apps.subscriptions.models import SubscriptionPlan, Subscription, SubscriptionPayment





def subscription_list(request):
    subs = SubscriptionPlan.objects.all()
    if request.method == 'POST':
        post_type = request.POST.get('post_type')
        # add new Subscription Plan
        if post_type == 'AddNew':
            monthly = float(request.POST.get('Plan_monthly'))
            yearly = float(monthly) * 12
            SubscriptionPlan.objects.create(
                name = request.POST.get('Plan_Name'),
                price_monthly = int(monthly),
                price_yearly = yearly,
                max_outlets = int(request.POST.get('Plan_maxOutlets')),
                max_users = int(request.POST.get('Plan_maxUsers')),
                is_active = bool(request.POST.get('is_active')),
                cloud_sync_enabled = bool(request.POST.get('is_cloudSynd')),
                advanced_reports = bool(request.POST.get('is_AdvReports')),
                inventory_management = bool(request.POST.get('is_invManagement')),
                kitchen_module = bool(request.POST.get('is_kitchen')),
                finance_module = bool(request.POST.get('is_finance'))
            )
            messages.success(request,f"New Subscription Plan Successfully Saved!")
            return render(request,"subscriptions/subscription_lists.html",{'subs':subs})
        # edit Subscription Plan
        if post_type == "Edit":
            plan_id = request.POST.get('plan_id')
            plan = SubscriptionPlan.objects.get(id=plan_id)
            plan.name = request.POST.get('Plan_Name')
            monthly = request.POST.get('Plan_monthly')
            plan.price_monthly = float(monthly)
            plan.price_yearly = float(monthly) * 12
            plan.max_outlets = int(request.POST.get('Plan_maxOutlets'))
            plan.max_users = int(request.POST.get('Plan_maxUsers'))
            plan.is_active = bool(request.POST.get('is_active'))
            plan.cloud_sync_enabled = bool(request.POST.get('is_cloudSynd'))
            plan.advanced_reports = bool(request.POST.get('is_AdvReports'))
            plan.inventory_management = bool(request.POST.get('is_invManagement'))
            plan.kitchen_module = bool(request.POST.get('is_kitchen'))
            plan.finance_module = bool(request.POST.get('is_finance'))
            plan.save()
            messages.success(request,f"Subscription Plan Successfully Updated")
            return render(request,"subscriptions/subscription_lists.html",{'subs':subs})
    return render(request,"subscriptions/subscription_lists.html",{'subs':subs})

def subscription_del(request,id):
    plan = SubscriptionPlan.objects.get(id=id)
    plan.delete()
    messages.error(request,f"Subscription Plan {plan.name} have been deleted")
    return redirect('subscriptions:subscriptions')


def is_super_admin(user):
    return user.role == 'SUPER_ADMIN' or user.is_superuser

@login_required
@user_passes_test(is_super_admin)
def assign_subscription(request):
    restaurants = Restaurant.objects.all()
    plans = SubscriptionPlan.objects.filter(is_active=True)

    if request.method == "POST":
        from apps.subscriptions.services import create_subscription_from_payment
        from django.core.exceptions import ValidationError

        restaurant = get_object_or_404(Restaurant, id=request.POST.get("restaurant"))
        plan = get_object_or_404(SubscriptionPlan, id=request.POST.get("plan"))

        try:
            subscription = create_subscription_from_payment(
                restaurant=restaurant,
                plan=plan,
                billing_cycle=request.POST.get("billing_cycle"),
                amount_paid=float(request.POST.get("amount")),
                payment_method=request.POST.get("payment_method"),
                reference=request.POST.get("reference", ""),
            )
        except ValidationError as e:
            messages.error(request, str(e))
            return redirect("subscriptions:assign_subscription")

        messages.success(
            request,
            f"Subscription assigned to {restaurant.name} till {subscription.end_date}"
        )
        return redirect("subscriptions:assign_subs")

    return render(request, "subscriptions/assign_subscription.html", {
        "restaurants": restaurants,
        "plans": plans,
        "billing_cycles": Subscription.BILLING_CYCLE,
        "payment_methods": SubscriptionPayment.PAYMENT_METHODS,
    })


@login_required
def subscription_expired(request):
    return render(request, "subscriptions/expired.html")


@login_required
def no_subscription(request):
    return render(request, "subscriptions/no_subscription.html")