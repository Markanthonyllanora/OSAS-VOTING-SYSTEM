from django import forms
from django.utils import timezone

from app.manage_elections.models import Election

from .models import Candidate, Voter


class CandidateForm(forms.ModelForm):
    class Meta:
        model = Candidate
        fields = [
            "first_name", "last_name", "middle_initial",
            "position", "party_name", "slogan",
            "election_event", "status",
            "biography", "photo",
        ]
        labels = {"middle_initial": "M.I."}
        widgets = {"biography": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["position"].choices = [
            ("", "Select Position")
        ] + list(Candidate.POSITION_CHOICES)

        # New candidates can only join elections that have not ended.
        elections = Election.objects.order_by("-start_date")
        if not self.instance.pk:
            elections = elections.filter(end_date__gte=timezone.now())

        field = self.fields["election_event"]
        field.queryset = elections
        field.required = True
        field.empty_label = "Select Election"
        field.label_from_instance = lambda e: (
            f"{e.title} - {e.get_election_type_display()} "
            f"({timezone.localtime(e.start_date):%b %d, %Y})"
        )

    def save(self, commit=True):
        # Type and department always follow the chosen election.
        event = self.cleaned_data["election_event"]
        self.instance.election = event.election_type
        self.instance.department = (
            event.department if event.election_type == "DEPARTMENT" else ""
        )
        return super().save(commit)


class VoterForm(forms.ModelForm):
    class Meta:
        model = Voter
        fields = [
            "voter_id", "first_name", "last_name", "middle_initial",
            "department", "email", "status",
        ]
        labels = {"middle_initial": "M.I."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].choices = [("", "Select Department")] + list(Candidate.DEPARTMENT_CHOICES)
        self.fields["voter_id"].widget.attrs["placeholder"] = "e.g. 2026-0001"

    def clean_voter_id(self):
        # Compare IDs without surrounding spaces / case differences
        voter_id = self.cleaned_data["voter_id"].strip().upper()
        duplicates = Voter.objects.filter(voter_id__iexact=voter_id)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("A voter with this ID already exists.")
        return voter_id

    def clean_email(self):
        # Emails are case-insensitive, so store them lowercase
        email = self.cleaned_data["email"].strip().lower()
        duplicates = Voter.objects.filter(email__iexact=email)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("A voter with this email already exists.")
        return email