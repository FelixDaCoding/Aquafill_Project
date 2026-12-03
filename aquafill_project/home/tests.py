"""
AquaFill end-to-end tests.

Run with:  python manage.py test
"""
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from authentication.models import Profile
from home.models import RefillReport, WaterStation
from user_profile.models import UserProfile
from user_settings.models import UserSettings

PASSWORD = 'Str0ng-Test-Pass!'


def make_user(username, role=Profile.Role.STUDENT, **extra):
    user = User.objects.create_user(username=username, password=PASSWORD, **extra)
    Profile.objects.create(user=user, institutional_email=f'{username}@cit.edu', role=role)
    return user


def make_station(**overrides):
    data = dict(name='Test Station', building='GLE Building', floor='3rd Floor',
                status=WaterStation.Status.ONLINE, current_level_percentage=80)
    data.update(overrides)
    return WaterStation.objects.create(**data)


class AuthenticationTests(TestCase):
    def test_root_redirects_to_login(self):
        resp = self.client.get('/')
        self.assertRedirects(resp, '/login/')

    def test_login_page_renders(self):
        resp = self.client.get(reverse('authentication:login'))
        self.assertEqual(resp.status_code, 200)

    def test_register_page_renders(self):
        resp = self.client.get(reverse('authentication:register'))
        self.assertEqual(resp.status_code, 200)

    def test_register_creates_user_with_all_related_records(self):
        resp = self.client.post(reverse('authentication:register'), {
            'username': 'newstudent',
            'institutional_email': 'NewStudent@cit.edu',
            'role': Profile.Role.STUDENT,
            'password1': PASSWORD,
            'password2': PASSWORD,
        })
        self.assertRedirects(resp, reverse('home:home'))
        user = User.objects.get(username='newstudent')
        self.assertEqual(user.email, 'newstudent@cit.edu')
        self.assertEqual(user.profile.role, Profile.Role.STUDENT)
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        self.assertTrue(UserSettings.objects.filter(user=user).exists())

    def test_register_rejects_duplicate_institutional_email(self):
        make_user('existing')
        resp = self.client.post(reverse('authentication:register'), {
            'username': 'someoneelse',
            'institutional_email': 'existing@cit.edu',
            'role': Profile.Role.STUDENT,
            'password1': PASSWORD,
            'password2': PASSWORD,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username='someoneelse').exists())

    def test_login_success_and_failure(self):
        make_user('alice')
        bad = self.client.post(reverse('authentication:login'), {'username': 'alice', 'password': 'wrong'})
        self.assertEqual(bad.status_code, 200)
        good = self.client.post(reverse('authentication:login'), {'username': 'alice', 'password': PASSWORD})
        self.assertRedirects(good, reverse('home:home'))

    def test_logout(self):
        make_user('bob')
        self.client.login(username='bob', password=PASSWORD)
        resp = self.client.post(reverse('authentication:logout'))
        self.assertRedirects(resp, reverse('authentication:login'))
        self.assertRedirects(self.client.get(reverse('home:home')), '/login/?next=/home/')


