from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Member, WeddingBudget, SignupPolicy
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


    def test_admin_policy_changes_appear_on_both_pages_and_record_new_version(self):
        policy = SignupPolicy.objects.get(pk=1)
        policy.content = "Updated signup policy.\n\n<script>alert('unsafe')</script>"
        policy.save()
        for name in ("signup", "privacy_policy"):
            response = self.client.get(reverse(name))
            self.assertContains(response, "Updated signup policy.")
            self.assertNotContains(response, "<script>alert('unsafe')</script>")
        data = self.signup_data()
        data["privacy_accepted"] = "on"
        self.client.post(reverse("signup"), data)
        member = Member.objects.get(email=data["email"])
        self.assertEqual(member.privacy_policy_version, policy.version)
        policy.content = "Another revision"
        policy.save()
        member.refresh_from_db()
        self.assertNotEqual(member.privacy_policy_version, policy.version)

    def test_policy_admin_requires_permission(self):
        user = get_user_model().objects.create_user(username="staff", is_staff=True)
        self.client.force_login(user)
        url = reverse("admin:planner_signuppolicy_change", args=[1])
        self.assertEqual(self.client.get(url).status_code, 403)
        user.is_superuser = True
        user.save()
        self.assertEqual(self.client.get(url).status_code, 200)
        response = self.client.post(url, {"content": "Policy edited in admin", "_save": "Save"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(SignupPolicy.objects.get(pk=1).content, "Policy edited in admin")


class StaffSignupPolicyTests(TestCase):
    def setUp(self):
        self.url = reverse("admin_signup_policy")
        self.staff = get_user_model().objects.create_user(username="policy-staff", is_staff=True)

    def test_staff_can_edit_policy_in_application(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertContains(response, "Save policy")
        self.assertContains(response, 'aria-current="page">Signup policy')
        original_version = SignupPolicy.objects.get(pk=1).version
        response = self.client.post(self.url, {"content": "Our updated application policy."})
        self.assertRedirects(response, self.url)
        policy = SignupPolicy.objects.get(pk=1)
        self.assertNotEqual(policy.version, original_version)
        for name in ("signup", "privacy_policy"):
            self.assertContains(self.client.get(reverse(name)), "Our updated application policy.")

    def test_blank_policy_is_rejected(self):
        self.client.force_login(self.staff)
        original = SignupPolicy.objects.get(pk=1)
        response = self.client.post(self.url, {"content": "  "})
        self.assertContains(response, "This field is required.")
        original.refresh_from_db()
        self.assertTrue(original.content)

    def test_anonymous_nonstaff_and_inactive_staff_cannot_read_or_change_policy(self):
        original = SignupPolicy.objects.get(pk=1).content
        member = get_user_model().objects.create_user(username="ordinary-member")
        inactive = get_user_model().objects.create_user(username="inactive-staff", is_staff=True, is_active=False)
        for user in (None, member, inactive):
            self.client.logout()
            if user:
                self.client.force_login(user)
            for method in (self.client.get, self.client.post):
                response = method(self.url, {"content": "Unauthorised change"})
                self.assertEqual(response.status_code, 302)
            self.assertEqual(SignupPolicy.objects.get(pk=1).content, original)

    def test_policy_save_requires_csrf_token(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(client.post(self.url, {"content": "Missing token"}).status_code, 403)


class PolicyHeadingTests(TestCase):
    def test_existing_section_titles_are_headings_on_both_pages(self):
        for name in ("signup", "privacy_policy"):
            response = self.client.get(reverse(name))
            self.assertContains(response, '<h2 style="font-size:18px;font-weight:700;line-height:1.4;margin:22px 0 8px">Who looks after your information</h2>', html=True)

    def test_custom_headings_are_formatted_and_html_is_escaped(self):
        policy = SignupPolicy.objects.get(pk=1)
        policy.content = "## A new section\n\nBody text.\n\n## <script>alert(1)</script>"
        policy.save()
        for name in ("signup", "privacy_policy"):
            response = self.client.get(reverse(name))
            self.assertContains(response, '>A new section</h2>')
            self.assertContains(response, '<p>Body text.</p>', html=True)
            self.assertNotContains(response, '<script>alert(1)</script>')
            self.assertContains(response, '&lt;script&gt;alert(1)&lt;/script&gt;')
