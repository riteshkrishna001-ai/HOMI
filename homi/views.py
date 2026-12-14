import json
from urllib.parse import urlencode

from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, IntegrityError, connection
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .context_processors import _compute_asset_version
from .forms import (
    AdminEventForm,
    AdminPlaceForm,
    AnswerForm,
    LoginForm,
    MessageForm,
    ProfileUpdateForm,
    QuestionForm,
    SignUpForm,
    StudyGroupForm,
)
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
from .services import (
    EMERGENCY_NUMBERS,
    GOALS,
    PLACE_CATEGORY_META,
    QUESTION_CATEGORIES,
    compute_match_score,
    derive_usn_info,
    get_client_ip,
    is_rate_limited,
)

LEGACY_HTML_MAP = {
    'index.html': 'landing',
    'login.html': 'login',
    'explore.html': 'explore',
    'places.html': 'places',
    'community.html': 'community',
    'friends.html': 'friends',
    'study.html': 'study',
    'events.html': 'events',
    'messages.html': 'messages',
    'emergency.html': 'emergency',
    'profile.html': 'profile',
}


def _relative_time(dt) -> str:
    delta = timezone.now() - dt
    seconds = max(0, int(delta.total_seconds()))
    if seconds < 60:
        return 'Just now'
    minutes = seconds // 60
    if minutes < 60:
        return f'{minutes} minute{"s" if minutes != 1 else ""} ago'
    hours = minutes // 60
    if hours < 24:
        return f'{hours} hour{"s" if hours != 1 else ""} ago'
    days = hours // 24
    if days == 1:
        return 'Yesterday'
    return f'{days} days ago'


def _wants_json(request) -> bool:
    accept = request.headers.get('Accept', '')
    return (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or 'application/json' in accept
    )


def _safe_next_url(request, raw_next: str | None) -> str | None:
    if not raw_next:
        return None
    candidate = raw_next.strip()
    if candidate in LEGACY_HTML_MAP:
        candidate = reverse(LEGACY_HTML_MAP[candidate])
    if url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return None


def _get_or_create_profile(user: User) -> Profile | None:
    profile = getattr(user, 'profile', None)
    if profile:
        return profile
    info = derive_usn_info(user.username)
    if info:
        profile, _ = Profile.objects.get_or_create(
            user=user,
            defaults={
                'usn': info['usn'],
                'full_name': user.get_full_name() or user.first_name or 'MCE Student',
                'department_code': info['code'],
                'hometown': '',
                'goals': [],
            },
        )
        return profile
    return None


def _serialize_question(question: Question, voted_answer_ids: set[int]) -> dict:
    answers_data = []
    for ans in question.answers.all():
        answers_data.append(
            {
                'id': ans.id,
                'by': ans.author_name,
                'role': ans.author_role,
                'badge': ans.badge_text,
                'text': ans.body,
                'helpful': ans.helpful_count,
                'voted': ans.id in voted_answer_ids,
            }
        )
    return {
        'id': question.id,
        'cat': question.category,
        'cat_label': question.category_label,
        'title': question.title,
        'body': question.body,
        'by': question.display_author,
        'ago': _relative_time(question.created_at),
        'answers': answers_data,
    }


def landing(request):
    places = [p.to_dict() for p in Place.objects.all()]
    return render(
        request,
        'homi/index.html',
        {
            'places_data': places,
            'places_count': len(places) or 14,
            'is_public_landing': True,
            'skip_app_css': True,
            'theme_color': '#efe9dc',
        },
    )


