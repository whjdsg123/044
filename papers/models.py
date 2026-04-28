import os
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.conf import settings

from conferences.models import Conference


def paper_upload_path(instance, filename):
    """Generate upload path for paper PDFs based on conference and paper."""
    ext = filename.split('.')[-1]
    if hasattr(instance, 'paper'):
        return f'papers/{instance.paper.conference.short_name}/{instance.paper.id}/version_{instance.version_number}.{ext}'
    return f'papers/temp/{filename}'


class Paper(models.Model):
    """
    Paper model representing a submitted paper to a conference.
    
    Authors can:
    - Submit papers with PDF file
    - Fill in title, abstract, keywords
    - Update versions before deadline
    """
    
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', _('草稿')
        SUBMITTED = 'SUBMITTED', _('已提交')
        UNDER_REVIEW = 'UNDER_REVIEW', _('审稿中')
        DECIDED = 'DECIDED', _('已出结果')
        ACCEPTED = 'ACCEPTED', _('已接收')
        REJECTED = 'REJECTED', _('已拒绝')
        ACCEPTED_WITH_MINOR = 'ACCEPTED_WITH_MINOR', _('小修后接收')
        ACCEPTED_WITH_MAJOR = 'ACCEPTED_WITH_MAJOR', _('大修后接收')
        WITHDRAWN = 'WITHDRAWN', _('已撤回')

    conference = models.ForeignKey(
        Conference,
        on_delete=models.PROTECT,
        related_name='papers',
        verbose_name=_('所属会议')
    )
    title = models.CharField(
        max_length=500,
        verbose_name=_('论文标题')
    )
    abstract = models.TextField(
        verbose_name=_('摘要')
    )
    keywords = models.CharField(
        max_length=500,
        blank=True,
        help_text=_('多个关键词用逗号分隔'),
        verbose_name=_('关键词')
    )
    authors = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='authored_papers',
        verbose_name=_('作者')
    )
    corresponding_author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='corresponding_papers',
        verbose_name=_('通讯作者')
    )
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name=_('论文状态')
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
        verbose_name = _('论文')
        verbose_name_plural = _('论文')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['conference', 'status']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f'{self.title[:50]}...' if len(self.title) > 50 else self.title

    @property
    def latest_version(self):
        """Get the latest version of the paper."""
        return self.versions.order_by('-version_number').first()

    @property
    def version_count(self):
        """Get the number of versions."""
        return self.versions.count()

    @property
    def keywords_list(self):
        """Get keywords as a list."""
        if self.keywords:
            return [k.strip() for k in self.keywords.split(',') if k.strip()]
        return []

    def is_editable(self):
        """Check if the paper can be edited (before submission deadline and not under review)."""
        return self.conference.is_submission_open and self.status in [
            self.Status.DRAFT,
            self.Status.SUBMITTED
        ]


class PaperVersion(models.Model):
    """
    Paper version model for tracking different versions of a paper.
    
    Each time a paper is updated, a new version is created.
    """
    
    paper = models.ForeignKey(
        Paper,
        on_delete=models.CASCADE,
        related_name='versions',
        verbose_name=_('论文')
    )
    version_number = models.PositiveIntegerField(
        verbose_name=_('版本号')
    )
    pdf_file = models.FileField(
        upload_to=paper_upload_path,
        verbose_name=_('PDF文件')
    )
    file_size = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        verbose_name=_('文件大小(字节)')
    )
    notes = models.TextField(
        blank=True,
        verbose_name=_('版本说明')
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        verbose_name=_('上传者')
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('创建时间')
    )

    class Meta:
        verbose_name = _('论文版本')
        verbose_name_plural = _('论文版本')
        ordering = ['-version_number']
        constraints = [
            models.UniqueConstraint(
                fields=['paper', 'version_number'],
                name='unique_version_per_paper'
            )
        ]

    def __str__(self):
        return f'{self.paper} - v{self.version_number}'

    def save(self, *args, **kwargs):
        """Auto-increment version number if not set."""
        if not self.version_number:
            latest = self.paper.latest_version
            self.version_number = (latest.version_number + 1) if latest else 1
        
        if self.pdf_file:
            self.file_size = self.pdf_file.size
        
        super().save(*args, **kwargs)

    @property
    def filename(self):
        """Get the filename of the PDF."""
        if self.pdf_file:
            return os.path.basename(self.pdf_file.name)
        return None

    @property
    def file_size_mb(self):
        """Get file size in MB."""
        if self.file_size:
            return f'{self.file_size / (1024 * 1024):.2f} MB'
        return '0 MB'
