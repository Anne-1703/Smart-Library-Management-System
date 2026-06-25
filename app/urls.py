from django.urls import path
from app import views

urlpatterns = [
    # Public
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("books/", views.book_list, name="book_list"),
    path("books/search-api/", views.book_search_api, name="book_search_api"),
    path("books/<int:book_id>/", views.book_detail, name="book_detail"),

    # Auth
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("forgot-password/", views.forgot_password, name="forgot_password"),
    path("dashboard/", views.dashboard_redirect, name="dashboard_redirect"),
    path("profile/", views.profile_view, name="profile"),

    # Student
    path("student/dashboard/", views.student_dashboard, name="student_dashboard"),
    path("student/wishlist/", views.wishlist_view, name="wishlist"),
    path("student/wishlist/toggle/<int:book_id>/", views.wishlist_toggle, name="wishlist_toggle"),
    path("student/borrow/<int:book_id>/", views.borrow_book, name="borrow_book"),
    path("student/return/<int:borrow_id>/", views.return_book, name="return_book"),
    path("student/borrowed/", views.borrowed_books_view, name="borrowed_books"),
    path("student/review/<int:book_id>/", views.add_review, name="add_review"),
    path("student/recommendations/", views.recommendations_view, name="recommendations"),
    path("student/leaderboard/", views.leaderboard_view, name="leaderboard"),
    path("student/analytics/", views.analytics_view, name="analytics"),
    path("student/notifications/", views.notifications_view, name="notifications"),
    path("student/ebooks/", views.ebook_list, name="ebook_list"),
    path("student/ebooks/<int:book_id>/read/", views.read_ebook, name="read_ebook"),
    path("student/reservations/", views.reservation_view, name="reservations"),
    path("student/reservations/<int:res_id>/cancel/", views.reservation_cancel, name="reservation_cancel"),
    path("student/fines/<int:fine_id>/pay/", views.pay_fine, name="pay_fine"),
    path("receipts/<int:payment_id>/download/", views.download_receipt, name="download_receipt"),
    path("borrow-slip/<int:borrow_id>/download/", views.download_borrow_slip, name="download_borrow_slip"),

    # Admin / Librarian
    path("admin-panel/dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-panel/books/", views.manage_books, name="manage_books"),
    path("admin-panel/books/add/", views.add_book, name="add_book"),
    path("admin-panel/books/<int:book_id>/edit/", views.edit_book, name="edit_book"),
    path("admin-panel/books/<int:book_id>/delete/", views.delete_book, name="delete_book"),
    path("admin-panel/users/", views.manage_users, name="manage_users"),
    path("admin-panel/librarians/", views.manage_librarians, name="manage_librarians"),
    path("admin-panel/users/<int:user_id>/toggle/", views.toggle_user_active, name="toggle_user_active"),
    path("admin-panel/fines/", views.manage_fines, name="manage_fines"),
    path("admin-panel/fines/<int:fine_id>/mark-paid/", views.mark_fine_paid, name="mark_fine_paid"),
    path("admin-panel/reports/", views.reports_view, name="reports"),
    path("admin-panel/reports/popular-books/download/", views.download_popular_books_report, name="download_popular_books_report"),
    path("admin-panel/reservations/", views.reservations_admin, name="reservations_admin"),
    path("admin-panel/scan/issue/", views.quick_scan_issue, name="quick_scan_issue"),
    path("admin-panel/scan/return/", views.quick_scan_return, name="quick_scan_return"),
]
