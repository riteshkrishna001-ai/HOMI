from django.contrib import admin
from django.utils.html import format_html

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

admin.site.site_header = 'Homi · MCE Hassan Admin'
admin.site.site_title = 'Homi Admin'
admin.site.index_title = 'Campus Administration & Moderation'


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = (
        'full_name',
        'usn',
        'department_code',
        'year_display',
        'hometown',
        'is_staff_user',
        'is_active_user',
        'created_at',
    )
    list_filter = ('department_code', 'user__is_staff', 'user__is_active')
    search_fields = ('full_name', 'usn', 'hometown')
    readonly_fields = ('created_at', 'updated_at')
    actions = ('activate_accounts', 'suspend_accounts')

    @admin.display(description='Year')
    def year_display(self, obj):
        return f'{obj.year_ordinal} year'

    @admin.display(boolean=True, description='Staff')
    def is_staff_user(self, obj):
        return obj.user.is_staff

    @admin.display(boolean=True, description='Active')
    def is_active_user(self, obj):
        return obj.user.is_active

    @admin.action(description='Activate selected student accounts')
    def activate_accounts(self, request, queryset):
        user_ids = queryset.values_list('user_id', flat=True)
        updated = queryset.model._meta.get_field('user').related_model.objects.filter(
            id__in=user_ids
        ).update(is_active=True)
        self.message_user(request, f'Activated {updated} account(s).')

    @admin.action(description='Suspend selected non-staff accounts')
    def suspend_accounts(self, request, queryset):
        user_ids = queryset.exclude(user=request.user).filter(user__is_staff=False).values_list(
            'user_id', flat=True
        )
        updated = queryset.model._meta.get_field('user').related_model.objects.filter(
            id__in=user_ids
        ).update(is_active=False)
        self.message_user(request, f'Suspended {updated} non-staff account(s).')


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ('sort_order', 'title', 'category', 'neighborhood', 'tariff', 'contact')
    list_display_links = ('title',)
    list_editable = ('sort_order',)
    list_filter = ('category',)
    search_fields = ('title', 'neighborhood', 'description', 'tip', 'contact')
    ordering = ('sort_order', 'id')


@admin.register(SavedPlace)
class SavedPlaceAdmin(admin.ModelAdmin):
    list_display = ('user', 'place', 'created_at')
    list_select_related = ('user', 'place')


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    fields = ('author', 'body', 'initial_helpful', 'created_at')
    readonly_fields = ('created_at',)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'author', 'is_anonymous', 'answer_total', 'created_at')
    list_filter = ('category', 'is_anonymous')
    search_fields = ('title', 'body', 'author__username')
    list_select_related = ('author',)
    inlines = (AnswerInline,)

    @admin.display(description='Answers')
    def answer_total(self, obj):
        return obj.answers.count()


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('question', 'author', 'helpful_total', 'created_at')
    search_fields = ('body', 'question__title', 'author__username')
    list_select_related = ('question', 'author')

    @admin.display(description='Helpful')
    def helpful_total(self, obj):
        return obj.helpful_count


@admin.register(HelpfulVote)
class HelpfulVoteAdmin(admin.ModelAdmin):
    list_display = ('answer', 'user', 'created_at')
    list_select_related = ('answer', 'user')


@admin.register(StudyGroup)
class StudyGroupAdmin(admin.ModelAdmin):
    list_display = ('title', 'subject', 'when_text', 'where', 'total_members', 'created_at')
    search_fields = ('title', 'subject', 'where')
    filter_horizontal = ('members',)

    @admin.display(description='Members')
    def total_members(self, obj):
        return obj.member_count


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('title', 'when_text', 'where', 'total_rsvps', 'created_at')
    search_fields = ('title', 'where')
    filter_horizontal = ('attendees',)

    @admin.display(description='Going')
    def total_rsvps(self, obj):
        return obj.rsvp_count


@admin.register(DirectMessage)
class DirectMessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'recipient', 'short_body', 'created_at')
    search_fields = ('sender__username', 'recipient__username', 'body')
    list_select_related = ('sender', 'recipient')

    @admin.display(description='Message')
    def short_body(self, obj):
        return format_html('{}', obj.body[:60])
