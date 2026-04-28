"""
Context processors for the conference review system.

Provides template context for blind review mode and other common functions.
"""


def blind_review_context(request):
    """
    Context processor to determine if current user should see author information.
    
    Rules:
    - Program chairs can always see author info
    - Area chairs can see author info
    - Reviewers CANNOT see author info in blind review mode
    - Authors can see their own paper info
    
    Returns:
        Dictionary with:
        - can_see_author_info: Boolean indicating if user can see author info
        - is_blind_review_active: Boolean if current paper/conference is in blind review
    """
    context = {
        'can_see_author_info': True,
        'is_blind_review_active': False,
    }
    
    if not request.user.is_authenticated:
        return context
    
    user = request.user
    
    if user.is_program_chair or user.is_superuser:
        context['can_see_author_info'] = True
        return context
    
    if user.is_area_chair:
        context['can_see_author_info'] = True
        return context
    
    if user.is_reviewer:
        context['can_see_author_info'] = False
        context['is_blind_review_active'] = True
        return context
    
    if user.is_author:
        context['can_see_author_info'] = True
        return context
    
    return context


def get_blind_review_paper_data(paper, user):
    """
    Get paper data filtered for blind review.
    
    Args:
        paper: Paper object
        user: User accessing the paper
    
    Returns:
        Dictionary with filtered paper data
    """
    if not paper:
        return None
    
    conference = paper.conference
    can_see_authors = True
    
    if user.is_authenticated:
        if user.is_reviewer and conference.is_blind_review:
            can_see_authors = False
            if paper.authors.filter(id=user.id).exists():
                can_see_authors = True
    
    return {
        'paper': paper,
        'can_see_authors': can_see_authors,
        'authors': paper.authors.all() if can_see_authors else [],
        'corresponding_author': paper.corresponding_author if can_see_authors else None,
    }


def filter_paper_list_for_blind_review(papers, user):
    """
    Filter paper list for blind review - hides author info in context.
    
    Args:
        papers: QuerySet of Paper objects
        user: User accessing the list
    
    Returns:
        List of dictionaries with paper info and visibility flags
    """
    result = []
    for paper in papers:
        paper_data = get_blind_review_paper_data(paper, user)
        if paper_data:
            result.append(paper_data)
    return result
