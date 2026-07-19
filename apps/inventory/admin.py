from django.contrib import admin
from .models import *


admin.site.register(Ingredient),
admin.site.register(InventoryStock),
admin.site.register(RecipeItem),
admin.site.register(InventoryTransaction),