@never_cache
def login_view(request):
    raw_next = request.POST.get('next') or request.GET.get('next')
    safe_next = _safe_next_url(request, raw_next)
    if safe_next == reverse('login'):
        safe_next = None
    prefill_usn = (request.GET.get('usn') or '').strip().upper()
    requested_mode = request.POST.get('mode') or request.GET.get('mode')
    if requested_mode not in ('login', 'signup'):
        requested_mode = 'signup' if prefill_usn else 'login'

    if request.user.is_authenticated and request.method == 'GET' and 'switch' not in request.GET:
        return redirect(safe_next or reverse('explore'))

    login_form = LoginForm(initial={'usn': prefill_usn})
    signup_form = SignUpForm(initial={'usn': prefill_usn})
    rate_error = None

    if request.method == 'POST':
        if is_rate_limited('auth', get_client_ip(request), limit=20, window_seconds=300):
            rate_error = 'Too many attempts. Please wait a few minutes and try again.'
            status = 429
        else:
            status = 200
            if requested_mode == 'signup':
                signup_form = SignUpForm(request.POST)
                if signup_form.is_valid():
                    usn = signup_form.cleaned_data['usn']
                    password = signup_form.cleaned_data['password']
                    name = signup_form.cleaned_data['name']
                    town = signup_form.cleaned_data['town']
                    goals = [g for g in signup_form.cleaned_data.get('goals', []) if g in GOALS]
                    info = derive_usn_info(usn)
                    user = User.objects.create_user(
                        username=usn,
                        password=password,
                        first_name=name.split()[0][:30],
                    )
                    Profile.objects.create(
                        user=user,
                        usn=usn,
                        full_name=name,
                        department_code=info['code'],
                        hometown=town,
                        goals=goals,
                    )
                    auth_login(request, user)
                    return redirect(safe_next or reverse('explore'))
                status = 400
            else:
                login_form = LoginForm(request.POST)
                if login_form.is_valid():
                    usn = login_form.cleaned_data['usn']
                    password = login_form.cleaned_data['password']
                    user = authenticate(request, username=usn, password=password)
                    if user is not None and user.is_active:
                        _get_or_create_profile(user)
                        auth_login(request, user)
                        return redirect(safe_next or reverse('explore'))
                    login_form.add_error(None, 'Invalid USN or password.')
                status = 400

        return render(
            request,
            'homi/login.html',
            {
                'mode': requested_mode,
                'login_form': login_form,
                'signup_form': signup_form,
                'goals_choices': GOALS,
                'selected_goals': request.POST.getlist('goals'),
                'next_url': raw_next or '',
                'rate_error': rate_error,
            },
            status=status,
        )

    return render(
        request,
        'homi/login.html',
        {
            'mode': requested_mode,
            'login_form': login_form,
            'signup_form': signup_form,
            'goals_choices': GOALS,
            'selected_goals': [],
            'next_url': raw_next or '',
            'rate_error': None,
        },
    )


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect('landing')


@login_required
def explore(request):
    me_profile = _get_or_create_profile(request.user)
    questions_count = Question.objects.count()
    groups_count = request.user.study_groups.count()
    events_count = request.user.rsvp_events.count()
    saved_count = SavedPlace.objects.filter(user=request.user).count()

    peer_ids = set()
    sent = DirectMessage.objects.filter(sender=request.user).values_list('recipient_id', flat=True)
    received = DirectMessage.objects.filter(recipient=request.user).values_list('sender_id', flat=True)
    peer_ids.update(sent)
    peer_ids.update(received)
    chats_count = len(peer_ids)

    top_match_text = 'No matches yet'
    if me_profile:
        other_profiles = Profile.objects.exclude(user=request.user)
        scores = [compute_match_score(me_profile, other)['score'] for other in other_profiles]
        if scores:
            top_match_text = f'{max(scores)}% match'

    return render(
        request,
        'homi/explore.html',
        {
            'page_title': 'Explore',
            'active_nav': 'explore',
            'show_back': False,
            'profile': me_profile,
            'questions_count': questions_count,
            'top_match_text': top_match_text,
            'groups_count': groups_count,
            'events_count': events_count,
            'saved_count': saved_count,
            'chats_count': chats_count,
            'emergency_count': len(EMERGENCY_NUMBERS),
        },
    )


@login_required
def places_view(request):
    me_profile = _get_or_create_profile(request.user)
    places = [p.to_dict() for p in Place.objects.all()]
    saved_ids = list(
        SavedPlace.objects.filter(user=request.user).values_list('place_id', flat=True)
    )
    return render(
        request,
        'homi/places.html',
        {
            'page_title': 'Places',
            'active_nav': 'places',
            'show_back': False,
            'profile': me_profile,
            'places_data': places,
            'saved_ids': saved_ids,
        },
    )


