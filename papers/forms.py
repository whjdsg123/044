from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Paper, PaperVersion


class PaperForm(forms.ModelForm):
    """Form for creating and editing papers."""
    
    class Meta:
        model = Paper
        fields = ['title', 'abstract', 'keywords']
        labels = {
            'title': _('论文标题'),
            'abstract': _('摘要'),
            'keywords': _('关键词'),
        }
        help_texts = {
            'keywords': _('多个关键词用逗号分隔'),
        }
        widgets = {
            'title': forms.TextInput(attrs={'size': 80}),
            'abstract': forms.Textarea(attrs={'rows': 10, 'cols': 80}),
            'keywords': forms.TextInput(attrs={'size': 80}),
        }


class PaperVersionForm(forms.ModelForm):
    """Form for uploading new paper versions."""
    
    class Meta:
        model = PaperVersion
        fields = ['pdf_file', 'notes']
        labels = {
            'pdf_file': _('PDF文件'),
            'notes': _('版本说明'),
        }
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def clean_pdf_file(self):
        pdf_file = self.cleaned_data.get('pdf_file')
        if pdf_file:
            if not pdf_file.name.lower().endswith('.pdf'):
                raise forms.ValidationError(_('只允许上传PDF文件'))
            
            max_size = 50 * 1024 * 1024
            if pdf_file.size > max_size:
                raise forms.ValidationError(
                    _('文件大小不能超过50MB')
                )
        
        return pdf_file
