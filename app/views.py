from django.shortcuts import render
from .forms import LoginForm, RegistrationForm
from .models import Book, Review, UserProfile, Movie
from django.contrib.auth.models import User
from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Avg, Count, Q
from django.db import models
from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from .recommendations import BookRecommender

recommender = BookRecommender()

def home(request):
    # Статистика для всех
    books_count = Book.objects.count()
    total_reviews_count = Review.objects.count()
    users_count = User.objects.count()

    # Топ-5 популярных книг (по количеству добавлений в профили)
    top_books = Book.objects.annotate(
        added_count=Count('read_by', distinct=True),  # Считаем количество пользователей, добавивших книгу
        avg_rating=Avg('reviews__rating')
    ).filter(
        added_count__gt=0  # Только книги, которые кто-то добавил
    ).order_by('-added_count', '-avg_rating')[:5]

    # Если нет книг с добавлениями, показываем книги по количеству оценок
    if not top_books:
        top_books = Book.objects.annotate(
            added_count=Count('reviews'),
            avg_rating=Avg('reviews__rating')
        ).filter(
            reviews__isnull=False
        ).order_by('-added_count', '-avg_rating')[:5]

    # Рекомендуемые книги
    recommended_books = Book.objects.annotate(
        avg_rating=Avg('reviews__rating'),
        reviews_count=Count('reviews')
    ).filter(reviews_count__gt=0).order_by('-avg_rating')[:8]

    # Последние рецензии
    recent_reviews = Review.objects.select_related('user', 'book').order_by('-id')[:5]

    # Персональная статистика и рекомендации
    user_books_count = 0
    user_reviews_count = 0
    personal_recommendations = None

    if request.user.is_authenticated:
        user_books_count = request.user.profile.read_books.count()
        user_reviews_count = Review.objects.filter(user=request.user).count()
        personal_recommendations = recommender.get_personal_recommendations(request.user, limit=8)

    if not personal_recommendations:
        personal_recommendations = recommender.get_popular_books(8)

    context = {
        'books_count': books_count,
        'total_reviews_count': total_reviews_count,
        'users_count': users_count,
        'recommended_books': recommended_books,
        'recent_reviews': recent_reviews,
        'personal_recommendations': personal_recommendations,
        'user_books_count': user_books_count,
        'user_reviews_count': user_reviews_count,
        'top_books': top_books,  # Добавляем топ книг в контекст
    }

    return render(request, 'home.html', context)


