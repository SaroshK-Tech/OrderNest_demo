from django.db import models
from django.conf import settings
from django.utils import timezone
from apps.orders.models import Order
from apps.outlets.models import Outlet


class PaymentMethod(models.TextChoices):
    CASH = "CASH", "Cash"
    CARD = "CARD", "Card"
    BANK = "BANK", "Bank Transfer"
    WALLET = "WALLET", "Wallet"


class TransactionType(models.TextChoices):
    INCOME = "INCOME", "Income"
    EXPENSE = "EXPENSE", "Expense"


class ExpenseCategory(models.Model):
    """
    Example:
    - Garbage
    - Cleaning
    - Utilities
    - Staff Welfare
    - Misc
    """
    name = models.CharField(max_length=100)
    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE,
        related_name="expense_categories"
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class FinanceTransaction(models.Model):
    """
    This is the SINGLE SOURCE OF TRUTH for finance.
    Everything (orders, salaries, expenses) eventually lands here.
    """

    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE,
        related_name="finance_transactions"
    )

    transaction_type = models.CharField(
        max_length=10,
        choices=TransactionType.choices
    )

    amount = models.DecimalField(max_digits=12, decimal_places=2)

    payment_method = models.CharField(
        max_length=10,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH
    )

    reference = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Order ID, Salary Month, Invoice Ref, etc"
    )

    expense_category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    description = models.TextField(blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_transactions"
    )

    created_at = models.DateTimeField(default=timezone.now)

    is_approved = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.transaction_type} - {self.amount}"


class OrderPayment(models.Model):
    """
    Links restaurant orders to finance.
    """

    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name="payment"
    )

    transaction = models.OneToOneField(
        FinanceTransaction,
        on_delete=models.CASCADE,
        related_name="order_payment"
    )

    paid_at = models.DateTimeField(default=timezone.now)


class SalaryPayment(models.Model):
    staff = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="salary_payments"
    )

    outlet = models.ForeignKey(
        Outlet,
        on_delete=models.CASCADE
    )

    month = models.CharField(max_length=20)  # e.g. "Jan 2026"
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    transaction = models.OneToOneField(
        FinanceTransaction,
        on_delete=models.CASCADE
    )

    paid_at = models.DateTimeField(default=timezone.now)
