from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.utils.text import slugify

from app.manage_elections.models import Election

from .forms import CandidateForm, VoterForm
from .importers import TEMPLATE_HEADER, TEMPLATE_ROWS, import_voters
from .models import Candidate, Vote, Voter


@staff_member_required
def manage_candidates(request):
    # The Add Candidate popup posts back to this same page.
    form = CandidateForm(request.POST or None, request.FILES or None)
    open_modal = False

    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Candidate added.")
            return redirect("elections:manage_candidates")
        open_modal = True  # reopen the popup so the errors are visible

    Candidate.deactivate_ended()
    candidates = Candidate.objects.all()
    q = request.GET.get("q", "").strip()
    position = request.GET.get("position", "")
    if q:
        candidates = candidates.filter(
            Q(first_name__icontains=q) | Q(last_name__icontains=q)
        )
    if position:
        candidates = candidates.filter(position=position)

    return render(request, "OSAS/manage_candidates.html", {
        "active_page": "candidates",
        "page_title": "Manage Candidates",
        "candidates": candidates,
        "q": q,
        "selected_position": position,
        "positions": Candidate.POSITION_CHOICES,
        "form": form,
        "open_modal": open_modal,
    })


@staff_member_required
def candidate_edit(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk)
    form = CandidateForm(request.POST or None, request.FILES or None, instance=candidate)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Candidate updated.")
        return redirect("elections:manage_candidates")

    return render(request, "OSAS/candidate_form.html", {
        "active_page": "candidates",
        "page_title": "Manage Candidates",
        "form_title": "Edit Candidate",
        "form": form,
    })


@staff_member_required
@require_POST
def candidate_delete(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk)
    candidate.delete()
    messages.success(request, "Candidate deleted.")
    return redirect("elections:manage_candidates")


