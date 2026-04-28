from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings


class Conference(models.Model):
    """
    Conference model representing an academic conference.
    
    Program chairs can create conferences and set:
    - Submission deadline
    - Review deadline
    - Decision date
    - Whether it's a blind review
    - Review criteria template
    """
    
    class Status(models.TextChoices):
        PLANNING = 'PLANNING', _('规划中')
        SUBMISSION_OPEN = 'SUBMISSION_OPEN', _('投稿开放')
        SUBMISSION_CLOSED = 'SUBMISSION_CLOSED', _('投稿已截止')
        REVIEWING = 'REVIEWING', _('审稿中')
        DECISION_MADE = 'DECISION_MADE', _('已出结果')
        COMPLETED = 'COMPLETED', _('已完成')

    name = models.CharField(
        max_length=200,
        verbose_name=_('会议名称')
    )
    short_name = models.CharField(
        max_length=50,
        verbose_name=_('会议简称')
    )
    description = models.TextField(
        blank=True,
        verbose_name=_('会议描述')
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNING,
        verbose_name=_('会议状态')
    )
    submission_deadline = models.DateTimeField(
        verbose_name=_('投稿截止日期')
    )
    review_deadline = models.DateTimeField(
        verbose_name=_('审稿截止日期')
    )
    decision_date = models.DateTimeField(
        verbose_name=_('结果公布日期')
    )
    is_blind_review = models.BooleanField(
        default=True,
        verbose_name=_('是否盲审')
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_conferences',
        verbose_name=_('创建者')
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
        verbose_name = _('会议')
        verbose_name_plural = _('会议')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['submission_deadline']),
        ]

    def __str__(self):
        return f'{self.name} ({self.short_name})'

    @property
    def is_submission_open(self):
        """Check if submission is currently open."""
        from django.utils import timezone
        now = timezone.now()
        return (
            self.status == self.Status.SUBMISSION_OPEN and
            now < self.submission_deadline
        )


class ReviewTemplate(models.Model):
    """
    Review template for a conference.
    
    Each conference has a review template that defines:
    - The criteria to be evaluated (originality, clarity, etc.)
    - Scoring guidelines
    """
    
    conference = models.OneToOneField(
        Conference,
        on_delete=models.CASCADE,
        related_name='review_template',
        verbose_name=_('会议')
    )
    name = models.CharField(
        max_length=100,
        default=_('默认审稿模板'),
        verbose_name=_('模板名称')
    )
    instructions = models.TextField(
        blank=True,
        verbose_name=_('审稿说明')
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name=_('是否激活')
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
        verbose_name = _('审稿模板')
        verbose_name_plural = _('审稿模板')

    def __str__(self):
        return f'{self.name} - {self.conference.short_name}'


class ReviewCriteria(models.Model):
    """
    Individual review criteria for a review template.
    
    Examples:
    - Originality (1-5)
    - Clarity (1-5)
    - Technical quality (1-5)
    - Relevance to conference (1-5)
    """
    
    template = models.ForeignKey(
        ReviewTemplate,
        on_delete=models.CASCADE,
        related_name='criteria',
        verbose_name=_('模板')
    )
    name = models.CharField(
        max_length=100,
        verbose_name=_('评分项名称')
    )
    description = models.TextField(
        blank=True,
        verbose_name=_('评分项说明')
    )
    max_score = models.PositiveIntegerField(
        default=5,
        verbose_name=_('最高分')
    )
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=1.0,
        verbose_name=_('权重')
    )
    order = models.PositiveIntegerField(
        default=0,
        verbose_name=_('排序')
    )
    is_required = models.BooleanField(
        default=True,
        verbose_name=_('是否必填')
    )

    class Meta:
        verbose_name = _('评分项')
        verbose_name_plural = _('评分项')
        ordering = ['order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['template', 'name'],
                name='unique_criteria_per_template'
            )
        ]

    def __str__(self):
        return f'{self.name} (满分{self.max_score})'
