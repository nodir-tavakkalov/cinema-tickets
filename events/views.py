import json
import os

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Avg, Count, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .forms import ReviewForm
from .models import (
    Concert, ConcertTicket, ConcertHall,
    Genre, Movie, PaymentMethod,
    Review, Session, Ticket,
)


def home_page(request):
    concerts = Concert.objects.all().order_by('date')
    movies = Movie.objects.all().annotate(rating_avg=Avg('reviews__rating'))
    return render(request, 'index.html', {'concerts': concerts, 'movies': movies})


def movie_detail(request, movie_id):
    movie = Movie.objects.annotate(rating_avg=Avg('reviews__rating')).get(id=movie_id)
    sessions = Session.objects.filter(movie=movie, start_time__gte=timezone.now()).order_by('start_time')
    reviews = movie.reviews.all().order_by('-created_at')

    user_review = None
    if request.user.is_authenticated:
        user_review = Review.objects.filter(movie=movie, user=request.user).first()

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, "Войдите, чтобы оставить отзыв")
            return redirect('login')
        if user_review:
            messages.warning(request, "Вы уже оставляли отзыв к этому фильму.")
            return redirect('movie_detail', movie_id=movie.id)
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.movie = movie
            review.user = request.user
            review.save()
            messages.success(request, "Ваш отзыв добавлен!")
            return redirect('movie_detail', movie_id=movie.id)
    else:
        form = ReviewForm()

    return render(request, 'movie_detail.html', {
        'movie': movie, 'sessions': sessions,
        'reviews': reviews, 'form': form, 'user_review': user_review,
    })


@login_required(login_url='/login/')
def seat_selection(request, session_id):
    session = get_object_or_404(Session, id=session_id)

    if request.method == 'POST':
        selected_seats_str = request.POST.get('selected_seats', '')
        if selected_seats_str:
            seats_list = selected_seats_str.split(',')
            count = 0
            for seat_data in seats_list:
                try:
                    row, seat = seat_data.split('-')
                    if not Ticket.objects.filter(session=session, row_number=row, seat_number=seat).exists():
                        Ticket.objects.create(session=session, row_number=row, seat_number=seat, user=request.user)
                        count += 1
                except ValueError:
                    continue
            if count > 0:
                messages.success(request, f"Вы успешно забронировали {count} мест(а)!")
            else:
                messages.warning(request, "Места уже заняты.")
            return redirect('profile')

    booked_tickets = Ticket.objects.filter(session=session)
    booked_seats = [f"{t.row_number}-{t.seat_number}" for t in booked_tickets]
    return render(request, 'select_seats.html', {
        'session': session,
        'rows_range': range(1, session.hall.rows + 1),
        'seats_range': range(1, session.hall.seats_per_row + 1),
        'booked_seats': booked_seats,
    })


def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'signup.html', {'form': form})


@login_required(login_url='/login/')
def user_profile(request):
    tickets = (
        Ticket.objects
        .filter(user=request.user)
        .select_related('session__movie', 'session__hall')
        .order_by('-bought_at')
    )
    concert_tickets = (
        ConcertTicket.objects
        .filter(user=request.user)
        .select_related('concert__hall')
        .order_by('-id')
    )
    return render(request, 'profile.html', {
        'tickets': tickets,
        'concert_tickets': concert_tickets,
    })

def sales_stats_view(request):
    sessions = Session.objects.annotate(
        tickets_count=Count('tickets'),
        total_revenue=Sum('tickets__price'),
    ).order_by('start_time')
    labels = [f"{s.movie.title} ({s.start_time.strftime('%H:%M')})" for s in sessions]
    data = [s.tickets_count for s in sessions]
    revenue = [float(s.total_revenue or 0) for s in sessions]
    return render(request, 'stats.html', {
        'labels': json.dumps(labels),
        'data': json.dumps(data),
        'revenue': json.dumps(revenue),
    })


