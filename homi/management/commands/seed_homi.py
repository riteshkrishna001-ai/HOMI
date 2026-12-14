from datetime import timedelta
import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from homi.models import Answer, Event, Place, Profile, Question, StudyGroup
from homi.services import derive_usn_info

PLACES_DATA = [
    {
        'sort_order': 1,
        'category': 'pg',
        'title': 'Sri Lakshmi Venkateshwara PG for Boys',
        'neighborhood': 'Salagame Road (350m from MCE)',
        'tariff': '₹5,200 – ₹5,800/mo (3 Meals)',
        'description': 'Clean 2-sharing rooms with attached bathrooms, RO water purifier, 24/7 backup, and quiet study corridors. Zero broker interference.',
        'tip': 'Contact owner Uncle directly at the gate; do not entertain third-party broker agents waiting near the main bus terminal.',
        'contact': '+91 94482 11450',
        'latitude': 13.0095,
        'longitude': 76.0980,
    },
    {
        'sort_order': 2,
        'category': 'pg',
        'title': 'Shanthi Nilaya Student Residency',
        'neighborhood': 'Kuvempunagar, 2nd Cross, Hassan',
        'tariff': '₹6,000/mo (Food + Wi-Fi)',
        'description': 'Walking distance from MCE North Gate. Well-ventilated rooms, CCTV surveillance, solar hot water, and dedicated bike parking.',
        'tip': 'Book before the 2nd week of college orientation; ground floor rooms are quieter for exam preparation.',
        'contact': '+91 98451 77230',
        'latitude': 13.0080,
        'longitude': 76.0950,
    },
    {
        'sort_order': 3,
        'category': 'pg',
        'title': 'Green View Luxury PG for Girls',
        'neighborhood': 'Near Dairy Circle, BM Road',
        'tariff': '₹6,200/mo (Full Boarding)',
        'description': 'Secure gated accommodation exclusively for female students. Full biometric access, round-the-clock female security warden.',
        'tip': 'Very safe for relocated outstation girls. Warden arranges auto pooling for late evening college lab batches.',
        'contact': '+91 99004 33812',
        'latitude': 13.0035,
        'longitude': 76.1020,
    },
    {
        'sort_order': 4,
        'category': 'food',
        'title': 'Annapoorna Traditional Student Mess',
        'neighborhood': 'Behind MCE Mechanical Block',
        'tariff': '₹2,600/mo (Lunch + Dinner)',
        'description': 'Homestyle North & South Karnataka meals. Unlimited hot rice, rasam, sambar, fresh chapati, buttermilk, and wholesome vegetables.',
        'tip': 'Take the monthly coupon card. If you travel home for holidays, unspent days carry forward to the next month.',
        'contact': '+91 97312 88401',
        'latitude': 13.0068,
        'longitude': 76.0968,
    },
    {
        'sort_order': 5,
        'category': 'food',
        'title': 'Hotel Dwaraka Veg & Upahar',
        'neighborhood': 'Salagame Circle, Hassan',
        'tariff': '₹40 – ₹90 per meal',
        'description': 'Famous for crispy Benne Dosa, soft Idli Vada, and authentic filter coffee. Quick self-service counter.',
        'tip': 'Gets extremely busy between 8:15 AM – 8:50 AM before morning class. Grab breakfast by 7:55 AM for immediate seating.',
        'contact': '+91 8172 261190',
        'latitude': 13.0090,
        'longitude': 76.0975,
    },
    {
        'sort_order': 6,
        'category': 'food',
        'title': 'Malnad Homestyle Tiffin & Dosa Corner',
        'neighborhood': 'Near College Post Office, Hassan',
        'tariff': '₹50 – ₹80 per meal',
        'description': 'Pocket-friendly tiffin point popular for evening snacks, ragi mudde meals, and light, easily digestible dinners.',
        'tip': 'Best spot if hostel mess food causes stomach sensitivity during your first month of relocation.',
        'contact': '+91 94498 66102',
        'latitude': 13.0070,
        'longitude': 76.0990,
    },
    {
        'sort_order': 7,
        'category': 'places',
        'title': 'Maharaja Park & Shaded Canopy Walk',
        'neighborhood': 'B.M. Road, Hassan (1.2 km)',
        'tariff': 'Free Public Access (6 AM – 8 PM)',
        'description': 'Expansive urban municipal park featuring 50-year-old shade trees, peaceful walking trails, and quiet stone benches away from urban noise.',
        'tip': 'Grounds your nervous system when feeling burnt out or homesick. Bring a notebook or earphones for an hour of quiet recovery.',
        'contact': 'Parks Board',
        'latitude': 13.0040,
        'longitude': 76.1060,
    },
    {
        'sort_order': 8,
        'category': 'places',
        'title': 'Hasanamba Heritage Temple Steps & Courtyard',
        'neighborhood': 'Old Town Precinct, Hassan',
        'tariff': 'Free Open Courtyard',
        'description': 'Historic temple precinct with shaded stone colonnades and calm morning courtyard completely isolated from traffic sounds.',
        'tip': 'Visit between 6:30 AM and 7:30 AM on weekend mornings. The peaceful environment is deeply calming for mental clarity.',
        'contact': 'Heritage Site',
        'latitude': 13.0010,
        'longitude': 76.0930,
    },
    {
        'sort_order': 9,
        'category': 'places',
        'title': 'The Green Oasis Garden Library',
        'neighborhood': 'Adjacent to MCE Central Library',
        'tariff': 'Free for MCE Students',
        'description': 'Open-air shaded reading lawn inside college campus with lush greenery, stone benches, and reliable Wi-Fi signal.',
        'tip': 'Much cooler and more refreshing than indoor AC rooms during afternoon breaks between lab sessions.',
        'contact': 'Campus Facility',
        'latitude': 13.0075,
        'longitude': 76.0960,
    },
    {
        'sort_order': 10,
        'category': 'transit',
        'title': 'Hassan KSRTC Central Depot & City Bus Routes',
        'neighborhood': 'B.M. Road Depot & MCE Main Gate Stop',
        'tariff': '₹10 / ₹150 monthly pass',
        'description': 'Direct city routes (Route 14 & Route 22) connecting MCE College Gate directly to Hassan Railway Station and New Central Bus Stand.',
        'tip': 'Apply for your KSRTC Student Bus Pass at the college administrative office within the first 10 days; saves over ₹1,200/month.',
        'contact': '08172-268060',
        'latitude': 13.0088,
        'longitude': 76.1085,
    },
    {
        'sort_order': 11,
        'category': 'transit',
        'title': 'MCE Main Gate Auto-Rickshaw Stand',
        'neighborhood': 'Opposite MCE Main College Arch',
        'tariff': '₹30 – ₹50 shared / ₹80 private',
        'description': 'Regulated campus auto stand with verified local drivers accustomed to student travel routes across Hassan city.',
        'tip': 'Always pool with 2-3 batchmates when heading to the railway station on Friday evenings to split the fare.',
        'contact': 'Auto Stand',
        'latitude': 13.0071,
        'longitude': 76.0965,
    },
    {
        'sort_order': 12,
        'category': 'medical',
        'title': 'Sanjeevini Multispeciality Hospital (24/7)',
        'neighborhood': 'Salagame Road (600m from MCE)',
        'tariff': 'Special Student Concession',
        'description': 'Full-fledged 24-hour emergency casualty, trauma ward, diagnostics, pharmacy, and student ambulance dispatch.',
        'tip': 'Keep this number saved on speed dial. Located just 3 minutes away from hostel zone.',
        'contact': '+91 8172 268200',
        'latitude': 13.0110,
        'longitude': 76.0995,
    },
    {
        'sort_order': 13,
        'category': 'medical',
        'title': 'Pradhan Mantri Jan Aushadhi 24/7 Pharmacy',
        'neighborhood': 'Opposite MCE North Gate',
        'tariff': 'Generic Rates (80% discounted)',
        'description': 'Round-the-clock government certified pharmacy stocking all essential emergency medicines, generic drugs at 80% discount, and first aid.',
        'tip': 'For common fever, cold, stomach upset, or basic vitamins, buy here instead of overpriced commercial pharmacies.',
        'contact': '+91 94480 55120',
        'latitude': 13.0078,
        'longitude': 76.0958,
    },
    {
        'sort_order': 14,
        'category': 'medical',
        'title': 'Hassan District Govt Hospital Ambulance Hotline',
        'neighborhood': 'Hassan District HQ, Hassan',
        'tariff': 'Free Emergency (Toll-Free 108)',
        'description': 'State emergency trauma center with 24/7 emergency response and blood bank.',
        'tip': 'Dial 108 immediately for severe emergencies or road incidents around campus.',
        'contact': 'Ambulance: 108',
        'latitude': 13.0025,
        'longitude': 76.0985,
    },
]