@login_required
@require_POST
def toggle_save_place(request, place_id: int):
    place = get_object_or_404(Place, pk=place_id)
    saved_obj = SavedPlace.objects.filter(user=request.user, place=place).first()
    if saved_obj:
        saved_obj.delete()
        saved = False
    else:
        SavedPlace.objects.create(user=request.user, place=place)
        saved = True
    return JsonResponse({'place_id': place.id, 'saved': saved})


@login_required
def community(request):
    me_profile = _get_or_create_profile(request.user)
    if request.method == 'POST':
        return ask_question(request)

    questions = (
        Question.objects.select_related('author__profile')
        .prefetch_related(
            Prefetch(
                'answers',
                queryset=Answer.objects.select_related('author__profile').prefetch_related('votes'),
            )
        )
        .all()
    )
    voted_ids = set(
        HelpfulVote.objects.filter(user=request.user).values_list('answer_id', flat=True)
    )
    serialized = [_serialize_question(q, voted_ids) for q in questions]
    return render(
        request,
        'homi/community.html',
        {
            'page_title': 'Community',
            'active_nav': 'community',
            'show_back': False,
            'profile': me_profile,
            'questions': serialized,
            'question_categories': QUESTION_CATEGORIES,
        },
    )


@login_required
@require_POST
def ask_question(request):
    if is_rate_limited('post', f'u:{request.user.id}', limit=20, window_seconds=60):
        msg = 'You are posting too quickly. Please wait a minute and try again.'
        if _wants_json(request):
            return JsonResponse({'error': msg}, status=429)
        return HttpResponse(msg, status=429)

    form = QuestionForm(request.POST)
    if not form.is_valid():
        if _wants_json(request):
            return JsonResponse({'error': 'Please fill in all fields.'}, status=400)
        return redirect('community')

    question = Question.objects.create(
        author=request.user,
        category=form.cleaned_data['cat'],
        title=form.cleaned_data['title'],
        body=form.cleaned_data['body'],
        is_anonymous=form.cleaned_data['anon'],
    )
    if _wants_json(request):
        return JsonResponse({'question': _serialize_question(question, set())}, status=201)
    return redirect('community')


@login_required
@require_POST
def post_answer(request, question_id: int):
    if is_rate_limited('post', f'u:{request.user.id}', limit=20, window_seconds=60):
        msg = 'You are posting too quickly. Please wait a minute and try again.'
        if _wants_json(request):
            return JsonResponse({'error': msg}, status=429)
        return HttpResponse(msg, status=429)

    question = get_object_or_404(Question, pk=question_id)
    form = AnswerForm(request.POST)
    if not form.is_valid():
        if _wants_json(request):
            return JsonResponse({'error': 'Please enter an answer.'}, status=400)
        return redirect('community')

    answer = Answer.objects.create(
        question=question,
        author=request.user,
        body=form.cleaned_data['t'],
    )
    if _wants_json(request):
        return JsonResponse(
            {
                'answer': {
                    'id': answer.id,
                    'question_id': question.id,
                    'by': answer.author_name,
                    'role': answer.author_role,
                    'badge': answer.badge_text,
                    'text': answer.body,
                    'helpful': answer.helpful_count,
                    'voted': False,
                }
            },
            status=201,
        )
    return redirect('community')


@login_required
@require_POST
def toggle_helpful(request, answer_id: int):
    answer = get_object_or_404(Answer, pk=answer_id)
    vote = HelpfulVote.objects.filter(answer=answer, user=request.user).first()
    if vote:
        vote.delete()
        voted = False
    else:
        try:
            HelpfulVote.objects.create(answer=answer, user=request.user)
            voted = True
        except IntegrityError:
            voted = True
    count = answer.helpful_count
    if _wants_json(request):
        return JsonResponse({'answer_id': answer.id, 'voted': voted, 'helpful': count})
    return redirect('community')


