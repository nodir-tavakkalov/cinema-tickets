from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from events import views 

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Главная
    path('', views.home_page, name='home'),
    
    # Фильмы и сеансы
    path('movie/<int:movie_id>/', views.movie_detail, name='movie_detail'),
    path('catalog/', views.movie_catalog, name='catalog'),
    path('session/<int:session_id>/', views.seat_selection, name='seat_selection'),
    path('checkout/<int:session_id>/', views.checkout, name='checkout'),
    
    # Профиль и пользователи
    path('profile/', views.user_profile, name='profile'),
    path('signup/', views.signup, name='signup'),
    path('login/', auth_views.LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),
    path('concerts/', views.concert_catalog, name='concert_catalog'),
    path('about/', views.about_page, name='about'),
    path('contacts/', views.contacts_page, name='contacts'),
    path('download-ticket/<int:ticket_id>/', views.download_ticket_pdf, name='download_ticket_pdf'),
    path('concert/<int:concert_id>/seats/', views.concert_seat_selection, name='concert_seat_selection'),
    path('concert/<int:concert_id>/payment/', views.concert_payment, name='concert_payment'),
    path('concert-ticket/<int:ticket_id>/pdf/', views.download_concert_ticket_pdf, name='download_concert_ticket_pdf'),
    
]

# Объединенный блок для медиа и статики (работает только при разработке)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)