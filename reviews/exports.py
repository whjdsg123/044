"""
Export utilities for review data.
Supports exporting review data to CSV/Excel formats.
"""
import csv
from io import StringIO
from datetime import datetime

from django.http import HttpResponse
from django.utils.translation import gettext_lazy as _

from .models import Review, ReviewScore, Decision
from conferences.models import Conference


def export_reviews_to_csv(conference=None, paper_ids=None):
    """
    Export review data to CSV format.
    
    Args:
        conference: Optional Conference object to filter reviews
        paper_ids: Optional list of paper IDs to filter
    
    Returns:
        StringIO containing CSV data
    """
    output = StringIO()
    writer = csv.writer(output, delimiter=',', quotechar='"', quoting=csv.QUOTE_MINIMAL)
    
    headers = [
        _('论文ID'),
        _('论文标题'),
        _('审稿人'),
        _('推荐意见'),
        _('总分'),
        _('给作者的意见'),
        _('给主席的保密意见'),
        _('提交时间'),
    ]
    
    if conference:
        template = conference.review_template
        criteria = template.criteria.all().order_by('order')
        for c in criteria:
            headers.append(f'{_("评分")}: {c.name}')
            headers.append(f'{_("说明")}: {c.name}')
    
    writer.writerow(headers)
    
    reviews = Review.objects.select_related(
        'paper', 'reviewer', 'assignment'
    ).prefetch_related('scores__criteria')
    
    if conference:
        reviews = reviews.filter(paper__conference=conference)
    
    if paper_ids:
        reviews = reviews.filter(paper__id__in=paper_ids)
    
    for review in reviews:
        row = [
            review.paper.id,
            review.paper.title,
            review.reviewer.get_full_name() if review.reviewer else '',
            review.get_recommendation_display() if review.recommendation else '',
            float(review.overall_score) if review.overall_score else '',
            review.comments_to_authors,
            review.comments_to_chairs,
            review.submitted_at.strftime('%Y-%m-%d %H:%M') if review.submitted_at else '',
        ]
        
        if conference:
            criteria_dict = {s.criteria.id: s for s in review.scores.all()}
            for c in criteria:
                score = criteria_dict.get(c.id)
                row.append(score.score if score else '')
                row.append(score.comments if score else '')
        
        writer.writerow(row)
    
    return output


def export_decisions_to_csv(conference=None):
    """
    Export decision data to CSV format.
    
    Args:
        conference: Optional Conference object to filter decisions
    
    Returns:
        StringIO containing CSV data
    """
    output = StringIO()
    writer = csv.writer(output, delimiter=',', quotechar='"', quoting=csv.QUOTE_MINIMAL)
    
    headers = [
        _('论文ID'),
        _('论文标题'),
        _('通讯作者'),
        _('最终决定'),
        _('决定说明'),
        _('决策人'),
        _('决定时间'),
        _('是否已通知'),
        _('终稿截止日期'),
    ]
    writer.writerow(headers)
    
    decisions = Decision.objects.select_related(
        'paper', 'made_by'
    ).prefetch_related('paper__authors')
    
    if conference:
        decisions = decisions.filter(paper__conference=conference)
    
    for decision in decisions:
        row = [
            decision.paper.id,
            decision.paper.title,
            decision.paper.corresponding_author.get_full_name() if decision.paper.corresponding_author else '',
            decision.get_decision_display(),
            decision.comments,
            decision.made_by.get_full_name() if decision.made_by else '',
            decision.created_at.strftime('%Y-%m-%d %H:%M'),
            _('是') if decision.is_notified else _('否'),
            decision.final_version_deadline.strftime('%Y-%m-%d') if decision.final_version_deadline else '',
        ]
        writer.writerow(row)
    
    return output


def create_csv_response(csv_output, filename):
    """
    Create an HTTP response for CSV download.
    
    Args:
        csv_output: StringIO containing CSV data
        filename: Filename for the download
    
    Returns:
        HttpResponse with CSV content
    """
    response = HttpResponse(csv_output.getvalue(), content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def generate_review_summary(conference):
    """
    Generate a summary of reviews for a conference.
    
    Args:
        conference: Conference object
    
    Returns:
        Dictionary containing summary statistics
    """
    papers = conference.papers.filter(
        status__in=['UNDER_REVIEW', 'DECIDED', 'ACCEPTED', 'REJECTED']
    )
    
    total_papers = papers.count()
    reviewed_papers = papers.filter(
        assignments__assignment_type='REVIEWER',
        assignments__status='COMPLETED'
    ).distinct().count()
    
    reviews = Review.objects.filter(
        paper__conference=conference,
        status='SUBMITTED'
    )
    
    total_reviews = reviews.count()
    avg_score = None
    
    if total_reviews > 0:
        from django.db.models import Avg
        avg_score = reviews.aggregate(Avg('overall_score'))['overall_score__avg']
    
    decisions = Decision.objects.filter(paper__conference=conference)
    decision_counts = {}
    
    for decision in decisions:
        dec_type = decision.decision
        if dec_type not in decision_counts:
            decision_counts[dec_type] = 0
        decision_counts[dec_type] += 1
    
    return {
        'conference': conference,
        'total_papers': total_papers,
        'reviewed_papers': reviewed_papers,
        'total_reviews': total_reviews,
        'average_score': float(avg_score) if avg_score else None,
        'decision_counts': decision_counts,
        'generated_at': datetime.now(),
    }
