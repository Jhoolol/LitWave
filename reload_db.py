import os
import sys
import json
import django

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'myproject.settings')
django.setup()

from app.models import Book, Review


def load_books():
    print("=" * 60)
    print("ЗАГРУЗКА БИБЛИОТЕКИ КНИГ")
    print("=" * 60)

    # Читаем JSON файл
    try:
        with open('books.json', 'r', encoding='utf-8') as file:
            books_data = json.load(file)
    except FileNotFoundError:
        print("Файл books_complete.json не найден!")
        print("Убедитесь, что файл находится в той же папке, что и скрипт.")
        return

    print(f"\nНайдено книг в файле: {len(books_data)}")

    # Очищаем старые данные
    confirm = input("Очистить базу данных перед загрузкой? (да/нет): ")
    if confirm.lower() == 'да':
        Review.objects.all().delete()
        Book.objects.all().delete()
        print("База данных очищена")

    # Загружаем новые книги
    loaded = 0
    errors = 0

    print("\n📖 Начинаю загрузку...\n")

    for book in books_data:
        try:
            Book.objects.create(
                title=book['title'],
                author=book['author'],
                description=book['description']
            )
            loaded += 1
            print(f"   ✓ {book['title']} — {book['author']}")
        except Exception as e:
            errors += 1
            print(f"   ✗ Ошибка: {book['title']} — {e}")

    print("\n" + "=" * 60)
    print("РЕЗУЛЬТАТЫ:")
    print(f"Успешно загружено: {loaded} книг")
    print(f"Ошибок: {errors}")
    print(f"Всего книг в базе: {Book.objects.count()}")
    print("=" * 60)

    # Показываем примеры
    print("\nПРИМЕРЫ ЗАГРУЖЕННЫХ КНИГ:")
    for book in Book.objects.all()[:10]:
        print(f"\n📖 {book.title}")
        print(f"   ✍️ {book.author}")
        print(f"   📄 {book.description[:120]}...")


if __name__ == "__main__":
    load_books()