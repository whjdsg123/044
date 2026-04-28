from django import forms
from django.forms.models import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from .models import Review, ReviewScore, Decision


class ReviewForm(forms.ModelForm):
    """Form for creating and editing reviews."""
    
    class Meta:
        model = Review
        fields = ['recommendation', 'comments_to_authors', 'comments_to_chairs']
        labels = {
            'recommendation': _('推荐意见'),
            'comments_to_authors': _('给作者的意见'),
            'comments_to_chairs': _('给主席的保密意见'),
        }
        widgets = {
            'comments_to_authors': forms.Textarea(attrs={'rows': 8}),
            'comments_to_chairs': forms.Textarea(attrs={'rows': 4}),
        }
        help_texts = {
            'comments_to_chairs': _('此内容仅程序主席可见'),
        }


class ReviewScoreForm(forms.ModelForm):
    """Form for individual review criteria scores."""
    
    class Meta:
        model = ReviewScore
        fields = ['score', 'comments']
        labels = {
            'score': _('得分'),
            'comments': _('说明'),
        }
        widgets = {
            'comments': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            criteria = self.instance.criteria
            if criteria:
                self.fields['score'].help_text = _(
                    '满分：%(max)s，权重：%(weight)s'
                ) % {'max': criteria.max_score, 'weight': criteria.weight}


ReviewScoreFormSet = inlineformset_factory(
    Review,
    ReviewScore,
    form=ReviewScoreForm,
    extra=0,
    can_delete=False,
    fields=['score', 'comments']
)


class DecisionForm(forms.ModelForm):
    """Form for creating decisions."""
    
    class Meta:
        model = Decision
        fields = ['decision', 'comments', 'final_version_deadline']
        labels = {
            'decision': _('最终决定'),
            'comments': _('决定说明'),
            'final_version_deadline': _('终稿截止日期'),
        }
        widgets = {
            'comments': forms.Textarea(attrs={'rows': 5}),
            'final_version_deadline': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M'
            ),
        }
        help_texts = {
            'final_version_deadline': _('仅适用于"小修后接收"或"大修后接收"的情况'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['final_version_deadline'].input_formats = [
            '%Y-%m-%dT%H:%M',
            '%Y-%m-%d %H:%M'
        ]
