from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

from .models import Review, ReviewScore, Decision, Notification
from .exports import (
    export_reviews_to_csv, export_decisions_to_csv,
    create_csv_response
)
from papers.models import Paper
from assignments.models import PaperAssignment
from conferences.models import Conference


@login_required
def review_list(request):
    """List reviews based on user role."""
    user = request.user
    
    if user.is_reviewer:
        reviews = Review.objects.filter(reviewer=user).select_related('paper')
    elif user.is_area_chair:
        papers = Paper.objects.filter(
            assignments__area_chair=user,
            assignments__assignment_type='AREA_CHAIR'
        )
        reviews = Review.objects.filter(paper__in=papers).select_related('paper', 'reviewer')
    elif user.is_program_chair:
        reviews = Review.objects.select_related('paper', 'reviewer', 'paper__conference')
    else:
        reviews = Review.objects.none()
    
    return render(request, 'reviews/list.html', {'reviews': reviews})


@login_required
def review_detail(request, pk):
    """Show review details."""
    review = get_object_or_404(Review, pk=pk)
    user = request.user
    
    if not user.is_program_chair:
        if user.is_area_chair:
            is_assigned = PaperAssignment.objects.filter(
                paper=review.paper,
                area_chair=user,
                assignment_type='AREA_CHAIR'
            ).exists()
            if not is_assigned:
                messages.error(request, _('您无权查看此审稿意见。'))
                return redirect('reviews:list')
        elif user.is_reviewer:
            if review.reviewer != user:
                messages.error(request, _('您无权查看此审稿意见。'))
                return redirect('reviews:list')
        else:
            messages.error(request, _('您无权查看此审稿意见。'))
            return redirect('reviews:list')
    
    scores = review.scores.select_related('criteria').all()
    return render(request, 'reviews/detail.html', {
        'review': review,
        'scores': scores,
    })


@login_required
@user_passes_test(lambda u: u.is_reviewer)
def review_edit(request, pk):
    """Edit review (reviewers only)."""
    review = get_object_or_404(Review, pk=pk, reviewer=request.user)
    
    if review.status != Review.Status.DRAFT:
        messages.error(request, _('该审稿意见已提交，无法修改。'))
        return redirect('reviews:detail', pk=pk)
    
    if request.method == 'POST':
        from .forms import ReviewForm, ReviewScoreFormSet
        form = ReviewForm(request.POST, instance=review)
        formset = ReviewScoreFormSet(
            request.POST,
            instance=review,
            queryset=review.scores.select_related('criteria')
        )
        
        if form.is_valid() and formset.is_valid():
            review = form.save(commit=False)
            review.updated_at = timezone.now()
            review.save()
            formset.save()
            messages.success(request, _('审稿意见已保存！'))
            return redirect('reviews:detail', pk=pk)
    else:
        from .forms import ReviewForm, ReviewScoreFormSet
        form = ReviewForm(instance=review)
        formset = ReviewScoreFormSet(
            instance=review,
            queryset=review.scores.select_related('criteria')
        )
    
    return render(request, 'reviews/edit.html', {
        'form': form,
        'formset': formset,
        'review': review,
    })


@login_required
@user_passes_test(lambda u: u.is_reviewer)
def review_submit(request, pk):
    """Submit review (reviewers only)."""
    review = get_object_or_404(Review, pk=pk, reviewer=request.user)
    
    if review.status != Review.Status.DRAFT:
        messages.error(request, _('该审稿意见已提交。'))
        return redirect('reviews:detail', pk=pk)
    
    if not review.recommendation:
        messages.error(request, _('请填写推荐意见后再提交。'))
        return redirect('reviews:edit', pk=pk)
    
    scores = review.scores.all()
    for score in scores:
        if score.criteria.is_required and score.score is None:
            messages.error(
                request,
                _('请完成所有必填评分项：%(criteria)s') % {'criteria': score.criteria.name}
            )
            return redirect('reviews:edit', pk=pk)
    
    review.status = Review.Status.SUBMITTED
    review.submitted_at = timezone.now()
    review.overall_score = review.calculate_overall_score()
    review.save()
    
    assignment = review.assignment
    if assignment:
        assignment.status = PaperAssignment.Status.COMPLETED
        assignment.save()
    
    messages.success(request, _('审稿意见提交成功！'))
    return redirect('reviews:detail', pk=pk)


@login_required
@user_passes_test(lambda u: u.is_program_chair)
def decision_list(request):
    """List all decisions (program chairs only)."""
    decisions = Decision.objects.select_related('paper', 'made_by').order_by('-created_at')
    return render(request, 'reviews/decision_list.html', {'decisions': decisions})


@login_required
def decision_detail(request, pk):
    """Show decision details."""
    decision = get_object_or_404(Decision, pk=pk)
    user = request.user
    
    if not user.is_program_chair:
        if not decision.paper.authors.filter(id=user.id).exists():
            messages.error(request, _('您无权查看此决定。'))
            return redirect('dashboard')
    
    reviews = Review.objects.filter(
        paper=decision.paper,
        status=Review.Status.SUBMITTED
    ).select_related('reviewer')
    
    return render(request, 'reviews/decision_detail.html', {
        'decision': decision,
        'reviews': reviews,
    })


@login_required
@user_passes_test(lambda u: u.is_program_chair)
def decision_create(request, paper_pk):
    """Create a decision for a paper (program chairs only)."""
    paper = get_object_or_404(Paper, pk=paper_pk)
    
    if request.method == 'POST':
        from .forms import DecisionForm
        form = DecisionForm(request.POST)
        if form.is_valid():
            decision = form.save(commit=False)
            decision.paper = paper
            decision.made_by = request.user
            decision.save()
            
            paper.status = form.cleaned_data['decision']
            paper.save()
            
            messages.success(request, _('决定已保存！'))
            return redirect('reviews:decision_detail', pk=decision.pk)
    else:
        from .forms import DecisionForm
        form = DecisionForm()
    
    reviews = Review.objects.filter(
        paper=paper,
        status=Review.Status.SUBMITTED
    ).select_related('reviewer')
    
    return render(request, 'reviews/decision_create.html', {
        'form': form,
        'paper': paper,
        'reviews': reviews,
    })


@login_required
def notification_list(request):
    """List notifications for current user."""
    notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by('-sent_at')
    
    return render(request, 'reviews/notification_list.html', {
        'notifications': notifications,
        'unread_count': notifications.filter(is_read=False).count(),
    })


@login_required
def notification_detail(request, pk):
    """Show notification details and mark as read."""
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    
    if not notification.is_read:
        notification.is_read = True
        notification.save()
    
    return render(request, 'reviews/notification_detail.html', {
        'notification': notification,
    })


@login_required
def notification_mark_read(request, pk):
    """Mark notification as read."""
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notification.is_read = True
    notification.save()
    
    return redirect('reviews:notification_list')


@login_required
@user_passes_test(lambda u: u.is_program_chair)
def export_reviews(request):
    """Export reviews to CSV (program chairs only)."""
    conference_id = request.GET.get('conference')
    
    if conference_id:
        conference = get_object_or_404(Conference, pk=conference_id)
        csv_output = export_reviews_to_csv(conference=conference)
        filename = f'reviews_{conference.short_name}_{timezone.now().strftime("%Y%m%d")}.csv'
    else:
        csv_output = export_reviews_to_csv()
        filename = f'reviews_{timezone.now().strftime("%Y%m%d")}.csv'
    
    return create_csv_response(csv_output, filename)
