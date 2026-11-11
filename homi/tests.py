from datetime import date
import json

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse

from homi.models import (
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
from homi.services import compute_match_score, derive_usn_info


class USNValidationTests(TestCase):
    def test_valid_usn_parsing_and_academic_year(self):
        # Reference date in November 2026 (month >= 7 -> academic year has advanced)
        ref_nov = date(2026, 11, 11)
        fresher = derive_usn_info(' 4mc26cs014 ', reference_date=ref_nov)
        self.assertIsNotNone(fresher)
        self.assertEqual(fresher['usn'], '4MC26CS014')
        self.assertEqual(fresher['code'], 'CS')
        self.assertEqual(fresher['dept'], 'Computer Science')
        self.assertEqual(fresher['year'], 1)
        self.assertEqual(fresher['ordinal'], '1st')

        senior = derive_usn_info('4MC23EC045', reference_date=ref_nov)
        self.assertEqual(senior['year'], 4)
        self.assertEqual(senior['dept'], 'Electronics & Communication')

        # Before July (month < 7): 2026 entry is still year 1 in March 2027
        ref_mar = date(2027, 3, 15)
        still_first = derive_usn_info('4MC26CS014', reference_date=ref_mar)
        self.assertEqual(still_first['year'], 1)

        # Clamped to [1, 4]
        clamped = derive_usn_info('4MC19CS001', reference_date=ref_nov)
        self.assertEqual(clamped['year'], 4)

    def test_invalid_usn_rejected(self):
        for bad in ['', '1RV24CS001', '4MC24C089', '4MC24CS08', '4MC24CS0899', '4MCXXCS089']:
            self.assertIsNone(derive_usn_info(bad), msg=f'Expected invalid USN for {bad!r}')


class AuthAndRedirectTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client()
        self.user = User.objects.create_user(
            username='4MC26CS089',
            password='StrongPassword99!',
            first_name='Riya',
        )
        Profile.objects.create(
            user=self.user,
            usn='4MC26CS089',
            full_name='Riya Menon',
            department_code='CS',
            hometown='Hassan',
            goals=['Placements'],
        )

    def test_protected_pages_redirect_with_next(self):
        for name in ('explore', 'places', 'community', 'friends', 'study', 'events', 'messages', 'emergency', 'profile'):
            url = reverse(name)
            res = self.client.get(url)
            self.assertEqual(res.status_code, 302)
            self.assertEqual(res.url, f"{reverse('login')}?next={url}")

    def test_signup_with_valid_usn_hashes_password_and_logs_in(self):
        res = self.client.post(
            reverse('login'),
            {
                'mode': 'signup',
                'usn': '4mc25cb007',
                'password': 'UniquePassword2026!',
                'name': 'Karthik Rao',
                'town': 'Mysuru',
                'goals': ['Placements', 'Startups'],
            },
        )
        self.assertRedirects(res, reverse('explore'))
        user = User.objects.get(username='4MC25CB007')
        self.assertNotEqual(user.password, 'UniquePassword2026!')
        self.assertTrue(user.check_password('UniquePassword2026!'))
        self.assertEqual(user.profile.department_code, 'CB')
        self.assertEqual(user.profile.department_name, 'CS & Business Systems')

    def test_signup_rejects_invalid_usn(self):
        res = self.client.post(
            reverse('login'),
            {
                'mode': 'signup',
                'usn': '1BG24CS001',
                'password': 'UniquePassword2026!',
                'name': 'Test User',
            },
        )
        self.assertEqual(res.status_code, 400)
        self.assertFalse(User.objects.filter(username='1BG24CS001').exists())

    def test_login_respects_safe_next_and_blocks_open_redirect(self):
        res = self.client.post(
            reverse('login'),
            {
                'mode': 'login',
                'usn': '4MC26CS089',
                'password': 'StrongPassword99!',
                'next': reverse('places'),
            },
        )
        self.assertRedirects(res, reverse('places'))

        self.client.post(reverse('logout'))

        res_evil = self.client.post(
            reverse('login'),
            {
                'mode': 'login',
                'usn': '4MC26CS089',
                'password': 'StrongPassword99!',
                'next': 'https://evil.example.com/phish',
            },
        )
        self.assertRedirects(res_evil, reverse('explore'))

    def test_login_rate_limiting(self):
        for _ in range(20):
            self.client.post(
                reverse('login'),
                {'mode': 'login', 'usn': '4MC26CS089', 'password': 'wrong-password'},
            )
        res = self.client.post(
            reverse('login'),
            {'mode': 'login', 'usn': '4MC26CS089', 'password': 'wrong-password'},
        )
        self.assertEqual(res.status_code, 429)


class MatchingScoreTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u1 = User.objects.create_user(username='4MC26CS001', password='Password123!', first_name='A')
        self.p1 = Profile.objects.create(
            user=self.u1,
            usn='4MC26CS001',
            full_name='Asha K',
            department_code='CS',
            hometown='Hubballi',
            goals=['Placements', 'Research', 'Startups'],
        )

        self.u2 = User.objects.create_user(username='4MC25CS002', password='Password123!', first_name='B')
        self.p2 = Profile.objects.create(
            user=self.u2,
            usn='4MC25CS002',
            full_name='Bharath M',
            department_code='CS',
            hometown='hubballi ',
            goals=['Placements', 'Research', 'Startups'],
        )

        self.u3 = User.objects.create_user(username='4MC23ME003', password='Password123!', first_name='C')
        self.p3 = Profile.objects.create(
            user=self.u3,
            usn='4MC23ME003',
            full_name='Chetan N',
            department_code='ME',
            hometown='Mysuru',
            goals=['Sports'],
        )

    def test_matching_score_formula_and_cap(self):
        ref = date(2026, 11, 11)
        # 50 + 15 (same dept) + 10 (year diff 1) + 15 (same hometown) + 30 (3 shared goals) = 120 -> capped at 100
        high = compute_match_score(self.p1, self.p2, reference_date=ref)
        self.assertEqual(high['score'], 100)
        self.assertIn('Same department', high['reasons'])
        self.assertIn('Close in year', high['reasons'])
        self.assertIn('Same hometown', high['reasons'])

        # 50 + 0 (diff dept) + 0 (year diff 3) + 0 (diff town) + 0 (no shared goals) = 50
        low = compute_match_score(self.p1, self.p3, reference_date=ref)
        self.assertEqual(low['score'], 50)
        self.assertEqual(low['reasons'], [])

    def test_friends_page_renders_real_users_without_exposing_usn(self):
        client = Client()
        client.force_login(self.u1)
        res = client.get(reverse('friends'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode()
        self.assertIn('Bharath M', html)
        self.assertIn('100%', html)
        self.assertNotIn('4MC25CS002', html)
        self.assertNotIn('4MC23ME003', html)


class CommunityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.fresher = User.objects.create_user(username='4MC26CS010', password='Password123!', first_name='Neha')
        Profile.objects.create(
            user=self.fresher,
            usn='4MC26CS010',
            full_name='Neha Hegde',
            department_code='CS',
            hometown='Sirsi',
            goals=['Placements'],
        )
        self.senior = User.objects.create_user(username='4MC25EC020', password='Password123!', first_name='Vikram')
        Profile.objects.create(
            user=self.senior,
            usn='4MC25EC020',
            full_name='Vikram Shetty',
            department_code='EC',
            hometown='Udupi',
            goals=['Research'],
        )

    def test_anonymous_question_hides_name_and_usn(self):
        client = Client()
        client.force_login(self.fresher)
        res = client.post(
            reverse('ask_question'),
            {
                'cat': 'pg',
                'title': 'Quiet PG near North Gate?',
                'body': '<script>alert(1)</script> Looking for single room.',
                'anon': 'on',
            },
        )
        self.assertEqual(res.status_code, 302)

        # View as another user (senior) and verify neither name nor USN appears
        senior_client = Client()
        senior_client.force_login(self.senior)
        page = senior_client.get(reverse('community'))
        html = page.content.decode()
        self.assertIn('Anonymous fresher', html)
        self.assertNotIn('Neha Hegde', html)
        self.assertNotIn('4MC26CS010', html)
        self.assertNotIn('<script>alert(1)</script>', html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html)

    def test_senior_guide_badge_for_year_2_and_above_only(self):
        q = Question.objects.create(
            author=self.fresher,
            category='food',
            title='Breakfast timings?',
            body='When does Dwaraka open?',
            is_anonymous=True,
        )
        # Year 1 fresher answers -> NO Senior guide badge
        fresher_client = Client()
        fresher_client.force_login(self.fresher)
        fresher_client.post(reverse('post_answer', args=[q.id]), {'t': 'Opens around 7:30 AM.'})

        # Year 2 senior answers -> HAS Senior guide badge
        senior_client = Client()
        senior_client.force_login(self.senior)
        senior_client.post(reverse('post_answer', args=[q.id]), {'t': 'Go before 8 AM to skip the rush.'})

        fresher_ans = Answer.objects.get(author=self.fresher)
        senior_ans = Answer.objects.get(author=self.senior)
        self.assertFalse(fresher_ans.has_senior_badge)
        self.assertEqual(fresher_ans.badge_text, '')
        self.assertTrue(senior_ans.has_senior_badge)
        self.assertEqual(senior_ans.badge_text, '★ Senior guide')

        html = fresher_client.get(reverse('community')).content.decode()
        self.assertEqual(html.count('★ Senior guide'), 1)
        self.assertNotIn('4MC25EC020', html)

    def test_one_helpful_vote_per_user_per_answer(self):
        q = Question.objects.create(
            author=self.fresher,
            category='transit',
            title='Bus pass?',
            body='Where to apply?',
        )
        ans = Answer.objects.create(question=q, author=self.senior, body='Admin office.')

        client = Client()
        client.force_login(self.fresher)

        # First vote increments to 1
        res1 = client.post(reverse('toggle_helpful', args=[ans.id]), HTTP_ACCEPT='application/json')
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1.json(), {'answer_id': ans.id, 'voted': True, 'helpful': 1})

        # Second click toggles vote off (back to 0), never 2
        res2 = client.post(reverse('toggle_helpful', args=[ans.id]), HTTP_ACCEPT='application/json')
        self.assertEqual(res2.json(), {'answer_id': ans.id, 'voted': False, 'helpful': 0})

        # DB UniqueConstraint prevents duplicate HelpfulVote rows
        HelpfulVote.objects.create(answer=ans, user=self.fresher)
        with self.assertRaises(IntegrityError):
            HelpfulVote.objects.create(answer=ans, user=self.fresher)


class StudyGroupAndEventTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='4MC26CS030', password='Password123!', first_name='Ananya')
        Profile.objects.create(
            user=self.user,
            usn='4MC26CS030',
            full_name='Ananya B',
            department_code='CS',
        )
        self.client = Client()
        self.client.force_login(self.user)

    def test_join_leave_and_create_study_group(self):
        group = StudyGroup.objects.create(
            title='OS Prep',
            subject='Operating Systems',
            when_text='Friday · 5 PM',
            where='Library',
        )
        self.assertEqual(group.member_count, 0)

        # Join
        r_join = self.client.post(reverse('toggle_study_group', args=[group.id]), HTTP_ACCEPT='application/json')
        self.assertEqual(r_join.json(), {'group_id': group.id, 'joined': True, 'count': 1})

        # Leave
        r_leave = self.client.post(reverse('toggle_study_group', args=[group.id]), HTTP_ACCEPT='application/json')
        self.assertEqual(r_leave.json(), {'group_id': group.id, 'joined': False, 'count': 0})

        # Create group auto-joins creator
        r_create = self.client.post(
            reverse('create_study_group'),
            {'title': 'DSA Evening', 'sub': 'Data Structures', 'when': 'Monday · 6 PM'},
            HTTP_ACCEPT='application/json',
        )
        self.assertEqual(r_create.status_code, 201)
        data = r_create.json()['group']
        self.assertEqual(data['count'], 1)
        self.assertTrue(data['joined'])

    def test_event_rsvp_toggle(self):
        event = Event.objects.create(
            title='Orientation Walk',
            when_text='Saturday · 10 AM',
            where='Main Gate',
        )
        r1 = self.client.post(reverse('toggle_event_rsvp', args=[event.id]), HTTP_ACCEPT='application/json')
        self.assertEqual(r1.json(), {'event_id': event.id, 'going': True, 'count': 1})

        r2 = self.client.post(reverse('toggle_event_rsvp', args=[event.id]), HTTP_ACCEPT='application/json')
        self.assertEqual(r2.json(), {'event_id': event.id, 'going': False, 'count': 0})


class PlacesMessagesAndSeedTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command('seed_homi')

    def test_seed_loads_14_places_and_2_questions_idempotently(self):
        self.assertEqual(Place.objects.count(), 14)
        self.assertEqual(Question.objects.count(), 2)
        call_command('seed_homi')
        self.assertEqual(Place.objects.count(), 14)
        self.assertEqual(Question.objects.count(), 2)

    def test_direct_messages_ordering_and_place_save(self):
        u1 = User.objects.get(username='4MC26CS014')
        u2 = User.objects.get(username='4MC23CS042')
        client = Client()
        client.force_login(u1)

        place = Place.objects.first()
        r_save = client.post(reverse('api_save_place', args=[place.id]))
        self.assertEqual(r_save.json(), {'place_id': place.id, 'saved': True})
        self.assertTrue(SavedPlace.objects.filter(user=u1, place=place).exists())

        client.post(reverse('api_send_message'), {'to': u2.id, 'body': 'First message'})
        DirectMessage.objects.create(sender=u2, recipient=u1, body='Second reply')
        r_poll = client.get(f"{reverse('api_messages')}?to={u2.id}")
        msgs = r_poll.json()['messages']
        self.assertEqual([m['body'] for m in msgs], ['First message', 'Second reply'])
        self.assertEqual([m['me'] for m in msgs], [True, False])

    def test_all_authenticated_pages_render_200_and_never_leak_usn(self):
        u1 = User.objects.get(username='4MC26CS014')
        client = Client()
        client.force_login(u1)
        for name in ('explore', 'places', 'community', 'friends', 'study', 'events', 'messages', 'emergency', 'profile'):
            res = client.get(reverse(name))
            self.assertEqual(res.status_code, 200, msg=f'{name} returned {res.status_code}')
            html = res.content.decode()
            if name != 'profile':
                self.assertNotIn('4MC26CS014', html, msg=f'Own USN leaked on {name}')
            self.assertNotIn('4MC23CS042', html, msg=f'Other user USN leaked on {name}')

    def test_service_worker_and_offline_emergency_endpoints(self):
        sw_res = self.client.get(reverse('service_worker'))
        self.assertEqual(sw_res.status_code, 200)
        self.assertIn('application/javascript', sw_res['Content-Type'])
        self.assertIn('/offline-emergency/', sw_res.content.decode())

        off_res = self.client.get(reverse('offline_emergency'))
        self.assertEqual(off_res.status_code, 200)
        self.assertIn('108', off_res.content.decode())

        api_res = self.client.get(reverse('api_emergency'))
        self.assertEqual(api_res.status_code, 200)
        payload = json.loads(api_res.content.decode())
        self.assertEqual(len(payload['numbers']), 3)
        self.assertEqual(len(payload['medical_places']), 3)

    def test_logout_profile_update_and_clear_activity(self):
        u1 = User.objects.get(username='4MC26CS014')
        client = Client()
        client.force_login(u1)

        # Save a place, join a group, RSVP to an event
        place = Place.objects.first()
        group = StudyGroup.objects.first()
        event = Event.objects.first()
        client.post(reverse('api_save_place', args=[place.id]))
        client.post(reverse('toggle_study_group', args=[group.id]))
        client.post(reverse('toggle_event_rsvp', args=[event.id]))

        # Update profile
        res = client.post(
            reverse('profile'),
            {'name': 'Sneha H', 'town': 'Bengaluru', 'goals': ['Research']},
        )
        self.assertEqual(res.status_code, 200)
        u1.profile.refresh_from_db()
        self.assertEqual(u1.profile.full_name, 'Sneha H')
        self.assertEqual(u1.profile.hometown, 'Bengaluru')
        self.assertEqual(u1.profile.goals, ['Research'])

        # Clear saved activity clears user's personal records without deleting shared questions
        client.post(reverse('clear_activity'))
        self.assertEqual(SavedPlace.objects.filter(user=u1).count(), 0)
        self.assertEqual(u1.study_groups.count(), 0)
        self.assertEqual(u1.rsvp_events.count(), 0)
        self.assertEqual(Question.objects.count(), 2)

        # Logout rejects GET and succeeds on POST
        self.assertEqual(client.get(reverse('logout')).status_code, 405)
        out = client.post(reverse('logout'))
        self.assertRedirects(out, reverse('landing'))
        self.assertEqual(client.get(reverse('explore')).status_code, 302)

    def test_posting_rate_limit_returns_429(self):
        u1 = User.objects.get(username='4MC26CS014')
        client = Client()
        client.force_login(u1)
        for idx in range(20):
            res = client.post(
                reverse('ask_question'),
                {'cat': 'general', 'title': f'Q {idx}', 'body': 'Body'},
                HTTP_ACCEPT='application/json',
            )
            self.assertEqual(res.status_code, 201)
        blocked = client.post(
            reverse('ask_question'),
            {'cat': 'general', 'title': 'Too fast', 'body': 'Body'},
            HTTP_ACCEPT='application/json',
        )
        self.assertEqual(blocked.status_code, 429)

    def test_landing_and_emergency_map_link_present(self):
        landing_html = self.client.get(reverse('landing')).content.decode()
        self.assertIn('The wall', landing_html)
        self.assertIn('Three stops to feeling at home', landing_html)
        self.assertIn('https://www.google.com/maps/search/?api=1', landing_html)

        u1 = User.objects.get(username='4MC26CS014')
        client = Client()
        client.force_login(u1)

        em_html = client.get(reverse('emergency')).content.decode()
        self.assertIn('href="/places/?c=medical"', em_html)
        self.assertIn('?c=medical&amp;place=', em_html)
        self.assertIn('https://www.google.com/maps/search/?api=1&amp;query=', em_html)

        off_html = client.get(reverse('offline_emergency')).content.decode()
        self.assertIn('?c=medical&amp;place=', off_html)
        self.assertIn('https://www.google.com/maps/search/?api=1&amp;query=', off_html)

        study_html = client.get(reverse('study')).content.decode()
        self.assertIn('/places/?place=', study_html)

        events_html = client.get(reverse('events')).content.decode()
        self.assertIn('/places/?place=', events_html)
