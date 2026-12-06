"""Private, revocable invitation links: one guest response for all invited events."""
import uuid

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods
from reportlab.graphics import renderSVG
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing

from .models import Member, WeddingGuest


def invitation_url(guest):
    return settings.PLAN2WED_SITE_URL + reverse('guest_rsvp', args=[guest.rsvp_token])


def private_response(response):
    response['Referrer-Policy'] = 'same-origin'
    response['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
    return response


def invited_events(guest):
    return guest.events.filter(budget_id=guest.budget_id).select_related('venue').order_by('event_date', 'name')


@never_cache
@login_required
@require_http_methods(['GET', 'POST'])
def guest_invitation(request, guest_id):
    member = getattr(request.user, 'member_profile', None)
    if member is None:
        return redirect('member_portal')
    guest = get_object_or_404(WeddingGuest, pk=guest_id, budget__member=member)
    if request.method == 'POST':
        with transaction.atomic():
            guest = WeddingGuest.objects.select_for_update().get(pk=guest.pk, budget__member=member)
            action = request.POST.get('action')
            if action == 'revoke':
                guest.rsvp_token = None
                guest.save(update_fields=['rsvp_token'])
                messages.success(request, 'Online RSVP link disabled. Existing printed QR codes will no longer work.')
            elif action in {'create', 'replace'}:
                if member.status != Member.Status.ACTIVE or not request.user.is_active:
                    messages.error(request, 'Your membership must be active to enable guest RSVP links.')
                elif not invited_events(guest).exists():
                    messages.error(request, 'Invite this guest to at least one event before creating an RSVP link.')
                elif action == 'create' and guest.rsvp_token:
                    messages.info(request, 'This guest already has an RSVP link.')
                else:
                    guest.rsvp_token = uuid.uuid4()
                    guest.save(update_fields=['rsvp_token'])
                    messages.success(request, 'RSVP link ready. Share it with this guest or print their QR code on their invitation.')
            else:
                return private_response(HttpResponse('Choose a valid invitation action.', status=400))
        return redirect('guest_invitation', guest_id=guest.pk)
    return private_response(render(request, 'planner/guest_invitation.html', {
        'guest': guest, 'events': invited_events(guest),
        'invitation_url': invitation_url(guest) if guest.rsvp_token else '',
    }))


@never_cache
@login_required
@require_GET
def guest_invitation_qr(request, guest_id):
    member = getattr(request.user, 'member_profile', None)
    if member is None:
        return redirect('member_portal')
    guest = get_object_or_404(WeddingGuest, pk=guest_id, budget__member=member, rsvp_token__isnull=False)
    # Local generation avoids sending private invitation links to a QR service.
    qr = QrCodeWidget(invitation_url(guest), barLevel='M', barBorder=4)
    x1, y1, x2, y2 = qr.getBounds()
    drawing = Drawing(300, 300, transform=[300 / (x2 - x1), 0, 0, 300 / (y2 - y1), 0, 0])
    drawing.add(qr)
    response = HttpResponse(renderSVG.drawToString(drawing), content_type='image/svg+xml')
    response['Content-Disposition'] = 'attachment; filename="guest-rsvp-qr.svg"' if request.GET.get('download') == '1' else 'inline'
    return private_response(response)


@never_cache
@require_http_methods(['GET', 'POST'])
def guest_rsvp(request, token):
    # Lock on POST so replacement/revocation and concurrent replies are serialised.
    with transaction.atomic():
        guests = WeddingGuest.objects.select_related('budget__member')
        if request.method == 'POST':
            guests = guests.select_for_update(of=('self',))
        guest = guests.filter(
            rsvp_token=token, budget__member__status=Member.Status.ACTIVE,
            budget__member__user__is_active=True,
        ).first()
        if guest is None or not invited_events(guest).exists():
            return private_response(render(request, 'planner/guest_rsvp.html', {'available': False}, status=404))
        error = ''
        if request.method == 'POST':
            response = request.POST.get('response')
            if response not in {WeddingGuest.RSVPStatus.ATTENDING, WeddingGuest.RSVPStatus.DECLINED}:
                error = 'Please choose Accept all or Decline all.'
            else:
                guest.rsvp_status = response
                guest.rsvp_responded_at = timezone.now()
                guest.save(update_fields=['rsvp_status', 'rsvp_responded_at'])
                return redirect(reverse('guest_rsvp', args=[token]) + '?saved=1')
        # Do not expose event notes, other guests or contact details on public pages.
        events = [{'name': event.name, 'date': event.event_date,
                   'venue': event.venue.name if event.venue and event.venue.budget_id == guest.budget_id else ''}
                  for event in invited_events(guest)]
        return private_response(render(request, 'planner/guest_rsvp.html', {
            'available': True, 'guest': guest, 'couple_name': guest.budget.member.couple_name,
            'events': events, 'error': error,
            'saved': request.GET.get('saved') == '1' and guest.rsvp_responded_at is not None,
        }, status=400 if error else 200))
