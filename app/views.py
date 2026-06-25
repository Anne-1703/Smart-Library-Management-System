import datetime
import json

from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.conf import settings

from app.forms import (
    BookForm, CategoryForm, ContactForm, LibrarianCreateForm,
    ProfileUpdateForm, QuickIssueForm, ReviewForm, SmartAuthenticationForm,
    StudentRegisterForm, StudyRoomReservationForm,
)
from app.models import (
    Book, BorrowedBook, Category, Fine, Notification, Payment,
    ReadingAnalytics, Review, StudyRoomReservation, User, Wishlist,
)
from app.utils import (
    generate_borrow_receipt_pdf, generate_payment_receipt_pdf,
    get_recommended_books, notify_user, role_required, update_reading_streak,
)


# =====================================================================
# PUBLIC PAGES
# =====================================================================
def home(request):
    featured_books = Book.objects.filter(is_active=True).order_by("-added_on")[:8]
    categories = Category.objects.all()[:8]
    return render(request, "home/index.html", {"featured_books": featured_books, "categories": categories})


def about(request):
    return render(request, "home/about.html")


def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            messages.success(request, "Thanks for reaching out! Our team will get back to you soon.")
            return redirect("contact")
    else:
        form = ContactForm()
    return render(request, "home/contact.html", {"form": form})


def book_list(request):
    query = request.GET.get("q", "").strip()
    category_id = request.GET.get("category", "")
    books = Book.objects.filter(is_active=True)

    if query:
        books = books.filter(
            Q(title__icontains=query) | Q(author__icontains=query)
            | Q(isbn__icontains=query) | Q(category__name__icontains=query)
        )
    if category_id:
        books = books.filter(category_id=category_id)

    paginator = Paginator(books.order_by("title"), 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "student/search_books.html", {
        "page_obj": page_obj, "query": query, "categories": Category.objects.all(),
        "selected_category": category_id,
    })


def book_search_api(request):
    """Lightweight JSON endpoint used by the live-search box (search.js)."""
    query = request.GET.get("q", "").strip()
    results = []
    if query:
        books = Book.objects.filter(
            Q(title__icontains=query) | Q(author__icontains=query) | Q(isbn__icontains=query)
        ).filter(is_active=True)[:8]
        results = [
            {
                "id": b.id, "title": b.title, "author": b.author,
                "cover": b.cover_image.url if b.cover_image else "",
                "url": f"/books/{b.id}/",
            }
            for b in books
        ]
    return JsonResponse({"results": results})


