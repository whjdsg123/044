from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Paper, PaperVersion


class PaperVersionInline(admin.TabularInline):
    """Inline for paper versions in paper admin."""
    model = PaperVersion
    extra = 0
    readonly_fields = ['version_number', 'pdf_file', 'file_size_mb', 'created_by', 'created_at']
    fields = ['version_number', 'pdf_file', 'file_size_mb', 'notes', 'created_by', 'created_at']


class AuthorFilter(admin.SimpleListFilter):
    """Filter to show papers where the user is an author."""
    title = _('作者')
    parameter_name = 'author'

    def lookups(self, request, model_admin):
        users = set()
        for paper in Paper.objects.all():
            for author in paper.authors.all():
                users.add(author)
        return [(user.id, str(user)) for user in users]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(authors__id=self.value())
        return queryset


@admin.register(Paper)
class PaperAdmin(admin.ModelAdmin):
    """Admin interface for Paper model."""
    
    list_display = [
        'title', 'conference', 'status', 'corresponding_author',
        'version_count', 'has_final_version', 'submitted_at', 'created_at'
    ]
    list_filter = ['status', 'conference', AuthorFilter, 'created_at']
    search_fields = ['title', 'abstract', 'keywords']
    readonly_fields = [
        'created_at', 'updated_at', 'submitted_at',
        'final_version_submitted_at'
    ]
    filter_horizontal = ['authors']
    date_hierarchy = 'created_at'
    inlines = [PaperVersionInline]
    
    fieldsets = (
        (_('基本信息'), {
            'fields': ('conference', 'title', 'abstract', 'keywords')
        }),
        (_('作者信息'), {
            'fields': ('authors', 'corresponding_author')
        }),
        (_('状态信息'), {
            'fields': ('status',)
        }),
        (_('终稿信息'), {
            'fields': ('final_version_pdf', 'final_version_notes', 'final_version_submitted_at'),
            'classes': ('collapse',),
        }),
        (_('系统信息'), {
            'fields': ('created_at', 'updated_at', 'submitted_at')
        }),
    )
    
    def has_final_version(self, obj):
        return obj.final_version_pdf is not None
    has_final_version.short_description = _('有终稿')
    has_final_version.boolean = True
    
    actions = [
        'mark_as_submitted', 'mark_as_under_review', 
        'mark_as_accepted', 'mark_as_rejected',
        'mark_as_minor_revision', 'mark_as_major_revision'
    ]
    
    @admin.action(description=_('标记为已提交'))
    def mark_as_submitted(self, request, queryset):
        queryset.update(status=Paper.Status.SUBMITTED)
    
    @admin.action(description=_('标记为审稿中'))
    def mark_as_under_review(self, request, queryset):
        queryset.update(status=Paper.Status.UNDER_REVIEW)
    
    @admin.action(description=_('标记为已接收'))
    def mark_as_accepted(self, request, queryset):
        queryset.update(status=Paper.Status.ACCEPTED)
    
    @admin.action(description=_('标记为已拒绝'))
    def mark_as_rejected(self, request, queryset):
        queryset.update(status=Paper.Status.REJECTED)
    
    @admin.action(description=_('标记为小修后接收'))
    def mark_as_minor_revision(self, request, queryset):
        queryset.update(status=Paper.Status.ACCEPTED_WITH_MINOR)
    
    @admin.action(description=_('标记为大修后接收'))
    def mark_as_major_revision(self, request, queryset):
        queryset.update(status=Paper.Status.ACCEPTED_WITH_MAJOR)


@admin.register(PaperVersion)
class PaperVersionAdmin(admin.ModelAdmin):
    """Admin interface for PaperVersion model."""
    
    list_display = [
        'paper', 'version_number', 'filename', 'file_size_mb',
        'created_by', 'created_at'
    ]
    list_filter = ['created_at', 'created_by']
    search_fields = ['paper__title', 'notes']
    readonly_fields = ['version_number', 'created_at', 'file_size']
