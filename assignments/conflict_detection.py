"""
Conflict of Interest Detection Module

This module provides algorithms to automatically detect conflicts of interest
between reviewers/authors and papers.

Detection Rules:
1. Same Institution - Reviewer and author are from the same institution
2. Recent Collaboration - Reviewer and author have collaborated (based on past papers)
3. Advisor-Advisee Relationship - Detected through keywords in profile/bio
4. Family/Personal Relationship - Self-reported or flagged by system
5. Financial Relationship - Self-reported
"""
import re
from difflib import SequenceMatcher
from datetime import datetime, timedelta
from django.utils import timezone

from .models import ConflictOfInterest
from papers.models import Paper
from accounts.models import User


class ConflictDetector:
    """
    Conflict of interest detector class.
    
    Example usage:
        detector = ConflictDetector()
        conflicts = detector.detect_all_conflicts_for_paper(paper)
        for conflict in conflicts:
            conflict.save()
    """
    
    INSTITUTION_SIMILARITY_THRESHOLD = 0.8
    RECENT_COLLABORATION_YEARS = 5
    
    ADVISOR_KEYWORDS = [
        'advisor', 'adviser', 'supervisor', 'mentor', 'phd advisor',
        '博士导师', '导师', '指导教师', '博士后导师', '指导老师'
    ]
    
    STUDENT_KEYWORDS = [
        'phd student', 'graduate student', 'student', 'former student',
        '博士生', '研究生', '学生', '毕业生', ' former phd'
    ]
    
    def __init__(self):
        self.advisor_patterns = [
            re.compile(r'\b' + kw + r'\b', re.IGNORECASE) 
            for kw in self.ADVISOR_KEYWORDS
        ]
        self.student_patterns = [
            re.compile(r'\b' + kw + r'\b', re.IGNORECASE) 
            for kw in self.STUDENT_KEYWORDS
        ]
    
    def detect_all_conflicts_for_paper(self, paper):
        """
        Detect all potential conflicts for a given paper.
        
        Args:
            paper: Paper object
            
        Returns:
            List of unsaved ConflictOfInterest objects
        """
        conflicts = []
        
        paper_authors = list(paper.authors.all())
        
        potential_reviewers = User.objects.filter(
            role__in=[User.Role.REVIEWER, User.Role.AREA_CHAIR]
        )
        
        for reviewer in potential_reviewers:
            conflict = self.detect_conflict_between(reviewer, paper_authors, paper)
            if conflict:
                conflicts.append(conflict)
        
        for author in paper_authors:
            conflict = self.detect_conflict_between(author, paper_authors, paper, is_author=True)
            if conflict:
                conflicts.append(conflict)
        
        return conflicts
    
    def detect_conflict_between(self, user, paper_authors, paper, is_author=False):
        """
        Detect conflict between a user and paper authors.
        
        Args:
            user: User object (reviewer or author)
            paper_authors: List of paper authors
            paper: Paper object
            is_author: Whether the user is an author of the paper
            
        Returns:
            ConflictOfInterest object if conflict detected, None otherwise
        """
        conflict_type = None
        description = ""
        
        for author in paper_authors:
            if user.id == author.id:
                continue
            
            if self._check_same_institution(user, author):
                conflict_type = ConflictOfInterest.ConflictType.SAME_INSTITUTION
                description = f"审稿人 {user.get_full_name()} 与作者 {author.get_full_name()} 来自同一机构: {user.affiliation}"
                break
            
            if self._check_advisor_advisee_relationship(user, author):
                conflict_type = ConflictOfInterest.ConflictType.ADVISOR_ADVISEE
                description = f"审稿人 {user.get_full_name()} 与作者 {author.get_full_name()} 存在师生关系"
                break
            
            if self._check_recent_collaboration(user, author):
                conflict_type = ConflictOfInterest.ConflictType.RECENT_COLLABORATION
                description = f"审稿人 {user.get_full_name()} 与作者 {author.get_full_name()} 近期有合作"
                break
        
        if is_author:
            for author in paper_authors:
                if user.id == author.id:
                    continue
                if self._check_family_keywords(user, author):
                    conflict_type = ConflictOfInterest.ConflictType.FAMILY
                    description = f"作者 {user.get_full_name()} 与作者 {author.get_full_name()} 存在亲属关系"
                    break
        
        if conflict_type:
            return ConflictOfInterest(
                paper=paper,
                user=user,
                conflict_type=conflict_type,
                description=description,
                detected_automatically=True
            )
        
        return None
    
    def _check_same_institution(self, user1, user2):
        """
        Check if two users are from the same institution.
        Uses string similarity to handle variations like "MIT" vs "Massachusetts Institute of Technology".
        """
        if not user1.affiliation or not user2.affiliation:
            return False
        
        aff1 = self._normalize_institution(user1.affiliation)
        aff2 = self._normalize_institution(user2.affiliation)
        
        if aff1 == aff2:
            return True
        
        similarity = SequenceMatcher(None, aff1, aff2).ratio()
        if similarity >= self.INSTITUTION_SIMILARITY_THRESHOLD:
            return True
        
        common_words = self._get_common_words(aff1, aff2)
        if len(common_words) >= 2:
            return True
        
        return False
    
    def _normalize_institution(self, affiliation):
        """Normalize institution name for comparison."""
        if not affiliation:
            return ""
        
        affiliation = affiliation.lower().strip()
        
        replacements = {
            'univ': 'university',
            'inst': 'institute',
            'tech': 'technology',
            'dept': 'department',
            'lab': 'laboratory',
            'coll': 'college',
            'sch': 'school',
            '中心': 'center',
            '研究院': 'institute',
            '研究所': 'institute',
            '大学': 'university',
            '学院': 'college',
            '系': 'department',
        }
        
        for old, new in replacements.items():
            affiliation = affiliation.replace(old, new)
        
        affiliation = re.sub(r'[^\w\s]', ' ', affiliation)
        affiliation = re.sub(r'\s+', ' ', affiliation)
        
        return affiliation.strip()
    
    def _get_common_words(self, s1, s2):
        """Get common significant words between two strings."""
        stop_words = {'the', 'a', 'an', 'of', 'in', 'for', 'and', 'or', 'on', 'at', 'to', 'with'}
        words1 = set(w for w in s1.split() if len(w) > 2 and w not in stop_words)
        words2 = set(w for w in s2.split() if len(w) > 2 and w not in stop_words)
        return words1 & words2
    
    def _check_advisor_advisee_relationship(self, user1, user2):
        """
        Check for advisor-advisee relationship based on profile keywords.
        This is a heuristic detection - it looks for advisor/student keywords
        in user bios and research areas.
        """
        combined_text1 = f"{user1.bio} {user1.research_areas}".lower()
        combined_text2 = f"{user2.bio} {user2.research_areas}".lower()
        
        user1_has_advisor = any(p.search(combined_text1) for p in self.advisor_patterns)
        user1_has_student = any(p.search(combined_text1) for p in self.student_patterns)
        
        user2_has_advisor = any(p.search(combined_text2) for p in self.advisor_patterns)
        user2_has_student = any(p.search(combined_text2) for p in self.student_patterns)
        
        if (user1_has_advisor and user2_has_student) or (user1_has_student and user2_has_advisor):
            name1 = user1.get_full_name().lower()
            name2 = user2.get_full_name().lower()
            
            parts1 = name1.split()
            parts2 = name2.split()
            
            if len(parts1) > 0 and len(parts2) > 0:
                last_name1 = parts1[-1] if parts1 else ""
                last_name2 = parts2[-1] if parts2 else ""
                
                if last_name1 and last_name2:
                    if last_name1 in combined_text2 or last_name2 in combined_text1:
                        return True
        
        return False
    
    def _check_recent_collaboration(self, user1, user2):
        """
        Check if two users have collaborated recently.
        This checks if they are co-authors on any papers in the system
        within the last N years.
        """
        cutoff_date = timezone.now() - timedelta(days=self.RECENT_COLLABORATION_YEARS * 365)
        
        user1_papers = Paper.objects.filter(
            authors=user1,
            created_at__gte=cutoff_date
        ).values_list('id', flat=True)
        
        user2_papers = Paper.objects.filter(
            authors=user2,
            created_at__gte=cutoff_date
        ).values_list('id', flat=True)
        
        common_papers = set(user1_papers) & set(user2_papers)
        
        return len(common_papers) > 0
    
    def _check_family_keywords(self, user1, user2):
        """
        Check for family relationship keywords in profiles.
        This is a simple check for family-related keywords.
        """
        family_keywords = [
            'brother', 'sister', 'father', 'mother', 'parent', 'son', 'daughter',
            'husband', 'wife', 'spouse', 'partner', 'relative', 'family',
            '哥哥', '弟弟', '姐姐', '妹妹', '父亲', '母亲', '父母',
            '儿子', '女儿', '丈夫', '妻子', '配偶', '伴侣', '亲戚', '家人'
        ]
        
        combined_text = f"{user1.bio} {user1.research_areas} {user2.bio} {user2.research_areas}".lower()
        
        name1 = user1.get_full_name().lower()
        name2 = user2.get_full_name().lower()
        
        for kw in family_keywords:
            if kw in combined_text:
                if name1 in combined_text or name2 in combined_text:
                    return True
        
        return False


def auto_detect_conflicts_for_paper(paper):
    """
    Convenience function to detect and save conflicts for a paper.
    
    Args:
        paper: Paper object
    
    Returns:
        Number of conflicts detected and saved
    """
    detector = ConflictDetector()
    conflicts = detector.detect_all_conflicts_for_paper(paper)
    
    saved_count = 0
    for conflict in conflicts:
        existing = ConflictOfInterest.objects.filter(
            paper=conflict.paper,
            user=conflict.user,
            conflict_type=conflict.conflict_type
        ).first()
        
        if not existing:
            conflict.save()
            saved_count += 1
    
    return saved_count


def check_conflict_for_assignment(assignment):
    """
    Check for conflicts when assigning a paper to a reviewer.
    
    Args:
        assignment: PaperAssignment object
    
    Returns:
        Tuple (has_conflict, conflicts) where:
        - has_conflict: boolean indicating if any conflict exists
        - conflicts: list of ConflictOfInterest objects
    """
    detector = ConflictDetector()
    
    if assignment.reviewer:
        reviewer = assignment.reviewer
        paper_authors = list(assignment.paper.authors.all())
        
        conflict = detector.detect_conflict_between(reviewer, paper_authors, assignment.paper)
        
        if conflict:
            existing = ConflictOfInterest.objects.filter(
                paper=conflict.paper,
                user=conflict.user
            ).first()
            
            if not existing:
                conflict.save()
                return True, [conflict]
            return True, [existing]
    
    return False, []
