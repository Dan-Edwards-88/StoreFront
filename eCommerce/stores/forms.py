"""Forms for auth, vendor onboarding, products and store styling.

Mixins in ``forms_mixins.py`` keep each form focused on its own logic.
"""

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from .models import (
    Product,
    Store,
    StoreTheme,
    validate_store_name,
    VendorSettings,
)
from .forms_mixins import (
    StyledFieldsMixin,
    PasswordConfirmMixin,
    OptionalInitialStoreMixin,
    MAX_LOGO_SIZE,
    PRODUCT_IMAGE_MAX_SIZE,
)

User = get_user_model()

########################################################################
# Base classes applying styling mixin automatically
########################################################################


class BaseStyledForm(StyledFieldsMixin, forms.Form):
    """Form base that reapplies style classes after validation."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()

    def full_clean(self):
        super().full_clean()
        self._style_fields()


class BaseStyledModelForm(StyledFieldsMixin, forms.ModelForm):
    """ModelForm variant with automatic styling."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()

    def full_clean(self):
        super().full_clean()
        self._style_fields()


########################################################################
# Registration / authentication
########################################################################


class UserRegistrationForm(PasswordConfirmMixin, BaseStyledForm):
    """Public user sign up with duplicate and password checks."""

    username = forms.CharField(max_length=150)
    email = forms.EmailField()
    password1 = forms.CharField(widget=forms.PasswordInput)
    password2 = forms.CharField(widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data.get("username", "")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Username is taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email is already in use.")
        return email

    def clean(self):
        data = super().clean()
        return self.password_confirm_clean(data)


class VendorRegistrationForm(
    PasswordConfirmMixin, OptionalInitialStoreMixin, BaseStyledForm
):
    """New account plus vendor profile and optional first store."""

    username = forms.CharField(max_length=150)
    email = forms.EmailField()
    password1 = forms.CharField(widget=forms.PasswordInput)
    password2 = forms.CharField(widget=forms.PasswordInput)

    vendor_name = forms.CharField(max_length=255, label="Vendor name")
    contact_email = forms.EmailField(label="Vendor contact email")
    phone_number = forms.CharField(max_length=20, required=False)

    # X (Twitter) options
    x_enable = forms.BooleanField(
        required=False,
        initial=True,
        label="Enable X (Twitter) posting",
        help_text="Let this vendor post updates to X.",
    )
    x_connect_now = forms.BooleanField(
        required=False,
        label="Connect X now (requires PIN)",
        help_text="After registering, you'll be sent to connect and paste a PIN.",
    )
    x_post_first_store = forms.BooleanField(
        required=False,
        label="Tweet first store after registration",
        help_text="If you create your first store now, tweet it after connecting.",
    )

    create_store = forms.BooleanField(
        required=False, initial=True, label="Create my first store now"
    )
    store_name = forms.CharField(
        max_length=255,
        required=False,
        help_text="Store URL will be based on this name",
    )

    def clean_username(self):
        username = self.cleaned_data.get("username", "")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Username is taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email is already in use.")
        return email

    def clean(self):
        data = super().clean()
        data = self.password_confirm_clean(data)
        return self.optional_store_clean(data)


class PasswordResetForm(BaseStyledForm):
    """Password reset request (email must exist)."""

    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={"class": "form-control", "autofocus": True}
        ),
    )

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if not User.objects.filter(email=email).exists():
            raise forms.ValidationError(
                "No user is associated with this email address."
            )
        return email


class PasswordResetConfirmForm(PasswordConfirmMixin, BaseStyledForm):
    """Set a new password after token validation."""

    token = forms.CharField(required=True, widget=forms.HiddenInput)
    password = forms.CharField(widget=forms.PasswordInput)
    password_confirm = forms.CharField(widget=forms.PasswordInput)

    # Adjust mixin field names
    password_field = "password"
    confirm_field = "password_confirm"

    def clean(self):
        data = super().clean()
        return self.password_confirm_clean(data)


class LoginForm(BaseStyledForm):
    """Simple username and password login form."""

    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)
    next = forms.CharField(required=False, widget=forms.HiddenInput)


class VendorUpgradeForm(OptionalInitialStoreMixin, BaseStyledForm):
    """Upgrade a user to vendor optionally creating a store."""

    vendor_name = forms.CharField(max_length=255, label="Vendor name")
    contact_email = forms.EmailField(label="Vendor contact email")
    phone_number = forms.CharField(max_length=20, required=False)

    x_enable = forms.BooleanField(
        required=False, initial=True, label="Enable X (Twitter) posting"
    )
    x_connect_now = forms.BooleanField(
        required=False, label="Connect X now (requires PIN)"
    )
    x_post_first_store = forms.BooleanField(
        required=False, label="Tweet new store after upgrade"
    )

    create_store = forms.BooleanField(required=False, initial=True)
    store_name = forms.CharField(max_length=255, required=False)

    def clean(self):
        data = super().clean()
        return self.optional_store_clean(data)