@login_required
def friends(request):
    me_profile = _get_or_create_profile(request.user)
    matches = []
    if me_profile:
        other_profiles = Profile.objects.select_related('user').exclude(user=request.user)
        for other in other_profiles:
            result = compute_match_score(me_profile, other)
            matches.append(
                {
                    'user_id': other.user_id,
                    'name': other.full_name,
                    'initials': other.initials,
                    'year_ordinal': other.year_ordinal,
                    'department_name': other.department_name,
                    'hometown': other.hometown or 'Hassan',
                    'score': result['score'],
                    'reasons': result['reasons'],
                }
            )
        matches.sort(key=lambda item: (-item['score'], item['name'].lower()))

    return render(
        request,
        'homi/friends.html',
        {
            'page_title': 'Friend matches',
            'active_nav': 'friends',
            'show_back': True,
            'profile': me_profile,
            'matches': matches,
        },
    )


def _resolve_place_map_url(where_text: str, places: list[Place]) -> str:
    text = (where_text or '').strip().lower()
    if not text or text == 'to be decided':
        return ''
    places_url = reverse('places')
    keyword_targets = [
        ('green oasis', 'Green Oasis'),
        ('central library', 'Green Oasis'),
        ('mechanical', 'Mechanical Block'),
        ('main gate', 'Main Gate'),
        ('administrative office', 'KSRTC'),
        ('ksrtc', 'KSRTC'),
        ('bus stand', 'KSRTC'),
        ('sanjeevini', 'Sanjeevini'),
        ('jan aushadhi', 'Jan Aushadhi'),
        ('dwaraka', 'Dwaraka'),
        ('annapoorna', 'Annapoorna'),
        ('maharaja', 'Maharaja Park'),
        ('hasanamba', 'Hasanamba'),
    ]
    for needle, place_hint in keyword_targets:
        if needle in text:
            hint_lower = place_hint.lower()
            match = next(
                (p for p in places if hint_lower in p.title.lower() or hint_lower in p.neighborhood.lower()),
                None,
            )
            if match:
                return f'{places_url}?place={match.id}'
    return places_url


@login_required
def study(request):
    me_profile = _get_or_create_profile(request.user)
    if request.method == 'POST':
        return create_study_group(request)

    joined_ids = set(request.user.study_groups.values_list('id', flat=True))
    all_places = list(Place.objects.all())
    groups = [
        {
            'id': g.id,
            'title': g.title,
            'subject': g.subject,
            'when': g.when_text,
            'where': g.where,
            'map_url': _resolve_place_map_url(g.where, all_places),
            'count': g.member_count,
            'joined': g.id in joined_ids,
        }
        for g in StudyGroup.objects.annotate(real_members=Count('members')).all()
    ]
    return render(
        request,
        'homi/study.html',
        {
            'page_title': 'Study hub',
            'active_nav': '',
            'show_back': True,
            'profile': me_profile,
            'groups': groups,
        },
    )


@login_required
@require_POST
def create_study_group(request):
    if is_rate_limited('post', f'u:{request.user.id}', limit=20, window_seconds=60):
        msg = 'You are posting too quickly. Please wait a minute and try again.'
        if _wants_json(request):
            return JsonResponse({'error': msg}, status=429)
        return HttpResponse(msg, status=429)

    form = StudyGroupForm(request.POST)
    if not form.is_valid():
        if _wants_json(request):
            return JsonResponse({'error': 'Please fill in all fields.'}, status=400)
        return redirect('study')

    group = StudyGroup.objects.create(
        title=form.cleaned_data['title'],
        subject=form.cleaned_data['sub'],
        when_text=form.cleaned_data['when'],
        where='To be decided',
        creator=request.user,
    )
    group.members.add(request.user)

    if _wants_json(request):
        return JsonResponse(
            {
                'group': {
                    'id': group.id,
                    'title': group.title,
                    'subject': group.subject,
                    'when': group.when_text,
                    'where': group.where,
                    'map_url': '',
                    'count': group.member_count,
                    'joined': True,
                }
            },
            status=201,
        )
    return redirect('study')


