from django.contrib import admin

from .models import FareQuote, Passenger, Register, Route, Ticket, Train

admin.site.register(Register)
admin.site.register(Route)
admin.site.register(Train)
admin.site.register(Ticket)
admin.site.register(Passenger)
admin.site.register(FareQuote)
