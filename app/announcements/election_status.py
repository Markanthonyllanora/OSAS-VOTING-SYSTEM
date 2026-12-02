from django.utils import timezone

from app.elections.models import Voter
from app.manage_elections.models import Election


def get_election_status(user):
    """Data for the Election Status card on the announcement pages."""

    now = timezone.now()

    # Students only see elections they can take part in
    voter = None
    if not user.is_staff:
        voter = Voter.objects.filter(voter_id=user.username, status="active").first()

    elections = []
    for election in Election.objects.all():
        if (
            voter
            and election.election_type == "DEPARTMENT"
            and election.department != voter.department
        ):
            continue
        elections.append(election)

    ongoing = sorted(
        [e for e in elections if e.start_date <= now <= e.end_date],
        key=lambda e: e.end_date,
    )
    upcoming = sorted(
        [e for e in elections if e.start_date > now],
        key=lambda e: e.start_date,
    )
    past = sorted(
        [e for e in elections if e.end_date < now],
        key=lambda e: e.end_date,
        reverse=True,
    )

    # 1) An election is running: Voting Open
    if ongoing:
        election = ongoing[0]
        total = (election.end_date - election.start_date).total_seconds()
        elapsed = (now - election.start_date).total_seconds()
        percent = int(max(0, min(100, elapsed / total * 100))) if total > 0 else 100

        return {
            "state": "open",
            "label": "Voting Open",
            "election": election,
            "percent": percent,
            "message": "You can now cast your vote.\nMake your voice count!",
        }

    # 2) Nothing running, but one is coming
    if upcoming:
        return {
            "state": "closed",
            "label": "Voting Closed",
            "election": upcoming[0],
            "percent": 0,
            "message": "Voting has not started yet.\nPlease check back on the start date.",
        }

    # 3) Everything has ended
    if past:
        return {
            "state": "closed",
            "label": "Voting Closed",
            "election": past[0],
            "percent": 100,
            "message": "Voting has ended.\nThank you for participating.",
        }

    # 4) No elections at all
    return {
        "state": "closed",
        "label": "Voting Closed",
        "election": None,
        "percent": 100,
        "message": "There are no elections at the moment.",
    }