class DashboardTests(TestCase):
    def setUp(self):
        self.student = make_user('student')
        self.station = make_station()

    def test_dashboard_requires_login(self):
        resp = self.client.get(reverse('home:home'))
        self.assertRedirects(resp, '/login/?next=/home/')

    def test_dashboard_renders_with_stations(self):
        self.client.login(username='student', password=PASSWORD)
        resp = self.client.get(reverse('home:home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Test Station')

    def test_dashboard_renders_with_empty_database(self):
        WaterStation.objects.all().delete()
        self.client.login(username='student', password=PASSWORD)
        self.assertEqual(self.client.get(reverse('home:home')).status_code, 200)

    def test_dashboard_renders_for_user_without_profile(self):
        User.objects.create_user(username='bare', password=PASSWORD)
        self.client.login(username='bare', password=PASSWORD)
        self.assertEqual(self.client.get(reverse('home:home')).status_code, 200)

    def test_report_empty_station_flags_low_water(self):
        self.client.login(username='student', password=PASSWORD)
        resp = self.client.post(reverse('home:report'), {
            'station': self.station.id,
            'issue_type': RefillReport.IssueType.EMPTY,
            'notes': 'Empty since morning',
        })
        self.assertRedirects(resp, reverse('home:home'))
        self.station.refresh_from_db()
        self.assertEqual(self.station.status, WaterStation.Status.LOW_WATER)
        self.assertEqual(self.station.current_level_percentage, 40)
        self.assertEqual(RefillReport.objects.get().reported_by, self.student)

    def test_student_cannot_refill(self):
        self.station.current_level_percentage = 10
        self.station.save()
        self.client.login(username='student', password=PASSWORD)
        self.client.get(reverse('home:refill', args=[self.station.id]))
        self.station.refresh_from_db()
        self.assertEqual(self.station.current_level_percentage, 10)

    def test_facility_staff_can_refill(self):
        make_user('janitor', role=Profile.Role.FACILITY_STAFF)
        self.station.current_level_percentage = 10
        self.station.save()
        self.client.login(username='janitor', password=PASSWORD)
        self.client.get(reverse('home:refill', args=[self.station.id]))
        self.station.refresh_from_db()
        self.assertEqual(self.station.current_level_percentage, 100)
        self.assertEqual(self.station.status, WaterStation.Status.ONLINE)

    def test_refill_unknown_station(self):
        User.objects.create_superuser('admin', 'admin@cit.edu', PASSWORD)
        self.client.login(username='admin', password=PASSWORD)
        resp = self.client.get(reverse('home:refill', args=[9999]))
        self.assertRedirects(resp, reverse('home:home'))


class ProfileAndSettingsTests(TestCase):
    def setUp(self):
        self.user = make_user('carol')
        self.client.login(username='carol', password=PASSWORD)

    def test_profile_pages_render(self):
        self.assertEqual(self.client.get(reverse('user_profile:profile')).status_code, 200)
        self.assertEqual(self.client.get(reverse('user_profile:edit')).status_code, 200)

    def test_log_water(self):
        before = self.user.profile_details.water_consumed_today_ml
        self.client.post(reverse('user_profile:log_water'), {'amount_ml': 250})
        self.user.profile_details.refresh_from_db()
        self.assertEqual(self.user.profile_details.water_consumed_today_ml, before + 250)

    def test_edit_profile(self):
        resp = self.client.post(reverse('user_profile:edit'), {
            'first_name': 'Carol', 'last_name': 'Reyes', 'email': 'carol@cit.edu',
            'department': 'CCS', 'student_id': '22-0001-CIT', 'phone_number': '',
            'bio': 'hi', 'daily_water_target_ml': 2500,
        })
        self.assertRedirects(resp, reverse('user_profile:profile'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Carol')
        self.assertEqual(self.user.profile_details.daily_water_target_ml, 2500)

    def test_settings_page_and_preferences(self):
        self.assertEqual(self.client.get(reverse('user_settings:settings')).status_code, 200)
        self.client.post(reverse('user_settings:settings'), {
            'action': 'update_preferences', 'dark_mode_preference': 'on',
        })
        s = UserSettings.objects.get(user=self.user)
        self.assertTrue(s.dark_mode_preference)
        self.assertFalse(s.email_station_alerts)

    def test_change_password(self):
        new = 'An0ther-Str0ng-Pass!'
        self.client.post(reverse('user_settings:settings'), {
            'action': 'change_password', 'old_password': PASSWORD,
            'new_password1': new, 'new_password2': new,
        })
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new))


class AdminAndSeedTests(TestCase):
    def test_seed_command(self):
        call_command('seed_aquafill', verbosity=0)
        self.assertEqual(WaterStation.objects.count(), 9)
        admin = User.objects.get(username='admin')
        self.assertTrue(admin.is_superuser)
        self.assertTrue(UserSettings.objects.filter(user=admin).exists())
        call_command('seed_aquafill', verbosity=0)  # must be safe to run twice
        self.assertEqual(WaterStation.objects.count(), 9)

    def test_admin_portal_only_for_admin(self):
        make_user('dave')
        self.client.login(username='dave', password=PASSWORD)
        self.assertNotEqual(self.client.get('/admin/').status_code, 200)
        User.objects.create_superuser('admin', 'admin@cit.edu', PASSWORD)
        self.client.login(username='admin', password=PASSWORD)
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        for url in ['/admin/home/waterstation/', '/admin/home/refillreport/', '/admin/auth/user/',
                    '/admin/user_profile/userprofile/', '/admin/user_settings/usersettings/',
                    '/admin/authentication/profile/']:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_admin_add_user_does_not_crash(self):
        User.objects.create_superuser('admin', 'admin@cit.edu', PASSWORD)
        self.client.login(username='admin', password=PASSWORD)
        resp = self.client.post('/admin/auth/user/add/', {
            'username': 'staffnew',
            'password1': PASSWORD,
            'password2': PASSWORD,
            'usable_password': 'true',
            '_save': 'Save',
        })
        self.assertEqual(resp.status_code, 302, resp.content[:2000])
        user = User.objects.get(username='staffnew')
        self.assertEqual(UserProfile.objects.filter(user=user).count(), 1)
        self.assertEqual(UserSettings.objects.filter(user=user).count(), 1)
        # editing the user afterwards still shows the profile boxes
        resp = self.client.get(f'/admin/auth/user/{user.id}/change/')
        self.assertContains(resp, 'Hydration Telemetry Profile')


class SqlDemoPageTests(TestCase):
    def setUp(self):
        self.user = make_user('erin')
        self.reported = make_station(name='Reported Station')
        self.quiet = make_station(name='Quiet Station')
        RefillReport.objects.create(station=self.reported, reported_by=self.user,
                                    issue_type=RefillReport.IssueType.EMPTY)
        self.client.login(username='erin', password=PASSWORD)

    def test_join_page_shows_report_with_station_and_reporter(self):
        resp = self.client.get(reverse('home:join_reports'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Reported Station')
        self.assertContains(resp, 'erin')
        self.assertIn('INNER JOIN', resp.context['sql_generated'])

    def test_subquery_page_splits_stations(self):
        resp = self.client.get(reverse('home:subquery_stations'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([s.name for s in resp.context['stations_with_reports']], ['Reported Station'])
        self.assertIn('Quiet Station', [s.name for s in resp.context['stations_without_reports']])
        self.assertIn('IN (SELECT', resp.context['sql_generated'].upper().replace('  ', ' '))
