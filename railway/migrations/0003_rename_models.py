from django.db import migrations


class Migration(migrations.Migration):
    """Give the models clear names and fix the travel time field name. Data is kept."""

    dependencies = [
        ("railway", "0002_add_train_total_seats"),
    ]

    operations = [
        migrations.RenameModel("Add_Train", "Train"),
        migrations.RenameModel("Add_route", "Route"),
        migrations.RenameModel("Book_ticket", "Ticket"),
        migrations.RenameModel("Asehi", "FareQuote"),
        migrations.RenameField("Train", "trevaltime", "travel_time"),
    ]
