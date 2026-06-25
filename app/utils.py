import io
import datetime
from functools import wraps

from django.contrib import messages
from django.core.files.base import ContentFile
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Count, Q
from django.shortcuts import redirect
from django.utils import timezone


# =====================================================================
# ROLE-BASED ACCESS CONTROL
# =====================================================================
def role_required(*roles):
    """Decorator restricting a view to users with one of the given roles."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("login")
            if request.user.role not in roles:
                messages.error(request, "You do not have permission to access that page.")
                return redirect("dashboard_redirect")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


# =====================================================================
# QR CODE / BARCODE GENERATION
# =====================================================================
def generate_book_qr_code(book):
    """Generate a QR code encoding the book's quick-issue URL and return a ContentFile."""
    try:
        import qrcode
    except ImportError:
        return None

    data = f"LIBRARY-BOOK|id={book.id}|isbn={book.isbn}|title={book.title}"
    qr = qrcode.QRCode(version=1, box_size=8, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return ContentFile(buffer.read(), name=f"qr_book_{book.id}.png")


def generate_book_barcode(book):
    """Generate a Code128 barcode image from the book's ISBN."""
    try:
        import barcode
        from barcode.writer import ImageWriter
    except ImportError:
        return None

    try:
        code128 = barcode.get_barcode_class("code128")
        clean_isbn = "".join(ch for ch in book.isbn if ch.isalnum())
        bc = code128(clean_isbn, writer=ImageWriter())
        buffer = io.BytesIO()
        bc.write(buffer, options={"write_text": True})
        buffer.seek(0)
        return ContentFile(buffer.read(), name=f"barcode_book_{book.id}.png")
    except Exception:
        return None


# =====================================================================
# AI-STYLE BOOK RECOMMENDATIONS
# (lightweight content-based recommendation using borrowing history)
# =====================================================================
def get_recommended_books(user, limit=8):
    from app.models import Book, BorrowedBook

    if not user.is_authenticated:
        return Book.objects.filter(is_active=True).order_by("-added_on")[:limit]

    borrowed_category_ids = (
        BorrowedBook.objects.filter(student=user)
        .values_list("book__category_id", flat=True)
    )
    already_borrowed_ids = BorrowedBook.objects.filter(student=user).values_list("book_id", flat=True)

    if borrowed_category_ids:
        recommended = (
            Book.objects.filter(category_id__in=borrowed_category_ids, is_active=True)
            .exclude(id__in=already_borrowed_ids)
            .annotate(borrow_count=Count("borrow_records"))
            .order_by("-borrow_count", "-added_on")[:limit]
        )
        if recommended:
            return recommended

    # Fallback: most popular books overall that the student hasn't read yet
    return (
        Book.objects.filter(is_active=True)
        .exclude(id__in=already_borrowed_ids)
        .annotate(borrow_count=Count("borrow_records"))
        .order_by("-borrow_count", "-added_on")[:limit]
    )


# =====================================================================
# READING STREAK
# =====================================================================
def update_reading_streak(user):
    today = timezone.now().date()
    if user.last_activity_date == today:
        return user.reading_streak
    if user.last_activity_date == today - datetime.timedelta(days=1):
        user.reading_streak += 1
    else:
        user.reading_streak = 1
    user.last_activity_date = today
    user.save(update_fields=["reading_streak", "last_activity_date"])
    return user.reading_streak


# =====================================================================
# NOTIFICATIONS + EMAIL
# =====================================================================
def notify_user(user, message, notif_type="GENERAL", send_email=False):
    from app.models import Notification

    Notification.objects.create(user=user, message=message, notif_type=notif_type)
    if send_email and user.email:
        try:
            send_mail(
                subject="Smart Library Notification",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
        except Exception:
            pass


def send_due_date_reminders():
    """Designed to be called from a daily cron job / management command."""
    from app.models import BorrowedBook

    upcoming = timezone.now().date() + datetime.timedelta(days=2)
    soon_due = BorrowedBook.objects.filter(status=BorrowedBook.Status.BORROWED, due_date=upcoming)
    count = 0
    for record in soon_due:
        notify_user(
            record.student,
            f"'{record.book.title}' is due on {record.due_date.strftime('%d %b %Y')}. Please return it on time to avoid a fine.",
            notif_type="DUE_REMINDER",
            send_email=True,
        )
        count += 1
    return count


# =====================================================================
# PDF RECEIPT / REPORT GENERATION
# =====================================================================
def generate_payment_receipt_pdf(payment):
    """Build a PDF receipt for a fine payment and attach it to the Payment record."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import cm
    except ImportError:
        return None

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    c.setFont("Helvetica-Bold", 18)
    c.drawString(2 * cm, height - 2.5 * cm, "Smart Library Management System")
    c.setFont("Helvetica", 11)
    c.drawString(2 * cm, height - 3.2 * cm, "Official Fine Payment Receipt")
    c.line(2 * cm, height - 3.5 * cm, width - 2 * cm, height - 3.5 * cm)

    c.setFont("Helvetica", 11)
    y = height - 4.5 * cm
    rows = [
        ("Receipt No.", payment.transaction_id),
        ("Student", payment.student.get_full_name() or payment.student.username),
        ("Book", payment.fine.borrowed_book.book.title),
        ("Days Overdue", str(payment.fine.borrowed_book.days_overdue)),
        ("Amount Paid", f"Rs. {payment.amount}"),
        ("Payment Date", payment.payment_date.strftime("%d %b %Y, %I:%M %p")),
    ]
    for label, value in rows:
        c.setFont("Helvetica-Bold", 11)
        c.drawString(2 * cm, y, f"{label}:")
        c.setFont("Helvetica", 11)
        c.drawString(7 * cm, y, str(value))
        y -= 0.8 * cm

    c.setFont("Helvetica-Oblique", 9)
    c.drawString(2 * cm, 2 * cm, "This is a system-generated receipt and does not require a signature.")
    c.showPage()
    c.save()
    buffer.seek(0)

    file_content = ContentFile(buffer.read(), name=f"receipt_{payment.transaction_id}.pdf")
    payment.receipt_file.save(file_content.name, file_content, save=True)
    return payment.receipt_file


def generate_borrow_receipt_pdf(borrowed_book):
    """Generate a simple issue/return slip for a BorrowedBook record."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import cm
    except ImportError:
        return None

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    c.setFont("Helvetica-Bold", 18)
    c.drawString(2 * cm, height - 2.5 * cm, "Smart Library Management System")
    c.setFont("Helvetica", 11)
    status_label = "Book Issue Slip" if borrowed_book.status == "BORROWED" else "Book Return Receipt"
    c.drawString(2 * cm, height - 3.2 * cm, status_label)
    c.line(2 * cm, height - 3.5 * cm, width - 2 * cm, height - 3.5 * cm)

    y = height - 4.5 * cm
    rows = [
        ("Student", borrowed_book.student.get_full_name() or borrowed_book.student.username),
        ("Book", borrowed_book.book.title),
        ("ISBN", borrowed_book.book.isbn),
        ("Borrow Date", borrowed_book.borrow_date.strftime("%d %b %Y")),
        ("Due Date", borrowed_book.due_date.strftime("%d %b %Y")),
        ("Return Date", borrowed_book.return_date.strftime("%d %b %Y") if borrowed_book.return_date else "—"),
        ("Fine", f"Rs. {borrowed_book.fine_amount}"),
    ]
    for label, value in rows:
        c.setFont("Helvetica-Bold", 11)
        c.drawString(2 * cm, y, f"{label}:")
        c.setFont("Helvetica", 11)
        c.drawString(7 * cm, y, str(value))
        y -= 0.8 * cm

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer
