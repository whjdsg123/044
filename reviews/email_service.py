"""
Email Service for Conference Review System

This module provides functions to send various types of email notifications:
- Reviewer invitation emails
- Paper submission confirmations
- Decision notifications
- Review submission confirmations
- Deadline reminders
"""
from django.conf import settings
from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.utils import timezone
from django.urls import reverse

from .models import Notification
from assignments.models import PaperAssignment
from papers.models import Paper
from conferences.models import Conference


class EmailService:
    """
    Email service class for sending notifications.
    
    Example usage:
        email_service = EmailService()
        email_service.send_reviewer_invitation(assignment)
    """
    
    def __init__(self):
        self.from_email = settings.DEFAULT_FROM_EMAIL
        self.system_name = getattr(settings, 'CONFERENCE_SYSTEM_NAME', '学术会议论文审稿系统')
        self.system_url = getattr(settings, 'CONFERENCE_SYSTEM_URL', 'http://localhost:8000')
    
    def _send_email(self, subject, template_name, context, to_email, cc=None, bcc=None):
        """
        Internal method to send an email using Django's email system.
        
        Args:
            subject: Email subject
            template_name: Path to the email template (without .html)
            context: Dictionary of context variables for the template
            to_email: Recipient email address
            cc: List of CC email addresses
            bcc: List of BCC email addresses
        
        Returns:
            True if email was sent successfully, False otherwise
        """
        try:
            context['system_name'] = self.system_name
            context['system_url'] = self.system_url
            context['current_year'] = timezone.now().year
            
            html_content = render_to_string(f'emails/{template_name}.html', context)
            text_content = strip_tags(html_content)
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=self.from_email,
                to=[to_email],
                cc=cc or [],
                bcc=bcc or []
            )
            email.attach_alternative(html_content, "text/html")
            
            email.send()
            return True
            
        except Exception as e:
            print(f"Email sending failed: {str(e)}")
            return False
    
    def send_reviewer_invitation(self, assignment):
        """
        Send a review invitation email to a reviewer.
        
        Args:
            assignment: PaperAssignment object for the reviewer
        
        Returns:
            True if email was sent successfully
        """
        reviewer = assignment.reviewer
        paper = assignment.paper
        conference = paper.conference
        
        context = {
            'reviewer_name': reviewer.get_full_name(),
            'paper_title': paper.title,
            'conference_name': conference.name,
            'conference_short': conference.short_name,
            'review_deadline': conference.review_deadline,
            'assignment_id': assignment.id,
            'paper_id': paper.id,
            'conference_id': conference.id,
            'accept_url': f"{self.system_url}{reverse('assignments:accept', kwargs={'pk': assignment.id})}",
            'decline_url': f"{self.system_url}{reverse('assignments:decline', kwargs={'pk': assignment.id})}",
            'dashboard_url': f"{self.system_url}{reverse('dashboard')}",
        }
        
        if conference.is_blind_review:
            context['is_blind_review'] = True
        
        subject = f"{conference.short_name}: 审稿邀请 - \"{paper.title[:50]}...\""
        
        success = self._send_email(
            subject=subject,
            template_name='reviewer_invitation',
            context=context,
            to_email=reviewer.email
        )
        
        if success:
            Notification.objects.create(
                recipient=reviewer,
                paper=paper,
                notification_type=Notification.NotificationType.REVIEW_INVITATION,
                title=subject,
                message=f"您已被邀请为论文 \"{paper.title}\" 审稿。请在 {conference.review_deadline} 前完成。"
            )
        
        return success
    
    def send_paper_submission_confirmation(self, paper):
        """
        Send a confirmation email to authors after paper submission.
        
        Args:
            paper: Paper object that was submitted
        
        Returns:
            True if email was sent successfully
        """
        authors = list(paper.authors.all())
        corresponding_author = paper.corresponding_author
        conference = paper.conference
        
        context = {
            'paper_title': paper.title,
            'conference_name': conference.name,
            'conference_short': conference.short_name,
            'paper_id': paper.id,
            'submission_deadline': conference.submission_deadline,
            'authors': [a.get_full_name() for a in authors],
            'version_number': paper.latest_version.version_number if paper.latest_version else 1,
        }
        
        subject = f"{conference.short_name}: 论文提交确认 - 编号 #{paper.id}"
        
        success = False
        for author in authors:
            context['author_name'] = author.get_full_name()
            context['is_corresponding'] = (author.id == corresponding_author.id) if corresponding_author else False
            
            if self._send_email(
                subject=subject,
                template_name='paper_submission_confirmation',
                context=context,
                to_email=author.email
            ):
                success = True
                
                Notification.objects.create(
                    recipient=author,
                    paper=paper,
                    notification_type=Notification.NotificationType.PAPER_SUBMITTED,
                    title=subject,
                    message=f"您的论文 \"{paper.title}\" 已成功提交到 {conference.name}。"
                )
        
        return success
    
    def send_decision_notification(self, decision):
        """
        Send decision notification email to authors.
        
        Args:
            decision: Decision object
        
        Returns:
            True if email was sent successfully
        """
        paper = decision.paper
        conference = paper.conference
        authors = list(paper.authors.all())
        
        decision_text = {
            'ACCEPT': '已接收',
            'ACCEPTED_WITH_MINOR': '小修后接收',
            'ACCEPTED_WITH_MAJOR': '大修后接收',
            'REJECT': '已拒绝',
        }.get(decision.decision, '待定')
        
        context = {
            'paper_title': paper.title,
            'conference_name': conference.name,
            'conference_short': conference.short_name,
            'paper_id': paper.id,
            'decision': decision.decision,
            'decision_text': decision_text,
            'decision_comments': decision.comments,
            'final_version_deadline': decision.final_version_deadline,
            'decision_date': decision.created_at,
        }
        
        subject = f"{conference.short_name}: 论文审稿结果 - \"{paper.title[:50]}...\""
        
        success = False
        for author in authors:
            context['author_name'] = author.get_full_name()
            
            if self._send_email(
                subject=subject,
                template_name='decision_notification',
                context=context,
                to_email=author.email
            ):
                success = True
                
                Notification.objects.create(
                    recipient=author,
                    paper=paper,
                    notification_type=Notification.NotificationType.DECISION_MADE,
                    title=subject,
                    message=f"您的论文 \"{paper.title}\" 的审稿结果已出：{decision_text}"
                )
        
        if success:
            decision.is_notified = True
            decision.save()
        
        return success
    
    def send_review_submission_confirmation(self, review):
        """
        Send confirmation email to reviewer after submitting a review.
        
        Args:
            review: Review object
        
        Returns:
            True if email was sent successfully
        """
        reviewer = review.reviewer
        paper = review.paper
        conference = paper.conference
        
        context = {
            'reviewer_name': reviewer.get_full_name(),
            'paper_title': paper.title,
            'conference_name': conference.name,
            'conference_short': conference.short_name,
            'submitted_at': review.submitted_at or timezone.now(),
            'recommendation': review.get_recommendation_display() if review.recommendation else '无',
        }
        
        subject = f"{conference.short_name}: 审稿提交确认 - \"{paper.title[:50]}...\""
        
        success = self._send_email(
            subject=subject,
            template_name='review_submission_confirmation',
            context=context,
            to_email=reviewer.email
        )
        
        if success:
            Notification.objects.create(
                recipient=reviewer,
                paper=paper,
                notification_type=Notification.NotificationType.REVIEW_SUBMITTED,
                title=subject,
                message=f"感谢您的审稿！您对论文 \"{paper.title}\" 的审稿意见已成功提交。"
            )
        
        return success
    
    def send_deadline_reminder(self, user, paper, deadline_type, days_left):
        """
        Send a deadline reminder email.
        
        Args:
            user: User object to send to
            paper: Related Paper object (optional)
            deadline_type: Type of deadline ('submission', 'review', 'final')
            days_left: Number of days left until deadline
        
        Returns:
            True if email was sent successfully
        """
        deadline_labels = {
            'submission': '投稿截止',
            'review': '审稿截止',
            'final': '终稿截止',
        }
        
        context = {
            'user_name': user.get_full_name(),
            'deadline_type': deadline_labels.get(deadline_type, deadline_type),
            'days_left': days_left,
            'urgent': days_left <= 2,
        }
        
        if paper:
            context['paper_title'] = paper.title
            context['paper_id'] = paper.id
            if paper.conference:
                context['conference_name'] = paper.conference.name
                context['conference_short'] = paper.conference.short_name
        
        subject = f"提醒：{deadline_labels.get(deadline_type, '截止日期')}还剩 {days_left} 天"
        
        if paper:
            subject = f"{paper.conference.short_name if paper.conference else '提醒'}: {subject} - \"{paper.title[:40]}...\""
        
        success = self._send_email(
            subject=subject,
            template_name='deadline_reminder',
            context=context,
            to_email=user.email
        )
        
        if success:
            Notification.objects.create(
                recipient=user,
                paper=paper,
                notification_type=Notification.NotificationType.REMINDER,
                title=subject,
                message=f"提醒：{deadline_labels.get(deadline_type, '截止日期')}还剩 {days_left} 天"
            )
        
        return success
    
    def send_assignment_notification(self, assignment):
        """
        Send notification when a paper is assigned to an area chair or reviewer.
        
        Args:
            assignment: PaperAssignment object
        
        Returns:
            True if email was sent successfully
        """
        if assignment.assignment_type == PaperAssignment.AssignmentType.AREA_CHAIR:
            assignee = assignment.area_chair
            role_text = '领域主席'
        else:
            assignee = assignment.reviewer
            role_text = '审稿人'
        
        paper = assignment.paper
        conference = paper.conference
        
        context = {
            'assignee_name': assignee.get_full_name(),
            'role_text': role_text,
            'paper_title': paper.title,
            'conference_name': conference.name,
            'conference_short': conference.short_name,
            'assignment_id': assignment.id,
        }
        
        if conference.is_blind_review and assignment.assignment_type == PaperAssignment.AssignmentType.REVIEWER:
            context['is_blind_review'] = True
        
        subject = f"{conference.short_name}: 论文分配 - \"{paper.title[:50]}...\""
        
        success = self._send_email(
            subject=subject,
            template_name='assignment_notification',
            context=context,
            to_email=assignee.email
        )
        
        if success:
            Notification.objects.create(
                recipient=assignee,
                paper=paper,
                notification_type=Notification.NotificationType.PAPER_ASSIGNED,
                title=subject,
                message=f"您已被分配为论文 \"{paper.title}\" 的{role_text}。"
            )
        
        return success
    
    def send_welcome_email(self, user):
        """
        Send welcome email to new users.
        
        Args:
            user: User object
        
        Returns:
            True if email was sent successfully
        """
        context = {
            'user_name': user.get_full_name(),
            'user_email': user.email,
            'role': user.get_role_display(),
        }
        
        subject = f"欢迎加入 {self.system_name}"
        
        return self._send_email(
            subject=subject,
            template_name='welcome',
            context=context,
            to_email=user.email
        )
    
    def send_password_reset_email(self, user, reset_url):
        """
        Send password reset email.
        
        Args:
            user: User object
            reset_url: Full URL for password reset
        
        Returns:
            True if email was sent successfully
        """
        context = {
            'user_name': user.get_full_name(),
            'reset_url': reset_url,
        }
        
        subject = f"{self.system_name}: 密码重置请求"
        
        return self._send_email(
            subject=subject,
            template_name='password_reset',
            context=context,
            to_email=user.email
        )


email_service = EmailService()


def send_reviewer_invitation(assignment):
    """Convenience function to send reviewer invitation."""
    return email_service.send_reviewer_invitation(assignment)


def send_paper_submission_confirmation(paper):
    """Convenience function to send paper submission confirmation."""
    return email_service.send_paper_submission_confirmation(paper)


def send_decision_notification(decision):
    """Convenience function to send decision notification."""
    return email_service.send_decision_notification(decision)


def send_review_submission_confirmation(review):
    """Convenience function to send review submission confirmation."""
    return email_service.send_review_submission_confirmation(review)


def send_assignment_notification(assignment):
    """Convenience function to send assignment notification."""
    return email_service.send_assignment_notification(assignment)
