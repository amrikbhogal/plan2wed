from .event_descriptions import description_source, suggested_description

from decimal import Decimal
import uuid

from django.db import models, transaction
from django.conf import settings
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from django.db.models.functions import Lower, Trim


def events_named(queryset, name):
    """Match event names without case or surrounding spaces."""
    return queryset.alias(_event_name=Lower(Trim('name'))).filter(_event_name=name.strip().lower())


class SignupPolicy(models.Model):
    content = models.TextField(help_text="Plain text. Separate paragraphs with a blank line.")
    version = models.CharField(max_length=32, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "signup policy"
        verbose_name_plural = "signup policy"

    def save(self, *args, **kwargs):
        self.pk = 1
        self.version = uuid.uuid4().hex
        super().save(*args, **kwargs)

    def __str__(self):
        return "Privacy and data protection policy"


class Member(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    class SignupRole(models.TextChoices):
        COUPLE = "couple", "Couple"
        REPRESENTATIVE = "representative", "Representative"

    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(max_length=500, blank=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_profile",
    )
    signup_role = models.CharField(max_length=20, choices=SignupRole.choices, default=SignupRole.COUPLE)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    joined_at = models.DateTimeField(auto_now_add=True)
    privacy_accepted_at = models.DateTimeField(null=True, blank=True, editable=False)
    privacy_policy_version = models.CharField(max_length=32, blank=True, editable=False)
    email_verified_at = models.DateTimeField(null=True, blank=True, editable=False)
    email_verification_sent_at = models.DateTimeField(null=True, blank=True, editable=False)
    # Nullable so workers from the previous release can finish registrations
    # during rollout. Sending a verification email always assigns a fresh nonce.
    email_verification_nonce = models.UUIDField(default=uuid.uuid4, null=True, editable=False)

    class Meta:
        ordering = ["-joined_at"]

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def couple_name(self):
        try:
            budget = self.wedding_budget
        except WeddingBudget.DoesNotExist:
            return f"{self.first_name} {self.last_name}"
        names = " & ".join(name for name in (budget.bride_name, budget.groom_name) if name)
        return names or f"{self.first_name} {self.last_name}"

    @property
    def couple_initials(self):
        try:
            budget = self.wedding_budget
        except WeddingBudget.DoesNotExist:
            budget = None
        first_names = [budget.bride_name, budget.groom_name] if budget else [self.first_name, self.last_name]
        return "".join(name[:1].upper() for name in first_names if name)


class WeddingBudget(models.Model):
    member = models.OneToOneField(Member, on_delete=models.CASCADE, related_name="wedding_budget")
    wedding_date = models.DateField(null=True, blank=True)
    wedding_location = models.CharField(max_length=160, blank=True)
    has_separate_meal = models.BooleanField(default=False)
    meal_date = models.DateField(null=True, blank=True)
    bride_name = models.CharField(max_length=160, blank=True)
    bride_email = models.EmailField(blank=True)
    bride_phone = models.CharField(max_length=40, blank=True)
    groom_name = models.CharField(max_length=160, blank=True)
    groom_email = models.EmailField(blank=True)
    groom_phone = models.CharField(max_length=40, blank=True)
    allocated = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "wedding budget"
        verbose_name_plural = "wedding budgets"

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if kwargs.get("update_fields") is None or "wedding_date" in kwargs["update_fields"]:
                event = self.events.filter(is_wedding_day=True).first()
                if event:
                    self.events.filter(pk=event.pk).update(event_date=self.wedding_date)
                elif self.wedding_date:
                    event = events_named(self.events, 'Wedding Day').order_by('pk').first()
                    if event is None:
                        event = events_named(self.events, 'Anand Karaj').order_by('pk').first()
                    if event is None:
                        event = events_named(self.events, 'Wedding Day (Anand Karaj)').order_by('pk').first()
                    if event:
                        self.events.filter(pk=event.pk).update(event_date=self.wedding_date, is_wedding_day=True)
                    else:
                        self.events.create(name="Wedding Day (Anand Karaj)", event_date=self.wedding_date, is_wedding_day=True,
                                           description=suggested_description('Anand Karaj'))
            fields = kwargs.get("update_fields")
            if fields is None or {"wedding_date", "has_separate_meal", "meal_date"}.intersection(fields):
                if self.has_separate_meal:
                    meal = self.events.filter(is_wedding_meal=True).first()
                    if meal is None:
                        meal = events_named(self.events, 'Wedding Meal / Reception').order_by('pk').first()
                        if meal is None:
                            meal = events_named(self.events, 'Reception').order_by('pk').first()
                    if meal:
                        self.events.filter(pk=meal.pk).update(
                            is_wedding_meal=True, event_date=self.meal_date or self.wedding_date,
                        )
                    else:
                        self.events.create(
                            name='Reception', is_wedding_meal=True,
                            event_date=self.meal_date or self.wedding_date,
                        )

    @property
    def spent(self):
        return sum((event.spent for event in self.events.all()), Decimal("0.00"))

    @property
    def pending(self):
        return sum((event.pending for event in self.events.all()), Decimal("0.00"))

    @property
    def remaining(self):
        return self.allocated - self.spent - self.pending

    def __str__(self):
        return f"{self.member} wedding budget"


class DirectoryVenue(models.Model):
    class VenueType(models.TextChoices):
        GURDWARA = 'gurdwara', 'Gurdwara'
        HALL = 'hall', 'Reception hall'
        HOTEL = 'hotel', 'Hotel'
        RESTAURANT = 'restaurant', 'Restaurant'
        OUTDOOR = 'outdoor', 'Outdoor venue'
        OTHER = 'other', 'Other'

    name = models.CharField(max_length=160)
    venue_type = models.CharField(max_length=20, choices=VenueType.choices, default=VenueType.OTHER)
    location = models.CharField(max_length=160, help_text='Town, city or region')
    address = models.CharField(max_length=300, blank=True)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    facilities = models.TextField(blank=True, help_text='For example: parking, accessible entrance, catering, accommodation')
    description = models.TextField(blank=True)
    contact_name = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    website = models.URLField(blank=True)
    photo_url = models.URLField(blank=True, help_text='Optional URL of an authorised venue photo')
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ['name', 'pk']
        verbose_name = 'directory venue'
        verbose_name_plural = 'venue directory'

    def __str__(self):
        return self.name


class Venue(models.Model):
    directory_entry = models.ForeignKey(DirectoryVenue, on_delete=models.SET_NULL, null=True, blank=True, related_name="member_venues", editable=False)
    budget = models.ForeignKey(WeddingBudget, on_delete=models.CASCADE, related_name="venues")
    name = models.CharField(max_length=160)
    address = models.CharField(max_length=300, blank=True)
    contact_name = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    website = models.URLField(blank=True)
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["budget", "directory_entry"], name="unique_member_directory_venue")]

    def __str__(self):
        return self.name


