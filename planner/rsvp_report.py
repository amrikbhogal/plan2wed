"""Read-only RSVP reporting scoped to the signed-in member's wedding."""
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .models import WeddingEvent, WeddingGuest, guests_for_event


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
        guests = guests_for_event(selected_event)
    status_field = 'event_rsvp_status' if selected_event else 'rsvp_status'
    summary = guests.aggregate(
        total=Count('pk', distinct=True),
        accepted=Count('pk', filter=Q(**{status_field: WeddingGuest.RSVPStatus.ATTENDING}), distinct=True),
        awaiting=Count('pk', filter=Q(**{status_field: WeddingGuest.RSVPStatus.INVITED}), distinct=True),
        declined=Count('pk', filter=Q(**{status_field: WeddingGuest.RSVPStatus.DECLINED}), distinct=True),
    )
    summary['accepted_percent'] = round(100 * summary['accepted'] / summary['total']) if summary['total'] else 0
    event_rows = events.filter(pk=selected_event.pk) if selected_event else events
    event_rows = list(event_rows)
    for event in event_rows:
        counts = guests_for_event(event).aggregate(
            invited_count=Count('pk'),
            accepted_count=Count('pk', filter=Q(event_rsvp_status='attending')),
            awaiting_count=Count('pk', filter=Q(event_rsvp_status='invited')),
            declined_count=Count('pk', filter=Q(event_rsvp_status='declined')),
        )
        for key, value in counts.items():
            setattr(event, key, value)
    status = request.GET.get('status', WeddingGuest.RSVPStatus.ATTENDING)
    if status not in ['', *WeddingGuest.RSVPStatus.values]:
        status = WeddingGuest.RSVPStatus.ATTENDING
    filtered_guests = guests.filter(**{status_field: status}) if status else guests
    filtered_guests = filtered_guests.prefetch_related(Prefetch('events', queryset=events), 'event_responses')
    for guest in filtered_guests:
        guest.report_status = getattr(guest, 'event_rsvp_status', guest.rsvp_status)
        replies = {reply.event_id: reply.get_status_display() for reply in guest.event_responses.all()}
        guest.report_events = [{'name': event.name, 'status': replies.get(event.pk, guest.get_rsvp_status_display())} for event in guest.events.all()]
    return render(request, 'planner/rsvp_report.html', {
        'events': events, 'selected_event': selected_event, 'summary': summary,
        'event_rows': event_rows, 'status_filter': status,
        'guests': filtered_guests,
        'status_label': {'attending': 'Accepted / attending', 'invited': 'Awaiting reply',
                         'declined': 'Declined', '': 'All guests'}[status],
    })
