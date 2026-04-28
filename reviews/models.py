from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings

from conferences.models import Conference, ReviewCriteria
from papers.models import Paper
from assignments.models import PaperAssignment


class Review(models.Model):
    """
    Review model for reviewer submissions.
    
    Each review includes:
    - Scoring against each criteria in the review template
    - Text comments for authors
    - Confidential comments for chairs
    - Overall recommendation
    """
    
    class Recommendation(models.TextChoices):
        STRONG_ACCEPT = 'STRONG_ACCEPT', _('强烈接收')
        ACCEPT = 'ACCEPT', _('接收')
        WEAK_ACCEPT = 'WEAK_ACCEPT', _('弱接收')
        BORDERLINE = 'BORDERLINE', _('待定')
        WEAK_REJECT = 'WEAK_REJECT', _('弱拒绝')
        REJECT = 'REJECT', _('拒绝')
        STRONG_REJECT = 'STRONG_REJECT', _('强烈拒绝')

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', _('草稿')
        SUBMITTED = 'SUBMITTED', _('已提交')
        VIEWED = 'VIEWED', _('已查看')

    assignment = models.OneToOneField(
        PaperAssignment,
        on_delete=models.CASCADE,
        related_name='review',
        verbose_name=_('分配任务')
    )
    paper = models.ForeignKey(
        Paper,
        on_delete=models.CASCADE,
        related_name='reviews',
        verbose_name=_('论文')
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='reviews',
        verbose_name=_('审稿人')
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name=_('状态')
    )
    recommendation = models.CharField(
        max_length=20,
        choices=Recommendation.choices,
        blank=True,
        null=True,
        verbose_name=_('推荐意见')
    )
    overall_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_('总分')
    )
    comments_to_authors = models.TextField(
        blank=True,
        verbose_name=_('给作者的意见')
    )
    comments_to_chairs = models.TextField(
        blank=True,
        verbose_name=_('给主席的保密意见')
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('创建时间')
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name=_('更新时间')
    )
    submitted_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('提交时间')
    )

    class Meta:
        verbose_name = _('审稿意见')
        verbose_name_plural = _('审稿意见')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['paper', 'status']),
            models.Index(fields=['reviewer', 'status']),
            models.Index(fields=['recommendation']),
        ]

    def __str__(self):
        return f'{self.reviewer} - {self.paper.title[:30]}...'

    def calculate_overall_score(self):
        """Calculate the weighted overall score based on criteria scores."""
        scores = self.scores.all()
        if not scores:
            return None
        
        total_weight = 0
        weighted_sum = 0
        
        for score in scores:
            if score.score is not None:
                criteria = score.criteria
                weight = float(criteria.weight)
                total_weight += weight
                weighted_sum += float(score.score) * weight
        
        if total_weight == 0:
            return None
        
        return weighted_sum / total_weight

    def save(self, *args, **kwargs):
        """Update overall score when saving."""
        if self.pk:
            self.overall_score = self.calculate_overall_score()
        super().save(*args, **kwargs)


class ReviewScore(models.Model):
    """
    Review score for individual criteria.
    
    Each criteria in the review template gets a score and optional comments.
    """
    
    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name='scores',
        verbose_name=_('审稿意见')
    )
    criteria = models.ForeignKey(
        ReviewCriteria,
        on_delete=models.PROTECT,
        related_name='review_scores',
        verbose_name=_('评分项')
    )
    score = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name=_('得分')
    )
    comments = models.TextField(
        blank=True,
        verbose_name=_('说明')
    )

    class Meta:
        verbose_name = _('单项评分')
        verbose_name_plural = _('单项评分')
        constraints = [
            models.UniqueConstraint(
                fields=['review', 'criteria'],
                name='unique_score_per_review_criteria'
            ),
        ]

    def __str__(self):
        return f'{self.criteria.name}: {self.score}'


class Decision(models.Model):
    """
    Decision model for final paper decisions.
    
    Only program chairs can make final decisions:
    - ACCEPT: Paper is accepted
    - ACCEPT_WITH_MINOR: Accepted with minor revisions
    - ACCEPT_WITH_MAJOR: Accepted with major revisions
    - REJECT: Paper is rejected
    """
    
    class DecisionType(models.TextChoices):
        ACCEPT = 'ACCEPT', _('接收')
        ACCEPT_WITH_MINOR = 'ACCEPTED_WITH_MINOR', _('小修后接收')
        ACCEPT_WITH_MAJOR = 'ACCEPTED_WITH_MAJOR', _('大修后接收')
        REJECT = 'REJECT', _('拒绝')

    paper = models.OneToOneField(
        Paper,
        on_delete=models.CASCADE,
        related_name='decision',
        verbose_name=_('论文')
    )
    decision = models.CharField(
        max_length=30,
        choices=DecisionType.choices,
        verbose_name=_('决定')
    )
    made_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='made_decisions',
        verbose_name=_('决策人')
    )
    comments = models.TextField(
        verbose_name=_('决定说明')
    )
    is_notified = models.BooleanField(
        default=False,
        verbose_name=_('是否已通知作者')
    )
    final_version_deadline = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('终稿截止日期')
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('创建时间')
    )

    class Meta:
        verbose_name = _('最终决定')
        verbose_name_plural = _('最终决定')
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.paper.title[:30]}... - {self.get_decision_display()}'


class Notification(models.Model):
    """
    Notification model for system notifications.
    
    Notifications can be sent to:
    - Authors: When paper status changes, decision made, etc.
    - Reviewers: When assigned a paper, when review period starts/ends
    - Area Chairs: When assigned papers, when reviews are submitted
    - Program Chairs: System notifications
    """
    
    class NotificationType(models.TextChoices):
        PAPER_SUBMITTED = 'PAPER_SUBMITTED', _('论文已提交')
        PAPER_ASSIGNED = 'PAPER_ASSIGNED', _('论文已分配')
        REVIEW_INVITATION = 'REVIEW_INVITATION', _('审稿邀请')
        REVIEW_SUBMITTED = 'REVIEW_SUBMITTED', _('审稿已提交')
        DECISION_MADE = 'DECISION_MADE', _('结果已公布')
        REMINDER = 'REMINDER', _('提醒')
        SYSTEM = 'SYSTEM', _('系统通知')

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name=_('接收人')
    )
    paper = models.ForeignKey(
        Paper,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications',
        verbose_name=_('相关论文')
    )
    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM,
        verbose_name=_('通知类型')
    )
    title = models.CharField(
        max_length=200,
        verbose_name=_('标题')
    )
    message = models.TextField(
        verbose_name=_('消息内容')
    )
    is_read = models.BooleanField(
        default=False,
        verbose_name=_('是否已读')
    )
    sent_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('发送时间')
    )

    class Meta:
        verbose_name = _('通知')
        verbose_name_plural = _('通知')
        ordering = ['-sent_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['notification_type']),
        ]

    def __str__(self):
        return f'{self.title} - {self.recipient}'
