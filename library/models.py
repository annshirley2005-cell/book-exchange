import os
import re

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.templatetags.static import static


ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
MAX_AVATAR_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB


def validate_avatar_file(value):
    """Validate profile image extension and max file size (2MB)."""
    if not value:
        return
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            'Unsupported file format. Allowed formats: .jpg, .jpeg, .png, .webp.'
        )
    if value.size > MAX_AVATAR_SIZE_BYTES:
        raise ValidationError('Profile picture must not exceed 2 MB.')


def validate_isbn(value):
    """Validate 10- or 13-digit ISBN (digits and optional hyphens/spaces)."""
    if not value:
        raise ValidationError('ISBN is required.')
    if not re.fullmatch(r'[0-9Xx\-\s]+', value.strip()):
        raise ValidationError('ISBN may only contain digits, hyphens, or a trailing X.')
    cleaned = re.sub(r'[\-\s]', '', value.strip())
    if len(cleaned) == 10:
        if not re.fullmatch(r'\d{9}[\dXx]', cleaned):
            raise ValidationError('Enter a valid 10-digit ISBN (e.g., 0-13-110362-8).')
    elif len(cleaned) == 13:
        if not re.fullmatch(r'\d{13}', cleaned):
            raise ValidationError('Enter a valid 13-digit ISBN (e.g., 978-0-13-110362-7).')
    else:
        raise ValidationError('ISBN must be exactly 10 or 13 digits (excluding hyphens).')


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(
        upload_to='profiles/',
        blank=True,
        null=True,
        validators=[validate_avatar_file],
    )

    def __str__(self):
        return f'{self.user.username} Profile'

    @property
    def avatar_url(self):
        if self.avatar and hasattr(self.avatar, 'url'):
            return self.avatar.url
        return static('img/default-avatar.svg')


@receiver(post_save, sender=User)
def create_or_save_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
    else:
        Profile.objects.get_or_create(user=instance)


class Book(models.Model):
    STATUS_AVAILABLE = 'Available'
    STATUS_RESERVED = 'Reserved'
    STATUS_BORROWED = 'Borrowed'
    STATUS_CHOICES = [
        (STATUS_AVAILABLE, 'Available'),
        (STATUS_RESERVED, 'Reserved'),
        (STATUS_BORROWED, 'Borrowed'),
    ]

    title = models.CharField(max_length=200)
    author = models.CharField(max_length=150)
    isbn = models.CharField(max_length=20, validators=[validate_isbn])
    edition = models.PositiveIntegerField(
        validators=[MinValueValidator(1, message='Edition must be at least 1.')]
    )
    copy_count = models.PositiveIntegerField(
        validators=[MinValueValidator(1, message='Copy count must be at least 1.')]
    )
    availability_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_AVAILABLE,
    )
    description = models.TextField()
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='books',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', 'title']

    def __str__(self):
        return f'{self.title} by {self.author}'


class BorrowRequest(models.Model):
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name='borrow_requests',
    )
    requester = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='borrow_requests',
    )
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.requester.username} -> {self.book.title}'
