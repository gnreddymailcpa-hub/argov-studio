"""Create a fictional XLSX fixture outside the source tree for hosted tests."""
from pathlib import Path
from tempfile import mkdtemp

from openpyxl import Workbook


def fixture():
    book = Workbook()
    subjects = book.active
    subjects.title = "ADSL"
    subjects.append(["USUBJID", "ARM", "AGE"])
    events = book.create_sheet("ADAE")
    events.append(["USUBJID", "AEDECOD"])
    for i in range(20):
        uid = f"TEST-{i:02}"
        subjects.append([uid, "Pilot" if i < 10 else "Reference", 21 + i])
        if i < 6 or 10 <= i < 15:
            events.append([uid, "Example A"])
        if i in (0, 10):
            events.append([uid, "Example B"])
    notes = book.create_sheet("Exclude")
    notes.append(["note"])
    notes.append(["Deselect this sheet for acceptance"])
    return book


def checkout(directory):
    marker = directory / ".git"
    return marker.is_file() or (marker / "HEAD").is_file()


if __name__ == "__main__":
    target = Path(mkdtemp(prefix="argov-fixture-")).resolve() / "Argov-41-synthetic.xlsx"
    project = Path(__file__).resolve().parents[2]
    if project.name == "emergent" and checkout(project.parent):
        project = project.parent
    if project == Path(project.anchor) or project in target.parents or any(checkout(d) for d in target.parents):
        raise SystemExit("Choose a temporary directory outside the repository.")
    fixture().save(target)
    print(target)
