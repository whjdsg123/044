from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.utils.translation import gettext_lazy as _

from .models import Conference, ReviewTemplate, ReviewCriteria
from .forms import ConferenceForm, ReviewTemplateForm, ReviewCriteriaFormSet


@login_required
def conference_list(request):
    """List all conferences."""
    conferences = Conference.objects.all().order_by('-created_at')
    return render(request, 'conferences/list.html', {'conferences': conferences})


@login_required
@user_passes_test(lambda u: u.is_program_chair)
def conference_create(request):
    """Create a new conference (program chairs only)."""
    if request.method == 'POST':
        form = ConferenceForm(request.POST)
        if form.is_valid():
            conference = form.save(commit=False)
            conference.created_by = request.user
            conference.save()
            
            template = ReviewTemplate.objects.create(
                conference=conference,
                name=_('默认审稿模板')
            )
            
            default_criteria = [
                {'name': _('原创性'), 'max_score': 5, 'weight': 1.0, 'order': 1},
                {'name': _('清晰度'), 'max_score': 5, 'weight': 1.0, 'order': 2},
                {'name': _('技术质量'), 'max_score': 5, 'weight': 1.0, 'order': 3},
                {'name': _('相关性'), 'max_score': 5, 'weight': 1.0, 'order': 4},
            ]
            for criteria in default_criteria:
                ReviewCriteria.objects.create(template=template, **criteria)
            
            messages.success(request, _('会议创建成功！'))
            return redirect('conferences:detail', pk=conference.pk)
    else:
        form = ConferenceForm()
    
    return render(request, 'conferences/create.html', {'form': form})


@login_required
def conference_detail(request, pk):
    """Show conference details."""
    conference = get_object_or_404(Conference, pk=pk)
    papers = conference.papers.all()
    return render(request, 'conferences/detail.html', {
        'conference': conference,
        'papers': papers,
    })


@login_required
@user_passes_test(lambda u: u.is_program_chair)
def conference_edit(request, pk):
    """Edit conference (program chairs only)."""
    conference = get_object_or_404(Conference, pk=pk)
    
    if request.method == 'POST':
        form = ConferenceForm(request.POST, instance=conference)
        if form.is_valid():
            form.save()
            messages.success(request, _('会议更新成功！'))
            return redirect('conferences:detail', pk=conference.pk)
    else:
        form = ConferenceForm(instance=conference)
    
    return render(request, 'conferences/edit.html', {
        'form': form,
        'conference': conference,
    })


@login_required
@user_passes_test(lambda u: u.is_program_chair)
def template_edit(request, pk):
    """Edit review template for a conference (program chairs only)."""
    conference = get_object_or_404(Conference, pk=pk)
    template = conference.review_template
    
    if request.method == 'POST':
        form = ReviewTemplateForm(request.POST, instance=template)
        formset = ReviewCriteriaFormSet(request.POST, instance=template)
        
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, _('审稿模板更新成功！'))
            return redirect('conferences:template_edit', pk=conference.pk)
    else:
        form = ReviewTemplateForm(instance=template)
        formset = ReviewCriteriaFormSet(instance=template)
    
    return render(request, 'conferences/template_edit.html', {
        'form': form,
        'formset': formset,
        'conference': conference,
        'template': template,
    })
