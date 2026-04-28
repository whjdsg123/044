"""
Bulk paper assignment module for reviewers and area chairs.

This module provides functionality to:
1. Auto-assign papers to reviewers based on expertise matching
2. Bulk assign papers from UI
3. Ensure minimum reviewer count per paper
"""
import re
from collections import defaultdict
from difflib import SequenceMatcher

from django.db import transaction
from django.utils import timezone

from .models import PaperAssignment, ConflictOfInterest
from papers.models import Paper
from conferences.models import Conference
from accounts.models import User
from assignments.conflict_detection import ConflictDetector
from reviews.email_service import email_service


class BulkAssignmentEngine:
    """
    Engine for bulk paper assignment.
    
    Features:
    - Expertise matching based on research areas and paper keywords
    - Conflict of interest detection
    - Workload balancing across reviewers
    - Minimum reviewer count enforcement
    """
    
    MIN_KEYWORD_MATCH_SCORE = 0.3
    EXPERTISE_WEIGHT = 0.6
    WORKLOAD_WEIGHT = 0.3
    DIVERSITY_WEIGHT = 0.1
    
    def __init__(self, conference=None):
        self.conference = conference
        self.conflict_detector = ConflictDetector()
        self.reviewer_workload = defaultdict(int)
        self.area_chair_workload = defaultdict(int)
    
    def calculate_expertise_score(self, reviewer, paper):
        """
        Calculate expertise match score between reviewer and paper.
        
        Args:
            reviewer: User object (reviewer or area chair)
            paper: Paper object
        
        Returns:
            Float between 0 and 1 representing match score
        """
        score = 0.0
        
        reviewer_areas = self._extract_keywords(reviewer.research_areas)
        reviewer_bio = self._extract_keywords(reviewer.bio)
        
        paper_keywords = set(paper.keywords_list)
        paper_title_words = self._extract_keywords(paper.title)
        paper_abstract_words = self._extract_keywords(paper.abstract)
        
        all_reviewer_keywords = reviewer_areas | reviewer_bio
        all_paper_keywords = paper_keywords | paper_title_words | paper_abstract_words
        
        if all_reviewer_keywords and all_paper_keywords:
            common = all_reviewer_keywords & all_paper_keywords
            union = all_reviewer_keywords | all_paper_keywords
            
            if union:
                jaccard = len(common) / len(union)
                score += jaccard * 0.7
            
            for kw in common:
                if len(kw) > 3:
                    score += 0.1
        
        if paper.conference:
            conference_name = paper.conference.name.lower()
            conference_short = paper.conference.short_name.lower()
            
            if conference_short in reviewer.research_areas.lower():
                score += 0.1
            if conference_name in reviewer.research_areas.lower():
                score += 0.1
        
        return min(score, 1.0)
    
    def _extract_keywords(self, text):
        """Extract meaningful keywords from text."""
        if not text:
            return set()
        
        stop_words = {
            'the', 'a', 'an', 'of', 'in', 'for', 'and', 'or', 'on', 'at', 'to', 'with',
            'by', 'from', 'as', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should',
            'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'which',
            'who', 'whom', 'what', 'when', 'where', 'why', 'how', 'we', 'our', 'ours',
            'their', 'they', 'them', 'him', 'his', 'her', 'she', 'it', 'its', 'my', 'me',
            'using', 'use', 'used', 'based', 'base', 'propose', 'proposed', 'method',
            'approach', 'system', 'model', 'algorithm', 'framework', 'study', 'research',
            'paper', 'conference', 'journal', 'workshop', 'symposium', 'proceedings',
            '基于', '方法', '系统', '模型', '算法', '研究', '论文', '会议', '期刊',
            '提出', '使用', '利用', '通过', '一种', '本文', '该', '的', '是', '在',
            '对', '和', '与', '及', '或', '等', '了', '将', '把', '被', '让', '给',
            '为', '以', '从', '于', '到', '向', '比', '同', '跟', '和', '等',
        }
        
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        words = text.split()
        
        keywords = set()
        for word in words:
            if len(word) > 2 and word not in stop_words:
                keywords.add(word)
        
        return keywords
    
    def rank_reviewers_for_paper(self, paper, reviewers, exclude_conflicts=True):
        """
        Rank reviewers for a given paper based on expertise, workload, etc.
        
        Args:
            paper: Paper object
            reviewers: List of User objects (potential reviewers)
            exclude_conflicts: Whether to exclude reviewers with conflicts
        
        Returns:
            List of tuples (reviewer, score, has_conflict) sorted by score descending
        """
        ranked = []
        
        for reviewer in reviewers:
            has_conflict = False
            
            if exclude_conflicts:
                conflict = ConflictOfInterest.objects.filter(
                    paper=paper,
                    user=reviewer,
                    is_resolved=False
                ).first()
                
                if conflict:
                    has_conflict = True
                
                paper_authors = list(paper.authors.all())
                auto_conflict = self.conflict_detector.detect_conflict_between(
                    reviewer, paper_authors, paper
                )
                if auto_conflict:
                    has_conflict = True
            
            expertise_score = self.calculate_expertise_score(reviewer, paper)
            
            current_workload = self.reviewer_workload.get(reviewer.id, 0)
            workload_score = 1.0 / (1.0 + current_workload * 0.1)
            
            final_score = (
                expertise_score * self.EXPERTISE_WEIGHT +
                workload_score * self.WORKLOAD_WEIGHT
            )
            
            ranked.append((reviewer, final_score, has_conflict))
        
        ranked.sort(key=lambda x: (x[2], -x[1]))
        
        return ranked
    
    def auto_assign_papers(
        self,
        papers,
        reviewers,
        min_reviewers_per_paper=2,
        max_reviewers_per_paper=5,
        max_papers_per_reviewer=5,
        send_notifications=False
    ):
        """
        Auto-assign papers to reviewers.
        
        Args:
            papers: List of Paper objects to assign
            reviewers: List of User objects (reviewers)
            min_reviewers_per_paper: Minimum number of reviewers per paper
            max_reviewers_per_paper: Maximum number of reviewers per paper
            max_papers_per_reviewer: Maximum papers per reviewer
            send_notifications: Whether to send email notifications
        
        Returns:
            Dictionary with assignment results
        """
        results = {
            'total_papers': len(papers),
            'total_reviewers': len(reviewers),
            'assignments_created': 0,
            'assignments_failed': 0,
            'papers_fully_assigned': 0,
            'papers_partially_assigned': 0,
            'conflicts_detected': 0,
            'details': []
        }
        
        with transaction.atomic():
            for reviewer in reviewers:
                existing = PaperAssignment.objects.filter(
                    reviewer=reviewer,
                    assignment_type=PaperAssignment.AssignmentType.REVIEWER,
                    paper__conference=self.conference
                ).count()
                self.reviewer_workload[reviewer.id] = existing
            
            for paper in papers:
                paper_result = {
                    'paper_id': paper.id,
                    'paper_title': paper.title,
                    'assignments': [],
                    'conflicts': []
                }
                
                ranked = self.rank_reviewers_for_paper(paper, reviewers)
                
                assigned_count = PaperAssignment.objects.filter(
                    paper=paper,
                    assignment_type=PaperAssignment.AssignmentType.REVIEWER
                ).count()
                
                reviewers_needed = max(0, min_reviewers_per_paper - assigned_count)
                
                assignments_made = 0
                for reviewer, score, has_conflict in ranked:
                    if reviewers_needed <= 0:
                        break
                    
                    if self.reviewer_workload.get(reviewer.id, 0) >= max_papers_per_reviewer:
                        continue
                    
                    existing = PaperAssignment.objects.filter(
                        paper=paper,
                        reviewer=reviewer,
                        assignment_type=PaperAssignment.AssignmentType.REVIEWER
                    ).first()
                    
                    if existing:
                        continue
                    
                    if has_conflict:
                        paper_result['conflicts'].append({
                            'reviewer_id': reviewer.id,
                            'reviewer_name': reviewer.get_full_name(),
                            'score': score
                        })
                        results['conflicts_detected'] += 1
                        continue
                    
                    assignment = PaperAssignment.objects.create(
                        paper=paper,
                        assignment_type=PaperAssignment.AssignmentType.REVIEWER,
                        reviewer=reviewer,
                        status=PaperAssignment.Status.PENDING,
                        assigned_by=None
                    )
                    
                    self.reviewer_workload[reviewer.id] = self.reviewer_workload.get(reviewer.id, 0) + 1
                    assignments_made += 1
                    reviewers_needed -= 1
                    
                    paper_result['assignments'].append({
                        'assignment_id': assignment.id,
                        'reviewer_id': reviewer.id,
                        'reviewer_name': reviewer.get_full_name(),
                        'score': score
                    })
                    
                    if send_notifications:
                        email_service.send_reviewer_invitation(assignment)
                    
                    results['assignments_created'] += 1
                
                if assignments_made > 0:
                    total_assigned = assigned_count + assignments_made
                    if total_assigned >= min_reviewers_per_paper:
                        results['papers_fully_assigned'] += 1
                    else:
                        results['papers_partially_assigned'] += 1
                
                results['details'].append(paper_result)
        
        return results
    
    def auto_assign_area_chairs(
        self,
        papers,
        area_chairs,
        max_papers_per_chair=10,
        send_notifications=False
    ):
        """
        Auto-assign papers to area chairs.
        
        Args:
            papers: List of Paper objects to assign
            area_chairs: List of User objects (area chairs)
            max_papers_per_chair: Maximum papers per area chair
            send_notifications: Whether to send email notifications
        
        Returns:
            Dictionary with assignment results
        """
        results = {
            'total_papers': len(papers),
            'total_area_chairs': len(area_chairs),
            'assignments_created': 0,
            'assignments_failed': 0,
            'details': []
        }
        
        with transaction.atomic():
            for chair in area_chairs:
                existing = PaperAssignment.objects.filter(
                    area_chair=chair,
                    assignment_type=PaperAssignment.AssignmentType.AREA_CHAIR,
                    paper__conference=self.conference
                ).count()
                self.area_chair_workload[chair.id] = existing
            
            for paper in papers:
                paper_result = {
                    'paper_id': paper.id,
                    'paper_title': paper.title,
                    'assignments': []
                }
                
                existing = PaperAssignment.objects.filter(
                    paper=paper,
                    assignment_type=PaperAssignment.AssignmentType.AREA_CHAIR
                ).first()
                
                if existing:
                    paper_result['existing_assignment'] = {
                        'assignment_id': existing.id,
                        'chair_id': existing.area_chair.id if existing.area_chair else None,
                        'chair_name': existing.area_chair.get_full_name() if existing.area_chair else None
                    }
                    results['details'].append(paper_result)
                    continue
                
                ranked = []
                for chair in area_chairs:
                    expertise_score = self.calculate_expertise_score(chair, paper)
                    current_workload = self.area_chair_workload.get(chair.id, 0)
                    workload_score = 1.0 / (1.0 + current_workload * 0.05)
                    final_score = expertise_score * 0.7 + workload_score * 0.3
                    ranked.append((chair, final_score, current_workload))
                
                ranked.sort(key=lambda x: (x[1], -x[2]), reverse=True)
                
                assigned = False
                for chair, score, workload in ranked:
                    if self.area_chair_workload.get(chair.id, 0) >= max_papers_per_chair:
                        continue
                    
                    assignment = PaperAssignment.objects.create(
                        paper=paper,
                        assignment_type=PaperAssignment.AssignmentType.AREA_CHAIR,
                        area_chair=chair,
                        status=PaperAssignment.Status.ACCEPTED,
                        assigned_by=None
                    )
                    
                    self.area_chair_workload[chair.id] = self.area_chair_workload.get(chair.id, 0) + 1
                    
                    paper_result['assignments'].append({
                        'assignment_id': assignment.id,
                        'chair_id': chair.id,
                        'chair_name': chair.get_full_name(),
                        'score': score
                    })
                    
                    if send_notifications:
                        email_service.send_assignment_notification(assignment)
                    
                    results['assignments_created'] += 1
                    assigned = True
                    break
                
                if not assigned:
                    results['assignments_failed'] += 1
                
                results['details'].append(paper_result)
        
        return results


def get_available_reviewers(conference, exclude_with_conflicts_for_paper=None):
    """
    Get available reviewers for a conference.
    
    Args:
        conference: Conference object
        exclude_with_conflicts_for_paper: Optional paper to exclude conflicting reviewers
    
    Returns:
        QuerySet of User objects
    """
    reviewers = User.objects.filter(
        role=User.Role.REVIEWER,
        is_active=True
    )
    
    if exclude_with_conflicts_for_paper:
        conflict_user_ids = ConflictOfInterest.objects.filter(
            paper=exclude_with_conflicts_for_paper,
            is_resolved=False
        ).values_list('user_id', flat=True)
        
        reviewers = reviewers.exclude(id__in=conflict_user_ids)
    
    return reviewers


def get_available_area_chairs(conference):
    """
    Get available area chairs for a conference.
    
    Args:
        conference: Conference object
    
    Returns:
        QuerySet of User objects
    """
    return User.objects.filter(
        role=User.Role.AREA_CHAIR,
        is_active=True
    )
