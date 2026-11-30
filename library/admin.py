from django.contrib import admin

from .models import Book, BorrowRequest, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'avatar')


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'isbn', 'edition', 'copy_count', 'availability_status', 'owner')
    list_filter = ('availability_status',)
    search_fields = ('title', 'author', 'isbn')


@admin.register(BorrowRequest)
class BorrowRequestAdmin(admin.ModelAdmin):
    list_display = ('book', 'requester', 'created_at')
    search_fields = ('book__title', 'requester__username', 'message')
