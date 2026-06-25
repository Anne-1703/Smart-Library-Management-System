from django.core.management.base import BaseCommand
from django.db import transaction

from app.models import Book, Category, User


DEMO_CATEGORIES = ["Fiction", "Science", "Technology", "History", "Biography", "Mystery"]

DEMO_BOOKS = [
    ("Clean Code", "Robert C. Martin", "Technology", "9780132350884", "A handbook of agile software craftsmanship."),
    ("A Brief History of Time", "Stephen Hawking", "Science", "9780553380163", "An exploration of cosmology for the general reader."),
    ("The Hobbit", "J.R.R. Tolkien", "Fiction", "9780547928227", "Bilbo Baggins' unexpected adventure."),
    ("Sapiens", "Yuval Noah Harari", "History", "9780062316097", "A brief history of humankind."),
    ("Steve Jobs", "Walter Isaacson", "Biography", "9781451648539", "The exclusive biography of Steve Jobs."),
    ("The Da Vinci Code", "Dan Brown", "Mystery", "9780307474278", "A mystery thriller novel."),
    ("Atomic Habits", "James Clear", "Science", "9780735211292", "An easy and proven way to build good habits."),
    ("1984", "George Orwell", "Fiction", "9780451524935", "A dystopian social science fiction novel."),
]


class Command(BaseCommand):
    help = "Seeds the database with demo categories, books, and sample admin/librarian/student accounts."

    @transaction.atomic
    def handle(self, *args, **options):
        for name in DEMO_CATEGORIES:
            Category.objects.get_or_create(name=name)
        self.stdout.write(self.style.SUCCESS(f"Ensured {len(DEMO_CATEGORIES)} categories exist."))

        for title, author, cat_name, isbn, desc in DEMO_BOOKS:
            category = Category.objects.get(name=cat_name)
            Book.objects.get_or_create(
                isbn=isbn,
                defaults=dict(title=title, author=author, category=category, description=desc, quantity=5, available_quantity=5),
            )
        self.stdout.write(self.style.SUCCESS(f"Ensured {len(DEMO_BOOKS)} demo books exist (with auto-generated QR codes)."))

        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(username="admin", email="admin@smartlibrary.local", password="Admin@123", role=User.Role.ADMIN)
            self.stdout.write(self.style.SUCCESS("Created admin account -> username: admin / password: Admin@123"))

        if not User.objects.filter(username="librarian1").exists():
            User.objects.create_user(username="librarian1", email="librarian@smartlibrary.local", password="Librarian@123", role=User.Role.LIBRARIAN)
            self.stdout.write(self.style.SUCCESS("Created librarian account -> username: librarian1 / password: Librarian@123"))

        if not User.objects.filter(username="student1").exists():
            User.objects.create_user(username="student1", email="student1@smartlibrary.local", password="Student@123", role=User.Role.STUDENT, first_name="Aarav")
            self.stdout.write(self.style.SUCCESS("Created student account -> username: student1 / password: Student@123"))

        self.stdout.write(self.style.SUCCESS("Demo data seeding complete."))
