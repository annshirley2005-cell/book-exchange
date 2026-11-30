from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Book, BorrowRequest, Profile, validate_avatar_file, validate_isbn


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=100, required=False)
    last_name = forms.CharField(max_length=100, required=False)

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email


class UserUpdateForm(forms.ModelForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('avatar',)
        widgets = {
            'avatar': forms.FileInput(attrs={'accept': '.jpg,.jpeg,.png,.webp'}),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar:
            validate_avatar_file(avatar)
        return avatar


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = (
            'title',
            'author',
            'isbn',
            'edition',
            'copy_count',
            'availability_status',
            'description',
        )
        widgets = {
            'title': forms.TextInput(attrs={'required': True, 'placeholder': 'e.g., Designing Data-Intensive Applications'}),
            'author': forms.TextInput(attrs={'required': True, 'placeholder': 'Martin Kleppmann'}),
            'isbn': forms.TextInput(
                attrs={
                    'required': True,
                    'placeholder': '978-1-4493-7332-0',
                    'pattern': r'[0-9Xx\-\s]{10,20}',
                    'title': 'Enter a valid 10- or 13-digit ISBN (digits and hyphens).',
                }
            ),
            'edition': forms.NumberInput(attrs={'required': True, 'min': '1', 'step': '1'}),
            'copy_count': forms.NumberInput(attrs={'required': True, 'min': '1', 'step': '1'}),
            'availability_status': forms.Select(attrs={'required': True}),
            'description': forms.Textarea(attrs={'required': True, 'rows': 4, 'placeholder': 'Condition, subject, and swap/lending notes...'}),
        }

    def clean_title(self):
        title = self.cleaned_data.get('title', '').strip()
        if not title:
            raise forms.ValidationError('Book title cannot be empty.')
        return title

    def clean_author(self):
        author = self.cleaned_data.get('author', '').strip()
        if not author:
            raise forms.ValidationError('Author name cannot be empty.')
        return author

    def clean_isbn(self):
        isbn = self.cleaned_data.get('isbn', '').strip()
        validate_isbn(isbn)
        return isbn

    def clean_edition(self):
        edition = self.cleaned_data.get('edition')
        if edition is None or edition < 1:
            raise forms.ValidationError('Edition must be at least 1.')
        return edition

    def clean_copy_count(self):
        copy_count = self.cleaned_data.get('copy_count')
        if copy_count is None or copy_count < 1:
            raise forms.ValidationError('Copy count must be at least 1.')
        return copy_count


class BorrowRequestForm(forms.ModelForm):
    class Meta:
        model = BorrowRequest
        fields = ('message',)
        widgets = {
            'message': forms.Textarea(
                attrs={
                    'required': True,
                    'rows': 3,
                    'placeholder': 'Introduce yourself, propose swap/borrow dates, or ask about the book...',
                }
            ),
        }

    def clean_message(self):
        message = self.cleaned_data.get('message', '').strip()
        if not message:
            raise forms.ValidationError('Please enter a message for the book owner.')
        return message
