from django.contrib import admin
from .models import *


admin.site.register(KitchenStation),
admin.site.register(KitchenTicket),
admin.site.register(KitchenTicketItem),
admin.site.register(KitchenActivityLog),