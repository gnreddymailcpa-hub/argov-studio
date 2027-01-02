"""Independent aggregate oracle, synthetic fixtures only. No source rows are logged."""
from collections import Counter
import sys
from openpyxl import load_workbook


def rows(book, sheet):
    data = book[sheet].values
    header = next(data)
    return [dict(zip(header, row)) for row in data]


def verify(path, invalid, missing):
    book = load_workbook(path, read_only=True, data_only=True)
    roster = {r['USUBJID']:r['TRT01A'] for r in rows(book,'ADSL') if r['SAFFL']=='Y'}
    events = [r for r in rows(book,'ADAE') if r['USUBJID'] in roster and r['TRTEMFL']=='Y']
    people = Counter(r['USUBJID'] for r in events)
    groups = Counter(roster[key] for key in people)
    assert (len(roster),len(people),len(events),sum(v-1 for v in people.values())) == (57,42,90,48)
    assert sorted(Counter(roster.values()).values()) == [19,19,19]
    assert sorted(groups.values()) == [13,14,15]
    assert sum(v>1 for v in people.values()) == 26
    for key,flag in [('AESER','Y'),('AESEV','SEVERE')]:
        assert len({r['USUBJID'] for r in events if str(r[key]).upper()==flag}) == 21
    values = Counter(r['CNSR'] for r in rows(book,'ADTTE'))
    assert (values['COMPLETED'],values[None]) == (invalid,missing)
    print('PASS 42/57, 90 qualifying, 48 additional reports, 26 repeaters, 21 serious, 21 severe',dict(groups),'CNSR',invalid,missing)
    book.close()


if __name__ == '__main__':
    verify(sys.argv[1],8,0)
    verify(sys.argv[2],5,3)
    other = load_workbook(sys.argv[3], read_only=True, data_only=True)
    reports = [r['Patient ID'] for r in rows(other,'Reactions') if r['AEDECOD'].lower()=='headache']
    assert (len(set(reports)),len(rows(other,'Patients')),len(reports)) == (3,12,4)
    print('PASS NewStudy headache 3/12, 4 reports')
    other.close()