class EventTemplate(models.Model):
    order_reference = models.PositiveIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1)],
        help_text='Typical wedding sequence; optional customs vary by family. Leave blank if unspecified.',
    )
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    guidance = models.TextField(blank=True, help_text='Family-specific guidance; suggestions are optional')
    source_url = models.URLField(blank=True)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = [models.F('order_reference').asc(nulls_last=True), 'name']
        verbose_name = 'suggested event'
        verbose_name_plural = 'suggested events'

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if events_named(type(self).objects.exclude(pk=self.pk), self.name).exists():
            raise ValidationError({'name': 'A suggested event with this name already exists. Edit the existing event instead.'})


class WeddingEvent(models.Model):
    event_template = models.ForeignKey(EventTemplate, on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="member_events")
    budget = models.ForeignKey(WeddingBudget, on_delete=models.CASCADE, related_name="events")
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    event_date = models.DateField(null=True, blank=True)
    requires_table_plan = models.BooleanField(default=True)
    is_wedding_day = models.BooleanField(default=False, editable=False)
    is_wedding_meal = models.BooleanField(default=False, editable=False)
    other_spent = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    other_pending = models.DecimalField(max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    notes = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["event_date", "name"]
        constraints = [
            models.UniqueConstraint(fields=["budget", "event_template"], name="unique_member_event_template"),
            models.UniqueConstraint(fields=["budget"], condition=models.Q(is_wedding_day=True), name="one_wedding_day_per_budget"),
            models.UniqueConstraint(fields=["budget"], condition=models.Q(is_wedding_meal=True), name="one_wedding_meal_per_budget"),
        ]

    def validate_duplicate_name(self):
        if not self.budget_id or not self.name:
            return
        # Existing duplicate records can still be maintained; prevent new ones
        # and renames into another event, without deleting or merging live data.
        original = type(self).objects.filter(pk=self.pk).values('budget_id', 'name').first() if self.pk else None
        if original and original['budget_id'] == self.budget_id and original['name'].strip().lower() == self.name.strip().lower():
            return
        if events_named(type(self).objects.filter(budget_id=self.budget_id).exclude(pk=self.pk), self.name).exists():
            raise ValidationError({'name': 'An event with this name is already in your wedding plan. Edit the existing event instead.'})

    def clean(self):
        super().clean()
        self.validate_duplicate_name()

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        if self._state.adding and not self.description:
            self.description = suggested_description(self.name)
        with transaction.atomic():
            # Serialise creation within a plan so two requests cannot both pass
            # the duplicate check before either has saved its event.
            WeddingBudget.objects.select_for_update().get(pk=self.budget_id)
            self.validate_duplicate_name()
            super().save(*args, **kwargs)
            if self.is_wedding_day and (kwargs.get("update_fields") is None or "event_date" in kwargs["update_fields"]):
                WeddingBudget.objects.filter(pk=self.budget_id).update(wedding_date=self.event_date)
                budget = WeddingBudget.objects.get(pk=self.budget_id)
                if budget.has_separate_meal and not budget.meal_date:
                    budget.events.filter(is_wedding_meal=True).update(event_date=self.event_date)
            if self.is_wedding_meal and (kwargs.get("update_fields") is None or "event_date" in kwargs["update_fields"]):
                # A date matching the ceremony continues to follow the wedding date.
                budget = WeddingBudget.objects.get(pk=self.budget_id)
                meal_date = self.event_date if self.event_date != budget.wedding_date else None
                WeddingBudget.objects.filter(pk=self.budget_id).update(meal_date=meal_date)

    def __str__(self):
        return self.name

    @property
    def description_source(self):
        return description_source(self.name, self.description)

    def _shopping_total(self, purchased):
        return sum(
            (item.total_cost for item in self.shopping_items.filter(is_purchased=purchased)),
            Decimal("0.00"),
        )

    @property
    def spent(self):
        return self.other_spent + self._shopping_total(True)

    @property
    def pending(self):
        return self.other_pending + self._shopping_total(False)


class ShoppingListItem(models.Model):
    class ListCategory(models.TextChoices):
        DECORATIONS = 'decorations', 'Decorations'
        FLOWERS = 'flowers', 'Flowers'
        FOOD = 'food', 'Food & catering'
        DRINKS = 'drinks', 'Drinks'
        CLOTHING = 'clothing', 'Clothing & accessories'
        GIFTS = 'gifts', 'Gifts & favours'
        CEREMONY = 'ceremony', 'Ceremony supplies'
        STATIONERY = 'stationery', 'Stationery'
        OTHER = 'other', 'Other'

    list_category = models.CharField(max_length=20, choices=ListCategory.choices, default=ListCategory.OTHER)
    event = models.ForeignKey(WeddingEvent, on_delete=models.CASCADE, related_name="shopping_items")
    name = models.CharField(max_length=160)
    quantity = models.PositiveIntegerField(default=1)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, default=None, validators=[MinValueValidator(0)])
    notes = models.CharField(max_length=300, blank=True)
    supplier_name = models.CharField(max_length=160, blank=True)
    supplier_contact = models.CharField(max_length=120, blank=True)
    supplier_email = models.EmailField(blank=True)
    supplier_phone = models.CharField(max_length=40, blank=True)
    supplier_website = models.URLField(blank=True)
    is_purchased = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["is_purchased", "name"]
        verbose_name = "shopping list item"
        verbose_name_plural = "shopping list items"

    def __str__(self):
        return self.name

    @property
    def total_cost(self):
        return (self.unit_cost or Decimal("0")) * self.quantity


