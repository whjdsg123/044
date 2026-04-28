from django import forms
from django.utils.translation import gettext_lazy as _
from django.forms.models import inlineformset_factory

from .models import Conference, ReviewTemplate, ReviewCriteria


class ConferenceForm(forms.ModelForm):
    """Form for creating and editing conferences."""
    
    class Meta:
        model = Conference
        fields = [
            'name', 'short_name', 'description',
            'submission_deadline', 'review_deadline',
            'decision_date', 'is_blind_review', 'status'
        ]
        labels = {
            'name': _('会议名称'),
            'short_name': _('会议简称'),
            'description': _('会议描述'),
            'submission_deadline': _('投稿截止日期'),
            'review_deadline': _('审稿截止日期'),
            'decision_date': _('结果公布日期'),
            'is_blind_review': _('是否盲审'),
            'status': _('会议状态'),
        }
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'submission_deadline': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M'
            ),
            'review_deadline': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M'
            ),
            'decision_date': forms.DateTimeInput(
                attrs={'type': 'datetime-local'},
                format='%Y-%m-%dT%H:%M'
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ['submission_deadline', 'review_deadline', 'decision_date']:
            self.fields[field].input_formats = ['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M']
    
    def clean(self):
        cleaned_data = super().clean()
        submission_deadline = cleaned_data.get('submission_deadline')
        review_deadline = cleaned_data.get('review_deadline')
        decision_date = cleaned_data.get('decision_date')
        
        if submission_deadline and review_deadline:
            if submission_deadline >= review_deadline:
                raise forms.ValidationError(
                    _('审稿截止日期必须晚于投稿截止日期')
                )
        
        if review_deadline and decision_date:
            if review_deadline >= decision_date:
                raise forms.ValidationError(
                    _('结果公布日期必须晚于审稿截止日期')
                )
        
        return cleaned_data


class ReviewTemplateForm(forms.ModelForm):
    """Form for editing review templates."""
    
    class Meta:
        model = ReviewTemplate
        fields = ['name', 'instructions', 'is_active']
        labels = {
            'name': _('模板名称'),
            'instructions': _('审稿说明'),
            'is_active': _('是否激活'),
        }
        widgets = {
            'instructions': forms.Textarea(attrs={'rows': 4}),
        }


class ReviewCriteriaForm(forms.ModelForm):
    """Form for review criteria."""
    
    class Meta:
        model = ReviewCriteria
        fields = ['name', 'description', 'max_score', 'weight', 'order', 'is_required']
        labels = {
            'name': _('评分项名称'),
            'description': _('评分项说明'),
            'max_score': _('最高分'),
            'weight': _('权重'),
            'order': _('排序'),
            'is_required': _('是否必填'),
        }
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }


ReviewCriteriaFormSet = inlineformset_factory(
    ReviewTemplate,
    ReviewCriteria,
    form=ReviewCriteriaForm,
    extra=0,
    can_delete=True,
    fields=['name', 'description', 'max_score', 'weight', 'order', 'is_required']
)
