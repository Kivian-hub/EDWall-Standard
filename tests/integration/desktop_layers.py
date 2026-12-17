"""Exercise layer precedence and per-layer revert in the Desktop editor."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch


def exercise(home, locale):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog
    from src.adapters.projects import ProjectStore
    from src.demo import station
    from src.i18n import select_language
    from src.ui.appearance import configure_app
    from src.ui.standard import Editor
    select_language(locale)
    app = QApplication([])
    configure_app(app)
    store = ProjectStore(home / "projects")
    project = station(store)
    editor = Editor(store, project)
    editor.setAttribute(Qt.WA_DontShowOnScreen)
    editor.show()
    app.processEvents()
    editor.author.setText("Synthetic author")
    attrs, chain = editor.attributes, editor.inheritance
    key = next(k for k, a in editor.model.attributes.items() if a.code == "FLOW")

    def state():
        model = store.read_standard(project.id)
        return sorted(model.layers[key]), model.attributes[key].ru, model.attributes[key].high

    def choose(widget, data):
        widget.setCurrentIndex(widget.findData(data))

    def edit(layer, name):
        attrs.items.setCurrentRow(attrs.keys.index(key))
        choose(attrs.level, layer)
        attrs.fields["ru"].setText(name)
        attrs.reason.setText("Synthetic layer check")
        with patch.object(Editor, "review_impact", return_value=QDialog.Accepted):
            attrs.apply()

    def revert(layer):
        choose(chain.attr, key)
        choose(chain.layer, layer)
        assert chain.reset.isEnabled()
        with patch.object(Editor, "review_impact", return_value=QDialog.Accepted):
            chain.remove()

    assert [attrs.level.itemData(i) for i in range(attrs.level.count())] == ["corporate", "customer", "project"]
    assert state() == (["base", "project"], "Расход", "100.00")
    edit("corporate", "Корпоративный расход")
    assert state() == (["base", "corporate", "project"], "Расход", "100.00")
    edit("customer", "Расход заказчика")
    assert state() == (["base", "corporate", "customer", "project"], "Расход", "100.00")
    choose(chain.attr, key)
    text = chain.chain.toPlainText()
    assert "Корпоративный расход" in text and "Расход заказчика" in text
    assert editor.grab().save(str(home / (locale + ".png")))
    revert("project")
    assert state() == (["base", "corporate", "customer"], "Расход заказчика", "100.00")
    revert("customer")
    assert state() == (["base", "corporate"], "Корпоративный расход", "100.00")
    revert("corporate")
    assert state() == (["base"], "Расход", "120.00")
    editor.close()
    print("Desktop layers", locale, "precedence, revert and base restoration OK", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        exercise(Path(sys.argv[1]), sys.argv[2])
    else:
        root = Path(__file__).resolve().parents[2]
        folder = Path(tempfile.mkdtemp(dir=root / ".local/tmp", prefix="Qt-layers-"))
        print(folder, flush=True)
        env = dict(os.environ, QT_QPA_PLATFORM="windows")
        for code in ("en", "ru"):
            home = folder / code
            home.mkdir()
            subprocess.run([sys.executable, "-B", "-m", "tests.integration.desktop_layers",
                            home, code], check=True, env=env, timeout=60)
