# Railway Reservation System (Online Train Ticket Booking)

[![CI](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/actions/workflows/ci.yml/badge.svg)](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/actions/workflows/ci.yml)

**Live demo:** https://railbook-jyo6.onrender.com  
Log in as `demo` / `demo12345` (passenger) or `admin` / `admin12345` (admin).  
_Free hosting: the first visit after a quiet spell can take about a minute while the app wakes up. Demo data resets on restart._

A web app for booking train tickets online, built with **Django 6.1 and Python 3.14**. Passengers register,
search trains between cities, add passengers, pay and manage their bookings. Admins manage trains, routes,
fares, bookings and registered users.

Built to be safe under real use: admin pages are **staff-only**, passengers can only see and cancel **their
own tickets**, and the seat check and booking run in **one row-locked transaction**, so the last seat
can't be sold twice. Tested in CI on SQLite and PostgreSQL 18.

> Final-year BCA project at **Rama University, Kanpur**.
> Team: Ashutosh Gupta, Ayush Kumar Singh, Km Sapana · Guided by Mr. Ravi Kant Mishra.
> Slides with screenshots, DFDs, ER and UML diagrams: [`docs/project-presentation.pdf`](docs/project-presentation.pdf)

## Who worked on what

This is a shared project, still developed by two of the original team. Each change is committed under the
name of the person who made it, so the [commit history](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/commits/main)
and [contributors](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/graphs/contributors) show who did what.

| Contributor | Work since December 2026 |
|---|---|
| **Ashutosh Gupta** ([@Ashutosh-Gupta84](https://github.com/Ashutosh-Gupta84)) | Upgrade to Django 6.1 and Python 3.14; new design; staff-only admin pages and ticket ownership checks; seat availability and row-locked booking; PostgreSQL support and Render deployment; CI, Ruff and tests; code cleanup |
| **Km Sapana** ([@sapana225](https://github.com/sapana225)) | Past or empty travel dates refused in search and booking, with 5 new tests ([#8](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/pull/8), fixing [#4](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/issues/4) and [#5](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/issues/5)); reported the fare ([#6](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/issues/6)) and form validation ([#7](https://github.com/Ashutosh-Gupta84/Railway-Reservation-System/issues/7)) problems |

New work comes in through pull requests and is merged with a merge commit, so it keeps its author's name.

## Features

**Passengers**
- Register and log in
- Search trains by source city, destination city and travel date
- See available trains with fares for each route
- **Seat availability tracking**: each train has a seat capacity, the search shows seats left for the chosen date, and booking stops when the train is full
- Add one or more passengers to a booking and see the running total
- Payment step (a **demo form**: no real payment is processed and no card details are stored)
- **My Bookings**: view tickets, check booking status, cancel bookings
- **No double-booking**: the seat check and the booking run in one database transaction with the train row locked, so two people can't both take the last seat

**Admin**
- Admin dashboard
- Add, edit and delete trains (name, number, cities, timings, distance, seat capacity, image)
- Add, edit and delete routes, with distance and fare for each stop
- View all bookings and registered users

**Security**
- Admin pages require a staff account. Customers get a "no access" page, and logged-out visitors are sent to login.
- Passengers can only view or cancel their own tickets.
- Production settings: HTTPS redirect, HSTS, secure cookies, secret key and hosts from environment variables.

## Screenshots

| Home | Search trains |
|---|---|
| ![Home page](docs/screenshots/home.jpg) | ![Search train](docs/screenshots/search-train.jpg) |
| **Available trains** | **Add passengers** |
| ![Available trains](docs/screenshots/available-trains.jpg) | ![Passenger details](docs/screenshots/passenger-details.jpg) |
| **My bookings** | **Admin dashboard** |
| ![My bookings](docs/screenshots/my-bookings.jpg) | ![Admin dashboard](docs/screenshots/admin-dashboard.jpg) |
| **Log in** | **Admin: trains** |
| ![Log in](docs/screenshots/login.jpg) | ![Admin trains](docs/screenshots/admin-trains.jpg) |

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.14, Django 6.1 |
| Database | SQLite (default) or PostgreSQL via `DATABASE_URL` |
| Testing | Django test runner: 37 tests, run in CI on both SQLite and PostgreSQL 18; code checked with Ruff |
| Frontend | Django templates and custom CSS (no JavaScript framework) |
| Deployment | Gunicorn, WhiteNoise, Render |

## Run locally

```bash
git clone https://github.com/Ashutosh-Gupta84/Railway-Reservation-System.git
cd Railway-Reservation-System

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py loaddata sample_trains   # optional: 3 sample trains with routes and fares
python manage.py seed_demo                # optional: demo / demo12345 and admin / admin12345

python manage.py runserver
```

Open http://127.0.0.1:8000. Register a passenger account from the site, or log in with the demo
accounts. Any staff account (such as one from `createsuperuser`) opens the admin dashboard.

### Configuration

Settings are read from environment variables. The defaults are fine for local development.

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | random on each start | Set a fixed value in production |
| `DJANGO_DEBUG` | `True` | Set to `False` in production |
| `DJANGO_ALLOWED_HOSTS` | *(empty)* | Comma-separated hostnames when deployed |
| `DEMO_MODE` | `False` | Shows the demo login details on the login page |
| `DATABASE_URL` | SQLite file | e.g. `postgres://user:pass@host:5432/railbook` to use PostgreSQL |

## Deploy

The repo includes a [`render.yaml`](render.yaml) blueprint for [Render](https://render.com):
**New > Blueprint**, pick this repository, and deploy. The build collects static files, creates the
database, loads the sample trains and creates two demo accounts:

| Account | Username | Password |
|---|---|---|
| Passenger | `demo` | `demo12345` |
| Admin | `admin` | `admin12345` |

The demo uses SQLite, so data resets on every deploy or restart. For lasting data, add a PostgreSQL
database on Render and set `DATABASE_URL`; nothing else changes.

## Project structure

```
├── manage.py
├── RailwayDjango/        Project settings and URL routes
├── railway/              Main app
│   ├── models.py         Register, Train, Route, Passenger, Ticket, FareQuote
│   ├── views.py          Passenger and admin views
│   ├── templates/        HTML pages
│   ├── static/           Theme CSS and site images
│   ├── management/       seed_demo command
│   └── fixtures/         Sample train and route data
├── media/                Uploaded train images (sample images included)
└── docs/                 Project presentation
```

## Future scope

- Mobile app
- More transport modes (bus, flight)
- Real payment gateway integration
- Personalised recommendations and real-time train status

## License

[MIT](LICENSE)