DEMO_USERS = [
    {
        'usn': '4MC23CS042',
        'name': 'Prachi Sharma',
        'town': 'Bengaluru',
        'goals': ['Placements', 'Research'],
    },
    {
        'usn': '4MC23CS011',
        'name': 'Aarav Nayak',
        'town': 'Mangaluru',
        'goals': ['Placements', 'Startups'],
    },
    {
        'usn': '4MC25EC021',
        'name': 'Meghana R',
        'town': 'Hubballi',
        'goals': ['Higher studies', 'Research'],
    },
    {
        'usn': '4MC24CB018',
        'name': 'Kiran Gowda',
        'town': 'Hassan',
        'goals': ['Placements', 'Sports'],
    },
    {
        'usn': '4MC26CS014',
        'name': 'Sneha Hegde',
        'town': 'Shivamogga',
        'goals': ['Research', 'Placements'],
    },
    {
        'usn': '4MC23ME055',
        'name': 'Rohit Patil',
        'town': 'Hubballi',
        'goals': ['Startups', 'Sports'],
    },
    {
        'usn': '4MC25CB033',
        'name': 'Divya S',
        'town': 'Mysuru',
        'goals': ['Higher studies', 'Placements'],
    },
    {
        'usn': '4MC26EC041',
        'name': 'Arjun Kulkarni',
        'town': 'Hubballi',
        'goals': ['Startups', 'Placements'],
    },
]