@login_required
@require_POST
def toggle_study_group(request, group_id: int):
    group = get_object_or_404(StudyGroup, pk=group_id)
    if group.members.filter(pk=request.user.pk).exists():
        group.members.remove(request.user)
        joined = False
    else:
        group.members.add(request.user)
        joined = True
    count = group.member_count
    if _wants_json(request):
        return JsonResponse({'group_id': group.id, 'joined': joined, 'count': count})
    return redirect('study')


@login_required
def events(request):
    me_profile = _get_or_create_profile(request.user)
    rsvp_ids = set(request.user.rsvp_events.values_list('id', flat=True))
    all_places = list(Place.objects.all())
    event_list = [
        {
            'id': e.id,
            'title': e.title,
            'when': e.when_text,
            'where': e.where,
            'map_url': _resolve_place_map_url(e.where, all_places),
            'count': e.rsvp_count,
            'going': e.id in rsvp_ids,
        }
        for e in Event.objects.all()
    ]
    return render(
        request,
        'homi/events.html',
        {
            'page_title': 'Campus events',
            'active_nav': '',
            'show_back': True,
            'profile': me_profile,
            'events': event_list,
        },
    )


@login_required
@require_POST
def toggle_event_rsvp(request, event_id: int):
    event = get_object_or_404(Event, pk=event_id)
    if event.attendees.filter(pk=request.user.pk).exists():
        event.attendees.remove(request.user)
        going = False
    else:
        event.attendees.add(request.user)
        going = True
    count = event.rsvp_count
    if _wants_json(request):
        return JsonResponse({'event_id': event.id, 'going': going, 'count': count})
    return redirect('events')


def _build_peers_and_thread(user: User, to_id_raw: str | None):
    peer_profiles = list(
        Profile.objects.select_related('user').exclude(user=user).order_by('full_name')
    )
    if not peer_profiles:
        return [], None, []

    active_peer = None
    if to_id_raw and str(to_id_raw).isdigit():
        target_id = int(to_id_raw)
        active_peer = next((p for p in peer_profiles if p.user_id == target_id), None)
    if active_peer is None:
        active_peer = peer_profiles[0]

    all_msgs = list(
        DirectMessage.objects.filter(Q(sender=user) | Q(recipient=user)).order_by('created_at', 'id')
    )
    last_preview = {}
    thread = []
    for msg in all_msgs:
        other_id = msg.recipient_id if msg.sender_id == user.id else msg.sender_id
        last_preview[other_id] = msg.body
        if other_id == active_peer.user_id:
            thread.append(
                {
                    'id': msg.id,
                    'me': msg.sender_id == user.id,
                    'body': msg.body,
                }
            )

    peers = [
        {
            'user_id': p.user_id,
            'name': p.full_name,
            'initials': p.initials,
            'preview': last_preview.get(p.user_id, 'No messages yet'),
            'active': p.user_id == active_peer.user_id,
        }
        for p in peer_profiles
    ]
    return peers, active_peer, thread


@login_required
def messages_view(request):
    me_profile = _get_or_create_profile(request.user)
    if request.method == 'POST':
        return send_message(request)

    peers, active_peer, thread = _build_peers_and_thread(request.user, request.GET.get('to'))
    return render(
        request,
        'homi/messages.html',
        {
            'page_title': 'Messages',
            'active_nav': '',
            'show_back': True,
            'profile': me_profile,
            'peers': peers,
            'active_peer': active_peer,
            'thread': thread,
        },
    )


@login_required
@require_GET
def api_messages(request):
    peers, active_peer, thread = _build_peers_and_thread(request.user, request.GET.get('to'))
    return JsonResponse(
        {
            'active_peer_id': active_peer.user_id if active_peer else None,
            'active_peer_name': active_peer.full_name if active_peer else '',
            'peers': peers,
            'messages': thread,
        }
    )


