from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Review, ReviewScore, Decision, Notification


class ReviewScoreInline(admin.TabularInline):
    """Inline for review scores in review admin."""
    model = ReviewScore
    extra = 0
    fields = ['criteria', 'score', 'comments']
    readonly_fields = ['criteria']


class ReviewerFilter(admin.SimpleListFilter):
    """Filter to show reviews by reviewer."""
    title = _('审稿人')
    parameter_name = 'reviewer'

    def lookups(self, request, model_admin):
        from accounts.models import User
        reviewers = User.objects.filter(role=User.Role.REVIEWER)
        return [(r.id, str(r)) for r in reviewers]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(reviewer__id=self.value())
        return queryset


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    """Admin interface for Review model."""
    
    list_display = [
        'paper', 'reviewer', 'status', 'recommendation',
        'overall_score', 'created_at', 'submitted_at'
    ]
    list_filter = [
        'status', 'recommendation', 'created_at', 'submitted_at',
        ReviewerFilter
    ]
    search_fields = [
        'paper__title', 'reviewer__email', 'reviewer__first_name',
        'comments_to_authors', 'comments_to_chairs'
    ]
    readonly_fields = [
        'created_at', 'updated_at', 'submitted_at', 'overall_score'
    ]
    date_hierarchy = 'created_at'
    inlines = [ReviewScoreInline]
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('assignment', 'paper', 'reviewer')
        }),
        (_('状态信息'), {
            'fields': ('status', 'recommendation', 'overall_score')
        }),
        (_('审稿意见'), {
            'fields': ('comments_to_authors', 'comments_to_chairs')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at', 'submitted_at')
        }),
    )
    
    actions = ['mark_submitted', 'mark_viewed']
    
    @admin.action(description=_('标记为已提交'))
    def mark_submitted(self, request, queryset):
        from django.utils import timezone
        queryset.update(
            status=Review.Status.SUBMITTED,
            submitted_at=timezone.now()
        )
    
    @admin.action(description=_('标记为已查看'))
    def mark_viewed(self, request, queryset):
        queryset.update(status=Review.Status.VIEWED)


@admin.register(ReviewScore)
class ReviewScoreAdmin(admin.ModelAdmin):
    """Admin interface for ReviewScore model."""
    
    list_display = ['review', 'criteria', 'score']
    list_filter = ['criteria']
    search_fields = ['review__paper__title', 'comments']


@admin.register(Decision)
class DecisionAdmin(admin.ModelAdmin):
    """Admin interface for Decision model."""
    
    list_display = [
        'paper', 'decision', 'made_by', 'is_notified',
        'final_version_deadline', 'created_at'
    ]
    list_filter = ['decision', 'is_notified', 'created_at']
    search_fields = ['paper__title', 'comments']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('paper', 'decision', 'made_by')
        }),
        (_('决定信息'), {
            'fields': ('comments', 'is_notified', 'final_version_deadline')
        }),
        (_('时间信息'), {
            'fields': ('created_at',)
        }),
    )
    
    actions = ['mark_notified', 'mark_unnotified']
    
    @admin.action(description=_('标记为已通知'))
    def mark_notified(self, request, queryset):
        queryset.update(is_notified=True)
    
    @admin.action(description=_('标记为未通知'))
    def mark_unnotified(self, request, queryset):
        queryset.update(is_notified=False)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Admin interface for Notification model."""
    
    list_display = [
        'title', 'recipient', 'notification_type',
        'paper', 'is_read', 'sent_at'
    ]
    list_filter = ['notification_type', 'is_read', 'sent_at']
    search_fields = ['title', 'message', 'recipient__email']
    readonly_fields = ['sent_at']
    date_hierarchy = 'sent_at'
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('recipient', 'paper', 'notification_type')
        }),
        (_('消息内容'), {
            'fields': ('title', 'message')
        }),
        (_('状态信息'), {
            'fields': ('is_read',)
        }),
        (_('时间信息'), {
            'fields': ('sent_at',)
        }),
    )
    
    actions = ['mark_read', 'mark_unread']
    
    @admin.action(description=_('标记为已读'))
    def mark_read(self, request, queryset):
        queryset.update(is_read=True)
    
    @admin.action(description=_('标记为未读'))
    def mark_unread(self, request, queryset):
        queryset.update(is_read=False)
