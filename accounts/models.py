from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    """Custom user manager for User model with email as unique identifier."""
    
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError(_('The Email field must be set'))
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError(_('Superuser must have is_staff=True.'))
        if extra_fields.get('is_superuser') is not True:
            raise ValueError(_('Superuser must have is_superuser=True.'))

        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    """
    Custom user model with role-based permissions for the conference review system.
    
    Roles:
    - AUTHOR: Can submit and manage papers
    - REVIEWER: Can review assigned papers
    - AREA_CHAIR: Can assign papers to reviewers in their area
    - PROGRAM_CHAIR: Full control over conference, can make final decisions
    """
    
    class Role(models.TextChoices):
        AUTHOR = 'AUTHOR', _('投稿者')
        REVIEWER = 'REVIEWER', _('审稿人')
        AREA_CHAIR = 'AREA_CHAIR', _('领域主席')
        PROGRAM_CHAIR = 'PROGRAM_CHAIR', _('程序委员会主席')

    username = None
    email = models.EmailField(_('email address'), unique=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.AUTHOR,
        verbose_name=_('角色')
    )
    affiliation = models.CharField(
        max_length=200,
        blank=True,
        verbose_name=_('所属机构')
    )
    research_areas = models.TextField(
        blank=True,
        verbose_name=_('研究领域')
    )
    bio = models.TextField(
        blank=True,
        verbose_name=_('个人简介')
    )
    is_verified = models.BooleanField(
        default=False,
        verbose_name=_('是否已验证')
    )

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    objects = UserManager()

    class Meta:
        verbose_name = _('用户')
        verbose_name_plural = _('用户')
        ordering = ['-date_joined']

    def __str__(self):
        return f'{self.get_full_name()} ({self.email})'

    def get_full_name(self):
        return f'{self.first_name} {self.last_name}'.strip() or self.email

    @property
    def is_author(self):
        return self.role == self.Role.AUTHOR

    @property
    def is_reviewer(self):
        return self.role == self.Role.REVIEWER

    @property
    def is_area_chair(self):
        return self.role == self.Role.AREA_CHAIR

    @property
    def is_program_chair(self):
        return self.role == self.Role.PROGRAM_CHAIR
