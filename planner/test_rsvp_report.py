from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Member, WeddingBudget, WeddingEvent, WeddingGuest


class RSVPReportTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='report-owner')
        self.member = Member.objects.create(user=self.user, first_name='Alex', last_name='Smith', email='report@example.com')
        self.budget = WeddingBudget.objects.create(member=self.member)
        self.ceremony = WeddingEvent.objects.create(budget=self.budget, name='Ceremony')
        self.reception = WeddingEvent.objects.create(budget=self.budget, name='Reception')
        self.accepted = WeddingGuest.objects.create(budget=self.budget, first_name='Accepted Guest', rsvp_status='attending')
        self.accepted.events.add(self.ceremony, self.reception)
        self.awaiting = WeddingGuest.objects.create(budget=self.budget, first_name='Awaiting Guest')
        self.awaiting.events.add(self.ceremony)
        self.declined = WeddingGuest.objects.create(budget=self.budget, first_name='Declined Guest', rsvp_status='declined')
        self.declined.events.add(self.reception)
        WeddingGuest.objects.create(budget=self.budget, first_name='Unassigned Guest', rsvp_status='attending')
        other = Member.objects.create(first_name='Other', last_name='Owner', email='other-report@example.com')
        other_budget = WeddingBudget.objects.create(member=other)
        self.other_event = WeddingEvent.objects.create(budget=other_budget, name='Private Event')
        self.other_guest = WeddingGuest.objects.create(budget=other_budget, first_name='Private Guest', rsvp_status='attending')
        self.other_guest.events.add(self.other_event)
        self.client.force_login(self.user)
        self.url = reverse('rsvp_report')

    def test_unique_counts_and_default_accepted_list(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['summary'], {'total': 4, 'accepted': 2, 'awaiting': 1, 'declined': 1, 'accepted_percent': 50})
        self.assertEqual(set(response.context['guests'].values_list('first_name', flat=True)), {'Accepted Guest', 'Unassigned Guest'})
        rows = {row.name: row for row in response.context['event_rows']}
        self.assertEqual((rows['Ceremony'].invited_count, rows['Ceremony'].accepted_count, rows['Ceremony'].awaiting_count), (2, 1, 1))
        self.assertEqual((rows['Reception'].invited_count, rows['Reception'].accepted_count, rows['Reception'].declined_count), (2, 1, 1))
        self.assertNotContains(response, 'Private Event')
        self.assertNotContains(response, 'Private Guest')
        self.assertContains(response, 'Event reports use each event')
        self.assertIn('no-store', response.headers['Cache-Control'])

    def test_event_and_status_filter_summary_is_independent_of_list(self):
        response = self.client.get(self.url, {'event': self.ceremony.pk, 'status': 'invited'})
        self.assertEqual(response.context['summary']['total'], 2)
        self.assertEqual(response.context['summary']['accepted'], 1)
        self.assertEqual(list(response.context['guests']), [self.awaiting])
        self.assertEqual(len(response.context['event_rows']), 1)
        all_statuses = self.client.get(self.url, {'status': ''})
        self.assertEqual(len(all_statuses.context['guests']), 4)
        invalid_status = self.client.get(self.url, {'status': 'bad'})
        self.assertEqual(invalid_status.context['status_filter'], 'attending')

    def test_ownership_even_with_inconsistent_event_assignments(self):
        self.other_guest.events.add(self.ceremony)
        self.accepted.events.add(self.other_event)
        response = self.client.get(self.url)
        row = next(row for row in response.context['event_rows'] if row.pk == self.ceremony.pk)
        self.assertEqual(row.invited_count, 2)
        self.assertNotContains(response, 'Private Event')
        self.assertNotContains(response, 'Private Guest')
        for event in [self.other_event.pk, 'not-an-id', '999999']:
            self.assertEqual(self.client.get(self.url, {'event': event}).status_code, 404)

    def test_empty_account_and_access(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        staff = get_user_model().objects.create_user(username='report-staff', is_staff=True)
        self.client.force_login(staff)
        self.assertRedirects(self.client.get(self.url), reverse('member_portal'))
        empty_user = get_user_model().objects.create_user(username='report-empty')
        Member.objects.create(user=empty_user, first_name='Empty', last_name='Account', email='empty-report@example.com')
        self.client.force_login(empty_user)
        response = self.client.get(self.url)
        self.assertEqual(response.context['summary']['total'], 0)
        self.assertEqual(response.context['summary']['accepted_percent'], 0)
        self.assertContains(response, 'No guests match this selection.')
        self.assertFalse(WeddingBudget.objects.filter(member__user=empty_user).exists())
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_report_links_from_account_and_event_guest_list(self):
        self.assertContains(self.client.get(reverse('member_portal')), self.url)
        response = self.client.get(reverse('guest_list'), {'event': self.ceremony.pk})
        self.assertContains(response, f'{self.url}?event={self.ceremony.pk}')
