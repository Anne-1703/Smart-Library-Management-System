from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from app.models import (
    User, Category, Book, BorrowedBook, Wishlist, Review,
    Notification, Fine, Payment, StudyRoomReservation, ReadingAnalytics,
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "role", "is_active")
    list_filter = ("role", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        ("Library Profile", {"fields": ("role", "phone_number", "profile_photo", "reading_streak", "last_activity_date")}),
    )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "category", "isbn", "quantity", "available_quantity", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("title", "author", "isbn")


@admin.register(BorrowedBook)
class BorrowedBookAdmin(admin.ModelAdmin):
    list_display = ("book", "student", "borrow_date", "due_date", "return_date", "status", "fine_amount")
    list_filter = ("status",)
    search_fields = ("book__title", "student__username")


admin.site.register(Wishlist)
admin.site.register(Review)
admin.site.register(Notification)
admin.site.register(Fine)
admin.site.register(Payment)
admin.site.register(StudyRoomReservation)
admin.site.register(ReadingAnalytics)

admin.site.site_header = "Smart Library Management System"
admin.site.site_title = "Smart Library Admin"