@login_required
def checkout(request, session_id):
    session = get_object_or_404(Session, id=session_id)
    selected_seats = request.GET.get('seats', '')

    if not selected_seats:
        return redirect('seat_selection', session_id=session.id)

    seats_list = selected_seats.split(',')
    total_price = len(seats_list) * session.price
    user_cards = request.user.payment_methods.all()

    if request.method == 'POST':
        card_id = request.POST.get('selected_card')
        save_card = request.POST.get('save_card') == 'on'
        try:
            with transaction.atomic():
                if card_id and card_id != 'new':
                    get_object_or_404(PaymentMethod, id=card_id, user=request.user)
                else:
                    card_number = request.POST.get('card_number', '').replace(' ', '')
                    card_holder = request.POST.get('card_holder')
                    expiry = request.POST.get('expiry')
                    if not card_number or not card_holder or not expiry:
                        raise ValueError("Все поля карты должны быть заполнены")
                    if save_card:
                        PaymentMethod.objects.create(
                            user=request.user, card_number=card_number,
                            card_holder=card_holder, expiry_date=expiry,
                        )
                for s in seats_list:
                    row, seat = s.split('-')
                    if Ticket.objects.filter(session=session, row_number=row, seat_number=seat).exists():
                        messages.error(request, f"Место {s} уже занято!")
                        return redirect('seat_selection', session_id=session.id)
                    Ticket.objects.create(session=session, row_number=row, seat_number=seat, user=request.user)
            messages.success(request, "Оплата прошла успешно! Приятного просмотра.")
            return redirect('profile')
        except Exception as e:
            messages.error(request, f"Ошибка: {e}")
            return redirect(request.path + f"?seats={selected_seats}")

    return render(request, 'checkout.html', {
        'session': session, 'seats': seats_list,
        'total_price': total_price, 'user_cards': user_cards,
    })


def movie_catalog(request):
    search_query = request.GET.get('search', '').strip()
    genre_filter = request.GET.get('genre', '')
    movies = Movie.objects.all()
    if genre_filter:
        movies = movies.filter(genres__name=genre_filter)
    if search_query:
        movies = movies.filter(title__icontains=search_query)
    genres_list = Genre.objects.values_list('name', flat=True).distinct()
    return render(request, 'catalog.html', {
        'movies': movies, 'genres': genres_list,
        'search_query': search_query, 'genre_filter': genre_filter,
    })


def concert_catalog(request):
    search_query = request.GET.get('search', '').strip()
    concerts = Concert.objects.all()
    if search_query:
        concerts = [
            c for c in concerts
            if search_query.lower() in c.title.lower()
            or (c.artist and search_query.lower() in c.artist.lower())
        ]
    return render(request, 'concert_catalog.html', {'concerts': concerts, 'search_query': search_query})


def about_page(request):
    return render(request, 'about.html')


def contacts_page(request):
    return render(request, 'contacts.html')


def concert_seat_selection(request, concert_id):
    concert = get_object_or_404(Concert, id=concert_id)
    if not concert.hall:
        return render(request, 'error.html', {'message': 'Зал не привязан'})
    booked_tickets = ConcertTicket.objects.filter(concert=concert)
    booked_seats = [f"{t.row_number}-{t.seat_number}" for t in booked_tickets]
    return render(request, 'concert_seats.html', {
        'concert': concert,
        'range_rows': range(1, concert.hall.rows_count + 1),
        'range_seats': range(1, concert.hall.seats_per_row + 1),
        'booked_seats': booked_seats,
    })


@login_required
def concert_payment(request, concert_id):
    concert = get_object_or_404(Concert, id=concert_id)

    if request.method == 'GET':
        seats_str = request.GET.get('seats', '').strip()
        if not seats_str:
            messages.error(request, "Вы не выбрали место!")
            return redirect('concert_seat_selection', concert_id=concert_id)

        seats_list = [s.strip() for s in seats_str.split(',') if s.strip()]
        total_price = concert.price * len(seats_list)

        return render(request, 'concert_payment.html', {
            'concert': concert,
            'seats': seats_list,
            'seats_str': seats_str,
            'total_price': total_price,
            'user_cards': request.user.payment_methods.all(),
        })

    # POST
    seats_str = request.POST.get('seats', '').strip()
    if not seats_str:
        messages.error(request, "Данные о местах потеряны. Попробуйте снова.")
        return redirect('concert_seat_selection', concert_id=concert_id)

    seats_list = [s.strip() for s in seats_str.split(',') if s.strip()]
    card_id = request.POST.get('selected_card')
    save_card = request.POST.get('save_card') == 'on'

    try:
        with transaction.atomic():
            # Сначала проверяем все места
            for seat_data in seats_list:
                row, seat = seat_data.split('-')
                if ConcertTicket.objects.filter(concert=concert, row_number=row, seat_number=seat).exists():
                    messages.error(request, f"Место {seat_data} уже занято!")
                    return redirect('concert_seat_selection', concert_id=concert_id)

            # Обрабатываем карту
            if card_id and card_id != 'new':
                get_object_or_404(PaymentMethod, id=card_id, user=request.user)
            else:
                card_number = request.POST.get('card_number', '').replace(' ', '')
                card_holder = request.POST.get('card_holder')
                expiry = request.POST.get('expiry')
                if not card_number or not card_holder or not expiry:
                    raise ValueError("Все поля карты должны быть заполнены")
                if save_card:
                    PaymentMethod.objects.create(
                        user=request.user, card_number=card_number,
                        card_holder=card_holder, expiry_date=expiry,
                    )

            # Создаём билеты
            for seat_data in seats_list:
                row, seat = seat_data.split('-')
                ConcertTicket.objects.create(
                    concert=concert, user=request.user,
                    row_number=row, seat_number=seat,
                )

        messages.success(request, f"Оплата прошла успешно! Куплено билетов: {len(seats_list)}.")
        return redirect('profile')

    except Exception as e:
        messages.error(request, f"Ошибка: {e}")
        return redirect(f"/concert/{concert_id}/payment/?seats={seats_str}")


