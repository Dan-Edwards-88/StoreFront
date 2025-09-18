"""Reusable form mixins and validation helpers.

Focus:
* Bootstrap styling via ``StyledFieldsMixin``
* Password confirmation logic
* Optional first store validation
* Size limits for uploads
"""

from django import forms
from django.conf import settings
from .models import validate_store_name

MAX_LOGO_SIZE = getattr(settings, "STORE_LOGO_MAX_BYTES", 2 * 1024 * 1024)
PRODUCT_IMAGE_MAX_SIZE = getattr(
    settings, "PRODUCT_IMAGE_MAX_BYTES", 5 * 1024 * 1024
)


def _normalized(value: str | None) -> str:
    """Return a trimmed string (None becomes empty)."""
    return (value or "").strip()


def validate_optional_store_name(raw: str | None):
    """Validate a store name if create flag is set.

    Raises ``ValidationError`` when empty or fails model validator.
    """
    name = _normalized(raw)
    if not name:
        raise forms.ValidationError("Please enter a store name.")
    validate_store_name(name)
    return name


class StyledFieldsMixin:
    """Add Bootstrap classes and invalid state markers."""

    BASE_WIDGETS = (
        forms.TextInput,
        forms.EmailInput,
        forms.PasswordInput,
        forms.NumberInput,
        forms.Textarea,
        forms.URLInput,
        forms.DateInput,
        forms.ClearableFileInput,
        forms.FileInput,
    )

    def _style_fields(self):
        """Mutate widget classes for styling and invalid state."""
        for field in getattr(self, "fields", {}).values():
            w = field.widget
            cls = w.attrs.get("class", "")
            if isinstance(w, self.BASE_WIDGETS):
                if "form-control" not in cls and not isinstance(
                    w, forms.CheckboxInput
                ):
                    w.attrs["class"] = (cls + " form-control").strip()
            if isinstance(w, forms.CheckboxInput):
                if "form-check-input" not in cls:
                    w.attrs["class"] = (cls + " form-check-input").strip()
        for name in getattr(self, "errors", {}):
            if name in getattr(self, "fields", {}):
                w = getattr(self, "fields")[name].widget
                cls = w.attrs.get("class", "")
                if "is-invalid" not in cls:
                    w.attrs["class"] = (cls + " is-invalid").strip()


class PasswordConfirmMixin:
    """Add a password confirmation check to cleaned data flow."""

    password_field = "password1"
    confirm_field = "password2"
    mismatch_message = "Passwords do not match."

    def add_error(self, field, error):  # pragma: no cover
        return super().add_error(field, error)  # type: ignore[attr-defined]

    def password_confirm_clean(self, data):
        p = data.get(self.password_field)
        c = data.get(self.confirm_field)
        if p and c and p != c:
            self.add_error(self.confirm_field, self.mismatch_message)
        return data


class OptionalInitialStoreMixin:
    """Validate optional store fields when user opts in."""

    create_flag = "create_store"
    name_field = "store_name"

    def add_error(self, field, error):  # pragma: no cover
        return super().add_error(field, error)  # type: ignore[attr-defined]

    def optional_store_clean(self, data):
        if data.get(self.create_flag):
            try:
                validate_optional_store_name(data.get(self.name_field))
            except forms.ValidationError as e:
                self.add_error(self.name_field, e)
        return data
