from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from app.models import (
    Book,
    Category,
    Review,
    StudyRoomReservation,
    User,
)


class SmartAuthenticationForm(AuthenticationForm):
    """AuthenticationForm with Bootstrap-styled widgets for the login page."""
    username = forms.CharField(widget=forms.TextInput(attrs={"class": "form-control", "autofocus": True}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "form-control"}))


class StudentRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={"class": "form-control"}))
    phone_number = forms.CharField(required=False, max_length=15, widget=forms.TextInput(attrs={"class": "form-control"}))
    profile_photo = forms.ImageField(required=False, widget=forms.ClearableFileInput(attrs={"class": "form-control"}))

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "phone_number", "profile_photo", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ["username", "first_name", "last_name", "password1", "password2"]:
            self.fields[name].widget.attrs["class"] = "form-control"

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.STUDENT
        user.email = self.cleaned_data["email"]
        user.phone_number = self.cleaned_data.get("phone_number", "")
        if self.cleaned_data.get("profile_photo"):
            user.profile_photo = self.cleaned_data["profile_photo"]
        if commit:
            user.save()
        return user


class LibrarianCreateForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={"class": "form-control"}))
    phone_number = forms.CharField(required=False, max_length=15, widget=forms.TextInput(attrs={"class": "form-control"}))

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email", "phone_number", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ["username", "first_name", "last_name", "password1", "password2"]:
            self.fields[name].widget.attrs["class"] = "form-control"

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.Role.LIBRARIAN
        user.email = self.cleaned_data["email"]
        user.phone_number = self.cleaned_data.get("phone_number", "")
        if commit:
            user.save()
        return user


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone_number", "profile_photo"]
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone_number": forms.TextInput(attrs={"class": "form-control"}),
            "profile_photo": forms.ClearableFileInput(attrs={"class": "form-control"}),
        }


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = [
            "title", "author", "category", "isbn", "description",
            "quantity", "cover_image", "ebook_file", "is_active",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "author": forms.TextInput(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "isbn": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "quantity": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "cover_image": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "ebook_file": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def save(self, commit=True):
        book = super().save(commit=False)
        # Keep available_quantity in sync with quantity for new books,
        # or adjust proportionally for edits.
        if not book.pk:
            book.available_quantity = book.quantity
        else:
            original = Book.objects.get(pk=book.pk)
            diff = book.quantity - original.quantity
            book.available_quantity = max(original.available_quantity + diff, 0)
        if commit:
            book.save()
        return book


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "comment"]
        widgets = {
            "rating": forms.Select(choices=[(i, f"{i} Star{'s' if i > 1 else ''}") for i in range(1, 6)], attrs={"class": "form-select"}),
            "comment": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Share your thoughts about this book..."}),
        }


class StudyRoomReservationForm(forms.ModelForm):
    class Meta:
        model = StudyRoomReservation
        fields = ["seat_number", "date", "start_time", "end_time"]
        widgets = {
            "seat_number": forms.Select(
                choices=[(f"{row}{num}", f"Seat {row}{num}") for row in "ABCD" for num in range(1, 6)],
                attrs={"class": "form-select"},
            ),
            "date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "start_time": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
            "end_time": forms.TimeInput(attrs={"class": "form-control", "type": "time"}),
        }


class ContactForm(forms.Form):
    name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control"}))
    subject = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    message = forms.CharField(widget=forms.Textarea(attrs={"class": "form-control", "rows": 5}))


class QuickIssueForm(forms.Form):
    """Used by librarians on the QR/barcode scan page to issue a book."""
    student_username = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Student username"}))
    book_code = forms.CharField(max_length=255, widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Scan QR / enter Book ID or ISBN"}))
