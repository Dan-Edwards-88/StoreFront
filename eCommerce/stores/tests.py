"""Focused unit tests for forms and image validation helpers.

Coverage is narrow but targets edge cases in validation logic.
"""

from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils.datastructures import MultiValueDict
from django.contrib.auth import get_user_model

from .forms import (
    UserRegistrationForm,
    VendorRegistrationForm,
    ProductForm,
    PasswordResetConfirmForm,
)

User = get_user_model()


class UserRegistrationFormTests(TestCase):
    """User registration validation edge cases."""

    def test_password_mismatch(self):
        form = UserRegistrationForm(
            data={
                "username": "alice",
                "email": "alice@example.com",
                "password1": "abc12345",
                "password2": "wrong",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_unique_username(self):
        User.objects.create_user(username="bob", email="b@e.com", password="x")
        form = UserRegistrationForm(
            data={
                "username": "bob",
                "email": "bob2@example.com",
                "password1": "abc12345",
                "password2": "abc12345",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)


class VendorRegistrationFormTests(TestCase):
    """Vendor registration must enforce name when flag set."""

    def test_store_name_required_when_flag_set(self):
        form = VendorRegistrationForm(
            data={
                "username": "vendorx",
                "email": "v@example.com",
                "password1": "abcd1234",
                "password2": "abcd1234",
                "vendor_name": "Vendor X",
                "contact_email": "v@example.com",
                "create_store": True,
                "store_name": "",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("store_name", form.errors)


class ProductFormTests(TestCase):
    """Image validation and multi upload acceptance tests."""

    def test_reject_large_image(self):
        big_content = b"0" * (6 * 1024 * 1024)  # exceed 5MB limit
        big_file = SimpleUploadedFile(
            "big.jpg", big_content, content_type="image/jpeg"
        )
        form = ProductForm(
            data={
                "name": "Widget",
                "sku": "W1",
                "price": "10.00",
                "stock": 5,
                "is_active": True,
                "description": "Test",
            },
            files={"images": big_file},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("images", form.errors)

    def test_reject_non_image_file(self):
        fake_txt = SimpleUploadedFile(
            "note.txt", b"hello world", content_type="text/plain"
        )
        form = ProductForm(
            data={
                "name": "WidgetX",
                "sku": "WX",
                "price": "5.00",
                "stock": 1,
                "is_active": True,
                "description": "Has a bad file",
            },
            files={"images": fake_txt},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("images", form.errors)

    def test_accept_multiple_small_images(self):
        img1 = SimpleUploadedFile("a.jpg", b"12345", content_type="image/jpeg")
        img2 = SimpleUploadedFile("b.jpg", b"67890", content_type="image/jpeg")
        files = MultiValueDict({"images": [img1, img2]})
        form = ProductForm(
            data={
                "name": "Widget2",
                "sku": "W2",
                "price": "20.00",
                "stock": 3,
                "is_active": True,
                "description": "Desc",
            },
            files=files,
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIn("images", form.cleaned_data)
        self.assertEqual(len(form.cleaned_data["images"]), 2)


class ProductFormMultiImageTest(TestCase):
    """Duplicate multi image test for explicit class naming."""

    def test_accept_multiple_small_images(self):
        img1 = SimpleUploadedFile("a.jpg", b"12345", content_type="image/jpeg")
        img2 = SimpleUploadedFile("b.jpg", b"67890", content_type="image/jpeg")
        files = MultiValueDict({"images": [img1, img2]})
        form = ProductForm(
            data={
                "name": "Widget2",
                "sku": "W2",
                "price": "20.00",
                "stock": 3,
                "is_active": True,
                "description": "Desc",
            },
            files=files,
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIn("images", form.cleaned_data)
        self.assertEqual(len(form.cleaned_data["images"]), 2)


class PasswordResetConfirmFormTests(TestCase):
    """Password reset confirm form validation tests."""

    def test_password_reset_confirm_mismatch(self):
        form = PasswordResetConfirmForm(
            data={
                "token": "dummy-token",
                "password": "NewPass123",
                "password_confirm": "Different123",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("password_confirm", form.errors)