class VendorXSettingsForm(forms.ModelForm):
    class Meta:
        model = VendorSettings
        fields = [
            "x_enabled",
            "post_new_store",
            "post_new_product",
            "x_use_vendor_app",
        ]
        widgets = {
            "x_enabled": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "post_new_store": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "post_new_product": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "x_use_vendor_app": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
        }

    def clean(self):
        data = super().clean()
        # If vendor app is ON but there are no stored creds yet, keep the setting
        # but you’ll fail connect until creds exist. Alternatively, uncomment to hard-enforce:
        # if data.get("x_use_vendor_app") and not (self.instance.x_consumer_key and self.instance.x_consumer_secret):
        #     raise forms.ValidationError("Add your consumer key/secret first.")
        return data


class VendorXCredentialsForm(forms.ModelForm):
    """Write only credentials form never prefilled."""

    class Meta:
        model = VendorSettings
        fields = ["x_consumer_key", "x_consumer_secret"]
        widgets = {
            "x_consumer_key": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": " ",
                    "autocomplete": "off",
                    "spellcheck": "false",
                }
            ),
            "x_consumer_secret": forms.PasswordInput(
                render_value=False,
                attrs={
                    "class": "form-control",
                    "placeholder": " ",
                    "autocomplete": "new-password",
                    "spellcheck": "false",
                },
            ),
        }

    # Demand both on submit
    def clean(self):
        data = super().clean()
        key = (data.get("x_consumer_key") or "").strip()
        sec = (data.get("x_consumer_secret") or "").strip()
        if not key or not sec:
            raise forms.ValidationError(
                "Both Consumer Key and Consumer Secret are required."
            )
        data["x_consumer_key"] = key
        data["x_consumer_secret"] = sec
        return data


class XPinForm(forms.Form):
    pin = forms.CharField(
        max_length=16,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Enter PIN from X"}
        ),
        label="PIN",
    )


class StoreCreateForm(BaseStyledModelForm):
    """Create a store with name validation and logo checks."""

    class Meta:
        model = Store
        fields = ["name", "description", "opening_date", "is_active", "logo"]
        widgets = {
            # class removed where redundant (added by mixin)
            "description": forms.Textarea(attrs={"style": "height: 100px;"}),
            "opening_date": forms.DateInput(attrs={"type": "date"}),
            "logo": forms.ClearableFileInput(attrs={"accept": "image/*"}),
        }

    help_texts = {
        "opening_date": "If set, the store stays closed until this date.",
    }

    def clean_name(self):  # Lowercase uniqueness + reserved check
        name = (self.cleaned_data.get("name") or "").strip()
        # reserved names
        try:
            validate_store_name(name)
        except ValidationError as e:
            # Re-raise as a form.ValidationError for nicer display
            raise forms.ValidationError(e)

        # case-insensitive uniqueness (friendlier than DB error)
        if Store.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError(
                "A store with this name already exists."
            )
        return name

    def clean_logo(self):  # Size + basic image type guard
        f = self.cleaned_data.get("logo")
        if not f:
            return f
        # Size check
        if f.size > MAX_LOGO_SIZE:
            raise forms.ValidationError("Logo must be < 2MB.")
        # Type check (simple)
        if not f.content_type.startswith("image/"):
            raise forms.ValidationError("Please upload an image file.")
        return f


class MultiFileInput(forms.ClearableFileInput):
    """Widget for multi file selection normalizing access pattern."""

    allow_multiple_selected = True

    def value_from_datadict(self, data, files, name):
        if not files:
            return []
        getlist = getattr(files, "getlist", None)
        if callable(getlist):
            try:
                return getlist(name)
            except Exception:
                pass
        single = files.get(name)
        if single:
            return [single]
        return []