@login_required
@require_POST
def send_message(request):
    if is_rate_limited('post', f'u:{request.user.id}', limit=30, window_seconds=60):
        msg = 'You are sending messages too quickly. Please wait a moment.'
        if _wants_json(request):
            return JsonResponse({'error': msg}, status=429)
        return HttpResponse(msg, status=429)

    recipient_id = request.POST.get('to')
    if not recipient_id or not str(recipient_id).isdigit():
        if _wants_json(request):
            return JsonResponse({'error': 'Invalid recipient.'}, status=400)
        return HttpResponseBadRequest('Invalid recipient')

    recipient = get_object_or_404(User, pk=int(recipient_id), is_active=True)
    if recipient.pk == request.user.pk:
        if _wants_json(request):
            return JsonResponse({'error': 'Cannot message yourself.'}, status=400)
        return HttpResponseBadRequest('Cannot message yourself')

    form = MessageForm(request.POST)
    if not form.is_valid():
        if _wants_json(request):
            return JsonResponse({'error': 'Message cannot be empty.'}, status=400)
        return redirect(f"{reverse('messages')}?to={recipient.pk}")

    dm = DirectMessage.objects.create(
        sender=request.user,
        recipient=recipient,
        body=form.cleaned_data['body'],
    )
    if _wants_json(request):
        return JsonResponse(
            {
                'message': {
                    'id': dm.id,
                    'me': True,
                    'body': dm.body,
                }
            },
            status=201,
        )
    return redirect(f"{reverse('messages')}?to={recipient.pk}")


@login_required
def emergency(request):
    me_profile = _get_or_create_profile(request.user)
    medical_places = Place.objects.filter(category='medical')
    return render(
        request,
        'homi/emergency.html',
        {
            'page_title': 'Emergency',
            'active_nav': '',
            'show_back': True,
            'profile': me_profile,
            'emergency_numbers': EMERGENCY_NUMBERS,
            'medical_places': medical_places,
        },
    )


def offline_emergency(request):
    medical_places = Place.objects.filter(category='medical')
    return render(
        request,
        'homi/offline_emergency.html',
        {
            'page_title': 'Emergency',
            'emergency_numbers': EMERGENCY_NUMBERS,
            'medical_places': medical_places,
        },
    )


@require_GET
def api_emergency(request):
    medical_places = [p.to_dict() for p in Place.objects.filter(category='medical')]
    return JsonResponse(
        {
            'numbers': EMERGENCY_NUMBERS,
            'medical_places': medical_places,
        }
    )


@login_required
def profile_view(request):
    me_profile = _get_or_create_profile(request.user)
    saved_message = ''
    if request.GET.get('cleared') == '1':
        saved_message = 'Saved places, study group memberships and event RSVPs were cleared.'

    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST)
        if form.is_valid() and me_profile:
            new_name = form.cleaned_data['name']
            me_profile.full_name = new_name
            me_profile.hometown = form.cleaned_data['town']
            me_profile.goals = [g for g in form.cleaned_data.get('goals', []) if g in GOALS]
            me_profile.save()
            request.user.first_name = new_name.split()[0][:30]
            request.user.save(update_fields=['first_name'])
            saved_message = 'Changes saved.'
        else:
            saved_message = 'Please enter a valid full name.'

    return render(
        request,
        'homi/profile.html',
        {
            'page_title': 'Profile',
            'active_nav': 'profile',
            'show_back': False,
            'profile': me_profile,
            'goals_choices': GOALS,
            'saved_message': saved_message,
        },
    )


@login_required
@require_POST
def clear_activity(request):
    SavedPlace.objects.filter(user=request.user).delete()
    request.user.study_groups.clear()
    request.user.rsvp_events.clear()
    if _wants_json(request):
        return JsonResponse(
            {'message': 'Saved places, study group memberships and event RSVPs were cleared.'}
        )
    return redirect(f"{reverse('profile')}?cleared=1")


def legacy_html_redirect(request, page: str):
    target_name = LEGACY_HTML_MAP.get(page)
    if not target_name:
        return redirect('landing')
    target_url = reverse(target_name)
    query = request.GET.urlencode()
    if query:
        return redirect(f'{target_url}?{query}')
    return redirect(target_url)


