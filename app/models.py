from django.db import models
from django.contrib.auth.models import User


class Book(models.Model):
    author = models.CharField(max_length=100)
    title = models.CharField(max_length=200)
    description = models.TextField()

    def __str__(self):
        return f"{self.title} - {self.author}"


class Movie(models.Model):
    director = models.CharField(max_length=100, verbose_name="Режиссёр")
    title = models.CharField(max_length=200, verbose_name="Название")
    description = models.TextField(verbose_name="Описание")
    year = models.IntegerField(null=True, blank=True, verbose_name="Год выпуска")
    genre = models.CharField(max_length=100, blank=True, verbose_name="Жанр")

    def __str__(self):
        return f"{self.title} - {self.director}"


class Review(models.Model):
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='reviews',
        null=True,
        blank=True
    )
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name='reviews',  # Это важно для movie
        null=True,
        blank=True
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    rating = models.IntegerField(null=False, blank=False)
    text = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['book', 'user', 'movie']

    def __str__(self):
        if self.book:
            return f"{self.user.username} - {self.book.title} - {self.rating}★"
        else:
            return f"{self.user.username} - {self.movie.title} - {self.rating}★"


class UserProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    age = models.IntegerField(null=True, blank=True)
    profile_description = models.CharField(max_length=100, blank=True)
    favorite_books = models.ManyToManyField(Book, blank=True, related_name='favorited_by')
    read_books = models.ManyToManyField(Book, blank=True, related_name='read_by')

    def __str__(self):
        return f"Профиль {self.user.username}"
