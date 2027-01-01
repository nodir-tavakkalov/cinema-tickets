import datetime

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .models import (
    CinemaHall, Concert, ConcertHall, ConcertTicket, Movie, PaymentMethod, Review, Session, Ticket,
)

CARD = {'card_number': '4242 4242 4242 4242', 'card_holder': 'TEST', 'expiry': '12/30', 'save_card': 'on'}


class BookingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('student')
        self.client.force_login(self.user)
        start = timezone.now() + datetime.timedelta(days=1)
        self.movie = Movie.objects.create(
            title='Фильм', description='-', release_year=2026, duration='2 ч', poster='movies/x.png')
        self.session = Session.objects.create(
            movie=self.movie, hall=CinemaHall.objects.create(name='Зал', rows=5, seats_per_row=10),
            start_time=start, price=50000)
        self.concert = Concert.objects.create(
            title='Концерт', artist='Артист', date=start, price=100,
            hall=ConcertHall.objects.create(name='Зал', rows_count=5, seats_per_row=10))
        self.checkout_url = f'/checkout/{self.session.id}/?seats='
        self.concert_url = f'/concert/{self.concert.id}/payment/'

    def count_tickets(self):
        return Ticket.objects.count() + ConcertTicket.objects.count()

    def test_purchase_creates_tickets(self):
        self.client.post(self.checkout_url + '1-1,1-2', CARD)
        self.client.post(self.concert_url, {**CARD, 'seats': '2-3'})
        self.assertEqual(Ticket.objects.count(), 2)
        self.assertEqual(ConcertTicket.objects.count(), 1)

    def test_seat_page_cannot_issue_ticket_without_payment(self):
        self.client.post(f'/session/{self.session.id}/', {'selected_seats': '1-1'})
        self.assertEqual(self.count_tickets(), 0)

    def test_checkout_without_card_is_rejected(self):
        self.client.post(self.checkout_url + '1-1', {})
        self.client.post(self.concert_url, {'seats': '1-1'})
        self.assertEqual(self.count_tickets(), 0)

    def test_seats_outside_the_hall_are_rejected(self):
        for seats in ('999-999', '0-1', '6-1', '1-11', '-1-1', 'abc', '1-1,9-9', ','):
            with self.subTest(seats=seats):
                self.client.post(self.checkout_url + seats, CARD)
                self.client.post(self.concert_url, {**CARD, 'seats': seats})
                self.assertEqual(self.count_tickets(), 0)

    def test_taken_seat_cancels_the_whole_order(self):
        Ticket.objects.create(session=self.session, user=self.user, row_number=1, seat_number=2)
        ConcertTicket.objects.create(concert=self.concert, user=self.user, row_number=1, seat_number=2)
        self.client.post(self.checkout_url + '1-1,1-2', CARD)
        self.client.post(self.concert_url, {**CARD, 'seats': '1-1,1-2'})
        self.assertEqual(self.count_tickets(), 2)
        self.assertEqual(PaymentMethod.objects.count(), 0)

    def test_database_forbids_duplicate_seat(self):
        Ticket.objects.create(session=self.session, user=self.user, row_number=1, seat_number=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Ticket.objects.create(session=self.session, user=self.user, row_number=1, seat_number=1)

    def test_only_last_four_card_digits_are_kept(self):
        self.client.post(self.checkout_url + '1-1', CARD)
        self.assertEqual(PaymentMethod.objects.get().card_last4, '4242')
        page = self.client.get(self.checkout_url + '1-2')
        self.assertContains(page, '**** **** **** 4242')
        self.assertNotContains(page, '4242424242424242')

    def test_pdf_is_available_only_to_the_owner(self):
        ticket = Ticket.objects.create(session=self.session, user=self.user, row_number=1, seat_number=1)
        url = f'/download-ticket/{ticket.id}/'
        self.client.force_login(User.objects.create_user('other'))
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_catalog_shows_average_rating(self):
        Review.objects.create(movie=self.movie, user=self.user, rating=8, text='-')
        Review.objects.create(movie=self.movie, user=User.objects.create_user('other'), rating=9, text='-')
        self.assertEqual(self.client.get('/catalog/').context['movies'][0].rating_avg, 8.5)

    def test_pages_open(self):
        for url in ('/', '/catalog/', '/concerts/', '/about/', '/profile/', f'/movie/{self.movie.id}/',
                    f'/session/{self.session.id}/', self.checkout_url + '1-1',
                    f'/concert/{self.concert.id}/seats/', self.concert_url + '?seats=1-1'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get('/movie/9999/').status_code, 404)