def download_ticket_pdf(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id, user=request.user)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Ticket_#{ticket.id}.pdf"'

    font_name = 'DejaVuSans.ttf'
    search_locations = [
        os.path.join(settings.BASE_DIR, 'static', 'fonts', font_name),
        os.path.join(settings.BASE_DIR, 'static', font_name),
        r"C:\Windows\Fonts\arial.ttf",
    ]
    font_path = next((loc for loc in search_locations if os.path.exists(loc)), None)
    if not font_path:
        return HttpResponse("Критическая ошибка: Шрифт не найден.", status=500)

    try:
        pdfmetrics.registerFont(TTFont('DejaVu', font_path))
    except Exception as e:
        return HttpResponse(f"Ошибка регистрации шрифта: {e}", status=500)

    w, h = 148 * mm, 105 * mm
    c = canvas.Canvas(response, pagesize=(w, h))

    c.setFillColorRGB(0.04, 0.04, 0.06)
    c.rect(0, 0, w, h, fill=1)
    c.setStrokeColorRGB(0.91, 0.1, 0.17)
    c.setLineWidth(2)
    c.roundRect(5 * mm, 5 * mm, w - 10 * mm, h - 10 * mm, 3 * mm, stroke=1, fill=0)

    c.setFont('DejaVu', 10)
    c.setFillColorRGB(0.91, 0.1, 0.17)
    c.drawString(12 * mm, h - 15 * mm, "ЭЛЕКТРОННЫЙ БИЛЕТ")
    c.setFont('DejaVu', 18)
    c.setFillColorRGB(1, 1, 1)
    c.drawString(12 * mm, h - 28 * mm, str(ticket.session.movie.title))

    c.setStrokeColorRGB(0.3, 0.3, 0.3)
    c.setDash(2, 2)
    c.line(12 * mm, h - 35 * mm, w - 12 * mm, h - 35 * mm)
    c.setDash(1, 0)

    formatted_date = ticket.session.start_time.strftime('%d.%m.%Y %H:%M')
    c.setFont('DejaVu', 8); c.setFillColorRGB(0.91, 0.1, 0.17)
    c.drawString(12 * mm, h - 45 * mm, "ДАТА И ВРЕМЯ")
    c.setFont('DejaVu', 11); c.setFillColorRGB(1, 1, 1)
    c.drawString(12 * mm, h - 52 * mm, formatted_date)

    c.setFont('DejaVu', 8); c.setFillColorRGB(0.91, 0.1, 0.17)
    c.drawString(12 * mm, h - 65 * mm, "МЕСТО")
    c.setFont('DejaVu', 11); c.setFillColorRGB(1, 1, 1)
    c.drawString(12 * mm, h - 72 * mm, f"Ряд {ticket.row_number}, Место {ticket.seat_number}")

    rx = w / 2 + 5 * mm
    c.setFont('DejaVu', 8); c.setFillColorRGB(0.91, 0.1, 0.17)
    c.drawString(rx, h - 45 * mm, "ЗАЛ")
    c.setFont('DejaVu', 11); c.setFillColorRGB(1, 1, 1)
    c.drawString(rx, h - 52 * mm, str(ticket.session.hall.name))

    c.setFont('DejaVu', 8); c.setFillColorRGB(0.91, 0.1, 0.17)
    c.drawString(rx, h - 65 * mm, "ID БИЛЕТА")
    c.setFont('DejaVu', 11); c.setFillColorRGB(1, 1, 1)
    c.drawString(rx, h - 72 * mm, f"#{ticket.id}")

    c.setFont('DejaVu', 7); c.setFillColorRGB(0.4, 0.4, 0.4)
    c.drawCentredString(w / 2, 10 * mm, "Приятного просмотра! КиноМир 2026")

    c.showPage()
    c.save()
    return response



