from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Member


class HelpBotTests(TestCase):
    def test_help_topics_and_links_render_for_members(self):
        user = get_user_model().objects.create_user(username='couple')
        Member.objects.create(user=user, first_name='A', last_name='B', email='couple@example.com')
        self.client.force_login(user)
        response = self.client.get(reverse('member_portal'))
        self.assertContains(response, 'Plan2Wed help')
        self.assertContains(response, 'Guests and RSVPs')
        self.assertContains(response, 'Tables and seating')
        self.assertContains(response, f'data-url="{reverse("guest_list")}"')
        self.assertNotContains(response, 'data-endpoint=')
        self.client.logout()
        self.assertNotContains(self.client.get(reverse('signup')), 'Plan2Wed help')
