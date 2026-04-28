from django.contrib.auth.forms import UserCreationForm, UserChangeForm, AuthenticationForm
from django import forms
from django.utils.translation import gettext_lazy as _

from .models import User


class UserRegistrationForm(UserCreationForm):
    """Form for user registration."""
    
    class Meta:
        model = User
        fields = [
            'email', 'first_name', 'last_name', 
            'password1', 'password2', 'affiliation', 
            'research_areas', 'bio'
        ]
        labels = {
            'email': _('电子邮箱'),
            'first_name': _('名'),
            'last_name': _('姓'),
            'affiliation': _('所属机构'),
            'research_areas': _('研究领域'),
            'bio': _('个人简介'),
        }
        widgets = {
            'research_areas': forms.Textarea(attrs={'rows': 3}),
            'bio': forms.Textarea(attrs={'rows': 3}),
        }


class UserUpdateForm(UserChangeForm):
    """Form for updating user profile."""
    
    password = None
    
    class Meta:
        model = User
        fields = [
            'first_name', 'last_name', 'affiliation', 
            'research_areas', 'bio'
        ]
        widgets = {
            'research_areas': forms.Textarea(attrs={'rows': 3}),
            'bio': forms.Textarea(attrs={'rows': 3}),
        }


class CustomLoginForm(AuthenticationForm):
    """Custom login form with email as username."""
    
    username = forms.EmailField(
        label=_('电子邮箱'),
        widget=forms.EmailInput(attrs={'autofocus': True})
    )
    
    error_messages = {
        'invalid_login': _(
            "请输入正确的电子邮箱和密码。注意密码区分大小写。"
        ),
        'inactive': _("此账户已被禁用。"),
    }
