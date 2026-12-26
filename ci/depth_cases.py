"""Fresh fictional holdout, one profile for each catalog entry. Run once per comparison in an empty folder."""
import json
import sys
from pathlib import Path

NOTES = """Checked keyboard navigation on the returns page
Added filters for archived invoices
Tested the address form with empty fields
Updated payment forms for overseas orders
Wrote SQL queries for dispatch totals
Validated parcel identifiers before import
Logged failed requests for ticket lookup
Fixed pagination in the depot directory
Built a form for parts requests
Helped test changes to refund processing
Checked failed builds before releases
Reviewed access policies for storage buckets
Tracked virtual machine alerts
Checked service logs for failed uploads
Compared invoice counts before and after import
Validated customer feeds for missing dates
Wrote SQL queries for monthly shipments
Compared pickup delays by district
Checked forecasts against weekly sales
Prepared text samples for classification
Reviewed generated answers against reference notes
Wrote tests for expired links
Recorded defects in claim forms
Added validation rules for missing contacts
Updated offline delivery screens
Tested notification settings on tablets
Fixed date formatting on receipt screens
Built a search page for equipment loans
Reviewed fixes for duplicate records
Helped investigate delayed requests
Checked backup logs for missing entries""".splitlines()


def build(folder):
    folder.mkdir(parents=True)
    roles = json.loads(Path('resume_bot/roles.json').read_text(encoding='utf8'))['roles']
    assert len(roles) == len(NOTES)
    for i, (role, note) in enumerate(zip(roles, NOTES)):
        years = [0, 1, 4, 8, 3][i % 5]
        skills = ', '.join(dict.fromkeys(s for group in list(role['groups'].values())[:2] for s in group[:2]))
        more = ['','Quarterly review notes','', 'Release checklist', ''][i % 5]
        line = note + ('\n' + more if more else '')
        entry = dict(role=role['name'], years_of_experience=years, full_name='Fictional River ' + chr(65+i//26)+chr(65+i%26),
                     phone=f'+91 90000 72{i:03}', email=f'river{i}@example.com', location='Pune, India',
                     current_company='', linkedin='', github='', portfolio='', skills=skills,
                     education=[dict(degree='BCA', specialization='Computer Applications', university='Example River College',
                                     graduation_year=str(2026-years-(2 if years else 0)), cgpa='')],
                     work_experience=[], projects=[], coding_platforms=[], certifications='', achievements='')
        if years:
            entry['work_experience'].append(dict(position=role['name'], company='Fictional River Services',
                                                 start=f'January {2026-years}', end='Present', location='', responsibilities=line))
        else:
            entry['projects'].append(dict(name='Campus Dispatch', stack=skills, description=line))
        (folder / (role['id'] + '.json')).write_text(json.dumps(entry, indent=2), encoding='utf8')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
