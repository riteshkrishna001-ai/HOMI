from django.contrib import admin

from .models import (
    Answer,
    DirectMessage,
    Event,
    HelpfulVote,
    Place,
    Profile,
    Question,
    SavedPlace,
    StudyGroup,
)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'usn', 'department_code', 'hometown', 'created_at')
    search_fields = ('full_name', 'usn', 'hometown')


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'neighborhood', 'tariff')
    list_filter = ('category',)
    search_fields = ('title', 'neighborhood', 'description')


@admin.register(SavedPlace)
class SavedPlaceAdmin(admin.ModelAdmin):
    list_display = ('user', 'place', 'created_at')


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'is_anonymous', 'created_at')
    list_filter = ('category', 'is_anonymous')


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('question', 'author', 'initial_helpful', 'created_at')


@admin.register(HelpfulVote)
class HelpfulVoteAdmin(admin.ModelAdmin):
    list_display = ('answer', 'user', 'created_at')


@admin.register(StudyGroup)
class StudyGroupAdmin(admin.ModelAdmin):
    list_display = ('title', 'subject', 'when_text', 'where', 'initial_members')


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('title', 'when_text', 'where', 'initial_rsvps')


@admin.register(DirectMessage)
class DirectMessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'recipient', 'created_at')
