from django.contrib import admin

from .models import SignupPolicy, EventTemplate, SuggestedShoppingItem, DirectoryVenue, Member, ShoppingListItem, Venue, WeddingBudget, WeddingEvent, WeddingGuest


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("couple", "email", "signup_role", "status", "joined_at")
    list_filter = ("signup_role", "status", "joined_at")
    search_fields = ("first_name", "last_name", "email", "wedding_budget__bride_name", "wedding_budget__groom_name")
    readonly_fields = ("joined_at", "email_verified_at", "email_verification_sent_at", "privacy_accepted_at", "privacy_policy_version")

    @admin.display(description="Couple")
    def couple(self, obj):
        return obj.couple_name

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.user_id:
            should_be_active = obj.status == Member.Status.ACTIVE
            if obj.user.is_active != should_be_active:
                obj.user.is_active = should_be_active
                obj.user.save(update_fields=("is_active",))


@admin.register(WeddingBudget)
class WeddingBudgetAdmin(admin.ModelAdmin):
    list_display = ("member", "allocated", "spent", "pending", "remaining", "updated_at")
    search_fields = ("member__first_name", "member__last_name", "member__email")
    readonly_fields = ("updated_at",)


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "budget", "contact_name", "phone", "email")
    search_fields = ("name", "address", "budget__member__email")


@admin.register(WeddingEvent)
class WeddingEventAdmin(admin.ModelAdmin):
    list_display = ("name", "budget", "event_date", "venue", "spent", "pending")
    list_filter = ("event_date",)
    search_fields = ("name", "budget__member__first_name", "budget__member__last_name", "budget__member__email")


@admin.register(ShoppingListItem)
class ShoppingListItemAdmin(admin.ModelAdmin):
    list_display = ("name", "event", "list_category", "quantity", "unit_cost", "total_cost", "supplier_name", "is_purchased")
    list_filter = ("is_purchased", "list_category")
    search_fields = ("name", "event__name", "event__budget__member__email")


@admin.register(WeddingGuest)
class WeddingGuestAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "email", "rsvp_status", "budget")
    list_filter = ("rsvp_status",)
    search_fields = ("first_name", "last_name", "email", "budget__member__email")


@admin.register(DirectoryVenue)
class DirectoryVenueAdmin(admin.ModelAdmin):
    list_display = ('name', 'venue_type', 'location', 'capacity', 'is_published')
    list_filter = ('is_published', 'venue_type')
    search_fields = ('name', 'location', 'address', 'facilities')
    list_editable = ('is_published',)
    fieldsets = (
        ('Listing', {'fields': ('name', 'venue_type', 'location', 'address', 'capacity', 'description', 'facilities')}),
        ('Contact & photo', {'fields': ('contact_name', 'email', 'phone', 'website', 'photo_url')}),
        ('Visibility', {'fields': ('is_published',)}),
    )


class SuggestedShoppingItemInline(admin.TabularInline):
    model = SuggestedShoppingItem
    extra = 1


@admin.register(EventTemplate)
class EventTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'order_reference', 'is_published')
    list_filter = ('is_published',)
    search_fields = ('name', 'description')
    list_editable = ('order_reference', 'is_published')
    inlines = [SuggestedShoppingItemInline]


@admin.register(SignupPolicy)
class SignupPolicyAdmin(admin.ModelAdmin):
    fields = ("content", "version", "updated_at")
    readonly_fields = ("version", "updated_at")

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not SignupPolicy.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