@require_GET
def service_worker(request):
    response = render(
        request,
        'sw.js',
        {'asset_version': _compute_asset_version()},
        content_type='application/javascript',
    )
    response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    return response


@never_cache
@require_GET
def healthz(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        return JsonResponse({'status': 'ok', 'database': 'ok'})
    except DatabaseError:
        return JsonResponse({'status': 'error', 'database': 'unavailable'}, status=503)


@require_GET
def robots_txt(request):
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /admin/',
        'Disallow: /api/',
    ]
    return HttpResponse('\n'.join(lines) + '\n', content_type='text/plain; charset=utf-8')


@require_GET
def manifest_view(request):
    icon_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 192 192'%3E"
        "%3Crect width='192' height='192' fill='%23bd2a17'/%3E"
        "%3Ctext x='96' y='136' font-size='124' font-weight='900' text-anchor='middle' "
        "fill='white' font-family='Arial Black,sans-serif'%3EH%3C/text%3E%3C/svg%3E"
    )
    payload = {
        'name': 'Homi · MCE Hassan',
        'short_name': 'Homi',
        'description': 'Verified peer network, campus map, and offline emergency directory for MCE Hassan students.',
        'start_url': '/explore/',
        'scope': '/',
        'display': 'standalone',
        'background_color': '#efe9dc',
        'theme_color': '#efe9dc',
        'icons': [
            {
                'src': icon_svg,
                'sizes': 'any',
                'type': 'image/svg+xml',
                'purpose': 'any',
            }
        ],
    }
    return HttpResponse(
        json.dumps(payload),
        content_type='application/manifest+json; charset=utf-8',
    )


@require_GET
def favicon_view(request):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<rect width="32" height="32" fill="#bd2a17"/>'
        '<text x="16" y="24" font-size="22" font-weight="900" text-anchor="middle" '
        'fill="white" font-family="Arial Black,sans-serif">H</text></svg>'
    )
    response = HttpResponse(svg, content_type='image/svg+xml')
    response['Cache-Control'] = 'public, max-age=86400'
    return response


def error_400(request, exception=None):
    return render(request, '400.html', status=400)


def error_403(request, exception=None):
    return render(request, '403.html', status=403)


def error_403_csrf(request, reason=''):
    return render(request, '403_csrf.html', status=403)


def error_404(request, exception=None):
    return render(request, '404.html', status=404)


def error_500(request):
    return render(request, '500.html', status=500)


ADMIN_NOTICE_MESSAGES = {
    'place_added': 'Place added to the verified campus directory.',
    'place_deleted': 'Place removed from the directory.',
    'place_error': 'Please fill in all place fields with valid coordinates.',
    'question_deleted': 'Question removed from community Q&A.',
    'answer_deleted': 'Answer removed from community Q&A.',
    'event_added': 'Campus event created.',
    'event_deleted': 'Campus event removed.',
    'event_error': 'Please fill in all campus event fields.',
    'group_deleted': 'Study group removed.',
    'user_updated': 'Student account access updated.',
    'self_guard': 'You cannot suspend or demote your own active admin account.',
}


def _require_staff(request):
    if not request.user.is_staff:
        raise PermissionDenied


@login_required
def admin_dashboard(request):
    _require_staff(request)
    me_profile = _get_or_create_profile(request.user)
    notice = ADMIN_NOTICE_MESSAGES.get(request.GET.get('msg', ''), '')

    profiles = Profile.objects.select_related('user').order_by('-user__is_staff', 'full_name')
    places = Place.objects.all()
    questions = Question.objects.select_related('author__profile').prefetch_related('answers__author__profile').all()
    study_groups = StudyGroup.objects.all()
    events_qs = Event.objects.all()

    return render(
        request,
        'homi/admin_control.html',
        {
            'page_title': 'Admin controls',
            'active_nav': '',
            'show_back': True,
            'profile': me_profile,
            'notice': notice,
            'place_categories': [(k, v[1]) for k, v in PLACE_CATEGORY_META.items()],
            'stats': {
                'users': profiles.count(),
                'active_users': sum(1 for p in profiles if p.user.is_active),
                'staff_users': sum(1 for p in profiles if p.user.is_staff),
                'places': places.count(),
                'questions': questions.count(),
                'answers': Answer.objects.count(),
                'groups': study_groups.count(),
                'events': events_qs.count(),
                'messages': DirectMessage.objects.count(),
            },
            'profiles': profiles,
            'places': places,
            'questions': questions,
            'study_groups': study_groups,
            'events': events_qs,
        },
    )


