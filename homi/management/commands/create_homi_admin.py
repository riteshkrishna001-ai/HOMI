from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from homi.models import Profile
from homi.services import derive_usn_info


class Command(BaseCommand):
    help = 'Create or promote an MCE USN account as a Homi staff superuser admin.'

    def add_arguments(self, parser):
        parser.add_argument('--usn', required=True, help='MCE USN matching ^4MC\\d{2}[A-Z]{2}\\d{3}$')
        parser.add_argument('--password', help='Password (required when creating a new user)')
        parser.add_argument('--name', default='Homi Admin', help='Full display name for the profile')
        parser.add_argument('--town', default='Hassan', help='Hometown for the profile')

    @transaction.atomic
    def handle(self, *args, **options):
        info = derive_usn_info(options['usn'])
        if not info:
            raise CommandError('Invalid MCE USN. Expected format like 4MC23CS042.')

        usn = info['usn']
        password = options.get('password')
        full_name = (options.get('name') or 'Homi Admin').strip()
        town = (options.get('town') or 'Hassan').strip()

        user = User.objects.filter(username=usn).first()
        if user is None:
            if not password:
                raise CommandError('--password is required when creating a new admin account.')
            user = User.objects.create_user(
                username=usn,
                password=password,
                first_name=full_name.split()[0][:30],
            )
            action = 'Created'
        else:
            if password:
                user.set_password(password)
            action = 'Promoted'

        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.save()

        Profile.objects.get_or_create(
            user=user,
            defaults={
                'usn': usn,
                'full_name': full_name,
                'department_code': info['code'],
                'hometown': town,
                'goals': [],
            },
        )

        self.stdout.write(self.style.SUCCESS(f'{action} {usn} as Homi staff superuser admin.'))
