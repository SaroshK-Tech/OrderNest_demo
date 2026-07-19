from django.contrib import admin
from .models import *


admin.site.register(ExpenseCategory),
admin.site.register(FinanceTransaction),
admin.site.register(OrderPayment),
admin.site.register(SalaryPayment),
