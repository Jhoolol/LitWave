from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('books/', views.book_list, name='book_list'),
    path('add-review/', views.add_review, name = 'add_review'),
    path('book/<int:pk>', views.book_detail, name = 'book_detail'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('favorites/add/<int:book_id>/', views.add_to_favorites, name='add_to_favorites'),
    path('favorites/remove/<int:book_id>/', views.remove_from_favorites, name='remove_from_favorites'),
    path('mark-read/<int:book_id>/', views.mark_as_read, name='mark_as_read'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('delete-review/<int:review_id>/', views.delete_review, name='delete_review'),
    path('recommendations/', views.recommendations_view, name='recommendations'),
    path('refresh-recommendations/', views.refresh_recommendations, name='refresh_recommendations'),
    path('add-new-book/', views.add_new_book, name = 'add_new_book'),
    path('remove-from-read/<int:book_id>/', views.remove_from_read, name='remove_from_read'),
    path('movies/', views.movie_list, name='movie_list'),
    path('movie/<int:pk>/', views.movie_detail, name='movie_detail'),
]