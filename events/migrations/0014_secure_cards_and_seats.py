from django.db import migrations, models


def keep_last4(apps, schema_editor):
    PaymentMethod = apps.get_model('events', 'PaymentMethod')
    for card in PaymentMethod.objects.all():
        card.card_number = card.card_number[-4:]
        card.save(update_fields=['card_number'])


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0013_remove_concert_venue_concert_hall_concertticket'),
    ]

    operations = [
        migrations.RunPython(keep_last4, migrations.RunPython.noop),
        migrations.RenameField('paymentmethod', 'card_number', 'card_last4'),
        migrations.AlterField(
            'paymentmethod', 'card_last4',
            models.CharField(max_length=4, verbose_name='Последние 4 цифры карты'),
        ),
        migrations.AddConstraint(
            'ticket',
            models.UniqueConstraint(fields=('session', 'row_number', 'seat_number'), name='unique_session_seat'),
        ),
        migrations.AddConstraint(
            'concertticket',
            models.UniqueConstraint(fields=('concert', 'row_number', 'seat_number'), name='unique_concert_seat'),
        ),
    ]
