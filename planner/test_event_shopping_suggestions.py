from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import EventTemplate, Member, ShoppingListItem, SuggestedShoppingItem, WeddingBudget


class EventShoppingSuggestionTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username='shopping-suggestions')
        self.member = Member.objects.create(user=user, email='suggestions@example.com')
        self.budget = WeddingBudget.objects.create(member=self.member)
        self.template = EventTemplate.objects.create(name='Test ceremony', is_published=True)
        self.suggestion = SuggestedShoppingItem.objects.create(event_template=self.template, name='Flowers', list_category='flowers')
        self.event = self.budget.events.create(name='Our renamed ceremony', event_template=self.template)
        self.client.force_login(user)

    def detail_url(self, template=None, event=None):
        return f"{reverse('event_template_detail', args=[(template or self.template).pk])}?event={(event or self.event).pk}"

    def test_browse_link_opens_linked_checklist_even_after_event_is_renamed(self):
        catalogue = f"{reverse('event_catalogue')}?event={self.event.pk}"
        self.assertContains(self.client.get(reverse('event_shopping_list', args=[self.event.pk])), catalogue)
        response = self.client.get(catalogue, follow=True)
        self.assertRedirects(response, self.detail_url())
        self.assertContains(response, 'Flowers')
        self.assertEqual(response.context['form']['event'].value(), self.event.pk)

    def test_repeated_additions_keep_existing_costs_and_use_original_event(self):
        item = ShoppingListItem.objects.create(event=self.event, name='Flowers', list_category='flowers', unit_cost=Decimal('12'), quantity=4)
        extra = SuggestedShoppingItem.objects.create(event_template=self.template, name='Candles')
        other = self.budget.events.create(name='Another event')
        for _ in range(2):
            response = self.client.post(self.detail_url(), {'event': other.pk, 'items': [self.suggestion.pk, extra.pk]})
            self.assertRedirects(response, reverse('event_shopping_list', args=[self.event.pk]))
        self.assertEqual(self.budget.events.count(), 2)
        self.assertEqual(self.event.shopping_items.count(), 2)
        self.assertFalse(other.shopping_items.exists())
        item.refresh_from_db()
        self.assertEqual(item.unit_cost, Decimal('12'))
        self.assertEqual(item.quantity, 4)

    def test_managed_ceremony_and_reception_can_browse_and_add_items(self):
        self.budget.wedding_date = date(2027, 6, 12)
        self.budget.has_separate_meal = True
        self.budget.save()
        for flag, name in [('is_wedding_day', 'Anand Karaj'), ('is_wedding_meal', 'Reception')]:
            event = self.budget.events.get(**{flag: True})
            template = EventTemplate.objects.get(name=name)
            suggestion = SuggestedShoppingItem.objects.create(event_template=template, name='Test ceremony item')
            url = self.detail_url(template, event)
            self.assertRedirects(self.client.get(f"{reverse('event_catalogue')}?event={event.pk}"), url)
            self.assertRedirects(self.client.post(url, {'items': [suggestion.pk]}), reverse('event_shopping_list', args=[event.pk]))
            self.assertTrue(event.shopping_items.filter(name=suggestion.name).exists())

    def test_custom_event_can_choose_a_checklist(self):
        self.event.event_template = None
        self.event.save()
        response = self.client.get(reverse('event_catalogue'), {'event': self.event.pk})
        self.assertContains(response, self.detail_url())
        self.assertContains(response, 'Browse shopping suggestions')

    def test_manual_event_matches_template_name(self):
        self.event.event_template = None
        self.event.name = 'TEST CEREMONY'
        self.event.save()
        self.assertRedirects(self.client.get(reverse('event_catalogue'), {'event': self.event.pk}), self.detail_url())

    def test_other_members_events_and_invalid_ids_are_inaccessible(self):
        member = Member.objects.create(email='another-suggestions@example.com')
        event = WeddingBudget.objects.create(member=member).events.create(name='Private')
        for event_id in [str(event.pk), 'invalid']:
            for path in [reverse('event_catalogue'), reverse('event_template_detail', args=[self.template.pk])]:
                url = f'{path}?event={event_id}'
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, {'items': [self.suggestion.pk]}).status_code, 404)
        self.assertFalse(event.shopping_items.exists())


class EventOrderReferenceTests(TestCase):
    def test_seeded_sequence_and_unspecified_events_sort_last(self):
        custom = EventTemplate.objects.create(name='AAA custom event')
        names = list(EventTemplate.objects.values_list('name', flat=True))
        self.assertLess(names.index('Baraat'), names.index('Milni'))
        self.assertLess(names.index('Milni'), names.index('Anand Karaj'))
        self.assertLess(names.index('Anand Karaj'), names.index('Reception'))
        self.assertEqual(names[-1], custom.name)

    def test_administrator_can_change_sequence(self):
        from .forms import EventTemplateAdminForm

        form = EventTemplateAdminForm(data={'name': 'Custom first event', 'order_reference': 1})
        self.assertTrue(form.is_valid(), form.errors)
        template = form.save()
        self.assertEqual(template.order_reference, 1)
        invalid = EventTemplateAdminForm(data={'name': 'Invalid order', 'order_reference': 0})
        self.assertFalse(invalid.is_valid())