def book_detail(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    reviews = book.reviews.select_related("student").all()
    in_wishlist = False
    user_review = None
    if request.user.is_authenticated and request.user.is_student:
        in_wishlist = Wishlist.objects.filter(student=request.user, book=book).exists()
        user_review = Review.objects.filter(student=request.user, book=book).first()
    return render(request, "student/book_detail.html", {
        "book": book, "reviews": reviews, "in_wishlist": in_wishlist, "user_review": user_review,
    })


# =====================================================================
# AUTHENTICATION
# =====================================================================
def register_view(request):
    if request.method == "POST":
        form = StudentRegisterForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save()
            messages.success(request, "Registration successful! Please log in.")
            login(request, user)
            return redirect("dashboard_redirect")
    else:
        form = StudentRegisterForm()
    return render(request, "auth/register.html", {"form": form})


def login_view(request):
    if request.method == "POST":
        form = SmartAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            update_reading_streak(user) if user.is_student else None
            return redirect("dashboard_redirect")
        messages.error(request, "Invalid username or password.")
    else:
        form = SmartAuthenticationForm()
    return render(request, "auth/login.html", {"form": form})


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("home")


def forgot_password(request):
    if request.method == "POST":
        email = request.POST.get("email", "")
        messages.success(request, "If an account exists with that email, password reset instructions have been sent.")
        return redirect("login")
    return render(request, "auth/forgot_password.html")


@login_required
def dashboard_redirect(request):
    if request.user.is_student:
        return redirect("student_dashboard")
    return redirect("admin_dashboard")


@login_required
def profile_view(request):
    if request.method == "POST":
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("profile")
    else:
        form = ProfileUpdateForm(instance=request.user)
    return render(request, "student/profile.html", {"form": form})


# =====================================================================
# STUDENT FEATURES
# =====================================================================
@role_required(User.Role.STUDENT)
def student_dashboard(request):
    user = request.user
    active_borrows = BorrowedBook.objects.filter(student=user, status=BorrowedBook.Status.BORROWED).select_related("book")
    overdue_count = sum(1 for b in active_borrows if b.is_overdue)
    history_count = BorrowedBook.objects.filter(student=user).count()
    wishlist_count = Wishlist.objects.filter(student=user).count()
    unpaid_fines = Fine.objects.filter(student=user, is_paid=False)
    recommended = get_recommended_books(user, limit=6)
    notifications = Notification.objects.filter(user=user).order_by("-created_on")[:5]

    return render(request, "student/dashboard.html", {
        "active_borrows": active_borrows,
        "overdue_count": overdue_count,
        "history_count": history_count,
        "wishlist_count": wishlist_count,
        "unpaid_fines": unpaid_fines,
        "recommended": recommended,
        "notifications": notifications,
        "reading_streak": user.reading_streak,
        "max_books": settings.MAX_BOOKS_PER_STUDENT,
    })


@role_required(User.Role.STUDENT)
def wishlist_view(request):
    items = Wishlist.objects.filter(student=request.user).select_related("book")
    return render(request, "student/wishlist.html", {"items": items})


@role_required(User.Role.STUDENT)
def wishlist_toggle(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    item, created = Wishlist.objects.get_or_create(student=request.user, book=book)
    if not created:
        item.delete()
        messages.info(request, f"Removed '{book.title}' from your wishlist.")
    else:
        messages.success(request, f"Added '{book.title}' to your wishlist.")
    return redirect("book_detail", book_id=book_id)


@role_required(User.Role.STUDENT)
def borrow_book(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    active_count = BorrowedBook.objects.filter(student=request.user, status=BorrowedBook.Status.BORROWED).count()

    if active_count >= settings.MAX_BOOKS_PER_STUDENT:
        messages.error(request, f"You already have {settings.MAX_BOOKS_PER_STUDENT} books borrowed. Return one before borrowing another.")
    elif not book.is_available:
        messages.error(request, "Sorry, this book is currently out of stock.")
    elif BorrowedBook.objects.filter(student=request.user, book=book, status=BorrowedBook.Status.BORROWED).exists():
        messages.warning(request, "You already have this book borrowed.")
    else:
        due_date = timezone.now().date() + datetime.timedelta(days=settings.LOAN_PERIOD_DAYS)
        BorrowedBook.objects.create(student=request.user, book=book, due_date=due_date)
        book.available_quantity -= 1
        book.save(update_fields=["available_quantity"])
        update_reading_streak(request.user)
        messages.success(request, f"You've successfully borrowed '{book.title}'. Due back {due_date.strftime('%d %b %Y')}.")
    return redirect("book_detail", book_id=book_id)


@role_required(User.Role.STUDENT)
def return_book(request, borrow_id):
    record = get_object_or_404(BorrowedBook, id=borrow_id, student=request.user)
    if record.status == BorrowedBook.Status.RETURNED:
        messages.info(request, "This book has already been returned.")
        return redirect("borrowed_books")

    record.return_date = timezone.now().date()
    record.status = BorrowedBook.Status.RETURNED
    fine_amount = record.calculate_fine()
    record.fine_amount = fine_amount
    record.save()

    record.book.available_quantity += 1
    record.book.save(update_fields=["available_quantity"])

    if fine_amount > 0:
        Fine.objects.get_or_create(borrowed_book=record, student=request.user, defaults={"amount": fine_amount})

    # Update monthly reading analytics
    month_start = record.return_date.replace(day=1)
    analytics, _ = ReadingAnalytics.objects.get_or_create(student=request.user, month=month_start)
    analytics.books_read += 1
    top_category = (
        BorrowedBook.objects.filter(student=request.user, book__category__isnull=False)
        .values("book__category__name").annotate(c=Count("id")).order_by("-c").first()
    )
    if top_category:
        analytics.favorite_genre = top_category["book__category__name"]
    analytics.save()

    update_reading_streak(request.user)
    messages.success(request, "Book returned successfully." + (f" A fine of Rs. {fine_amount} applies." if fine_amount else ""))
    return redirect("borrowed_books")


@role_required(User.Role.STUDENT)
def borrowed_books_view(request):
    active = BorrowedBook.objects.filter(student=request.user, status=BorrowedBook.Status.BORROWED).select_related("book")
    history = BorrowedBook.objects.filter(student=request.user, status=BorrowedBook.Status.RETURNED).select_related("book")
    return render(request, "student/borrowed_books.html", {"active": active, "history": history})


@role_required(User.Role.STUDENT)
def add_review(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    has_borrowed = BorrowedBook.objects.filter(student=request.user, book=book).exists()
    if not has_borrowed:
        messages.error(request, "You can only review books you have borrowed.")
        return redirect("book_detail", book_id=book_id)

    existing = Review.objects.filter(student=request.user, book=book).first()
    if request.method == "POST":
        form = ReviewForm(request.POST, instance=existing)
        if form.is_valid():
            review = form.save(commit=False)
            review.student = request.user
            review.book = book
            review.save()
            messages.success(request, "Thanks for your review!")
    return redirect("book_detail", book_id=book_id)


@role_required(User.Role.STUDENT)
def recommendations_view(request):
    recommended = get_recommended_books(request.user, limit=12)
    return render(request, "student/recommendations.html", {"recommended": recommended})


@role_required(User.Role.STUDENT)
def leaderboard_view(request):
    top_readers = (
        User.objects.filter(role=User.Role.STUDENT)
        .annotate(books_read=Count("borrowed_books", filter=Q(borrowed_books__status="RETURNED")))
        .order_by("-books_read")[:20]
    )
    return render(request, "student/leaderboard.html", {"top_readers": top_readers})


@role_required(User.Role.STUDENT)
def analytics_view(request):
    user = request.user
    monthly = list(ReadingAnalytics.objects.filter(student=user).order_by("month"))[-6:]
    months_labels = [m.month.strftime("%b %Y") for m in monthly]
    months_data = [m.books_read for m in monthly]

    genre_counts = (
        BorrowedBook.objects.filter(student=user, book__category__isnull=False)
        .values("book__category__name").annotate(c=Count("id")).order_by("-c")[:6]
    )
    genre_labels = [g["book__category__name"] for g in genre_counts]
    genre_data = [g["c"] for g in genre_counts]

    total_read = BorrowedBook.objects.filter(student=user, status=BorrowedBook.Status.RETURNED).count()
    currently_borrowed = BorrowedBook.objects.filter(student=user, status=BorrowedBook.Status.BORROWED).count()

    context = {
        "months_labels": json.dumps(months_labels),
        "months_data": json.dumps(months_data),
        "genre_labels": json.dumps(genre_labels),
        "genre_data": json.dumps(genre_data),
        "reading_streak": user.reading_streak,
        "total_read": total_read,
        "currently_borrowed": currently_borrowed,
    }
    return render(request, "student/analytics.html", context)


@role_required(User.Role.STUDENT)
def notifications_view(request):
    notifications = Notification.objects.filter(user=request.user)
    notifications.filter(is_read=False).update(is_read=True)
    return render(request, "student/dashboard.html", {"notifications_page": notifications})


@role_required(User.Role.STUDENT)
def ebook_list(request):
    ebooks = Book.objects.filter(is_active=True).exclude(ebook_file="").exclude(ebook_file__isnull=True)
    return render(request, "ebooks/ebook_list.html", {"ebooks": ebooks})


@role_required(User.Role.STUDENT)
def read_ebook(request, book_id):
    book = get_object_or_404(Book, id=book_id, is_active=True)
    if not book.ebook_file:
        messages.error(request, "No e-book file is available for this title.")
        return redirect("ebook_list")
    return render(request, "ebooks/read_ebook.html", {"book": book})


@role_required(User.Role.STUDENT)
def reservation_view(request):
    if request.method == "POST":
        form = StudyRoomReservationForm(request.POST)
        if form.is_valid():
            clash = StudyRoomReservation.objects.filter(
                seat_number=form.cleaned_data["seat_number"],
                date=form.cleaned_data["date"],
                status=StudyRoomReservation.Status.CONFIRMED,
            ).filter(
                Q(start_time__lt=form.cleaned_data["end_time"]) & Q(end_time__gt=form.cleaned_data["start_time"])
            )
            if clash.exists():
                messages.error(request, "That seat is already booked for the selected time slot.")
            else:
                reservation = form.save(commit=False)
                reservation.student = request.user
                reservation.save()
                notify_user(request.user, f"Study room seat {reservation.seat_number} reserved for {reservation.date}.", notif_type="RESERVATION")
                messages.success(request, "Seat reserved successfully!")
                return redirect("reservations")
    else:
        form = StudyRoomReservationForm()
    my_reservations = StudyRoomReservation.objects.filter(student=request.user).order_by("-date")
    return render(request, "student/reservations.html", {"form": form, "my_reservations": my_reservations})


@role_required(User.Role.STUDENT)
def reservation_cancel(request, res_id):
    reservation = get_object_or_404(StudyRoomReservation, id=res_id, student=request.user)
    reservation.status = StudyRoomReservation.Status.CANCELLED
    reservation.save()
    messages.info(request, "Reservation cancelled.")
    return redirect("reservations")


@role_required(User.Role.STUDENT)
def pay_fine(request, fine_id):
    fine = get_object_or_404(Fine, id=fine_id, student=request.user, is_paid=False)
    if request.method == "POST":
        payment = Payment.objects.create(fine=fine, student=request.user, amount=fine.amount)
        fine.is_paid = True
        fine.paid_on = timezone.now()
        fine.save()
        generate_payment_receipt_pdf(payment)
        messages.success(request, "Payment successful. Your receipt is ready to download.")
        return redirect("download_receipt", payment_id=payment.id)
    return render(request, "student/borrowed_books.html", {"pay_fine_target": fine})


@login_required
def download_receipt(request, payment_id):
    payment = get_object_or_404(Payment, id=payment_id)
    if payment.student != request.user and not request.user.is_admin_role and not request.user.is_librarian:
        messages.error(request, "Not authorized.")
        return redirect("dashboard_redirect")
    if payment.receipt_file:
        return FileResponse(payment.receipt_file.open("rb"), as_attachment=True, filename=f"receipt_{payment.transaction_id}.pdf")
    messages.error(request, "Receipt not found.")
    return redirect("dashboard_redirect")


@login_required
def download_borrow_slip(request, borrow_id):
    record = get_object_or_404(BorrowedBook, id=borrow_id)
    if record.student != request.user and not (request.user.is_admin_role or request.user.is_librarian):
        messages.error(request, "Not authorized.")
        return redirect("dashboard_redirect")
    buffer = generate_borrow_receipt_pdf(record)
    if not buffer:
        messages.error(request, "Could not generate the slip.")
        return redirect("dashboard_redirect")
    return FileResponse(buffer, as_attachment=True, filename=f"slip_{record.id}.pdf")


# =====================================================================
# ADMIN / LIBRARIAN FEATURES
# =====================================================================
@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def admin_dashboard(request):
    total_books = Book.objects.count()
    total_students = User.objects.filter(role=User.Role.STUDENT).count()
    issued = BorrowedBook.objects.filter(status=BorrowedBook.Status.BORROWED).count()
    returned = BorrowedBook.objects.filter(status=BorrowedBook.Status.RETURNED).count()
    overdue = sum(1 for b in BorrowedBook.objects.filter(status=BorrowedBook.Status.BORROWED) if b.is_overdue)
    fine_collected = Payment.objects.aggregate(total=Sum("amount"))["total"] or 0
    fine_pending = Fine.objects.filter(is_paid=False).aggregate(total=Sum("amount"))["total"] or 0
    low_stock_books = Book.objects.filter(available_quantity__lte=2, available_quantity__gt=0, is_active=True)
    popular_books = (
        Book.objects.annotate(borrow_count=Count("borrow_records")).order_by("-borrow_count")[:5]
    )
    recent_borrows = BorrowedBook.objects.select_related("book", "student").order_by("-borrow_date")[:8]

    return render(request, "admin/dashboard.html", {
        "total_books": total_books, "total_students": total_students,
        "issued": issued, "returned": returned, "overdue": overdue,
        "fine_collected": fine_collected, "fine_pending": fine_pending,
        "low_stock_books": low_stock_books, "popular_books": popular_books,
        "recent_borrows": recent_borrows,
    })


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def manage_books(request):
    query = request.GET.get("q", "")
    books = Book.objects.all()
    if query:
        books = books.filter(Q(title__icontains=query) | Q(author__icontains=query) | Q(isbn__icontains=query))
    paginator = Paginator(books.order_by("title"), 15)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "admin/manage_books.html", {"page_obj": page_obj, "query": query})


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def add_book(request):
    if request.method == "POST":
        form = BookForm(request.POST, request.FILES)
        cat_form = CategoryForm(request.POST if request.POST.get("new_category_name") else None)
        if form.is_valid():
            form.save()
            messages.success(request, "Book added successfully, with QR code and barcode generated.")
            return redirect("manage_books")
    else:
        form = BookForm()
    return render(request, "admin/add_book.html", {"form": form, "categories": Category.objects.all()})


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def edit_book(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    if request.method == "POST":
        form = BookForm(request.POST, request.FILES, instance=book)
        if form.is_valid():
            form.save()
            messages.success(request, "Book updated successfully.")
            return redirect("manage_books")
    else:
        form = BookForm(instance=book)
    return render(request, "admin/add_book.html", {"form": form, "book": book, "categories": Category.objects.all()})


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def delete_book(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    book.delete()
    messages.info(request, "Book deleted.")
    return redirect("manage_books")


@role_required(User.Role.ADMIN)
def manage_users(request):
    students = User.objects.filter(role=User.Role.STUDENT).order_by("-date_joined")
    return render(request, "admin/manage_users.html", {"students": students})


@role_required(User.Role.ADMIN)
def manage_librarians(request):
    librarians = User.objects.filter(role=User.Role.LIBRARIAN)
    if request.method == "POST":
        form = LibrarianCreateForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Librarian account created.")
            return redirect("manage_librarians")
    else:
        form = LibrarianCreateForm()
    return render(request, "admin/manage_users.html", {"librarians": librarians, "librarian_form": form, "is_librarian_page": True})


@role_required(User.Role.ADMIN)
def toggle_user_active(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.is_active = not user.is_active
    user.save(update_fields=["is_active"])
    messages.info(request, f"{user.username} is now {'active' if user.is_active else 'deactivated'}.")
    return redirect(request.META.get("HTTP_REFERER", "manage_users"))


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def manage_fines(request):
    fines = Fine.objects.select_related("student", "borrowed_book__book").order_by("-created_on")
    payments = Payment.objects.select_related("student").order_by("-payment_date")[:25]
    return render(request, "admin/fines.html", {"fines": fines, "payments": payments})


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def mark_fine_paid(request, fine_id):
    fine = get_object_or_404(Fine, id=fine_id)
    if not fine.is_paid:
        payment = Payment.objects.create(fine=fine, student=fine.student, amount=fine.amount)
        fine.is_paid = True
        fine.paid_on = timezone.now()
        fine.save()
        generate_payment_receipt_pdf(payment)
        messages.success(request, "Fine marked as paid and receipt generated.")
    return redirect("manage_fines")


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def reports_view(request):
    popular_books = Book.objects.annotate(borrow_count=Count("borrow_records")).order_by("-borrow_count")[:10]
    low_stock = Book.objects.filter(available_quantity__lte=2, is_active=True)
    overdue_records = [b for b in BorrowedBook.objects.filter(status=BorrowedBook.Status.BORROWED) if b.is_overdue]
    return render(request, "admin/reports.html", {
        "popular_books": popular_books, "low_stock": low_stock, "overdue_records": overdue_records,
    })


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def download_popular_books_report(request):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import cm
    except ImportError:
        messages.error(request, "reportlab is not installed.")
        return redirect("reports")

    import io
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    c.setFont("Helvetica-Bold", 16)
    c.drawString(2 * cm, height - 2 * cm, "Popular Books Report")
    c.setFont("Helvetica", 10)
    y = height - 3 * cm
    for book in Book.objects.annotate(borrow_count=Count("borrow_records")).order_by("-borrow_count")[:20]:
        c.drawString(2 * cm, y, f"{book.title} — {book.author} — Borrowed {book.borrow_count} times")
        y -= 0.7 * cm
        if y < 2 * cm:
            c.showPage()
            y = height - 2 * cm
    c.showPage()
    c.save()
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename="popular_books_report.pdf")


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def reservations_admin(request):
    reservations = StudyRoomReservation.objects.select_related("student").order_by("-date")
    return render(request, "admin/reservations.html", {"reservations": reservations})


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def quick_scan_issue(request):
    """Page that a librarian uses to scan a book's QR code and issue it instantly."""
    if request.method == "POST":
        form = QuickIssueForm(request.POST)
        if form.is_valid():
            student = User.objects.filter(username=form.cleaned_data["student_username"], role=User.Role.STUDENT).first()
            code = form.cleaned_data["book_code"]
            book = _resolve_book_from_code(code)

            if not student:
                messages.error(request, "Student not found.")
            elif not book:
                messages.error(request, "Book not found for that QR/code value.")
            elif not book.is_available:
                messages.error(request, "This book is currently out of stock.")
            else:
                due_date = timezone.now().date() + datetime.timedelta(days=settings.LOAN_PERIOD_DAYS)
                BorrowedBook.objects.create(student=student, book=book, due_date=due_date, issued_by=request.user)
                book.available_quantity -= 1
                book.save(update_fields=["available_quantity"])
                messages.success(request, f"Issued '{book.title}' to {student.username}. Due {due_date}.")
            return redirect("quick_scan_issue")
    else:
        form = QuickIssueForm()
    return render(request, "admin/quick_scan.html", {"form": form, "mode": "issue"})


@role_required(User.Role.ADMIN, User.Role.LIBRARIAN)
def quick_scan_return(request):
    if request.method == "POST":
        code = request.POST.get("book_code", "")
        book = _resolve_book_from_code(code)
        if not book:
            messages.error(request, "Book not found for that QR/code value.")
        else:
            record = BorrowedBook.objects.filter(book=book, status=BorrowedBook.Status.BORROWED).order_by("borrow_date").first()
            if not record:
                messages.warning(request, "No active borrow record found for this book.")
            else:
                record.return_date = timezone.now().date()
                record.status = BorrowedBook.Status.RETURNED
                record.fine_amount = record.calculate_fine()
                record.save()
                book.available_quantity += 1
                book.save(update_fields=["available_quantity"])
                if record.fine_amount > 0:
                    Fine.objects.get_or_create(borrowed_book=record, student=record.student, defaults={"amount": record.fine_amount})
                messages.success(request, f"'{book.title}' marked as returned by {record.student.username}.")
        return redirect("quick_scan_return")
    return render(request, "admin/quick_scan.html", {"mode": "return"})


def _resolve_book_from_code(code):
    code = (code or "").strip()
    if not code:
        return None
    if code.startswith("LIBRARY-BOOK|"):
        parts = dict(p.split("=", 1) for p in code.split("|")[1:] if "=" in p)
        book_id = parts.get("id")
        if book_id and book_id.isdigit():
            return Book.objects.filter(id=int(book_id)).first()
    if code.isdigit():
        book = Book.objects.filter(id=int(code)).first()
        if book:
            return book
    return Book.objects.filter(isbn=code).first()
