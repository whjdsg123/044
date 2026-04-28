from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.translation import gettext_lazy as _

from .forms import UserRegistrationForm, UserUpdateForm


def register(request):
    """User registration view."""
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(
                request, 
                _('注册成功！您现在可以登录了。')
            )
            return redirect('accounts:login')
    else:
        form = UserRegistrationForm()
    
    return render(request, 'accounts/register.html', {'form': form})


@login_required
def profile(request):
    """User profile view."""
    user = request.user
    return render(request, 'accounts/profile.html', {'user': user})


@login_required
def edit_profile(request):
    """Edit user profile view."""
    if request.method == 'POST':
        form = UserUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, _('个人资料已更新。'))
            return redirect('accounts:profile')
    else:
        form = UserUpdateForm(instance=request.user)
    
    return render(request, 'accounts/edit_profile.html', {'form': form})


@login_required
def dashboard(request):
    """User dashboard view based on role."""
    user = request.user
    context = {
        'user': user,
    }
    
    if user.is_program_chair:
        from conferences.models import Conference
        context['conferences'] = Conference.objects.filter(created_by=user)
        template = 'dashboard/program_chair.html'
    elif user.is_area_chair:
        from assignments.models import PaperAssignment
        context['assignments'] = PaperAssignment.objects.filter(
            area_chair=user,
            assignment_type=PaperAssignment.AssignmentType.AREA_CHAIR
        )
        template = 'dashboard/area_chair.html'
    elif user.is_reviewer:
        from assignments.models import PaperAssignment
        context['assignments'] = PaperAssignment.objects.filter(
            reviewer=user,
            assignment_type=PaperAssignment.AssignmentType.REVIEWER
        )
        template = 'dashboard/reviewer.html'
    else:
        from papers.models import Paper
        context['papers'] = Paper.objects.filter(authors=user)
        template = 'dashboard/author.html'
    
    return render(request, template, context)
