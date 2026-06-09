from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from django.core.cache import cache
from .models import Book, Review
from django.db.models import Avg, Count, Q


class BookRecommender:

    def __init__(self):
        # Используем модель, которая хорошо работает с русским языком
        self.model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        self.books_cache_key = 'books_embeddings'

    def get_book_text(self, book):
        # Комбинируем название, автора и описание
        text = f"{book.title} {book.author} {book.description}"
        return text.lower()

    def create_embeddings_for_books(self, books=None):
        if books is None:
            books = Book.objects.all()

        book_list = list(books)
        if not book_list:
            return {}

        texts = [self.get_book_text(book) for book in book_list]

        # Создаем эмбеддинги
        print(f"Создаю эмбеддинги для {len(texts)} книг...")
        embeddings = self.model.encode(texts, show_progress_bar=True)

        book_embeddings = {}
        for book, embedding in zip(book_list, embeddings):
            book_embeddings[book.id] = embedding

        cache.set(self.books_cache_key, book_embeddings, timeout=3600)

        return book_embeddings

    def get_book_embeddings(self):
        embeddings = cache.get(self.books_cache_key)
        if embeddings is None:
            embeddings = self.create_embeddings_for_books()
        return embeddings

    def get_similar_books(self, book, limit=5):
        # Получаем эмбеддинги всех книг
        all_embeddings = self.get_book_embeddings()

        if book.id not in all_embeddings:
            # Если эмбеддинга нет, создаем для этой книги
            book_embedding = self.model.encode([self.get_book_text(book)])[0]
        else:
            book_embedding = all_embeddings[book.id]

        # Вычисляем схожесть со всеми книгами
        similarities = []
        for book_id, embedding in all_embeddings.items():
            if book_id != book.id:
                similarity = cosine_similarity([book_embedding], [embedding])[0][0]
                similarities.append((book_id, similarity))

        # Сортируем по схожести
        similarities.sort(key=lambda x: x[1], reverse=True)

        # Получаем top-N книг
        similar_book_ids = [book_id for book_id, _ in similarities[:limit]]
        similar_books = Book.objects.filter(id__in=similar_book_ids)

        # Сохраняем порядок
        book_order = {book_id: i for i, book_id in enumerate(similar_book_ids)}
        similar_books = sorted(similar_books, key=lambda x: book_order.get(x.id, 999))

        return similar_books

    def get_personal_recommendations(self, user, limit=10):
        # Получаем книги, которые пользователь оценил высоко (4-5 звезд)
        liked_books = Review.objects.filter(
            user=user,
            rating__gte=4
        ).select_related('book')

        if not liked_books:
            # Если нет оценок, возвращаем популярные книги
            return self.get_popular_books(limit)

        # Получаем эмбеддинги всех книг
        all_embeddings = self.get_book_embeddings()

        # Создаем профиль пользователя (усредненный эмбеддинг понравившихся книг)
        user_profile = None
        liked_count = 0

        for review in liked_books:
            book_id = review.book.id
            if book_id in all_embeddings:
                if user_profile is None:
                    user_profile = all_embeddings[book_id].copy()
                else:
                    user_profile += all_embeddings[book_id]
                liked_count += 1

        if user_profile is not None and liked_count > 0:
            user_profile /= liked_count

            # Получаем ID книг, которые пользователь уже оценил
            rated_book_ids = set(Review.objects.filter(user=user).values_list('book_id', flat=True))

            # Вычисляем схожесть со всеми книгами
            similarities = []
            for book_id, embedding in all_embeddings.items():
                if book_id not in rated_book_ids:
                    similarity = cosine_similarity([user_profile], [embedding])[0][0]
                    similarities.append((book_id, similarity))

            # Сортируем по схожести
            similarities.sort(key=lambda x: x[1], reverse=True)

            # Получаем top-N книг
            recommended_ids = [book_id for book_id, _ in similarities[:limit]]
            recommendations = Book.objects.filter(id__in=recommended_ids)

            # Сохраняем порядок
            book_order = {book_id: i for i, book_id in enumerate(recommended_ids)}
            recommendations = sorted(recommendations, key=lambda x: book_order.get(x.id, 999))

            return recommendations

        return self.get_popular_books(limit)

    def get_popular_books(self, limit=10):
        popular_books = Book.objects.annotate(
            avg_rating=Avg('reviews__rating'),
            reviews_count=Count('reviews')
        ).filter(
            reviews_count__gt=0
        ).order_by('-avg_rating', '-reviews_count')[:limit]

        return list(popular_books)

    def update_embeddings_for_new_books(self):
        all_embeddings = self.get_book_embeddings()
        existing_ids = set(all_embeddings.keys())

        # Находим книги без эмбеддингов
        new_books = Book.objects.exclude(id__in=existing_ids)

        if new_books.exists():
            print(f"Найдено {new_books.count()} новых книг. Обновляем эмбеддинги...")
            new_embeddings = self.create_embeddings_for_books(new_books)
            all_embeddings.update(new_embeddings)
            cache.set(self.books_cache_key, all_embeddings, timeout=3600)

        return len(new_embeddings) if new_embeddings else 0