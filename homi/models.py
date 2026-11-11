from django.contrib.auth.models import User
from django.db import models

from .services import (
    BRANCHES,
    ORDINALS,
    PLACE_CATEGORY_META,
    QUESTION_CATEGORIES,
    derive_usn_info,
)


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    usn = models.CharField(max_length=10, unique=True)
    full_name = models.CharField(max_length=100)
    department_code = models.CharField(max_length=4)
    hometown = models.CharField(max_length=100, blank=True, default='')
    goals = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.full_name} ({self.department_code})'

    def get_year(self, reference_date=None) -> int:
        info = derive_usn_info(self.usn, reference_date=reference_date)
        return info['year'] if info else 1

    @property
    def year_of_study(self) -> int:
        return self.get_year()

    @property
    def year_ordinal(self) -> str:
        return ORDINALS[self.year_of_study - 1]

    @property
    def department_name(self) -> str:
        return BRANCHES.get(self.department_code, self.department_code)

    @property
    def first_name(self) -> str:
        parts = (self.full_name or '').strip().split()
        return parts[0] if parts else 'Student'

    @property
    def initials(self) -> str:
        parts = (self.full_name or '').strip().split()[:2]
        letters = ''.join(p[0] for p in parts if p).upper()
        return letters or '?'

    @property
    def is_senior_guide(self) -> bool:
        return self.year_of_study >= 2


class Place(models.Model):
    CATEGORY_CHOICES = [(k, v[1]) for k, v in PLACE_CATEGORY_META.items()]

    category = models.CharField(max_length=16, choices=CATEGORY_CHOICES)
    title = models.CharField(max_length=150, unique=True)
    neighborhood = models.CharField(max_length=150)
    tariff = models.CharField(max_length=100)
    description = models.TextField()
    tip = models.TextField()
    contact = models.CharField(max_length=80)
    latitude = models.FloatField()
    longitude = models.FloatField()
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.title

    @property
    def category_badge(self) -> str:
        return PLACE_CATEGORY_META.get(self.category, ('?', 'Place'))[0]

    @property
    def category_label(self) -> str:
        return PLACE_CATEGORY_META.get(self.category, ('?', 'Place'))[1]

    @property
    def google_maps_url(self) -> str:
        return f'https://www.google.com/maps/search/?api=1&query={self.latitude},{self.longitude}'

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'category': self.category,
            'title': self.title,
            'neighborhood': self.neighborhood,
            'tariff': self.tariff,
            'desc': self.description,
            'tip': self.tip,
            'contact': self.contact,
            'lat': self.latitude,
            'lng': self.longitude,
            'maps_url': self.google_maps_url,
        }


class SavedPlace(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_places')
    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name='saved_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'place'], name='unique_saved_place_per_user'),
        ]

    def __str__(self):
        return f'{self.user_id} saved {self.place_id}'


class Question(models.Model):
    CATEGORY_CHOICES = list(QUESTION_CATEGORIES.items())

    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='questions')
    category = models.CharField(max_length=16, choices=CATEGORY_CHOICES, default='general')
    title = models.CharField(max_length=200)
    body = models.TextField()
    is_anonymous = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return self.title

    @property
    def category_label(self) -> str:
        return QUESTION_CATEGORIES.get(self.category, 'General')

    @property
    def display_author(self) -> str:
        profile = getattr(self.author, 'profile', None)
        year = profile.year_of_study if profile else 1
        if self.is_anonymous:
            return 'Anonymous fresher' if year == 1 else 'Anonymous student'
        return profile.full_name if profile else 'MCE student'


class Answer(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='answers')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='answers')
    body = models.TextField()
    initial_helpful = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'Answer #{self.id} to Q#{self.question_id}'

    @property
    def author_name(self) -> str:
        profile = getattr(self.author, 'profile', None)
        return profile.full_name if profile else 'MCE student'

    @property
    def author_role(self) -> str:
        profile = getattr(self.author, 'profile', None)
        if not profile:
            return '1st year fresher'
        kind = 'fresher' if profile.year_of_study == 1 else 'senior'
        return f'{profile.year_ordinal} year {kind}'

    @property
    def has_senior_badge(self) -> bool:
        profile = getattr(self.author, 'profile', None)
        return bool(profile and profile.year_of_study >= 2)

    @property
    def badge_text(self) -> str:
        return '★ Senior guide' if self.has_senior_badge else ''

    @property
    def helpful_count(self) -> int:
        return self.initial_helpful + self.votes.count()


class HelpfulVote(models.Model):
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE, related_name='votes')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='helpful_votes')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['answer', 'user'], name='unique_helpful_vote_per_user'),
        ]

    def __str__(self):
        return f'Vote by user {self.user_id} on answer {self.answer_id}'


class StudyGroup(models.Model):
    title = models.CharField(max_length=120)
    subject = models.CharField(max_length=120)
    when_text = models.CharField(max_length=120)
    where = models.CharField(max_length=120, default='To be decided')
    creator = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_study_groups',
    )
    initial_members = models.PositiveIntegerField(default=0)
    members = models.ManyToManyField(User, related_name='study_groups', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return self.title

    @property
    def member_count(self) -> int:
        return self.initial_members + self.members.count()


class Event(models.Model):
    title = models.CharField(max_length=150)
    when_text = models.CharField(max_length=120)
    where = models.CharField(max_length=150)
    initial_rsvps = models.PositiveIntegerField(default=0)
    attendees = models.ManyToManyField(User, related_name='rsvp_events', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.title

    @property
    def rsvp_count(self) -> int:
        return self.initial_rsvps + self.attendees.count()


class DirectMessage(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages')
    body = models.TextField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'DM {self.sender_id} -> {self.recipient_id}'