def download_concert_ticket_pdf(request, ticket_id):
    ticket = get_object_or_404(ConcertTicket, id=ticket_id, user=request.user)
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="ConcertTicket_#{ticket.id}.pdf"'

    font_name = 'DejaVuSans.ttf'
    search_locations = [
        os.path.join(settings.BASE_DIR, 'static', 'fonts', font_name),
        os.path.join(settings.BASE_DIR, 'static', font_name),
        r"C:\Windows\Fonts\arial.ttf",
    ]
    font_path = next((loc for loc in search_locations if os.path.exists(loc)), None)
    if not font_path:
        return HttpResponse("Критическая ошибка: Шрифт не найден.", status=500)

    try:
        pdfmetrics.registerFont(TTFont('DejaVu', font_path))
    except Exception as e:
        return HttpResponse(f"Ошибка регистрации шрифта: {e}", status=500)

    w, h = 148 * mm, 105 * mm
    c = canvas.Canvas(response, pagesize=(w, h))

    # Фон
    c.setFillColorRGB(0.04, 0.04, 0.06)
    c.rect(0, 0, w, h, fill=1)

    # Рамка — фиолетовая для концерта
    c.setStrokeColorRGB(0.54, 0.17, 0.89)
    c.setLineWidth(2)
    c.roundRect(5 * mm, 5 * mm, w - 10 * mm, h - 10 * mm, 3 * mm, stroke=1, fill=0)

    # Заголовок
    c.setFont('DejaVu', 10)
    c.setFillColorRGB(0.54, 0.17, 0.89)
    c.drawString(12 * mm, h - 15 * mm, "КОНЦЕРТНЫЙ БИЛЕТ")

    # Исполнитель
    c.setFont('DejaVu', 18)
    c.setFillColorRGB(1, 1, 1)
    c.drawString(12 * mm, h - 28 * mm, str(ticket.concert.artist))

    # Название концерта
    c.setFont('DejaVu', 10)
    c.setFillColorRGB(0.7, 0.7, 0.7)
    c.drawString(12 * mm, h - 36 * mm, str(ticket.concert.title))

    # Разделитель
    c.setStrokeColorRGB(0.3, 0.3, 0.3)
    c.setDash(2, 2)
    c.line(12 * mm, h - 42 * mm, w - 12 * mm, h - 42 * mm)
    c.setDash(1, 0)

    # Дата и время
    formatted_date = ticket.concert.date.strftime('%d.%m.%Y %H:%M')
    c.setFont('DejaVu', 8)
    c.setFillColorRGB(0.54, 0.17, 0.89)
    c.drawString(12 * mm, h - 52 * mm, "ДАТА И ВРЕМЯ")
    c.setFont('DejaVu', 11)
    c.setFillColorRGB(1, 1, 1)
    c.drawString(12 * mm, h - 59 * mm, formatted_date)

    # Место
    c.setFont('DejaVu', 8)
    c.setFillColorRGB(0.54, 0.17, 0.89)
    c.drawString(12 * mm, h - 70 * mm, "МЕСТО")
    c.setFont('DejaVu', 11)
    c.setFillColorRGB(1, 1, 1)
    c.drawString(12 * mm, h - 77 * mm, f"Ряд {ticket.row_number}, Место {ticket.seat_number}")

    # Правая колонка
    rx = w / 2 + 5 * mm

    # Зал
    c.setFont('DejaVu', 8)
    c.setFillColorRGB(0.54, 0.17, 0.89)
    c.drawString(rx, h - 52 * mm, "ЗАЛ")
    c.setFont('DejaVu', 11)
    c.setFillColorRGB(1, 1, 1)
    hall_name = str(ticket.concert.hall.name) if ticket.concert.hall else "—"
    c.drawString(rx, h - 59 * mm, hall_name)

    # ID билета
    c.setFont('DejaVu', 8)
    c.setFillColorRGB(0.54, 0.17, 0.89)
    c.drawString(rx, h - 70 * mm, "ID БИЛЕТА")
    c.setFont('DejaVu', 11)
    c.setFillColorRGB(1, 1, 1)
    c.drawString(rx, h - 77 * mm, f"#{ticket.id}")

    # Подпись внизу
    c.setFont('DejaVu', 7)
    c.setFillColorRGB(0.4, 0.4, 0.4)
    c.drawCentredString(w / 2, 10 * mm, "Приятного концерта! AFISHA 2026")

    c.showPage()
    c.save()
    return response