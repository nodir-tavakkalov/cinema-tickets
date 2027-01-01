from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class Genre(models.Model):
    name = models.CharField(max_length=100, verbose_name="Название жанра")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Жанр"
        verbose_name_plural = "Жанры"


class Movie(models.Model):
    title = models.CharField(max_length=255, verbose_name="Название фильма")
    description = models.TextField(verbose_name="Описание")
    release_year = models.IntegerField(verbose_name="Год выпуска")
    duration = models.CharField(max_length=50, verbose_name="Длительность")
    genres = models.ManyToManyField(Genre, verbose_name="Жанры")
    poster = models.ImageField(upload_to='movies/', verbose_name="Постер")
    is_now_showing = models.BooleanField(default=True, verbose_name="Сейчас в кино")

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = "Фильм"
        verbose_name_plural = "Фильмы"


class CinemaHall(models.Model):
    name = models.CharField(max_length=100, verbose_name="Название зала")
    rows = models.PositiveIntegerField(default=5, verbose_name="Рядов")
    seats_per_row = models.PositiveIntegerField(default=10, verbose_name="Мест в ряду")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Кинозал"
        verbose_name_plural = "Кинозалы"


class Session(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='sessions', verbose_name="Фильм")
    hall = models.ForeignKey(CinemaHall, on_delete=models.CASCADE, verbose_name="Зал")
    start_time = models.DateTimeField(verbose_name="Время начала")
    price = models.IntegerField(verbose_name="Цена билета (в сумах)")

    def __str__(self):
        return f"{self.movie.title} | {self.hall.name} | {self.start_time.strftime('%d.%m %H:%M')}"

    class Meta:
        verbose_name = "Сеанс"
        verbose_name_plural = "Сеансы"


class Ticket(models.Model):
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name='tickets', verbose_name="Сеанс")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='my_tickets', verbose_name="Пользователь")
    row_number = models.PositiveIntegerField(verbose_name="Ряд")
    seat_number = models.PositiveIntegerField(verbose_name="Место")
    bought_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата покупки")

    def __str__(self):
        return f"{self.user.username} - {self.session.movie.title}"

    class Meta:
        verbose_name = "Билет"
        verbose_name_plural = "Билеты"
        constraints = [
            models.UniqueConstraint(fields=["session", "row_number", "seat_number"], name="unique_session_seat"),
        ]


class PaymentMethod(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='payment_methods',
        verbose_name="Пользователь"
    )
    card_last4 = models.CharField(max_length=4, verbose_name="Последние 4 цифры карты")
    card_holder = models.CharField(max_length=100, verbose_name="Владелец карты")
    expiry_date = models.CharField(max_length=5, verbose_name="Срок действия")
    is_default = models.BooleanField(default=False, verbose_name="Основная карта")

    def masked_number(self):
        return f"**** **** **** {self.card_last4}"

    def __str__(self):
        return f"{self.card_holder} | {self.masked_number()}"

    class Meta:
        verbose_name = "Метод оплаты"
        verbose_name_plural = "Методы оплаты"
        ordering = ['-is_default', 'id']


class Review(models.Model):
    movie = models.ForeignKey('Movie', on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(10)]
    )
    text = models.TextField(max_length=500, verbose_name="Ваш отзыв")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('movie', 'user')

    def __str__(self):
        return f"{self.user.username} - {self.movie.title} ({self.rating})"


class ConcertHall(models.Model):
    name = models.CharField(max_length=255, verbose_name="Название зала")
    address = models.CharField(max_length=500, verbose_name="Адрес", blank=True)
    rows_count = models.PositiveIntegerField(default=10, verbose_name="Количество рядов")
    seats_per_row = models.PositiveIntegerField(default=10, verbose_name="Мест в каждом ряду")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "Концертный зал"
        verbose_name_plural = "Концертные залы"


class Concert(models.Model):
    title = models.CharField(max_length=200, verbose_name="Название концерта")
    artist = models.CharField(max_length=200, verbose_name="Исполнитель")
    date = models.DateTimeField(verbose_name="Дата и время")
    hall = models.ForeignKey(
        ConcertHall,
        on_delete=models.CASCADE,
        verbose_name="Зал",
        related_name="concerts",
        null=True
    )
    description = models.TextField(verbose_name="Описание", blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Цена билета")
    poster = models.ImageField(upload_to='concerts/', verbose_name="Афиша", blank=True, null=True)

    def __str__(self):
        return f"{self.artist} — {self.title}"

    class Meta:
        verbose_name = "Концерт"
        verbose_name_plural = "Концерты"


class ConcertTicket(models.Model):
    concert = models.ForeignKey(Concert, on_delete=models.CASCADE, related_name='tickets', verbose_name="Концерт")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='concert_tickets', verbose_name="Пользователь")
    row_number = models.PositiveIntegerField(verbose_name="Ряд")
    seat_number = models.PositiveIntegerField(verbose_name="Место")
    bought_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата покупки")

    def __str__(self):
        return f"{self.user.username} | {self.concert.artist} | Ряд {self.row_number}, Место {self.seat_number}"

    class Meta:
        verbose_name = "Билет на концерт"
        verbose_name_plural = "Билеты на концерты"
        constraints = [
            models.UniqueConstraint(fields=["concert", "row_number", "seat_number"], name="unique_concert_seat"),
        ]
