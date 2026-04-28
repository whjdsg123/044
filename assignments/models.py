from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings

from conferences.models import Conference
from papers.models import Paper


class PaperAssignment(models.Model):
    """
    Paper assignment model for managing paper assignments.
    
    Two types of assignments:
    1. AREA_CHAIR: Program chair assigns paper to an area chair
    2. REVIEWER: Area chair assigns paper to reviewers (at least 2)
    """
    
    class AssignmentType(models.TextChoices):
        AREA_CHAIR = 'AREA_CHAIR', _('领域主席')
        REVIEWER = 'REVIEWER', _('审稿人')

    class Status(models.TextChoices):
        PENDING = 'PENDING', _('待接受')
        ACCEPTED = 'ACCEPTED', _('已接受')
        DECLINED = 'DECLINED', _('已拒绝')
        COMPLETED = 'COMPLETED', _('已完成')

    paper = models.ForeignKey(
        Paper,
        on_delete=models.CASCADE,
        related_name='assignments',
        verbose_name=_('论文')
    )
    assignment_type = models.CharField(
        max_length=20,
        choices=AssignmentType.choices,
        verbose_name=_('分配类型')
    )
    area_chair = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='area_chair_assignments',
        verbose_name=_('领域主席')
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewer_assignments',
        verbose_name=_('审稿人')
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        verbose_name=_('状态')
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='made_assignments',
        verbose_name=_('分配人')
    )
    assigned_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('分配时间')
    )
    responded_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('响应时间')
    )
    notes = models.TextField(
        blank=True,
        verbose_name=_('备注')
    )

    class Meta:
        verbose_name = _('论文分配')
        verbose_name_plural = _('论文分配')
        ordering = ['-assigned_at']
        indexes = [
            models.Index(fields=['paper', 'assignment_type', 'status']),
            models.Index(fields=['area_chair', 'status']),
            models.Index(fields=['reviewer', 'status']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['paper', 'area_chair'],
                condition=models.Q(assignment_type='AREA_CHAIR'),
                name='unique_area_chair_per_paper'
            ),
            models.UniqueConstraint(
                fields=['paper', 'reviewer'],
                condition=models.Q(assignment_type='REVIEWER'),
                name='unique_reviewer_per_paper'
            ),
        ]

    def __str__(self):
        if self.assignment_type == self.AssignmentType.AREA_CHAIR:
            return f'{self.paper.title[:30]}... -> 领域主席: {self.area_chair}'
        return f'{self.paper.title[:30]}... -> 审稿人: {self.reviewer}'

    def get_assigned_user(self):
        """Get the user who is assigned (area chair or reviewer)."""
        if self.assignment_type == self.AssignmentType.AREA_CHAIR:
            return self.area_chair
        return self.reviewer

    @property
    def assigned_user(self):
        return self.get_assigned_user()


class ConflictOfInterest(models.Model):
    """
    Conflict of interest model for detecting and recording conflicts.
    
    Types of conflicts:
    - Same institution: Reviewer and author are from the same institution
    - Recent collaboration: Reviewer and author have collaborated in recent years
    - Advisor-advisee: Reviewer is advisor of author or vice versa
    - Family relation: Reviewer and author are family members
    - Other: Other conflict types
    """
    
    class ConflictType(models.TextChoices):
        SAME_INSTITUTION = 'SAME_INSTITUTION', _('同一机构')
        RECENT_COLLABORATION = 'RECENT_COLLABORATION', _('近期合作')
        ADVISOR_ADVISEE = 'ADVISOR_ADVISEE', _('师生关系')
        FAMILY = 'FAMILY', _('亲属关系')
        PERSONAL = 'PERSONAL', _('个人关系')
        FINANCIAL = 'FINANCIAL', _('经济利益')
        OTHER = 'OTHER', _('其他')

    paper = models.ForeignKey(
        Paper,
        on_delete=models.CASCADE,
        related_name='conflicts',
        verbose_name=_('论文')
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reported_conflicts',
        verbose_name=_('涉及用户')
    )
    conflict_type = models.CharField(
        max_length=30,
        choices=ConflictType.choices,
        default=ConflictType.OTHER,
        verbose_name=_('冲突类型')
    )
    description = models.TextField(
        blank=True,
        verbose_name=_('冲突描述')
    )
    detected_automatically = models.BooleanField(
        default=False,
        verbose_name=_('是否自动检测')
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reported_conflicts_by',
        verbose_name=_('报告人')
    )
    is_resolved = models.BooleanField(
        default=False,
        verbose_name=_('是否已解决')
    )
    resolution_notes = models.TextField(
        blank=True,
        verbose_name=_('解决说明')
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('创建时间')
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name=_('更新时间')
    )

    class Meta:
        verbose_name = _('利益冲突')
        verbose_name_plural = _('利益冲突')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['paper', 'user']),
            models.Index(fields=['is_resolved']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['paper', 'user'],
                name='unique_conflict_per_paper_user'
            ),
        ]

    def __str__(self):
        return f'{self.user} - {self.paper.title[:30]}... ({self.get_conflict_type_display()})'
