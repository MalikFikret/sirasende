from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db import models
from django.utils import timezone

from apps.restaurants.models import Restaurant


class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **fields):
        user = self.model(username=self.model.normalize_username(username), **fields)
        user.set_password(password)  # Stores only a salted hash.
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **fields):
        return self.create_user(username, password, is_superuser=True, **fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Staff member or manager of one restaurant.

    The platform administrator is the only user without a restaurant.
    """

    class Role(models.TextChoices):
        MANAGER = "MANAGER", "Yönetici"
        STAFF = "STAFF", "Personel"

    username_validator = UnicodeUsernameValidator()

    restaurant = models.ForeignKey(
        Restaurant,
        verbose_name="restoran",
        on_delete=models.CASCADE,
        related_name="users",
        null=True,
        blank=True,
    )
    username = models.CharField(
        "kullanıcı adı",
        max_length=150,
        unique=True,
        validators=[username_validator],
        error_messages={"unique": "Bu kullanıcı adı kullanılıyor."},
    )
    full_name = models.CharField("ad soyad", max_length=120)
    email = models.EmailField("e-posta (isteğe bağlı)", null=True, blank=True)
    role = models.CharField("rol", max_length=10, choices=Role.choices, default=Role.STAFF)
    is_active = models.BooleanField("aktif", default=True)
    date_joined = models.DateTimeField("kayıt zamanı", default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "username"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "app_user"
        verbose_name = "kullanıcı"
        verbose_name_plural = "kullanıcılar"
        ordering = ["full_name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=["MANAGER", "STAFF"]), name="ck_user_role"
            ),
            models.CheckConstraint(
                condition=models.Q(is_superuser=True) | models.Q(restaurant__isnull=False),
                name="ck_user_has_restaurant",
            ),
        ]

    def __str__(self):
        return self.full_name or self.username

    @property
    def is_manager(self):
        return self.restaurant_id is not None and self.role == self.Role.MANAGER

    @property
    def is_staff(self):
        """Django admin access: only the platform administrator."""
        return self.is_superuser
