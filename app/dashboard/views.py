
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.shortcuts import get_object_or_404
from app.accounts.forms import EditUserForm
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from app.announcements.models import Announcement
from app.elections.models import Candidate, Voter
from app.manage_elections.models import Election


User = get_user_model()


def _election_kind(title):
    t = title.lower()

    if "ssc" in t or "supreme" in t:
        return "ssc"
    if "campus" in t:
        return "campus"
    if "department" in t or "dept" in t:
        return "department"

    return "generic"


def _decorate(election, now):
    election.status = election.get_status()
    election.kind = _election_kind(election.title)

    total = (election.end_date - election.start_date).total_seconds()
    elapsed = (now - election.start_date).total_seconds()

    election.progress = (
        int(max(0, min(100, (elapsed / total) * 100)))
        if total > 0 else 0
    )

    return election


def _current_election(now):
    ongoing = Election.objects.filter(
        start_date__lte=now,
        end_date__gte=now
    ).order_by("end_date").first()

    if ongoing:
        return ongoing

    upcoming = Election.objects.filter(
        start_date__gt=now
    ).order_by("start_date").first()

    if upcoming:
        return upcoming

    return Election.objects.order_by("-end_date").first()


# =========================================
# ADMIN DASHBOARD
# =========================================


@staff_member_required(login_url="/accounts/login/")
def admin_dashboard(request):

    now = timezone.now()
    Candidate.deactivate_ended()

    elections = Election.objects.all()

    # ELECTION COUNTS
    ongoing_count = elections.filter(
        start_date__lte=now,
        end_date__gte=now
    ).count()

    upcoming_count = elections.filter(
        start_date__gt=now
    ).count()

    closed_count = elections.filter(
        end_date__lt=now
    ).count()

    # CURRENT ELECTION
    current = _current_election(now)

    if current:
        _decorate(current, now)

    # RECENT ELECTIONS
    recent_elections = [
        _decorate(e, now)
        for e in elections.order_by("-start_date")[:5]
    ]

    # CANDIDATES BY ELECTION
    cand_rows = Candidate.objects.values("election").annotate(
        total=Count("id")
    ).order_by("-total")

    election_labels = dict(Candidate.ELECTION_CHOICES)

    cand_max = max(
        [r["total"] for r in cand_rows],
        default=0
    )

    candidates_by_election = [
        {
            "label": election_labels.get(
                r["election"],
                r["election"]
            ),
            "total": r["total"],
            "pct": int(r["total"] / cand_max * 100) if cand_max else 0,
        }
        for r in cand_rows
    ]

    # VOTERS BY DEPARTMENT
    voter_rows = Voter.objects.values("department").annotate(
        total=Count("id")
    ).order_by("-total")

    voter_max = max(
        [r["total"] for r in voter_rows],
        default=0
    )

    voters_by_department = [
        {
            "label": r["department"],
            "total": r["total"],
            "pct": int(r["total"] / voter_max * 100) if voter_max else 0,
        }
        for r in voter_rows
    ]

    # USER MANAGEMENT
    registered_users = User.objects.all().order_by("-date_joined")

    # Use our custom VoteHub Edit User page
    for account in registered_users:
        account.edit_url = reverse(
            "dashboard:edit_user",
            args=[account.pk]
        )

        account.delete_url = reverse(
            "dashboard:delete_user",
            args=[account.pk]
        )

    

    student_users = User.objects.filter(
        is_staff=False,
        is_superuser=False
    )

    admin_users = User.objects.filter(
        Q(is_staff=True) | Q(is_superuser=True)
    )

    total_users = registered_users.count()
    total_students = student_users.count()
    total_admins = admin_users.count()

    active_accounts = registered_users.filter(
        is_active=True
    ).count()

    inactive_accounts = registered_users.filter(
        is_active=False
    ).count()

    # DASHBOARD STATISTICS
    stats = {
        "elections": elections.count(),
        "ongoing": ongoing_count,
        "upcoming": upcoming_count,
        "closed": closed_count,

        "candidates": Candidate.objects.count(),
        "active_candidates": Candidate.objects.filter(
            status="active"
        ).count(),

        "voters": Voter.objects.count(),
        "active_voters": Voter.objects.filter(
            status="active"
        ).count(),

        "student_accounts": total_students,

        "pending_admins": User.objects.filter(
            is_staff=True,
            is_active=False
        ).count(),
    }

    # RENDER ADMIN DASHBOARD
    return render(request, "OSAS/dashboard_admin.html", {

        "active_page": "dashboard",
        "page_title": "Dashboard",

        "stats": stats,
        "current": current,
        "recent_elections": recent_elections,
        "candidates_by_election": candidates_by_election,
        "voters_by_department": voters_by_department,

        "announcements": Announcement.objects.all()[:5],

        # USER MANAGEMENT DATA
        "registered_users": registered_users,

        "total_users": total_users,
        "total_students": total_students,
        "total_admins": total_admins,

        "active_accounts": active_accounts,
        "inactive_accounts": inactive_accounts,
    })



# =========================================
# STUDENT DASHBOARD
# =========================================

@login_required
def student_dashboard(request):

    if request.user.is_staff:
        return redirect("dashboard:admin_dashboard")

    now = timezone.now()

    current = _current_election(now)

    if current:
        _decorate(current, now)

    ongoing = list(
        Election.objects.filter(
            start_date__lte=now,
            end_date__gte=now
        ).order_by("end_date")
    )

    upcoming = list(
        Election.objects.filter(
            start_date__gt=now
        ).order_by("start_date")
    )

    upcoming_elections = [
        _decorate(e, now)
        for e in (ongoing + upcoming)[:3]
    ]

    announcements = Announcement.objects.filter(
        is_published=True
    )

    if not ongoing:
        announcements = announcements.exclude(
            visibility="election"
        )

    announcements = announcements.order_by(
        "-is_pinned",
        "-date_posted",
        "-id"
    )[:3]

    return render(request, "STUDENT/dashboard_student.html", {

        "active_page": "dashboard",
        "page_title": "Dashboard",

        "current": current,
        "upcoming_elections": upcoming_elections,
        "announcements": announcements,
    })



@staff_member_required(login_url="/accounts/login/")
def edit_user(request, user_id):
    account = get_object_or_404(User, pk=user_id)

    # Prevent editing your own admin account
    if account.pk == request.user.pk:
        messages.error(request, "You cannot edit your own account here.")
        return redirect("dashboard:admin_dashboard")

    if request.method == "POST":
        form = EditUserForm(request.POST, user=account)

        if form.is_valid():
            form.save()
            messages.success(request, "User updated successfully.")
            return redirect("dashboard:admin_dashboard")

    else:
        form = EditUserForm(user=account)

    return render(request, "OSAS/edit_user.html", {
        "form": form,
        "account": account,
    })


@staff_member_required(login_url="/accounts/login/")
def delete_user(request, user_id):
    account = get_object_or_404(User, pk=user_id)

    # Prevent deleting your own admin account
    if account.pk == request.user.pk:
        messages.error(request, "You cannot delete your own account.")
        return redirect("dashboard:admin_dashboard")

    if request.method == "POST":
        account.delete()
        messages.success(request, "User deleted successfully.")
        return redirect("dashboard:admin_dashboard")

    return render(request, "OSAS/delete_user.html", {
        "account": account,
    })

