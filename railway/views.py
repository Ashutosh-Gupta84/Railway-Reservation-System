import datetime
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import FareQuote, Passenger, Register, Route, Ticket, Train

PAID = "set"  # Passenger.status once the booking is paid


def customer_required(view):
    """Pages for logged-in users: send anonymous visitors to the login page."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login_customer")
        return view(request, *args, **kwargs)
    return wrapper


def staff_required(view):
    """Admin pages: send anonymous users to login, refuse logged-in customers."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login_customer")
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def current_customer(request):
    return get_object_or_404(Register, user=request.user)


# ---------- Public pages ----------

def home(request):
    return render(request, "carousel.html")


def about(request):
    return render(request, "about.html")


def contact(request):
    return render(request, "contact.html")


def login_customer(request):
    failed = False
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("uname", ""), password=request.POST.get("pwd", ""))
        if user is not None:
            login(request, user)
            return redirect("admindashboard" if user.is_staff else "dashboard")
        failed = True
    return render(request, "login_customer.html", {"login_failed": failed})


def register_customer(request):
    if request.method == "POST":
        username = request.POST.get("uname", "").strip()
        if not username:
            messages.error(request, "Please choose a username.")
        elif User.objects.filter(username__iexact=username).exists():
            messages.error(request, f"The username “{username}” is already taken. Please pick another one.")
        else:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    password=request.POST["pwd"],
                    first_name=request.POST.get("fname", ""),
                    last_name=request.POST.get("lname", ""),
                    email=request.POST.get("email", ""),
                )
                Register.objects.create(
                    user=user,
                    add=request.POST.get("add", ""),
                    mobile=request.POST.get("mobile", ""),
                    gender=request.POST.get("male", ""),
                    dob=request.POST.get("birth") or None,
                )
            messages.success(request, "Account created. You can log in now.")
            return redirect("login_customer")
    return render(request, "register_customer.html")


def logout_view(request):
    logout(request)
    return redirect("nav")


# ---------- Passenger pages ----------

@customer_required
def dashboard(request):
    return render(request, "dashboard.html")


def journey_fare(from_route, to_route):
    """Fare between two stops of the same train: the difference of their fares, at least 5."""
    fare = abs(to_route.fare - from_route.fare)
    return 5 if 0 < fare < 5 else fare


def parse_travel_date(value):
    """The date typed in the search form, or None if it is empty or not a real date."""
    try:
        return datetime.date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


@customer_required
def search_train(request):
    today = timezone.localdate()
    context = {"stops": Route.objects.values("route").distinct(), "today": today}
    if request.method == "POST":
        from_stop = request.POST["fcity"]
        to_stop = request.POST["tcity"]
        travel_date = parse_travel_date(request.POST.get("date"))
        if travel_date is None:
            messages.error(request, "Please choose a travel date.")
            return render(request, "search_train.html", context)
        if travel_date < today:
            messages.error(request, "Please choose today or a later date. Tickets can't be booked for past dates.")
            return render(request, "search_train.html", context)
        to_routes = {r.train_id: r for r in Route.objects.filter(route=to_stop).select_related("train")}
        trains, fare = [], 0
        for start in Route.objects.filter(route=from_stop).select_related("train"):
            end = to_routes.get(start.train_id)
            if end is None or start.train in trains:
                continue
            start.train.seats_left = start.train.seats_available(travel_date)
            trains.append(start.train)
            fare = fare or journey_fare(start, end)
        quote = FareQuote.objects.create(fare=fare, train_name="search", date3=travel_date)
        context.update(searched=True, trains=trains, fare=fare, quote_id=quote.id, journey=f"{from_stop} to {to_stop}")
    return render(request, "search_train.html", context)


@customer_required
def book_detail(request, quote_id, train_id, journey):
    quote = FareQuote.objects.filter(id=quote_id).first()
    train = get_object_or_404(Train, id=train_id)
    customer = current_customer(request)
    passengers = Passenger.objects.filter(user=customer)

    if request.method == "POST":
        if quote is None:
            messages.info(request, "Please search for a train and date first")
            return redirect("search_train")
        if quote.date3 is None or quote.date3 < timezone.localdate():
            messages.info(request, "That travel date has passed. Please search again.")
            return redirect("search_train")
        try:
            age = int(request.POST["age"])
        except (KeyError, ValueError):
            age = 0
        name = request.POST.get("name", "").strip()
        if not name or not 0 < age <= 120:
            messages.error(request, "Please enter the passenger's name and an age between 1 and 120.")
            return redirect("book_detail", quote_id, train_id, journey)
        # Lock the train row so two people can't both take the last seat.
        with transaction.atomic():
            locked = Train.objects.select_for_update().get(id=train.id)
            if locked.seats_available(quote.date3) <= 0:
                messages.info(request, "No seats left on this train for the selected date")
                return redirect("book_detail", quote_id, train_id, journey)
            passenger = Passenger.objects.create(user=customer, train=locked, route=journey, name=name,
                                                 gender=request.POST.get("gender", ""), age=age,
                                                 fare=quote.fare, date1=quote.date3)
            Ticket.objects.create(user=customer, route=journey, fare=quote.fare, passenger=passenger,
                                  date2=quote.date3)
        return redirect("book_detail", quote_id, train_id, journey)

    pending = [p for p in passengers if p.status != PAID]
    total = sum(p.fare or 0 for p in pending)
    context = {"quote": quote, "train": train, "passengers": pending, "total": total,
               "journey": journey, "quote_id": quote_id}
    return render(request, "book_detail.html", context)