class ProductForm(BaseStyledModelForm):
    """Create or update products with optional multi images.

    Images live in ``cleaned_data['images']``; views persist them.
    """

    class MultiImageField(forms.Field):
        """
        Field that collects and validates multiple uploaded images.
        """

        def __init__(self, *args, **kwargs):
            kwargs.setdefault("required", False)
            super().__init__(*args, **kwargs)
            # instantiate widget with multiple file support
            self.widget = MultiFileInput(attrs={"accept": "image/*"})

        def clean(self, value):  # value is list from widget
            value = super().clean(value)
            if not value:
                return []
            cleaned = []
            for f in value:
                if getattr(f, "size", 0) > PRODUCT_IMAGE_MAX_SIZE:
                    raise forms.ValidationError(
                        f"Image {getattr(f, 'name', '(file)')} "
                        "exceeds 5MB limit."
                    )
                if not getattr(f, "content_type", "").startswith("image/"):
                    raise forms.ValidationError(
                        f"File {getattr(f, 'name', '(file)')} is not an image."
                    )
                cleaned.append(f)
            return cleaned

    images = MultiImageField(
        help_text=(
            "Upload one or more images (each <5MB). First becomes primary "
            "unless you choose another later."
        )
    )

    def __init__(self, *args, **kwargs):
        self.store = kwargs.pop("store", None)
        super().__init__(*args, **kwargs)

    def clean_sku(self):
        sku = (self.cleaned_data.get("sku") or "").strip()
        if not sku:
            raise forms.ValidationError("SKU is required.")
        qs = Product.objects.all()
        if self.store is not None:
            # enforce per-store uniqueness
            qs = qs.filter(store=self.store)
        if self.instance and self.instance.pk:
            # allow unchanged on edit
            qs = qs.exclude(pk=self.instance.pk)
        if qs.filter(sku__iexact=sku).exists():
            raise forms.ValidationError(
                "A product with this SKU already exists."
            )
        return sku

    class Meta:
        model = Product
        fields = ["name", "sku", "price", "stock", "is_active", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": " "}),
            "sku": forms.TextInput(attrs={"placeholder": " "}),
            "price": forms.NumberInput(
                attrs={"placeholder": " ", "step": "0.01", "min": "0"}
            ),
            "stock": forms.NumberInput(attrs={"placeholder": " ", "min": "0"}),
            "description": forms.Textarea(
                attrs={"placeholder": " ", "style": "height: 120px"}
            ),
        }


########################################################################
# Store settings / theme editing
########################################################################
class StoreStyleForm(BaseStyledModelForm):
    """General store settings form (excludes theme palette)."""

    class Meta:
        model = Store
        fields = [
            "name",
            "description",
            "opening_date",
            "logo",
            "banner_image",
            "banner_title",
            "banner_subtitle",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"style": "height: 100px;"}),
            "opening_date": forms.DateInput(attrs={"type": "date"}),
        }


# === Theme form (no manual accent) ===
class ColorInput(forms.TextInput):
    """HTML5 color input with styling class applied."""

    input_type = "color"

    def __init__(self, *args, **kwargs):
        attrs = kwargs.setdefault("attrs", {})
        attrs.setdefault("class", "form-control form-control-color")
        super().__init__(*args, **kwargs)


class StoreThemeForm(BaseStyledModelForm):
    """Theme customization (colors / typography / layout)."""

    class Meta:
        model = StoreTheme
        fields = [
            "preset",
            "nav_bg",
            "nav_text",
            "show_name_in_navbar",
            "color_bg",
            "color_surface",
            "color_text",
            "color_muted",
            "color_primary",
            "color_secondary",
            "font_body",
            "font_heading",
            "radius",
            "shadow",
            "container",
            "custom_css",
        ]
        widgets = {
            "preset": forms.Select(
                attrs={"class": "form-select", "id": "preset"}
            ),
            "nav_bg": ColorInput(),
            "nav_text": ColorInput(),
            "show_name_in_navbar": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "color_bg": ColorInput(),
            "color_surface": ColorInput(),
            "color_text": ColorInput(),
            "color_muted": ColorInput(),
            "color_primary": ColorInput(),
            "color_secondary": ColorInput(),
            "font_body": forms.TextInput(
                attrs={"placeholder": "Inter", "id": "fontBody"}
            ),
            "font_heading": forms.TextInput(
                attrs={"placeholder": "Inter", "id": "fontHeading"}
            ),
            "radius": forms.Select(
                attrs={"class": "form-select", "id": "radius"}
            ),
            "shadow": forms.Select(
                attrs={"class": "form-select", "id": "shadow"}
            ),
            "container": forms.Select(
                attrs={"class": "form-select", "id": "container"}
            ),
            "custom_css": forms.Textarea(attrs={"style": "height: 100px;"}),
        }


class ReviewForm(BaseStyledForm):
    """Product review (rating with optional comment)."""

    STAR_CHOICES = [
        (i, f"{i} Star" if i == 1 else f"{i} Stars") for i in range(1, 6)
    ]
    rating = forms.ChoiceField(choices=STAR_CHOICES, widget=forms.RadioSelect)
    comment = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 4}), required=False
    )


class RemoveStoreForm(BaseStyledForm):
    """Safety confirmation form for deleting a store."""

    confirm_name = forms.CharField(
        label="Type store name to confirm", max_length=255
    )
    ack = forms.BooleanField(
        label=(
            "I understand this will permanently delete the store and its data."
        ),
        required=True,
    )

    def __init__(self, *args, **kwargs):
        self.store = kwargs.pop("store", None)
        super().__init__(*args, **kwargs)

    def clean_confirm_name(self):  # Must exactly match store name
        name = self.cleaned_data.get("confirm_name", "").strip()
        if self.store and name != self.store.name:
            raise forms.ValidationError("Name does not match store.")
        return name