def register_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Добро пожаловать, {user.username}!')
            return redirect('home')
        else:
            for error in form.errors.values():
                messages.error(request, error)
    else:
        form = RegistrationForm()

    return render(request, 'register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'С возвращением, {username}!')
                return redirect('home')
        else:
            messages.error(request, 'Неверное имя пользователя или пароль.')
    else:
        form = LoginForm()

    return render(request, 'login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'Вы вышли из системы.')
    return redirect('home')


@login_required
def profile_view(request):
    user_reviews = Review.objects.filter(user=request.user).select_related('book')
    user_profile = UserProfile.objects.get_or_create(user=request.user)[0]

    # Статистика пользователя
    total_reviews = user_reviews.count()
    avg_rating = user_reviews.aggregate(Avg('rating'))['rating__avg']
    favorite_books = user_profile.favorite_books.all()

    context = {
        'user_reviews': user_reviews,
        'total_reviews': total_reviews,
        'avg_rating': avg_rating,
        'favorite_books': favorite_books,
        'user_profile': user_profile,
    }

    return render(request, 'profile.html', context)


@login_required
def edit_profile(request):
    profile = request.user.profile

    if request.method == 'POST':
        # Обновляем данные пользователя
        request.user.first_name = request.POST.get('first_name', '')
        request.user.last_name = request.POST.get('last_name', '')
        request.user.save()

        # Обновляем профиль
        profile.age = request.POST.get('age') or None
        profile.profile_description = request.POST.get('profile_description', '')
        profile.save()

        messages.success(request, 'Профиль успешно обновлен!')
        return redirect('profile')

    return render(request, 'edit_profile.html', {'profile': profile})


@login_required
def add_review(request):
    if request.method == 'POST':
        book_id = request.POST.get('book_id')
        rating = request.POST.get('rating')
        text = request.POST.get('text', '')

        book = get_object_or_404(Book, id=book_id)

        review, created = Review.objects.update_or_create(
            user=request.user,
            book=book,
            defaults={'rating': rating, 'text': text}
        )

        # Добавляем книгу в прочитанные, если её там нет
        profile = request.user.profile
        if not profile.read_books.filter(id=book.id).exists():
            profile.read_books.add(book)

        if created:
            messages.success(request, f'Спасибо за оценку книги "{book.title}"!')
        else:
            messages.success(request, f'Вы обновили оценку книги "{book.title}"!')

    return redirect(request.META.get('HTTP_REFERER', 'home'))


def book_detail(request, pk):
    book = get_object_or_404(Book.objects.annotate(
        avg_rating=Avg('reviews__rating'),
        reviews_count=Count('reviews')
    ), pk=pk)

    # Получаем все рецензии на книгу
    reviews = Review.objects.filter(book=book).select_related('user')

    # Статистика оценок
    rating_stats = {}
    for i in range(1, 6):
        rating_stats[i] = reviews.filter(rating=i).count()

    # Проверяем, оценил ли текущий пользователь эту книгу
    user_review = None
    user_has_read = False
    user_favorited = False

    if request.user.is_authenticated:
        user_review = reviews.filter(user=request.user).first()
        profile = request.user.profile
        user_has_read = profile.read_books.filter(id=book.id).exists()
        user_favorited = profile.favorite_books.filter(id=book.id).exists()

    # Используем эмбеддинги для поиска похожих книг
    similar_books = recommender.get_similar_books(book, limit=4)

    # Другие книги этого автора
    other_books_by_author = Book.objects.filter(author=book.author).exclude(id=book.id).count()

    context = {
        'book': book,
        'reviews': reviews,
        'avg_rating': book.avg_rating or 0,
        'reviews_count': book.reviews_count or 0,
        'rating_stats': rating_stats,
        'user_review': user_review,
        'user_has_read': user_has_read,
        'user_favorited': user_favorited,
        'similar_books': similar_books,
        'other_books_by_author': other_books_by_author,
    }

    return render(request, 'book_detail.html', context)

@login_required
def add_to_favorites(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    profile = request.user.profile
    profile.favorite_books.add(book)
    messages.success(request, f'Книга "{book.title}" добавлена в избранное!')
    return redirect(request.META.get('HTTP_REFERER', 'home'))

@login_required
def remove_from_favorites(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    profile = request.user.profile
    profile.favorite_books.remove(book)
    messages.info(request, f'Книга "{book.title}" удалена из избранного.')
    return redirect(request.META.get('HTTP_REFERER', 'home'))

@login_required
def mark_as_read(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    profile = request.user.profile
    profile.read_books.add(book)
    messages.success(request, f'Книга "{book.title}" отмечена как прочитанная!')
    return redirect(request.META.get('HTTP_REFERER', 'home'))


def book_list(request):
    books = Book.objects.annotate(
        avg_rating=Avg('reviews__rating'),
        reviews_count=Count('reviews')
    )

    # Поиск по названию и автору
    search_query = request.GET.get('search', '')
    if search_query:
        books = books.filter(
            models.Q(title__icontains=search_query) |
            models.Q(author__icontains=search_query)
        )

    # Фильтр по автору
    author_filter = request.GET.get('author', '')
    if author_filter:
        books = books.filter(author=author_filter)

    # Сортировка
    sort_by = request.GET.get('sort', '-avg_rating')  # По умолчанию по рейтингу
    if sort_by == 'title':
        books = books.order_by('title')
    elif sort_by == '-title':
        books = books.order_by('-title')
    elif sort_by == 'author':
        books = books.order_by('author')
    elif sort_by == '-author':
        books = books.order_by('-author')
    elif sort_by == '-avg_rating':
        books = books.order_by('-avg_rating')
    elif sort_by == 'avg_rating':
        books = books.order_by('avg_rating')
    elif sort_by == '-reviews_count':
        books = books.order_by('-reviews_count')
    else:
        books = books.order_by('-avg_rating')

    # Пагинация (по 12 книг на страницу)
    paginator = Paginator(books, 12)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    # Список всех авторов для фильтра
    authors = Book.objects.values_list('author', flat=True).distinct().order_by('author')

    context = {
        'page_obj': page_obj,
        'search_query': search_query,
        'author_filter': author_filter,
        'authors': authors,
        'sort_by': sort_by,
        'total_books': books.count(),
    }

    return render(request, 'book_list.html', context)

@login_required
def delete_review(request, review_id):
    review = get_object_or_404(Review, id=review_id, user=request.user)
    book_title = review.book.title
    review.delete()
    messages.success(request, f'Рецензия на книгу "{book_title}" удалена.')
    return redirect(request.META.get('HTTP_REFERER', 'home'))


@login_required
def recommendations_view(request):
    personal_recs = recommender.get_personal_recommendations(request.user, limit=30)

    for book in personal_recs:
        book.avg_rating = book.reviews.aggregate(Avg('rating'))['rating__avg']

    popular_books = recommender.get_popular_books(10)

    user_liked_books = Review.objects.filter(
        user=request.user,
        rating__gte=4
    ).select_related('book')[:5]

    context = {
        'personal_recommendations': personal_recs,
        'popular_books': popular_books,
        'user_liked_books': user_liked_books,
    }

    return render(request, 'recommendations.html', context)


@login_required
def refresh_recommendations(request):
    #Обновить рекомендации (пересчитать эмбеддинги)
    recommender.create_embeddings_for_books()
    messages.success(request, 'Рекомендации обновлены!')
    return redirect('recommendations')


@login_required
def add_new_book(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        author = request.POST.get('author', '').strip()
        rating = request.POST.get('rating')
        review_text = request.POST.get('review_text', '')

        # Проверяем обязательные поля
        if not title or not author or not rating:
            messages.error(request, 'Пожалуйста, заполните все обязательные поля!')
            return redirect('home')

        try:
            rating = int(rating)
            if rating < 1 or rating > 5:
                messages.error(request, 'Оценка должна быть от 1 до 5!')
                return redirect('home')
        except ValueError:
            messages.error(request, 'Неверный формат оценки!')
            return redirect('home')

        # Проверяем, существует ли уже такая книга
        book, created = Book.objects.get_or_create(
            title=title,
            author=author,
            defaults={
                'description': 'Описание пока отсутствует, загляните позже!'
            }
        )

        if created:
            messages.success(request, f'Книга "{title}" добавлена в библиотеку!')
        else:
            messages.info(request, f'Книга "{title}" уже есть в библиотеке.')

        # Проверяем, не оставлял ли пользователь уже рецензию на эту книгу
        existing_review = Review.objects.filter(user=request.user, book=book).first()

        if existing_review:
            # Обновляем существующую рецензию
            existing_review.rating = rating
            existing_review.text = review_text
            existing_review.save()
            messages.success(request, f'Ваша оценка для книги "{title}" обновлена!')
        else:
            # Создаём новую рецензию
            Review.objects.create(
                user=request.user,
                book=book,
                rating=rating,
                text=review_text
            )
            messages.success(request, f'Спасибо за оценку книги "{title}"!')

        # Добавляем книгу в прочитанные, если пользователь её оценил
        profile = request.user.profile
        profile.read_books.add(book)

        return redirect('home')

    return redirect('home')


@login_required
def remove_from_read(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    profile = request.user.profile

    # Удаляем из прочитанных
    profile.read_books.remove(book)

    # Также удаляем из избранного, если она там есть
    if profile.favorite_books.filter(id=book.id).exists():
        profile.favorite_books.remove(book)
        messages.info(request, f'Книга "{book.title}" удалена из прочитанных и избранного.')
    else:
        messages.info(request, f'Книга "{book.title}" удалена из прочитанных.')

    return redirect(request.META.get('HTTP_REFERER', 'profile'))


def movie_list(request):
    """Список всех фильмов"""
    movies = Movie.objects.annotate(
        avg_rating=Avg('reviews__rating'),
        reviews_count=Count('reviews')
    )

    search_query = request.GET.get('search', '')
    if search_query:
        movies = movies.filter(
            models.Q(title__icontains=search_query) |
            models.Q(director__icontains=search_query)
        )

    sort_by = request.GET.get('sort', '-avg_rating')
    if sort_by == 'title':
        movies = movies.order_by('title')
    elif sort_by == '-title':
        movies = movies.order_by('-title')
    elif sort_by == 'director':
        movies = movies.order_by('director')
    elif sort_by == '-director':
        movies = movies.order_by('-director')
    elif sort_by == 'year':
        movies = movies.order_by('year')
    elif sort_by == '-year':
        movies = movies.order_by('-year')
    else:
        movies = movies.order_by('-avg_rating')

    paginator = Paginator(movies, 12)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'search_query': search_query,
        'sort_by': sort_by,
        'total_movies': movies.count(),
    }

    return render(request, 'movie_list.html', context)


def movie_detail(request, pk):
    movie = get_object_or_404(Movie.objects.annotate(
        avg_rating=Avg('reviews__rating'),
        reviews_count=Count('reviews')
    ), pk=pk)

    reviews = Review.objects.filter(movie=movie).select_related('user')

    rating_stats = {}
    for i in range(1, 6):
        rating_stats[i] = reviews.filter(rating=i).count()

    context = {
        'movie': movie,
        'reviews': reviews,
        'avg_rating': movie.avg_rating or 0,
        'reviews_count': movie.reviews_count or 0,
        'rating_stats': rating_stats,
    }

    return render(request, 'movie_detail.html', context)


@login_required
def recommendations_view(request):
    # Персональные рекомендации книг (на основе оценок пользователя)
    personal_recs = recommender.get_personal_recommendations(request.user, limit=20)

    # Добавляем средний рейтинг для каждой книги
    for book in personal_recs:
        book.avg_rating = book.reviews.aggregate(Avg('rating'))['rating__avg'] or 0

    # Если нет персональных рекомендаций, показываем популярные книги
    if not personal_recs:
        personal_recs = Book.objects.annotate(
            avg_rating=Avg('reviews__rating'),
            reviews_count=Count('reviews')
        ).filter(reviews_count__gt=0).order_by('-avg_rating', '-reviews_count')[:20]

    # Популярные фильмы (без изменений)
    popular_movies = Movie.objects.annotate(
        avg_rating=Avg('reviews__rating'),
        reviews_count=Count('reviews')
    ).filter(reviews_count__gt=0).order_by('-avg_rating', '-reviews_count')[:20]

    # Если нет фильмов с оценками, показываем все фильмы
    if not popular_movies:
        popular_movies = Movie.objects.all()[:20]

    # Любимые книги пользователя (для отображения в алерте)
    user_liked_books = Review.objects.filter(
        user=request.user,
        rating__gte=4
    ).select_related('book')[:5]

    context = {
        'personal_recommendations': personal_recs,
        'popular_movies': popular_movies,
        'user_liked_books': user_liked_books,
    }

    return render(request, 'recommendations.html', context)