@customer_required
@require_POST
def delete_passenger(request, passenger_id, quote_id, train_id, journey):
    passenger = get_object_or_404(Passenger, id=passenger_id, user__user=request.user)
    passenger.delete()
    messages.info(request, "Passenger removed")
    return redirect("book_detail", quote_id, train_id, journey)


@customer_required
def card_detail(request):
    customer = current_customer(request)
    pending = Passenger.objects.filter(user=customer).exclude(status=PAID)
    if request.method == "POST":
        paid = pending.update(status=PAID)
        messages.success(request, f"Payment received. {paid} ticket{'s' if paid != 1 else ''} confirmed.")
        return redirect("my_booking")
    total = sum(p.fare or 0 for p in pending)
    return render(request, "card_detail.html", {"total": total})


@customer_required
def my_booking(request):
    customer = current_customer(request)
    context = {"passengers": Passenger.objects.filter(user=customer).select_related("train")}
    return render(request, "my_booking.html", context)


@customer_required
def view_ticket(request, passenger_id):
    # Each passenger has one ticket; my_booking.html links to it by passenger id.
    ticket = Ticket.objects.filter(passenger_id=passenger_id, user__user=request.user).first()
    if ticket is None:
        raise Http404("Ticket not found")
    return render(request, "view_ticket.html", {"ticket": ticket})


@customer_required
@require_POST
def delete_my_booking(request, passenger_id):
    passenger = get_object_or_404(Passenger, id=passenger_id, user__user=request.user)
    passenger.delete()
    messages.info(request, "Booking cancelled")
    return redirect("my_booking")


# ---------- Admin pages ----------

@staff_required
def admin_dashboard(request):
    return render(request, "admindashboard.html")


@staff_required
def view_bookings(request):
    tickets = Ticket.objects.select_related("passenger__train")
    return render(request, "viewbookings.html", {"tickets": tickets})


@staff_required
@require_POST
def delete_booking(request, passenger_id):
    get_object_or_404(Passenger, id=passenger_id).delete()
    messages.info(request, "Booking deleted")
    return redirect("viewbookings")


def read_train_form(request, train):
    train.trainname = request.POST["busname"]
    train.train_no = request.POST["bus_no"]
    train.from_city = request.POST["fcity"]
    train.to_city = request.POST["tcity"]
    train.departuretime = request.POST["dtime"]
    train.arrivaltime = request.POST["atime"]
    train.travel_time = request.POST["ttime"]
    train.distance = request.POST["dis"]


@staff_required
def add_train(request):
    if request.method == "POST":
        image = request.FILES.get("img")
        if image is None:
            messages.error(request, "Please choose an image for the train.")
        else:
            train = Train(img=image, total_seats=request.POST.get("seats") or 72)
            read_train_form(request, train)
            train.save()
            messages.success(request, f"Train {train.trainname} added")
            return redirect("view_train")
    return render(request, "add_train.html")


@staff_required
def edit_train(request, train_id):
    train = get_object_or_404(Train, id=train_id)
    if request.method == "POST":
        read_train_form(request, train)
        train.save()
        messages.success(request, f"Train {train.trainname} updated")
        return redirect("view_train")
    return render(request, "edittrain.html", {"train": train})


@staff_required
def view_train(request):
    return render(request, "view_train.html", {"trains": Train.objects.all()})


@staff_required
@require_POST
def delete_train(request, train_id):
    get_object_or_404(Train, id=train_id).delete()
    messages.info(request, "Train deleted")
    return redirect("view_train")


@staff_required
def change_image(request, train_id):
    train = get_object_or_404(Train, id=train_id)
    image_status = ""
    if request.method == "POST":
        image = request.FILES.get("newpic")
        if image is None:
            image_status = "missing"
        else:
            train.img = image
            train.save()
            image_status = "saved"
    return render(request, "change_image.html", {"image_status": image_status, "train": train})


@staff_required
def add_route(request):
    if request.method == "POST":
        train = get_object_or_404(Train, id=request.POST["bus"])
        Route.objects.create(train=train, route=request.POST["route"], distance=request.POST["dis"],
                             fare=request.POST["fare"])
        messages.success(request, "Route added")
        return redirect("availableroute")
    return render(request, "add_route.html", {"trains": Train.objects.all()})


@staff_required
def edit_route(request, route_id):
    route = get_object_or_404(Route, id=route_id)
    if request.method == "POST":
        route.train = get_object_or_404(Train, id=request.POST["bus"])
        route.route = request.POST["route"]
        route.fare = request.POST["fare"]
        route.distance = request.POST["dis"]
        route.save()
        messages.success(request, "Route updated")
        return redirect("availableroute")
    return render(request, "editroute.html", {"route": route, "trains": Train.objects.all()})


@staff_required
def view_routes(request):
    return render(request, "availableroute.html", {"routes": Route.objects.select_related("train")})


@staff_required
@require_POST
def delete_route(request, route_id):
    get_object_or_404(Route, id=route_id).delete()
    messages.info(request, "Route deleted")
    return redirect("availableroute")


@staff_required
def view_registered_users(request):
    customers = Register.objects.filter(user__is_staff=False).select_related("user")
    return render(request, "view_regusers.html", {"customers": customers})


@staff_required
@require_POST
def delete_user(request, user_id):
    user = get_object_or_404(User, id=user_id, is_staff=False)
    user.delete()
    messages.info(request, f"User {user.username} deleted")
    return redirect("view_regusers")