class SuggestedShoppingItem(models.Model):
    event_template = models.ForeignKey(EventTemplate, on_delete=models.CASCADE, related_name='shopping_suggestions')
    name = models.CharField(max_length=160)
    list_category = models.CharField(max_length=20, choices=ShoppingListItem.ListCategory.choices, default=ShoppingListItem.ListCategory.OTHER)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['list_category', 'name', 'pk']

    def __str__(self):
        return self.name


class WeddingGuest(models.Model):
    class RSVPStatus(models.TextChoices):
        INVITED = "invited", "Invited"
        ATTENDING = "attending", "Attending"
        DECLINED = "declined", "Declined"

    budget = models.ForeignKey(WeddingBudget, on_delete=models.CASCADE, related_name="guests")
    events = models.ManyToManyField(WeddingEvent, blank=True, related_name="guests")
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    rsvp_status = models.CharField(max_length=10, choices=RSVPStatus.choices, default=RSVPStatus.INVITED)
    rsvp_token = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    rsvp_responded_at = models.DateTimeField(null=True, blank=True, editable=False)
    notes = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["first_name", "last_name"]

    def __str__(self):
        return f"{self.first_name} {self.last_name}".strip()


class GuestEventRSVP(models.Model):
    guest = models.ForeignKey(WeddingGuest, on_delete=models.CASCADE, related_name="event_responses")
    event = models.ForeignKey(WeddingEvent, on_delete=models.CASCADE, related_name="guest_responses")
    status = models.CharField(max_length=10, choices=WeddingGuest.RSVPStatus.choices)
    responded_at = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["guest", "event"], name="unique_guest_event_rsvp")]


