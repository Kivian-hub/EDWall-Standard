"""Drive the native requirements matrix with an isolated synthetic project."""
from hashlib import sha256
from pathlib import Path
import sys

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.i18n import select_language, tr


def exercise(app, folder, lang, ui, theme):
    from src.adapters.projects import ProjectStore
    from src.demo import sample_plant
    from src.ui.standard import Editor
    name = f"{lang}-{ui}-{theme}"
    app.workspace_theme.configure(density=ui, mode=theme)
    store = ProjectStore(folder / name)
    project = sample_plant(store)
    with store.edit_classes(project) as classes:
        ids = [classes.create("tag", f"C{index}", f"Test class {index}").id for index in range(20)]
    with store.edit_standard(store.open(project.id)) as model:
        attr = next(key for key, field in model.attributes.items() if field.code == "FLOW")
        stage_id = next(key for key, value in model.stages.items() if value == "FEED")
        for index, uid in enumerate(ids):
            state = ("required", "optional", "notApplicable", "undetermined")[index % 4]
            model.decide(f"{uid}/{attr}/{stage_id}", state, "Synthetic decision")
    project = store.open(project.id)
    editor = Editor(store, project)
    editor.setAttribute(Qt.WA_DontShowOnScreen)
    matrix = editor.matrix
    editor.tabs.setCurrentWidget(matrix)
    editor.resize(900, 680)
    editor.show()
    app.processEvents()
    stage = matrix.stage.findText("FEED")
    assert stage >= 0
    matrix.stage.setCurrentIndex(stage)
    row = next(n for n, text in enumerate(matrix.rows.values()) if "· PUMP ·" in text)
    column = next(n for n, text in enumerate(matrix.columns.values()) if text.startswith("FLOW ·"))
    matrix.table.setCurrentCell(row, column)
    database = store.path(project.id)
    key = matrix.table.currentItem().data(Qt.UserRole)
    initial = sha256(database.read_bytes()).hexdigest()
    assert matrix.evidence.currentData() == "" and not matrix.criticality.isEnabled()
    matrix.evidence.setCurrentIndex(matrix.evidence.findData("certificate"))
    assert matrix.evidence.currentText() == tr("Certificate")
    assert matrix.criticality.isEnabled()
    matrix.criticality.setCurrentIndex(matrix.criticality.findData("advisory"))
    matrix.save.click()
    assert editor.notice.text() == tr("Required values need blocking evidence.")
    assert sha256(database.read_bytes()).hexdigest() == initial
    matrix.criticality.setCurrentIndex(matrix.criticality.findData("blocking"))
    matrix.save.click()
    assert editor.notice.text() == tr("Saved in project")
    project = store.open(project.id)
    assert store.read_standard(project.id).requirements[key]["evidencePolicy"] == {
        "evidence": "certificate", "criticality": "blocking"}
    matrix.table.setCurrentCell((row + 1) % len(matrix.rows), column)
    assert matrix.evidence.currentData() == ""
    matrix.table.setCurrentCell(row, column)
    assert matrix.evidence.currentText() == tr("Certificate")
    assert matrix.criticality.currentText() == tr("Blocking")
    matrix.reason.setText("Pending rationale")
    assert matrix.applicability.isEnabled()
    assert matrix.applicability.text() == tr("Preview applicability")
    assert editor.grab().save(str(folder / (name + "-matrix.png")))
    original = sha256(database.read_bytes()).hexdigest()
    errors = []

    def drive():
        panel = app.activeModalWidget()
        try:
            assert panel.input.toPlainText() == "" and panel.baseline is None
            panel.resize(760, 550)
            app.processEvents()
            assert panel.focusWidget() is panel.input
            panel.check.click()
            assert panel.status.text() == tr("No sample objects") and panel.results.rowCount() == 0
            panel.input.setPlainText("\n".join(f"P-{i}\tC{i}" for i in range(20)))
            panel.check.click()
            assert panel.status.text() == tr("Applicable") + " · 10 / 20"
            assert [panel.results.item(i, 2).text() for i in range(20)] == [
                tr("Missing value"), tr("Optional value absent"), tr("Excluded"), tr("Applicability unknown")
            ] * 5
            assert [panel.results.item(i, 0).text() for i in range(20) if panel.results.item(i, 4).text() != "—"] == [
                "P-0", "P-1", "P-4", "P-5", "P-8", "P-9", "P-12", "P-13", "P-16", "P-17"
            ]
            panel.input.setPlainText("P-001\tPUMP\t120\tм³/ч\nP-002\tPUMP\nP-003\tUNKNOWN")
            QTest.keyClick(panel.input, Qt.Key_Tab)
            assert panel.focusWidget() is panel.check
            QTest.keyClick(panel.check, Qt.Key_Space)
            table = panel.results
            assert panel.status.text() == tr("Applicable") + " · 2 / 3", panel.status.text()
            assert "Datasheet" in panel.description.text() and "м³/ч" in panel.description.text()
            assert [table.item(i, 2).text() for i in range(3)] == [
                tr("Value checked"), tr("Missing value"), tr("Evaluation error")]
            assert table.item(0, 3).text() == "1 / 1…1" and table.item(0, 4).text() == tr("Blocking")
            assert table.item(0, 5).text() == tr("Certificate")
            assert table.item(2, 5).text() == "—"
            assert table.item(0, 6).text() == "PUMP"
            assert table.item(0, 7).text() == "Rotating standard baseline"
            app.processEvents()
            assert table.viewport().rect().contains(table.visualItemRect(table.item(0, 5)))
            assert panel.grab().save(str(folder / (name + "-evidence.png")))
            panel.keep.click()
            assert panel.focusWidget() is panel.input and not table.rowCount()
            panel.input.setPlainText("P-001\tPUMP\nP-004\tPUMP\tNaN\tм³/ч")
            panel.check.click()
            assert table.rowCount() == 4
            assert [table.item(i, 3).text() for i in range(4)] == [
                tr("Value checked"), tr("New object"), tr("Missing value"), tr("Evaluation error")]
            assert table.item(1, 2).text() == tr("Invalid sample value")
            assert table.item(2, 2).text() == tr("Absent from sample")
            app.processEvents()
            assert panel.grab().save(str(folder / (name + "-comparison.png")))
            panel.input.setPlainText("P-001\tMOTOR")
            assert table.rowCount() == 0 and not panel.keep.isEnabled()
            panel.check.click()
            assert table.item(0, 3).text() == tr("New object") and table.item(1, 2).text() == tr("Absent from sample")
            panel.clear.click()
            assert panel.baseline is None and table.rowCount() == 0
            panel.input.setPlainText("P-001\tPUMP\n" * 201)
            panel.check.click()
            assert panel.status.text() == tr("Use at most 200 rows and 32768 characters.")
            assert panel.results.rowCount() == 0 and not panel.keep.isEnabled()
            panel.input.setPlainText("P-002\tPUMP\t120\tм³/ч")
            panel.check.click()
            panel.keep.click()
            assert sha256(database.read_bytes()).hexdigest() == original
            updated = store.save(project, "Changed externally", project.code, project.description)
            changed = sha256(database.read_bytes()).hexdigest()
            panel.check.click()
            assert panel.status.text() == tr("Project changed. Refresh before comparing.")
            assert panel.baseline is None and not table.rowCount()
            assert store.open(project.id) == updated and sha256(database.read_bytes()).hexdigest() == changed
        except Exception as exc:
            errors.append(exc)
        finally:
            QTest.keyClick(panel, Qt.Key_Escape)

    QTimer.singleShot(0, drive)
    matrix.applicability.click()
    if errors:
        raise errors[0]
    assert matrix.table.currentRow() == row and matrix.table.currentColumn() == column
    assert matrix.reason.text() == "Pending rationale"
    editor.close()
    print("PASS", name, "read-only, comparison, reset, limit, stale project, selection")


def main():
    lang, folder = sys.argv[1], Path(sys.argv[2])
    assert lang in ("en", "ru")
    select_language(lang)
    from src.ui.appearance import configure_app
    app = QApplication([])
    for name in ("segoeui.ttf", "segoeuib.ttf", "georgia.ttf", "consola.ttf"):
        font = Path("C:/Windows/Fonts") / name
        if font.is_file():
            QFontDatabase.addApplicationFont(str(font))
    app.setFont(QFont("Segoe UI", 10))
    configure_app(app)
    for ui in ("regular", "compact"):
        for theme in ("light", "dark"):
            exercise(app, folder, lang, ui, theme)


if __name__ == "__main__":
    main()
