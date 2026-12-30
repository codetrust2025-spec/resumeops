"""Reviews drafted before 30 December 2026, when work was suggested from a job's title and a project's stack.

Such lines are no longer drafted (resume_bot.ai_sections.evidence), but a review saved before then still waits with them, and
whatever an AI line says, it is unticked, its added facts are named, and only a ticked line prints. The tests of those rules keep
every assertion; ``earlier_review`` only drafts their review the way that version did."""
import sys
from contextlib import ExitStack
from functools import wraps
from unittest.mock import patch


def earlier_review(test):
    def work(facts, target, label, years, missing, for_role, model, progress):
        from resume_bot import generate
        return generate.draft_role_content(facts, target, label, years, missing, False, model, progress, grounded=False)[0]

    def points(facts, projects, label, years, model, progress):
        from resume_bot import generate
        return {str(index): generate.draft_project_details(facts, project, label, years, model, progress) for index, project in projects}

    @wraps(test)
    def run(*args, **kwargs):
        # The tests load the class as automation_jobs or as dashboard.automation_jobs.
        loaded = [sys.modules[name].AutomationJobs for name in ('automation_jobs', 'dashboard.automation_jobs') if name in sys.modules]
        with ExitStack() as patches:
            for jobs in loaded:
                for name, earlier in (('_work_from_notes', work), ('_points_from_notes', points),
                                      ('_supported_drafts', lambda lines, notes: list(lines))):
                    patches.enter_context(patch.object(jobs, name, staticmethod(earlier)))
            return test(*args, **kwargs)
    return run
