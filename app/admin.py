# from django.contrib import admin
# from .models import Book, User, Review
#
# admin.site.register(Book)
# admin.site.register(Review)

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from .models import Book, Review, UserProfile


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author')
    search_fields = ('title', 'author')
    list_filter = ('author',)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
    'user', 'book', 'rating', 'created_at' if 'created_at' in [f.name for f in Review._meta.fields] else 'id')
    list_filter = ('rating',)
    search_fields = ('user__username', 'book__title')

    # Если у тебя есть поле created_at, добавь его в модель Review
    # created_at = models.DateTimeField(auto_now_add=True)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'age')
    search_fields = ('user__username',)

# Если хочешь кастомизировать отображение пользователей
# admin.site.unregister(User)
#
# @admin.register(User)
# class CustomUserAdmin(UserAdmin):
#     list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff')
#     list_filter = ('is_staff', 'is_superuser', 'is_active')
#     search_fields = ('username', 'email')
