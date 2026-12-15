"""URL configuration for RailwayDjango."""
from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve

from railway import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name="nav"),
    path('about/', views.about, name="about"),
    path('login/', views.login_customer, name="login_customer"),
    path('register_customer/', views.register_customer, name="register_customer"),
    path('contact/', views.contact, name="contact"),
    path('search_train/', views.search_train, name="search_train"),
    path('book_detail/<int:quote_id>/<int:train_id>/<str:journey>/', views.book_detail, name="book_detail"),
    path('delete_passenger/<int:passenger_id>/<int:quote_id>/<int:train_id>/<str:journey>/', views.delete_passenger,
         name="delete_passenger"),
    path('dashboard/', views.dashboard, name="dashboard"),
    path('card_detail/', views.card_detail, name="card_detail"),
    path('log_out/', views.logout_view, name="log_out"),
    path('my_booking/', views.my_booking, name="my_booking"),
    path('delete_my_booking/<int:passenger_id>/', views.delete_my_booking, name="delete_my_booking"),
    path('dashboard2/', views.admin_dashboard, name="admindashboard"),
    path('addtrain/', views.add_train, name="add_train"),
    path('addroute/', views.add_route, name="add_route"),
    path('edittrain/<int:train_id>/', views.edit_train, name="edittrain"),
    path('editroute/<int:route_id>/', views.edit_route, name="editroute"),
    path('delete/<int:train_id>/', views.delete_train, name="delete"),
    path('delete_route/<int:route_id>/', views.delete_route, name="delete_route"),
    path('viewtrain/', views.view_train, name="view_train"),
    path('availableroute/', views.view_routes, name="availableroute"),
    path('viewbookings/', views.view_bookings, name="viewbookings"),
    path('deletebooking/<int:passenger_id>/', views.delete_booking, name="deletebooking"),
    path('view_ticket/<int:passenger_id>/', views.view_ticket, name="view_ticket"),
    path('change_image/<int:train_id>/', views.change_image, name="change_image"),
    path('view_regusers/', views.view_registered_users, name="view_regusers"),
    path('delete_user/<int:user_id>/', views.delete_user, name="delete_user"),

    # Uploaded train images. Served by Django so they also work on the demo deployment.
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]
