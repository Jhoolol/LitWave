import os
import sys
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'myproject.settings')
django.setup()

from app.models import Book
from django.db.models import Count, Min


def simple_remove_duplicates():

    duplicates = Book.objects.values('title', 'author').annotate(
        count=Count('id'),
        min_id=Min('id')
    ).filter(count__gt=1)

    for dup in duplicates:
        Book.objects.filter(
            title=dup['title'],
            author=dup['author']
        ).exclude(id=dup['min_id']).delete()

        print(f"{dup['title']} - оставлена (было {dup['count']})")

    print(f"Дубликаты удалены. Осталось книг: {Book.objects.count()}")


if __name__ == "__main__":
    simple_remove_duplicates()