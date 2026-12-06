import uuid
from unittest.mock import patch
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .guest_rsvp import invitation_url
from .models import Member, WeddingBudget, WeddingEvent, WeddingGuest


@override_settings(PLAN2WED_SITE_URL='https://plan2wed.co.uk')
class GuestOnlineRSVPTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='rsvp-host')
        self.member = Member.objects.create(user=self.user, first_name='Host', last_name='Family', email='host@example.com', status='active')
        self.budget = WeddingBudget.objects.create(member=self.member, bride_name='Alex', groom_name='Sam')
        self.event = WeddingEvent.objects.create(budget=self.budget, name='Ceremony', notes='Private event notes')
        self.reception = WeddingEvent.objects.create(budget=self.budget, name='Reception')
        self.guest = WeddingGuest.objects.create(budget=self.budget, first_name='Taylor', email='guest-private@example.com', notes='Private guest notes')
        self.guest.events.add(self.event, self.reception)
        self.owner_url = reverse('guest_invitation', args=[self.guest.pk])
        self.client.force_login(self.user)
        self.visitor = Client()

    def enable(self):
        self.client.post(self.owner_url, {'action': 'create'})
        self.guest.refresh_from_db()
        return reverse('guest_rsvp', args=[self.guest.rsvp_token])

    def test_links_require_explicit_owner_post_and_are_unique(self):
        response = self.client.get(self.owner_url)
        self.assertEqual(response.status_code, 200)
        self.guest.refresh_from_db()
        self.assertIsNone(self.guest.rsvp_token)
        self.enable()
        token = self.guest.rsvp_token
        self.client.post(self.owner_url, {'action': 'create'})
        self.guest.refresh_from_db()
        self.assertEqual(token, self.guest.rsvp_token)
        second = WeddingGuest.objects.create(budget=self.budget, first_name='Second')
        second.events.add(self.event)
        self.client.post(reverse('guest_invitation', args=[second.pk]), {'action': 'create'})
        second.refresh_from_db()
        self.assertNotEqual(self.guest.rsvp_token, second.rsvp_token)
        self.assertEqual(invitation_url(self.guest), 'https://plan2wed.co.uk' + reverse('guest_rsvp', args=[self.guest.rsvp_token]))

    def test_public_get_shows_only_this_invitation_and_changes_nothing(self):
        url = self.enable()
        WeddingGuest.objects.create(budget=self.budget, first_name='OtherPrivateGuest')
        response = self.visitor.get(url)
        self.assertEqual(response.status_code, 200)
        for visible in ['Taylor', 'Alex &amp; Sam', 'Ceremony', 'Reception', 'Accept all', 'Decline all']:
            self.assertContains(response, visible)
        for hidden in ['guest-private@example.com', 'Private guest notes', 'Private event notes', 'OtherPrivateGuest']:
            self.assertNotContains(response, hidden)
        self.guest.refresh_from_db()
        self.assertEqual(self.guest.rsvp_status, 'invited')
        self.assertIsNone(self.guest.rsvp_responded_at)
        self.assertEqual(response['Referrer-Policy'], 'same-origin')
        self.assertIn('noindex', response['X-Robots-Tag'])
        self.assertIn('no-store', response['Cache-Control'])

    def test_accept_decline_and_update_without_login_feed_report(self):
        url = self.enable()
        for status, count in [('attending', 1), ('declined', 0), ('attending', 1)]:
            response = self.visitor.post(url, {'response': status})
            self.assertRedirects(response, url + '?saved=1')
            self.guest.refresh_from_db()
            self.assertEqual(self.guest.rsvp_status, status)
            self.assertIsNotNone(self.guest.rsvp_responded_at)
            self.assertEqual(self.guest.events.count(), 2)
            report = self.client.get(reverse('rsvp_report'))
            self.assertEqual(report.context['summary']['accepted'], count)
            self.assertTrue(all(row.accepted_count == count for row in report.context['event_rows']))
        self.assertContains(self.visitor.get(url + '?saved=1'), 'Your reply has been saved')

    def test_invalid_response_and_get_parameters_never_change_status(self):
        url = self.enable()
        for data in [{}, {'response': 'invited'}, {'response': 'yes'}, {'response': 'attending', 'guest_id': '999'}]:
            response = self.visitor.post(url, data)
            if data.get('response') == 'attending':
                self.assertEqual(response.status_code, 302)
            else:
                self.assertEqual(response.status_code, 400)
                self.guest.refresh_from_db()
                self.assertEqual(self.guest.rsvp_status, 'invited')
        self.visitor.get(url, {'response': 'declined'})
        self.guest.refresh_from_db()
        self.assertEqual(self.guest.rsvp_status, 'attending')

    def test_revocation_replacement_and_guest_deletion(self):
        old_url = self.enable()
        self.client.post(self.owner_url, {'action': 'replace'})
        self.guest.refresh_from_db()
        new_url = reverse('guest_rsvp', args=[self.guest.rsvp_token])
        self.assertNotEqual(old_url, new_url)
        self.assertEqual(self.visitor.get(old_url).status_code, 404)
        self.assertEqual(self.visitor.post(old_url, {'response': 'attending'}).status_code, 404)
        self.visitor.post(new_url, {'response': 'attending'})
        self.client.post(self.owner_url, {'action': 'revoke'})
        self.guest.refresh_from_db()
        self.assertIsNone(self.guest.rsvp_token)
        self.assertEqual(self.guest.rsvp_status, 'attending')
        self.assertEqual(self.visitor.get(new_url).status_code, 404)
        final_url = self.enable()
        self.guest.delete()
        self.assertEqual(self.visitor.get(final_url).status_code, 404)

    def test_missing_or_foreign_event_and_inactive_host(self):
        self.guest.events.clear()
        self.client.post(self.owner_url, {'action': 'create'})
        self.guest.refresh_from_db()
        self.assertIsNone(self.guest.rsvp_token)
        self.guest.events.add(self.event)
        url = self.enable()
        self.guest.events.clear()
        self.assertEqual(self.visitor.get(url).status_code, 404)
        self.assertEqual(self.visitor.post(url, {'response': 'attending'}).status_code, 404)
        self.guest.events.add(self.event)
        for model, field, value in [(self.member, 'status', 'inactive'), (self.user, 'is_active', False)]:
            original = getattr(model, field)
            setattr(model, field, value)
            model.save(update_fields=[field])
            self.assertEqual(self.visitor.get(url).status_code, 404)
            setattr(model, field, original)
            model.save(update_fields=[field])
        self.assertEqual(self.visitor.get(reverse('guest_rsvp', args=[uuid.uuid4()])).status_code, 404)

    def test_foreign_events_are_never_shown_and_cannot_enable_an_invitation(self):
        other = Member.objects.create(first_name='Other', last_name='Person', email='foreign-event@example.com')
        budget = WeddingBudget.objects.create(member=other)
        event = WeddingEvent.objects.create(budget=budget, name='Foreign Private Event')
        self.guest.events.add(event)
        url = self.enable()
        self.assertNotContains(self.visitor.get(url), 'Foreign Private Event')
        self.assertNotContains(self.client.get(self.owner_url), 'Foreign Private Event')
        self.guest.events.remove(self.event, self.reception)
        self.assertEqual(self.visitor.get(url).status_code, 404)

    def test_owner_and_qr_access_are_scoped_and_anonymous_cannot_generate_links(self):
        url = self.enable()
        qr_url = reverse('guest_invitation_qr', args=[self.guest.pk])
        self.assertEqual(self.visitor.get(self.owner_url).status_code, 302)
        self.assertEqual(self.visitor.post(self.owner_url, {'action': 'replace'}).status_code, 302)
        self.assertEqual(self.visitor.get(qr_url).status_code, 302)
        other_user = get_user_model().objects.create_user(username='other-host')
        Member.objects.create(user=other_user, first_name='Other', last_name='Host', email='other-rsvp@example.com', status='active')
        self.client.force_login(other_user)
        self.assertEqual(self.client.get(self.owner_url).status_code, 404)
        self.assertEqual(self.client.post(self.owner_url, {'action': 'revoke'}).status_code, 404)
        self.assertEqual(self.client.get(qr_url).status_code, 404)
        self.assertEqual(self.visitor.get(url).status_code, 200)

    def test_csrf_required_for_public_response_and_owner_actions(self):
        url = self.enable()
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post(url, {'response': 'attending'}).status_code, 403)
        strict.get(url)
        csrf = strict.cookies['csrftoken'].value
        self.assertEqual(strict.post(url, {'response': 'attending', 'csrfmiddlewaretoken': csrf}).status_code, 302)
        strict.force_login(self.user)
        self.assertEqual(strict.post(self.owner_url, {'action': 'revoke'}).status_code, 403)

    def test_qr_svg_is_generated_locally_and_downloadable(self):
        self.enable()
        qr_url = reverse('guest_invitation_qr', args=[self.guest.pk])
        from . import guest_rsvp
        with patch.object(guest_rsvp, 'QrCodeWidget', wraps=guest_rsvp.QrCodeWidget) as qr:
            response = self.client.get(qr_url, {'download': '1'})
            qr.assert_called_once_with(invitation_url(self.guest), barLevel='M', barBorder=4)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/svg+xml')
        self.assertIn('attachment;', response['Content-Disposition'])
        self.assertEqual(ElementTree.fromstring(response.content).tag, '{http://www.w3.org/2000/svg}svg')
        self.client.post(self.owner_url, {'action': 'revoke'})
        self.assertEqual(self.client.get(qr_url).status_code, 404)

    def test_guest_list_has_invitation_management_link(self):
        self.assertContains(self.client.get(reverse('guest_list')), self.owner_url)
