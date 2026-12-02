from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import render
from django.utils import timezone
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.template.loader import render_to_string

from app.manage_elections.models import Election

from .models import Candidate, Vote, Voter


def _percent(part, whole):
    return f"{part / whole * 100:.1f}" if whole else "0.0"


def _position_results(election):
    """Vote counts per position for one election."""
    counts = dict(
        Vote.objects.filter(
            election=election,
            candidate__election_event=election
        )
    .values_list("candidate_id")
    .annotate(total=Count("id"))
    )
    # Candidates of this election only, plus anyone who received votes here
    candidates = list(
        Candidate.objects.filter(election_event=election)
    )

    positions = []
    for value, label in Candidate.POSITION_CHOICES:
        rows = [
            {"candidate": c, "votes": counts.get(c.pk, 0)}
            for c in candidates if c.position == value
        ]
        if not rows:
            continue
        rows.sort(key=lambda r: -r["votes"])
        total = sum(r["votes"] for r in rows)
        for r in rows:
            r["percent"] = _percent(r["votes"], total)
        top = rows[0]["votes"]
        positions.append({
            "value": value,
            "name": label,
            "rows": rows,
            "leaders": [r for r in rows if top and r["votes"] == top],
        })
    return positions


@login_required
def results(request):
    now = timezone.now()
    is_admin = request.user.is_staff
    Candidate.deactivate_ended()
    elections = Election.objects.all().order_by("-end_date")

    # Students only see finished elections that they belong to.
    if not is_admin:
        voter = Voter.objects.filter(
            voter_id__iexact=request.user.username,
            status="active"
        ).first()

        if voter:
            elections = elections.filter(
                ~Q(election_type="DEPARTMENT") |
                Q(department=voter.department)
            )
        else:
            elections = elections.none()

    elections = list(elections)
    wanted = request.GET.get("election")
    default = next(
        (e for e in elections if e.start_date <= now),
        elections[0] if elections else None,
    )
    election = next((e for e in elections if str(e.pk) == wanted), default)

    context = {
        "active_page": "results",
        "page_title": "Election Result",
        "elections": elections,
        "election": election,
    }

    if election:
        eligible = Q(status="active")
        if election.election_type == "DEPARTMENT":
            eligible &= Q(department=election.department)
        total_voters = (
            Voter.objects.filter(eligible | Q(votes__election=election))
            .distinct().count()
        )
        votes_cast = (
            Vote.objects.filter(election=election)
            .values("voter").distinct().count()
        )
        positions = _position_results(election)
        wanted_position = request.GET.get("position")
        context.update({
            "is_final": election.end_date < now,
            "total_voters": total_voters,
            "votes_cast": votes_cast,
            "turnout": _percent(votes_cast, total_voters),
            "positions": positions,
            "selected": next(
                (p for p in positions if p["value"] == wanted_position),
                positions[0] if positions else None,
            ),
        })

    return render(request, "OSAS/results.html", context)



@staff_member_required
def live_results(request, election_id):

    election = Election.objects.filter(pk=election_id).first()

    if not election:
        return JsonResponse(
            {"success": False, "message": "Election not found."},
            status=404
        )

    now = timezone.now()

    positions = _position_results(election)

    eligible = Q(status="active")

    if election.election_type == "DEPARTMENT":
        eligible &= Q(department=election.department)

    total_voters = Voter.objects.filter(
        eligible | Q(votes__election=election)
    ).distinct().count()

    votes_cast = Vote.objects.filter(
        election=election
    ).values("voter").distinct().count()

    wanted_position = request.GET.get("position")

    selected = next(
        (
            p for p in positions
            if p["value"] == wanted_position
        ),
        positions[0] if positions else None
    )

    context = {
        "election": election,
        "is_final": election.end_date < now,
        "total_voters": total_voters,
        "votes_cast": votes_cast,
        "turnout": _percent(votes_cast, total_voters),
        "positions": positions,
        "selected": selected,
    }

    html = render_to_string(
        "OSAS/partials/results_live_content.html",
        context,
        request=request
    )

    return JsonResponse({
        "success": True,
        "html": html
    })
