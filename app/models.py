import datetime
import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Avg
from django.urls import reverse
from django.utils import timezone


# =====================================================================
# USERS  (Admins / Librarians / Students all share one auth table via
# a `role` flag -- this is the standard, supported way to do
# role-based access in Django while still using a single AUTH_USER_MODEL)
# =====================================================================
class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        LIBRARIAN = "LIBRARIAN", "Librarian"
        STUDENT = "STUDENT", "Student"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    phone_number = models.CharField(max_length=15, blank=True)
    profile_photo = models.ImageField(upload_to="profile_photos/", blank=True, null=True)
    reading_streak = models.PositiveIntegerField(default=0)
    last_activity_date = models.DateField(blank=True, null=True)

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_librarian(self):
        return self.role == self.Role.LIBRARIAN

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    @property
    def profile_photo_url(self):
        if self.profile_photo:
            return self.profile_photo.url
        return "/static/images/profile_photos/default.png"

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"


# =====================================================================
# CATEGORIES
# =====================================================================
class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


# =====================================================================
# BOOKS
# =====================================================================
class Book(models.Model):
    title = models.CharField(max_length=255)
    author = models.CharField(max_length=255)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="books")
    isbn = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    quantity = models.PositiveIntegerField(default=1)
    available_quantity = models.PositiveIntegerField(default=1)
    cover_image = models.ImageField(upload_to="book_covers/", blank=True, null=True)
    ebook_file = models.FileField(upload_to="ebooks/", blank=True, null=True)
    qr_code = models.ImageField(upload_to="qr_codes/", blank=True, null=True)
    barcode_image = models.ImageField(upload_to="barcodes/", blank=True, null=True)
    added_on = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-added_on"]

    def __str__(self):
        return f"{self.title} by {self.author}"

    def get_absolute_url(self):
        return reverse("book_detail", args=[self.id])

    @property
    def is_available(self):
        return self.available_quantity > 0

    @property
    def is_low_stock(self):
        return 0 < self.available_quantity <= 2

    @property
    def average_rating(self):
        return self.reviews.aggregate(avg=Avg("rating"))["avg"] or 0

    @property
    def review_count(self):
        return self.reviews.count()

    @property
    def is_ebook(self):
        return bool(self.ebook_file)

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        super().save(*args, **kwargs)
        # Generate QR + barcode after the first save so we have a PK.
        if not self.qr_code or not self.barcode_image:
            from app.utils import generate_book_qr_code, generate_book_barcode
            updated = False
            if not self.qr_code:
                qr_file = generate_book_qr_code(self)
                if qr_file:
                    self.qr_code.save(qr_file.name, qr_file, save=False)
                    updated = True
            if not self.barcode_image:
                bc_file = generate_book_barcode(self)
                if bc_file:
                    self.barcode_image.save(bc_file.name, bc_file, save=False)
                    updated = True
            if updated:
                super().save(update_fields=["qr_code", "barcode_image"])


# =====================================================================
# BORROWED BOOKS
# =====================================================================
class BorrowedBook(models.Model):
    class Status(models.TextChoices):
        BORROWED = "BORROWED", "Borrowed"
        RETURNED = "RETURNED", "Returned"
        OVERDUE = "OVERDUE", "Overdue"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="borrowed_books")
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="borrow_records")
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="issued_books"
    )
    borrow_date = models.DateField(auto_now_add=True)
    due_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.BORROWED)
    fine_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    class Meta:
        ordering = ["-borrow_date"]

    def __str__(self):
        return f"{self.book.title} -> {self.student.username}"

    def save(self, *args, **kwargs):
        if not self.due_date:
            self.due_date = timezone.now().date() + datetime.timedelta(days=settings.LOAN_PERIOD_DAYS)
        super().save(*args, **kwargs)

    @property
    def days_overdue(self):
        end = self.return_date or timezone.now().date()
        delta = (end - self.due_date).days
        return max(delta, 0)

    @property
    def is_overdue(self):
        return self.status == self.Status.BORROWED and timezone.now().date() > self.due_date

    def calculate_fine(self):
        days = self.days_overdue
        return round(days * settings.FINE_PER_DAY, 2) if days else 0


# =====================================================================
# WISHLIST
# =====================================================================
class Wishlist(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist_items")
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="wishlisted_by")
    added_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "book")
        ordering = ["-added_on"]


# =====================================================================
# REVIEWS / RATINGS
# =====================================================================
class Review(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(default=5)
    comment = models.TextField(blank=True)
    created_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "book")
        ordering = ["-created_on"]

    def __str__(self):
        return f"{self.student.username} rated {self.book.title} ({self.rating}/5)"


# =====================================================================
# NOTIFICATIONS
# =====================================================================
class Notification(models.Model):
    class NotifType(models.TextChoices):
        DUE_REMINDER = "DUE_REMINDER", "Due Date Reminder"
        RETURN_CONFIRM = "RETURN_CONFIRM", "Return Confirmation"
        FINE = "FINE", "Fine Notice"
        RESERVATION = "RESERVATION", "Study Room Reservation"
        GENERAL = "GENERAL", "General"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=255)
    notif_type = models.CharField(max_length=20, choices=NotifType.choices, default=NotifType.GENERAL)
    is_read = models.BooleanField(default=False)
    created_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_on"]


# =====================================================================
# FINES & PAYMENTS
# =====================================================================
class Fine(models.Model):
    borrowed_book = models.OneToOneField(BorrowedBook, on_delete=models.CASCADE, related_name="fine")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="fines")
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    is_paid = models.BooleanField(default=False)
    created_on = models.DateTimeField(auto_now_add=True)
    paid_on = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_on"]

    def __str__(self):
        return f"Fine of {self.amount} for {self.student.username}"


class Payment(models.Model):
    fine = models.ForeignKey(Fine, on_delete=models.CASCADE, related_name="payments")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    transaction_id = models.CharField(max_length=40, unique=True, default=uuid.uuid4)
    payment_date = models.DateTimeField(auto_now_add=True)
    receipt_file = models.FileField(upload_to="receipts/", blank=True, null=True)

    class Meta:
        ordering = ["-payment_date"]


# =====================================================================
# STUDY ROOM RESERVATIONS
# =====================================================================
class StudyRoomReservation(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"
        COMPLETED = "COMPLETED", "Completed"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reservations")
    seat_number = models.CharField(max_length=20)
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.CONFIRMED)
    created_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-start_time"]
        unique_together = ("seat_number", "date", "start_time")

    def __str__(self):
        return f"Seat {self.seat_number} on {self.date} ({self.start_time}-{self.end_time})"


# =====================================================================
# READING ANALYTICS (monthly cache, updated when a book is returned)
# =====================================================================
class ReadingAnalytics(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="analytics")
    month = models.DateField(help_text="First day of the month this row represents")
    books_read = models.PositiveIntegerField(default=0)
    favorite_genre = models.CharField(max_length=100, blank=True)

    class Meta:
        unique_together = ("student", "month")
        ordering = ["month"]
        verbose_name_plural = "Reading Analytics"
