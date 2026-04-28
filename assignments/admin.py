from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import PaperAssignment, ConflictOfInterest


class AreaChairFilter(admin.SimpleListFilter):
    """Filter to show assignments by area chair."""
    title = _('领域主席')
    parameter_name = 'area_chair'

    def lookups(self, request, model_admin):
        from accounts.models import User
        area_chairs = User.objects.filter(role=User.Role.AREA_CHAIR)
        return [(ac.id, str(ac)) for ac in area_chairs]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(area_chair__id=self.value())
        return queryset


class ReviewerFilter(admin.SimpleListFilter):
    """Filter to show assignments by reviewer."""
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


@admin.register(PaperAssignment)
class PaperAssignmentAdmin(admin.ModelAdmin):
    """Admin interface for PaperAssignment model."""
    
    list_display = [
        'paper', 'assignment_type', 'area_chair', 'reviewer',
        'status', 'assigned_by', 'assigned_at', 'responded_at'
    ]
    list_filter = [
        'assignment_type', 'status', 'assigned_at', 'responded_at',
        AreaChairFilter, ReviewerFilter
    ]
    search_fields = [
        'paper__title', 'area_chair__email', 'area_chair__first_name',
        'reviewer__email', 'reviewer__first_name', 'notes'
    ]
    readonly_fields = ['assigned_at', 'responded_at']
    date_hierarchy = 'assigned_at'
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('paper', 'assignment_type')
        }),
        (_('分配信息'), {
            'fields': ('area_chair', 'reviewer')
        }),
        (_('状态信息'), {
            'fields': ('status', 'assigned_by', 'notes')
        }),
        (_('时间信息'), {
            'fields': ('assigned_at', 'responded_at')
        }),
    )
    
    actions = ['accept_assignment', 'decline_assignment', 'mark_completed']
    
    @admin.action(description=_('标记为已接受'))
    def accept_assignment(self, request, queryset):
        from django.utils import timezone
        queryset.update(status=PaperAssignment.Status.ACCEPTED, responded_at=timezone.now())
    
    @admin.action(description=_('标记为已拒绝'))
    def decline_assignment(self, request, queryset):
        from django.utils import timezone
        queryset.update(status=PaperAssignment.Status.DECLINED, responded_at=timezone.now())
    
    @admin.action(description=_('标记为已完成'))
    def mark_completed(self, request, queryset):
        queryset.update(status=PaperAssignment.Status.COMPLETED)


@admin.register(ConflictOfInterest)
class ConflictOfInterestAdmin(admin.ModelAdmin):
    """Admin interface for ConflictOfInterest model."""
    
    list_display = [
        'paper', 'user', 'conflict_type', 'detected_automatically',
        'is_resolved', 'created_at'
    ]
    list_filter = [
        'conflict_type', 'detected_automatically', 'is_resolved',
        'created_at'
    ]
    search_fields = [
        'paper__title', 'user__email', 'user__first_name',
        'description', 'resolution_notes'
    ]
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('paper', 'user')
        }),
        (_('冲突信息'), {
            'fields': ('conflict_type', 'description', 'detected_automatically', 'reported_by')
        }),
        (_('解决信息'), {
            'fields': ('is_resolved', 'resolution_notes')
        }),
        (_('时间信息'), {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    actions = ['mark_resolved', 'mark_unresolved']
    
    @admin.action(description=_('标记为已解决'))
    def mark_resolved(self, request, queryset):
        queryset.update(is_resolved=True)
    
    @admin.action(description=_('标记为未解决'))
    def mark_unresolved(self, request, queryset):
        queryset.update(is_resolved=False)