@login_required
@require_POST
def admin_create_place(request):
    _require_staff(request)
    form = AdminPlaceForm(request.POST)
    if not form.is_valid():
        return redirect(f"{reverse('admin_control')}?msg=place_error")
    next_order = (Place.objects.order_by('-sort_order').values_list('sort_order', flat=True).first() or 0) + 1
    Place.objects.create(
        category=form.cleaned_data['category'],
        title=form.cleaned_data['title'],
        neighborhood=form.cleaned_data['neighborhood'],
        tariff=form.cleaned_data['tariff'],
        description=form.cleaned_data['description'],
        tip=form.cleaned_data['tip'],
        contact=form.cleaned_data['contact'],
        latitude=form.cleaned_data['latitude'],
        longitude=form.cleaned_data['longitude'],
        sort_order=next_order,
    )
    return redirect(f"{reverse('admin_control')}?msg=place_added")


@login_required
@require_POST
def admin_delete_place(request, place_id: int):
    _require_staff(request)
    place = get_object_or_404(Place, pk=place_id)
    place.delete()
    return redirect(f"{reverse('admin_control')}?msg=place_deleted")


@login_required
@require_POST
def admin_delete_question(request, question_id: int):
    _require_staff(request)
    question = get_object_or_404(Question, pk=question_id)
    question.delete()
    return redirect(f"{reverse('admin_control')}?msg=question_deleted")


@login_required
@require_POST
def admin_delete_answer(request, answer_id: int):
    _require_staff(request)
    answer = get_object_or_404(Answer, pk=answer_id)
    answer.delete()
    return redirect(f"{reverse('admin_control')}?msg=answer_deleted")


@login_required
@require_POST
def admin_create_event(request):
    _require_staff(request)
    form = AdminEventForm(request.POST)
    if not form.is_valid():
        return redirect(f"{reverse('admin_control')}?msg=event_error")
    Event.objects.create(
        title=form.cleaned_data['title'],
        when_text=form.cleaned_data['when_text'],
        where=form.cleaned_data['where'],
    )
    return redirect(f"{reverse('admin_control')}?msg=event_added")


@login_required
@require_POST
def admin_delete_event(request, event_id: int):
    _require_staff(request)
    event = get_object_or_404(Event, pk=event_id)
    event.delete()
    return redirect(f"{reverse('admin_control')}?msg=event_deleted")


@login_required
@require_POST
def admin_delete_study_group(request, group_id: int):
    _require_staff(request)
    group = get_object_or_404(StudyGroup, pk=group_id)
    group.delete()
    return redirect(f"{reverse('admin_control')}?msg=group_deleted")


@login_required
@require_POST
def admin_toggle_user_active(request, user_id: int):
    _require_staff(request)
    target = get_object_or_404(User, pk=user_id)
    if target.pk == request.user.pk:
        return redirect(f"{reverse('admin_control')}?msg=self_guard")
    if target.is_superuser and not request.user.is_superuser:
        raise PermissionDenied
    target.is_active = not target.is_active
    target.save(update_fields=['is_active'])
    return redirect(f"{reverse('admin_control')}?msg=user_updated")


@login_required
@require_POST
def admin_toggle_user_staff(request, user_id: int):
    _require_staff(request)
    if not request.user.is_superuser:
        raise PermissionDenied
    target = get_object_or_404(User, pk=user_id)
    if target.pk == request.user.pk:
        return redirect(f"{reverse('admin_control')}?msg=self_guard")
    target.is_staff = not target.is_staff
    target.save(update_fields=['is_staff'])
    return redirect(f"{reverse('admin_control')}?msg=user_updated")
