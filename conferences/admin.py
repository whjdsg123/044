from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Conference, ReviewTemplate, ReviewCriteria


class ReviewCriteriaInline(admin.TabularInline):
    """Inline for review criteria in review template admin."""
    model = ReviewCriteria
    extra = 1
    fields = ['name', 'description', 'max_score', 'weight', 'order', 'is_required']


@admin.register(Conference)
class ConferenceAdmin(admin.ModelAdmin):
    """Admin interface for Conference model."""
    
    list_display = [
        'name', 'short_name', 'status', 'submission_deadline',
        'review_deadline', 'decision_date', 'is_blind_review',
        'created_by', 'created_at'
    ]
    list_filter = ['status', 'is_blind_review', 'created_at']
    search_fields = ['name', 'short_name', 'description']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('name', 'short_name', 'description', 'created_by')
        }),
        (_('日期设置'), {
            'fields': ('submission_deadline', 'review_deadline', 'decision_date')
        }),
        (_('状态设置'), {
            'fields': ('status', 'is_blind_review')
        }),
        (_('系统信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    actions = ['open_submission', 'close_submission', 'start_reviewing', 'make_decision']
    
    @admin.action(description=_('开放投稿'))
    def open_submission(self, request, queryset):
        queryset.update(status=Conference.Status.SUBMISSION_OPEN)
    
    @admin.action(description=_('关闭投稿'))
    def close_submission(self, request, queryset):
        queryset.update(status=Conference.Status.SUBMISSION_CLOSED)
    
    @admin.action(description=_('开始审稿'))
    def start_reviewing(self, request, queryset):
        queryset.update(status=Conference.Status.REVIEWING)
    
    @admin.action(description=_('已出结果'))
    def make_decision(self, request, queryset):
        queryset.update(status=Conference.Status.DECISION_MADE)


@admin.register(ReviewTemplate)
class ReviewTemplateAdmin(admin.ModelAdmin):
    """Admin interface for ReviewTemplate model."""
    
    list_display = ['name', 'conference', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'conference__name', 'conference__short_name']
    readonly_fields = ['created_at', 'updated_at']
    inlines = [ReviewCriteriaInline]
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('conference', 'name', 'instructions')
        }),
        (_('状态'), {
            'fields': ('is_active',)
        }),
        (_('系统信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(ReviewCriteria)
class ReviewCriteriaAdmin(admin.ModelAdmin):
    """Admin interface for ReviewCriteria model."""
    
    list_display = ['name', 'template', 'max_score', 'weight', 'order', 'is_required']
    list_filter = ['is_required', 'template']
    search_fields = ['name', 'description']
