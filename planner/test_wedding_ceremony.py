from datetime import date
from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.db import connection
from django.test import TestCase

from .models import Member, ShoppingListItem, WeddingBudget, WeddingGuest


class WeddingCeremonyTests(TestCase):
    def setUp(self):
        member = Member.objects.create(email='ceremony@example.com')
        self.budget = WeddingBudget.objects.create(member=member)

    def test_wedding_date_creates_one_combined_ceremony(self):
        self.budget.wedding_date = date(2027, 6, 12)
        self.budget.save()
        self.budget.save()
        event = self.budget.events.get()
        self.assertEqual(event.name, 'Wedding Day (Anand Karaj)')
        self.assertTrue(event.is_wedding_day)
        self.assertTrue(event.description)

    def test_existing_anand_karaj_is_reused_with_its_plans(self):
        event = self.budget.events.create(name='Anand Karaj')
        guest = WeddingGuest.objects.create(budget=self.budget, first_name='Guest')
        guest.events.add(event)
        item = ShoppingListItem.objects.create(event=event, name='Flowers')
        self.budget.wedding_date = date(2027, 6, 12)
        self.budget.save()
        event.refresh_from_db()
        self.assertEqual(self.budget.events.count(), 1)
        self.assertTrue(event.is_wedding_day)
        self.assertEqual(event.event_date, self.budget.wedding_date)
        self.assertEqual(event.guests.get(), guest)
        self.assertEqual(event.shopping_items.get(), item)

    def test_migration_labels_default_name_and_preserves_custom_name(self):
        event = self.budget.events.create(name='Wedding Day', is_wedding_day=True)
        custom_member = Member.objects.create(email='custom-ceremony@example.com')
        custom_budget = WeddingBudget.objects.create(member=custom_member)
        custom = custom_budget.events.create(name='Our ceremony', is_wedding_day=True)
        migration = import_module('planner.migrations.0026_wedding_day_anand_karaj')
        migration.label_wedding_day(apps, SimpleNamespace(connection=connection))
        event.refresh_from_db()
        custom.refresh_from_db()
        self.assertEqual(event.name, 'Wedding Day (Anand Karaj)')
        self.assertEqual(custom.name, 'Our ceremony')
