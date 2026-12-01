from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache

from .forms import (
    BookForm,
    BorrowRequestForm,
    ProfileUpdateForm,
    SignUpForm,
    UserUpdateForm,
)
from .models import Book, BorrowRequest, Profile


def book_list(request):
    all_books = Book.objects.select_related('owner')
    status_filter = request.GET.get('status', 'all')
    valid_statuses = {Book.STATUS_AVAILABLE, Book.STATUS_RESERVED, Book.STATUS_BORROWED}

    if status_filter in valid_statuses:
        books_qs = all_books.filter(availability_status=status_filter)
    else:
        status_filter = 'all'
        books_qs = all_books

    paginator = Paginator(books_qs, 5)
    page_number = request.GET.get('page', 1)

    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    context = {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'total_books': all_books.count(),
        'available_count': all_books.filter(availability_status=Book.STATUS_AVAILABLE).count(),
        'request_count': BorrowRequest.objects.count(),
    }
    return render(request, 'library/book_list.html', context)


def book_detail(request, pk):
    book = get_object_or_404(
        Book.objects.select_related('owner').prefetch_related('borrow_requests__requester'),
        pk=pk,
    )
    is_owner = request.user.is_authenticated and book.owner == request.user
    borrow_form = BorrowRequestForm()

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('login')
        if is_owner:
            messages.error(request, 'You cannot submit a borrow request for your own book.')
            return redirect('book_detail', pk=book.pk)

        borrow_form = BorrowRequestForm(request.POST)
        if borrow_form.is_valid():
            inquiry = borrow_form.save(commit=False)
            inquiry.book = book
            inquiry.requester = request.user
            inquiry.save()
            messages.success(request, f'Borrow inquiry sent to {book.owner.username}.')
            return redirect('book_detail', pk=book.pk)

    return render(
        request,
        'library/book_detail.html',
        {
            'book': book,
            'is_owner': is_owner,
            'borrow_form': borrow_form,
            'inquiries': book.borrow_requests.all(),
        },
    )


@login_required
def book_create(request):
    if request.method == 'POST':
        form = BookForm(request.POST)
        if form.is_valid():
            book = form.save(commit=False)
            book.owner = request.user
            book.save()
            messages.success(request, f'Book "{book.title}" listed successfully.')
            return redirect('book_detail', pk=book.pk)
    else:
        form = BookForm()

    return render(
        request,
        'library/book_form.html',
        {'form': form, 'page_title': 'List a Book', 'submit_label': 'Publish Listing'},
    )


@login_required
def book_update(request, pk):
    book = get_object_or_404(Book, pk=pk)
    if book.owner != request.user:
        return HttpResponseForbidden('Only the owner who listed this book can edit it.')

    if request.method == 'POST':
        form = BookForm(request.POST, instance=book)
        if form.is_valid():
            form.save()
            messages.success(request, f'Book "{book.title}" updated successfully.')
            return redirect('book_detail', pk=book.pk)
    else:
        form = BookForm(instance=book)

    return render(
        request,
        'library/book_form.html',
        {'form': form, 'book': book, 'page_title': 'Edit Book Listing', 'submit_label': 'Save Changes'},
    )


@login_required
def book_delete(request, pk):
    book = get_object_or_404(Book, pk=pk)
    if book.owner != request.user:
        return HttpResponseForbidden('Only the owner who listed this book can delete it.')

    if request.method == 'POST':
        title = book.title
        book.delete()
        messages.success(request, f'Book "{title}" removed from catalog.')
        return redirect('book_list')

    return render(request, 'library/book_confirm_delete.html', {'book': book})


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('book_list')

    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to the Community Book Exchange, {user.username}!')
            return redirect('book_list')
    else:
        form = SignUpForm()

    return render(request, 'library/signup.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('book_list')


@login_required
@never_cache
def profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    old_avatar_name = profile.avatar.name if profile.avatar else None

    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            updated_profile = profile_form.save()
            if 'avatar' in request.FILES and old_avatar_name and old_avatar_name != updated_profile.avatar.name:
                old_storage = updated_profile.avatar.storage
                if old_storage.exists(old_avatar_name):
                    old_storage.delete(old_avatar_name)
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile')
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=profile)

    return render(
        request,
        'library/profile.html',
        {'user_form': user_form, 'profile_form': profile_form, 'profile': profile},
    )
