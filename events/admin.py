from django.contrib import admin
from django.utils.safestring import mark_safe
from django.db.models import Sum, Count
from .models import Movie, Session, Genre, Ticket, CinemaHall,PaymentMethod
import json


class SessionInline(admin.TabularInline):
    model = Session
    extra = 1
    fields = ('hall', 'start_time', 'price')


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = (
        'id', 
        'get_poster_icon', 
        'title', 
        'display_genres', 
        'get_tickets_count', 
        'get_total_revenue', 
        'is_now_showing'
    )
    list_display_links = ('id', 'title')
    list_editable = ('is_now_showing',)
    list_filter = ('is_now_showing', 'release_year', 'genres')
    search_fields = ('title',)
    filter_horizontal = ('genres',)
    inlines = [SessionInline]

    fieldsets = (
        ("Основная информация", {
            "fields": ("title", "description", "genres"),
            "description": "Базовые данные о киноленте"
        }),
        ("Медиа и статус", {
            "fields": ("poster", "is_now_showing"),
        }),
        ("Технические детали", {
            "fields": ("release_year", "duration"),
            "classes": ("collapse",),
        }),
    )

    def changelist_view(self, request, extra_context=None):
        total_revenue = Ticket.objects.aggregate(total=Sum('session__price'))['total'] or 0
        total_tickets = Ticket.objects.count()
        summary_msg = mark_safe(
            f"📈 <b>АНАЛИТИКА СЕТИ:</b> Продано билетов: <b>{total_tickets}</b> | "
            f"Общая выручка: <b style='color: #fffefc;'>{total_revenue:,} сум</b>"
        )
        self.message_user(request, summary_msg)
        return super().changelist_view(request, extra_context=extra_context)

    def get_poster_icon(self, obj):
        if obj.poster:
            return mark_safe(f'<img src="{obj.poster.url}" width="45" height="60" style="border-radius:4px; object-fit:cover;">')
        return "❌"
    get_poster_icon.short_description = 'Постер'

    def display_genres(self, obj):
        return ", ".join([g.name for g in obj.genres.all()])
    display_genres.short_description = 'Жанры'

    def get_tickets_count(self, obj):
        count = Ticket.objects.filter(session__movie=obj).count()
        icon = "🔥" if count > 10 else "🎟️"
        return f"{icon} {count}"
    get_tickets_count.short_description = 'Билеты'

    def get_total_revenue(self, obj):
        total = Ticket.objects.filter(session__movie=obj).aggregate(total_sum=Sum('session__price'))['total_sum'] or 0
        return mark_safe(f"<span style='font-weight:600;'>{total:,}</span>")
    get_total_revenue.short_description = 'Доход (сум)'


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ('movie', 'hall', 'start_time', 'price', 'get_occupancy', 'get_revenue')
    list_filter = ('start_time', 'movie', 'hall')
    search_fields = ('movie__title',)

    def changelist_view(self, request, extra_context=None):
        chart_sessions = Session.objects.annotate(
            tickets_sold=Count('tickets')
        ).order_by('-start_time')[:15]

        labels = [f"{s.movie.title} ({s.start_time.strftime('%d.%m %H:%M')})" for s in chart_sessions]
        tickets_data = [s.tickets_sold for s in chart_sessions]
        revenue_data = [s.tickets_sold * float(s.price) for s in chart_sessions]
        dates_data = [s.start_time.strftime('%Y-%m-%d') for s in chart_sessions]

        extra_context = extra_context or {}
        extra_context['chart_labels'] = json.dumps(labels, ensure_ascii=False)
        extra_context['chart_data'] = json.dumps(tickets_data)
        extra_context['chart_revenue'] = json.dumps(revenue_data)
        extra_context['chart_dates'] = json.dumps(dates_data)

        return super().changelist_view(request, extra_context=extra_context)

    def get_occupancy(self, obj):
        total_seats = obj.hall.rows * obj.hall.seats_per_row
        sold_tickets = obj.tickets.count()
        percent = (sold_tickets / total_seats) * 100 if total_seats > 0 else 0
        color = "green" if percent > 50 else "orange" if percent > 0 else "red"
        return mark_safe(f'<b style="color: {color};">{percent:.1f}% ({sold_tickets}/{total_seats})</b>')
    get_occupancy.short_description = 'Заполнение'

    def get_revenue(self, obj):
        revenue = obj.tickets.count() * obj.price
        return f"{revenue:,} сум"
    get_revenue.short_description = 'Выручка'


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_movie_title', 'user', 'row_number', 'seat_number', 'bought_at')
    list_filter = ('session__movie', 'bought_at')
    search_fields = ('user__username', 'session__movie__title')
    readonly_fields = ('bought_at',)

    def get_movie_title(self, obj):
        return obj.session.movie.title
    get_movie_title.short_description = 'Фильм'


@admin.register(CinemaHall)
class CinemaHallAdmin(admin.ModelAdmin):
    list_display = ('name', 'rows', 'seats_per_row')
    search_fields = ('name',)


@admin.register(PaymentMethod)
class PaymentMethodAdmin(admin.ModelAdmin):
    list_display = ('user', 'card_holder', 'get_card_masked')
    readonly_fields = ('card_number',)
    search_fields = ('card_holder', 'user__username', 'card_number')

    def get_card_masked(self, obj):
        return obj.masked_number()
    get_card_masked.short_description = 'Карта'




@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)


from django.contrib import admin
from .models import ConcertHall, Concert, ConcertTicket # Убедись, что импортировал модель

@admin.register(ConcertHall)
class ConcertHallAdmin(admin.ModelAdmin):
    list_display = ('name', 'rows_count', 'seats_per_row', 'get_total_seats')
    search_fields = ('name',)

    def get_total_seats(self, obj):
        return obj.rows_count * obj.seats_per_row
    get_total_seats.short_description = 'Всего мест'

# Регистрация концертов и билетов (если еще нет)
@admin.register(Concert)
class ConcertAdmin(admin.ModelAdmin):
    list_display = ('title', 'artist', 'hall', 'date', 'price')
    list_filter = ('date', 'artist', 'hall')

@admin.register(ConcertTicket)
class ConcertTicketAdmin(admin.ModelAdmin):
    list_display = ('concert', 'user', 'row_number', 'seat_number', 'bought_at')
    list_filter = ('concert__artist', 'concert', 'bought_at')
    search_fields = ('user__username', 'concert__title', 'concert__artist')
    ordering = ('-bought_at',)