STUDY_GROUPS_DATA = [
    {
        'title': 'DBMS exam prep',
        'subject': 'Database Management Systems',
        'when_text': 'Tuesday and Thursday · 6:30 PM',
        'where': 'Central Library, 2nd floor',
        'initial_members': 8,
    },
    {
        'title': 'Algorithms problem hour',
        'subject': 'Design & Analysis of Algorithms',
        'when_text': 'Wednesday · 5:00 PM',
        'where': 'Green Oasis Garden Library',
        'initial_members': 11,
    },
    {
        'title': 'Web programming lab batch',
        'subject': 'Web Programming',
        'when_text': 'Saturday · 11:00 AM',
        'where': 'Computer lab block',
        'initial_members': 6,
    },
    {
        'title': 'Linear algebra, step by step',
        'subject': 'Linear Algebra',
        'when_text': 'Monday · 6:00 PM',
        'where': 'Seminar hall corridor',
        'initial_members': 9,
    },
]

EVENTS_DATA = [
    {
        'title': 'Freshers’ walk around campus and Salagame Road',
        'when_text': 'Saturday · 10:00 AM',
        'where': 'MCE main gate',
        'initial_rsvps': 42,
    },
    {
        'title': 'Senior Q&A meetup',
        'when_text': 'Sunday · 5:00 PM',
        'where': 'Green Oasis Garden Library',
        'initial_rsvps': 27,
    },
    {
        'title': 'Mess tasting: find your monthly plan',
        'when_text': 'Wednesday · 7:30 PM',
        'where': 'Behind the Mechanical block',
        'initial_rsvps': 19,
    },
    {
        'title': 'Bus pass help desk',
        'when_text': 'Monday · 11:00 AM',
        'where': 'College administrative office',
        'initial_rsvps': 33,
    },
]