def guests_for_event(event):
    """Use an event reply when present, otherwise retain the host's guest RSVP."""
    from django.db.models import OuterRef, Subquery
    from django.db.models.functions import Coalesce
    response = GuestEventRSVP.objects.filter(guest_id=OuterRef('pk'), event=event)
    return event.guests.filter(budget_id=event.budget_id).annotate(
        event_rsvp_status=Coalesce(Subquery(response.values('status')[:1]), 'rsvp_status'))


class SeatingTable(models.Model):
    event = models.ForeignKey(WeddingEvent, on_delete=models.CASCADE, related_name="seating_tables")
    name = models.CharField(max_length=80)
    capacity = models.PositiveIntegerField(default=10, validators=[MinValueValidator(1)])
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["event", "name"], name="unique_table_name_per_event"),
            models.CheckConstraint(condition=models.Q(capacity__gte=1), name="table_capacity_positive"),
        ]

    def __str__(self):
        return self.name


class SeatingAssignment(models.Model):
    event = models.ForeignKey(WeddingEvent, on_delete=models.CASCADE, related_name="seating_assignments")
    table = models.ForeignKey(SeatingTable, on_delete=models.CASCADE, related_name="assignments")
    guest = models.ForeignKey(WeddingGuest, on_delete=models.CASCADE, related_name="seating_assignments")

    class Meta:
        ordering = ["guest__first_name", "guest__last_name"]
        constraints = [models.UniqueConstraint(fields=["event", "guest"], name="one_table_per_guest_per_event")]
