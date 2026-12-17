from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Member, WeddingBudget
from .privacy import PRIVACY_POLICY_VERSION


class MembershipPrivacyTests(TestCase):
    def signup_data(self):
        return {
            "signup_role": "couple", "first_name": "Alex", "last_name": "Smith",
            "email": "privacy@example.com", "bride_name": "Alex", "groom_name": "Sam",
            "password1": "LongUniquePassword!2026", "password2": "LongUniquePassword!2026",
        }

    def test_unchecked_or_false_acknowledgement_cannot_create_account(self):
        for value in (None, "", "False"):
            with self.subTest(value=value):
                data = self.signup_data()
                if value is not None:
                    data["privacy_accepted"] = value
                response = self.client.post(reverse("signup"), data)
                self.assertEqual(response.status_code, 200)
                self.assertIn("privacy_accepted", response.context["form"].errors)
                self.assertContains(response, "Please read and agree")
                self.assertFalse(Member.objects.exists())
                self.assertFalse(get_user_model().objects.exists())
                self.assertFalse(WeddingBudget.objects.exists())

    def test_acceptance_records_notice_version_and_timestamp_for_both_roles(self):
        for role in Member.SignupRole.values:
            data = self.signup_data()
            data.update(privacy_accepted="on", signup_role=role, email=f"{role}@example.com")
            response = self.client.post(reverse("signup"), data)
            self.assertRedirects(response, reverse("signup_complete"))
            member = Member.objects.get(email=data["email"])
            self.assertIsNotNone(member.privacy_accepted_at)
            self.assertEqual(member.privacy_policy_version, PRIVACY_POLICY_VERSION)
            self.assertFalse(member.user.is_active)

    def test_policy_is_public_and_signup_checkbox_is_unchecked(self):
        response = self.client.get(reverse("privacy_policy"))
        self.assertContains(response, "Planetbhogal.com")
        self.assertContains(response, PRIVACY_POLICY_VERSION)
        response = self.client.get(reverse("signup"))
        self.assertContains(response, reverse("privacy_policy"))
        self.assertContains(response, '<details class="signup-policy">')
        self.assertContains(response, "Planetbhogal.com")
        self.assertContains(response, PRIVACY_POLICY_VERSION)
        self.assertContains(response, "Changes to this policy")
        self.assertNotContains(response, "opens in a new tab")
        self.assertFalse(response.context["form"]["privacy_accepted"].value())

    def test_existing_member_has_no_invented_acceptance(self):
        member = Member.objects.create(first_name="Existing", last_name="Member", email="old@example.com")
        member.refresh_from_db()
        self.assertIsNone(member.privacy_accepted_at)
        self.assertEqual(member.privacy_policy_version, "")
