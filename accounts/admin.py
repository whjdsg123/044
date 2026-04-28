from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin interface for User model."""
    
    list_display = [
        'email', 'first_name', 'last_name', 'role', 
        'affiliation', 'is_active', 'is_verified', 'date_joined'
    ]
    list_filter = ['role', 'is_active', 'is_verified', 'date_joined']
    search_fields = ['email', 'first_name', 'last_name', 'affiliation']
    ordering = ['-date_joined']
    readonly_fields = ['last_login', 'date_joined']
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('email', 'password')
        }),
        (_('个人信息'), {
            'fields': ('first_name', 'last_name', 'affiliation', 'research_areas', 'bio')
        }),
        (_('权限信息'), {
            'fields': ('role', 'is_active', 'is_verified', 'is_staff', 'is_superuser', 'groups', 'user_permissions')
        }),
        (_('重要日期'), {
            'fields': ('last_login', 'date_joined')
        }),
    )
    
    add_fieldsets = (
        (_('创建用户'), {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'password1', 'password2', 'role', 'affiliation')
        }),
    )
    
    actions = ['make_verified', 'make_unverified', 'assign_reviewer_role', 'assign_area_chair_role', 'assign_program_chair_role']
    
    @admin.action(description=_('标记为已验证'))
    def make_verified(self, request, queryset):
        queryset.update(is_verified=True)
    
    @admin.action(description=_('标记为未验证'))
    def make_unverified(self, request, queryset):
        queryset.update(is_verified=False)
    
    @admin.action(description=_('分配审稿人角色'))
    def assign_reviewer_role(self, request, queryset):
        queryset.update(role=User.Role.REVIEWER)
    
    @admin.action(description=_('分配领域主席角色'))
    def assign_area_chair_role(self, request, queryset):
        queryset.update(role=User.Role.AREA_CHAIR)
    
    @admin.action(description=_('分配程序委员会主席角色'))
    def assign_program_chair_role(self, request, queryset):
        queryset.update(role=User.Role.PROGRAM_CHAIR)