@staff_member_required
def manage_voters(request):
    # The Add Voter popup posts back to this same page.
    form = VoterForm(request.POST or None)
    open_modal = False

    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Voter added.")
            return redirect("elections:manage_voters")
        open_modal = True  # reopen the popup so the errors are visible

    voters = Voter.objects.all()
    q = request.GET.get("q", "").strip()
    department = request.GET.get("department", "")
    status = request.GET.get("status", "")
    if q:
        voters = voters.filter(
            Q(voter_id__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(email__icontains=q)
        )
    if department:
        voters = voters.filter(department=department)
    if status:
        voters = voters.filter(status=status)

    return render(request, "OSAS/manage_voters.html", {
        "active_page": "voters",
        "page_title": "Manage Voters",
        "voters": voters,
        "q": q,
        "selected_department": department,
        "selected_status": status,
        "departments": Candidate.DEPARTMENT_CHOICES,
        "statuses": Voter.STATUS_CHOICES,
        "form": form,
        "open_modal": open_modal,
    })


@staff_member_required
def voter_edit(request, pk):
    voter = get_object_or_404(Voter, pk=pk)
    form = VoterForm(request.POST or None, instance=voter)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Voter updated.")
        return redirect("elections:manage_voters")

    return render(request, "OSAS/voter_form.html", {
        "active_page": "voters",
        "page_title": "Manage Voters",
        "voter": voter,
        "form": form,
    })


@staff_member_required
@require_POST
def voter_delete(request, pk):
    voter = get_object_or_404(Voter, pk=pk)
    voter.delete()
    messages.success(request, "Voter deleted.")
    return redirect("elections:manage_voters")


@staff_member_required
@require_POST
def voter_import(request):
    upload = request.FILES.get("file")
    if not upload:
        messages.error(request, "Please choose a CSV or Excel file first.")
        return redirect("elections:manage_voters")

    result = import_voters(upload)
    if result.fatal:
        messages.error(request, result.fatal)
        return redirect("elections:manage_voters")

    if result.created:
        messages.success(request, f"Imported {result.created} voter(s).")
    if result.skipped:
        messages.warning(request, f"Skipped {len(result.skipped)} row(s) with problems:")
        for row_number, reason in result.skipped[:10]:
            messages.error(request, f"Row {row_number}: {reason}")
        if len(result.skipped) > 10:
            messages.error(request, f"...and {len(result.skipped) - 10} more.")
    if not result.created and not result.skipped:
        messages.warning(request, "No voters were imported.")
    return redirect("elections:manage_voters")


@staff_member_required
def voter_import_template(request):
    """A ready-to-fill CSV that Excel opens correctly."""
    import csv

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="voters_template.csv"'
    response.write("\ufeff")  # BOM so Excel reads it as UTF-8
    writer = csv.writer(response)
    writer.writerow(TEMPLATE_HEADER)
    writer.writerows(TEMPLATE_ROWS)
    return response


# True = the student must pick a candidate for every position before submitting
REQUIRE_ALL_POSITIONS = False


def get_eligible_candidates(election, voter):
    """Active candidates this voter may vote for, or None if not eligible."""
    # Department election: only shown to its own department
    if (election.election_type == "DEPARTMENT"
            and election.department != voter.department):
        return None

    # Only the candidates of this specific election
    return Candidate.objects.filter(
        election_event=election,
        status="active"
    )


@login_required(login_url="/accounts/login/")
def student_candidates(request):

    # Find the logged-in student
    try:
        voter = Voter.objects.get(
            voter_id=request.user.username,
            status="active"
        )
    except Voter.DoesNotExist:
        messages.error(request, "Your voter account was not found.")
        return redirect("/")

    now = timezone.now()

    # Get ongoing elections
    elections = Election.objects.filter(
        start_date__lte=now,
        end_date__gte=now
    )

    election_sections = []

    for election in elections:

        candidates = get_eligible_candidates(election, voter)

        # Department election: only shown to its own department
        if candidates is None:
            continue

        # Votes this student already cast in this election
        votes = {
            vote.position: vote.candidate
            for vote in Vote.objects.filter(
                voter=voter, election=election
            ).select_related("candidate")
        }

        positions = []

        # Group candidates by position
        for position_value, position_label in Candidate.POSITION_CHOICES:

            position_candidates = candidates.filter(position=position_value)

            if position_candidates.exists():
                positions.append({
                    "name": position_label,
                    "slug": slugify(position_value),
                    "candidates": position_candidates,
                    "voted_candidate": votes.get(position_value),
                })

        election_sections.append({
            "election": election,
            "positions": positions,
            "has_voted": bool(votes),
        })

    return render(request, "STUDENT/candidates.html", {
        "active_page": "candidates",
        "election_sections": election_sections,
        "voter": voter,
        "page_title": "Candidates"
    })


def ballot_error(message, status=400):
    return JsonResponse({"success": False, "message": message}, status=status)


@login_required(login_url="/accounts/login/")
@require_POST
def cast_ballot(request, election_id):

    voter = Voter.objects.filter(
        voter_id=request.user.username,
        status="active"
    ).first()

    if not voter:
        return ballot_error("Your voter account was not found or is inactive.", 403)

    now = timezone.now()

    # Voting is only allowed while the election is ongoing
    election = Election.objects.filter(
        id=election_id,
        start_date__lte=now,
        end_date__gte=now
    ).first()

    if not election:
        return ballot_error("This election is not open for voting.")

    candidates = get_eligible_candidates(election, voter)

    if candidates is None:
        return ballot_error("You are not eligible to vote in this election.", 403)

    if Vote.objects.filter(voter=voter, election=election).exists():
        return ballot_error("You have already voted in this election.")

    picks = []

    for position_value, position_label in Candidate.POSITION_CHOICES:

        position_candidates = candidates.filter(position=position_value)

        if not position_candidates.exists():
            continue

        chosen = request.POST.get("pos-" + slugify(position_value), "")

        if not chosen:
            if REQUIRE_ALL_POSITIONS:
                return ballot_error(f"Please select a candidate for {position_label}.")
            continue

        # The chosen candidate must really belong to this position
        candidate = position_candidates.filter(id=chosen).first() if chosen.isdigit() else None

        if not candidate:
            return ballot_error(f"Invalid selection for {position_label}.")

        picks.append(Vote(
            voter=voter,
            election=election,
            candidate=candidate,
            position=position_value,
        ))

    if not picks:
        return ballot_error("Please select at least one candidate before submitting.")

    # All votes are saved together, or none are
    try:
        with transaction.atomic():
            Vote.objects.bulk_create(picks)
    except IntegrityError:
        return ballot_error("You have already voted in this election.")

    return JsonResponse({
        "success": True,
        "message": "Your ballot has been submitted. Thank you for voting!"
    })