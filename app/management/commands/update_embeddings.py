from django.core.management.base import BaseCommand
from app.recommendations import BookRecommender


class Command(BaseCommand):
    help = 'Обновляет эмбеддинги для всех книг'

    def handle(self, *args, **options):
        self.stdout.write('Начинаю обновление эмбеддингов...')
        recommender = BookRecommender()
        recommender.create_embeddings_for_books()
        self.stdout.write(self.style.SUCCESS('Эмбеддинги успешно обновлены!'))