class Command(BaseCommand):
    help = 'Seed Homi with the 14 Hassan places, two starter Q&As, study groups, events, and student accounts.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--password',
            default=os.environ.get('HOMI_SEED_PASSWORD', 'HomiMce2026!'),
            help='Password assigned to newly created demo student accounts.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        seed_password = options['password']

        for entry in PLACES_DATA:
            Place.objects.update_or_create(
                title=entry['title'],
                defaults=entry,
            )

        users_by_usn = {}
        for entry in DEMO_USERS:
            info = derive_usn_info(entry['usn'])
            user, created = User.objects.get_or_create(
                username=info['usn'],
                defaults={'first_name': entry['name'].split()[0]},
            )
            if created:
                user.set_password(seed_password)
                user.save()
            Profile.objects.get_or_create(
                user=user,
                defaults={
                    'usn': info['usn'],
                    'full_name': entry['name'],
                    'department_code': info['code'],
                    'hometown': entry['town'],
                    'goals': entry['goals'],
                },
            )
            users_by_usn[info['usn']] = user

        now = timezone.now()

        q1, q1_created = Question.objects.get_or_create(
            title='Which monthly mess near Salagame Road is best for freshers with sensitive stomachs?',
            defaults={
                'author': users_by_usn['4MC26CS014'],
                'category': 'food',
                'body': (
                    'I relocated from Hubli last week and have been falling sick from spicy '
                    'commercial canteens. Need clean, homestyle South Indian food with flexible '
                    'billing when traveling home.'
                ),
                'is_anonymous': True,
            },
        )
        if q1_created:
            Question.objects.filter(pk=q1.pk).update(created_at=now - timedelta(hours=2))
            Answer.objects.create(
                question=q1,
                author=users_by_usn['4MC23CS042'],
                body=(
                    'Go for Annapoorna Traditional Student Mess right behind the Mechanical block. '
                    'It costs ₹2,600/month for unlimited rice, rasam, and fresh chapatis. Senior '
                    'insider tip: take the 28-day monthly coupon card. If you travel home on long '
                    'weekends, your unused days carry forward so you don’t lose money.'
                ),
                initial_helpful=18,
            )

        q2, q2_created = Question.objects.get_or_create(
            title='How do I get a KSRTC student bus pass?',
            defaults={
                'author': users_by_usn['4MC26EC041'],
                'category': 'transit',
                'body': 'I live a few stops from campus and want to stop paying per ride.',
                'is_anonymous': True,
            },
        )
        if q2_created:
            Question.objects.filter(pk=q2.pk).update(created_at=now - timedelta(days=1))
            Answer.objects.create(
                question=q2,
                author=users_by_usn['4MC25EC021'],
                body=(
                    'Apply at the college administrative office within the first 10 days. '
                    'It saves over ₹1,200 a month compared with paying per ride.'
                ),
                initial_helpful=9,
            )

        for entry in STUDY_GROUPS_DATA:
            StudyGroup.objects.get_or_create(
                title=entry['title'],
                defaults=entry,
            )

        for entry in EVENTS_DATA:
            Event.objects.get_or_create(
                title=entry['title'],
                defaults=entry,
            )

        admin_usn = os.environ.get('HOMI_ADMIN_USN', '').strip().upper()
        if admin_usn:
            admin_info = derive_usn_info(admin_usn)
            if admin_info:
                admin_pw = os.environ.get('HOMI_ADMIN_PASSWORD', '').strip()
                admin_user = User.objects.filter(username=admin_info['usn']).first()
                if admin_user is None and admin_pw:
                    admin_user = User.objects.create_user(
                        username=admin_info['usn'],
                        password=admin_pw,
                        first_name='Homi',
                    )
                if admin_user is not None:
                    admin_user.is_staff = True
                    admin_user.is_superuser = True
                    admin_user.is_active = True
                    admin_user.save(update_fields=['is_staff', 'is_superuser', 'is_active'])
                    Profile.objects.get_or_create(
                        user=admin_user,
                        defaults={
                            'usn': admin_info['usn'],
                            'full_name': 'Homi Admin',
                            'department_code': admin_info['code'],
                            'hometown': 'Hassan',
                            'goals': [],
                        },
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f'Seeded {Place.objects.count()} places, {Question.objects.count()} questions, '
                f'{StudyGroup.objects.count()} study groups, {Event.objects.count()} events, '
                f'and {Profile.objects.count()} student profiles.'
            )
        )
