"""Read-only RSVP reporting scoped to the signed-in member's wedding."""
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .models import WeddingEvent, WeddingGuest


@never_cache
@login_required
@require_GET
def rsvp_report(request):
    member = getattr(request.user, 'member_profile', None)
    if member is None:
        return redirect('member_portal')
    events = WeddingEvent.objects.filter(budget__member=member).order_by('event_date', 'name', 'pk')
    guests = WeddingGuest.objects.filter(budget__member=member)
    selected_event = None
    event_id = request.GET.get('event', '')
    if event_id:
        selected_event = get_object_or_404(events, pk=event_id if event_id.isdecimal() else None)
        guests = guests.filter(events=selected_event)
    summary = guests.aggregate(
        total=Count('pk', distinct=True),
        accepted=Count('pk', filter=Q(rsvp_status=WeddingGuest.RSVPStatus.ATTENDING), distinct=True),
        awaiting=Count('pk', filter=Q(rsvp_status=WeddingGuest.RSVPStatus.INVITED), distinct=True),
        declined=Count('pk', filter=Q(rsvp_status=WeddingGuest.RSVPStatus.DECLINED), distinct=True),
    )
    summary['accepted_percent'] = round(100 * summary['accepted'] / summary['total']) if summary['total'] else 0
    event_rows = events.filter(pk=selected_event.pk) if selected_event else events
    owned_guests = Q(guests__budget__member=member)
    event_rows = event_rows.annotate(
        invited_count=Count('guests', filter=owned_guests, distinct=True),
        accepted_count=Count('guests', filter=owned_guests & Q(guests__rsvp_status='attending'), distinct=True),
        awaiting_count=Count('guests', filter=owned_guests & Q(guests__rsvp_status='invited'), distinct=True),
        declined_count=Count('guests', filter=owned_guests & Q(guests__rsvp_status='declined'), distinct=True),
    )
    status = request.GET.get('status', WeddingGuest.RSVPStatus.ATTENDING)
    if status not in ['', *WeddingGuest.RSVPStatus.values]:
        status = WeddingGuest.RSVPStatus.ATTENDING
    filtered_guests = guests.filter(rsvp_status=status) if status else guests
    return render(request, 'planner/rsvp_report.html', {
        'events': events, 'selected_event': selected_event, 'summary': summary,
        'event_rows': event_rows, 'status_filter': status,
        'guests': filtered_guests.prefetch_related(Prefetch('events', queryset=events)),
        'status_label': {'attending': 'Accepted / attending', 'invited': 'Awaiting reply',
                         'declined': 'Declined', '': 'All guests'}[status],
    })
