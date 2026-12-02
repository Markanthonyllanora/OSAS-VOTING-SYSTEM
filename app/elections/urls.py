from django.urls import path

from . import results, views

app_name = "elections"

urlpatterns = [
    path("results/", results.results, name="results"),
    path("candidates/", views.manage_candidates, name="manage_candidates"),
    path("candidates/<int:pk>/edit/", views.candidate_edit, name="candidate_edit"),
    path("candidates/<int:pk>/delete/", views.candidate_delete, name="candidate_delete"),
    path("voters/", views.manage_voters, name="manage_voters"),
    path("voters/import/", views.voter_import, name="voter_import"),
    path("voters/import/template/", views.voter_import_template, name="voter_import_template"),
    path("voters/<int:pk>/edit/", views.voter_edit, name="voter_edit"),
    path("voters/<int:pk>/delete/", views.voter_delete, name="voter_delete"),
    path("STUDENT/candidates/", views.student_candidates, name="student_candidates"),
    path('STUDENT/vote/<int:election_id>/', views.cast_ballot, name='cast_ballot'),
    path("results/live/<int:election_id>/",results.live_results, name="live_results"
),
]