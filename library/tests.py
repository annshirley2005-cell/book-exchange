import io

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import Book, BorrowRequest, Profile


def make_test_image(name='avatar.png', fmt='PNG', size=(50, 50)):
    buf = io.BytesIO()
    Image.new('RGB', size, color='teal').save(buf, format=fmt)
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type=f'image/{fmt.lower()}')


class BookExchangeTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username='owner1',
            email='owner1@campus.edu',
            password='StrongPassword123!',
        )
        self.other = User.objects.create_user(
            username='resident2',
            email='resident2@campus.edu',
            password='StrongPassword123!',
        )

    def test_profile_fallback_and_avatar_validation(self):
        profile = Profile.objects.get(user=self.owner)
        self.assertIn('default-avatar.svg', profile.avatar_url)

        self.client.login(username='owner1', password='StrongPassword123!')

        # Invalid extension (.gif)
        bad_ext = make_test_image('bad.gif', 'GIF')
        res = self.client.post(
            reverse('profile'),
            {'first_name': 'Owner', 'last_name': '', 'email': 'owner1@campus.edu', 'avatar': bad_ext},
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Unsupported file format')

        # Oversized (>2MB)
        big_img = make_test_image('big.png', 'PNG', size=(100, 100))
        big_bytes = big_img.read() + (b'\x00' * (2 * 1024 * 1024))
        oversized = SimpleUploadedFile('big.png', big_bytes, content_type='image/png')
        res = self.client.post(
            reverse('profile'),
            {'first_name': 'Owner', 'last_name': '', 'email': 'owner1@campus.edu', 'avatar': oversized},
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'must not exceed 2 MB')

        # Valid upload
        good_img = make_test_image('valid.png', 'PNG')
        res = self.client.post(
            reverse('profile'),
            {'first_name': 'Owner', 'last_name': '', 'email': 'owner1@campus.edu', 'avatar': good_img},
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        self.owner.profile.refresh_from_db()
        self.assertTrue(bool(self.owner.profile.avatar))
        self.owner.profile.avatar.delete(save=True)

    def test_book_validations_crud_and_ownership(self):
        self.client.login(username='owner1', password='StrongPassword123!')

        # Invalid ISBN, edition=0, copy_count=0
        res = self.client.post(
            reverse('book_create'),
            {
                'title': 'Clean Code',
                'author': 'Robert Martin',
                'isbn': '12345',
                'edition': '0',
                'copy_count': '0',
                'availability_status': 'Available',
                'description': 'Software craftsmanship.',
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'ISBN must be exactly 10 or 13 digits')
        self.assertContains(res, 'Edition must be at least 1.')
        self.assertContains(res, 'Copy count must be at least 1.')

        # Valid create
        res = self.client.post(
            reverse('book_create'),
            {
                'title': 'Clean Code',
                'author': 'Robert Martin',
                'isbn': '978-0-13-235088-4',
                'edition': '1',
                'copy_count': '2',
                'availability_status': 'Available',
                'description': 'Software craftsmanship.',
            },
            follow=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Clean Code')
        book = Book.objects.get(title='Clean Code')

        # Non-owner blocked from edit/delete (GET & POST -> 403), can submit BorrowRequest
        self.client.logout()
        self.client.login(username='resident2', password='StrongPassword123!')

        self.assertEqual(self.client.get(reverse('book_update', args=[book.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('book_update', args=[book.pk]), {}).status_code, 403)
        self.assertEqual(self.client.get(reverse('book_delete', args=[book.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('book_delete', args=[book.pk])).status_code, 403)

        # Detail page hides Edit/Delete for non-owner & allows BorrowRequest
        detail_res = self.client.get(reverse('book_detail', args=[book.pk]))
        self.assertNotContains(detail_res, 'Edit Listing')
        self.assertNotContains(detail_res, 'Delete Listing')

        req_res = self.client.post(
            reverse('book_detail', args=[book.pk]),
            {'message': 'Hi, can I borrow this for 2 weeks?'},
            follow=True,
        )
        self.assertEqual(req_res.status_code, 200)
        self.assertTrue(BorrowRequest.objects.filter(book=book, requester=self.other).exists())

        # Owner can update & delete
        self.client.logout()
        self.client.login(username='owner1', password='StrongPassword123!')
        upd_res = self.client.post(
            reverse('book_update', args=[book.pk]),
            {
                'title': 'Clean Code (Updated)',
                'author': 'Robert Martin',
                'isbn': '978-0-13-235088-4',
                'edition': '2',
                'copy_count': '2',
                'availability_status': 'Reserved',
                'description': 'Reserved for swap.',
            },
            follow=True,
        )
        self.assertContains(upd_res, 'Clean Code (Updated)')
        self.assertContains(upd_res, 'Reserved')

        del_res = self.client.post(reverse('book_delete', args=[book.pk]), follow=True)
        self.assertEqual(del_res.status_code, 200)
        self.assertFalse(Book.objects.filter(pk=book.pk).exists())

    def test_pagination_and_edge_cases(self):
        for i in range(7):
            Book.objects.create(
                title=f'Textbook {i + 1}',
                author='Author',
                isbn=f'978013110362{i}',
                edition=1,
                copy_count=1,
                availability_status=Book.STATUS_AVAILABLE,
                description='Study guide.',
                owner=self.owner,
            )

        res1 = self.client.get(reverse('book_list'))
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(len(res1.context['page_obj']), 5)

        res2 = self.client.get(reverse('book_list') + '?page=2')
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(len(res2.context['page_obj']), 2)

        res_nan = self.client.get(reverse('book_list') + '?page=invalid')
        self.assertEqual(res_nan.status_code, 200)
        self.assertEqual(res_nan.context['page_obj'].number, 1)

        res_oob = self.client.get(reverse('book_list') + '?page=999')
        self.assertEqual(res_oob.status_code, 200)
        self.assertEqual(res_oob.context['page_obj'].number, 2)
