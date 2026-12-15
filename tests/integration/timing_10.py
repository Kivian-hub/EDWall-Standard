"""Local Qt rendering probe. The clock includes painting into a pixmap."""

from time import perf_counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.adapters.library import LIBRARY
from src.ui.appearance import configure_app
from src.ui.browser import Browser


def run():
    app = QApplication([])
    configure_app(app)
    window = Browser(LIBRARY)
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()
    app.processEvents()
    window.role.setCurrentIndex(window.role.findData("tag"))
    names = ("centrifugal pump", "electric motor", "pump", "heat exchanger", "compressor", "valve")
    classes = [window.index.find(name, "tag")[0] for name in names]
    for field in ("code", "name", "ru", "select"):
        window.search.clear()
        times = []
        for n in range(31):
            item = classes[n % len(classes)]
            if field == "select":
                start = perf_counter()
                window.tree.setCurrentItem(window.nodes[item.uid])
            else:
                query = getattr(item, field)
                window.search.setText(query[:-1])
                app.processEvents()
                start = perf_counter()
                window.search.insert(query[-1])
            app.processEvents()
            shot = window.grab()
            elapsed = 1000 * (perf_counter() - start)
            if shot.isNull() or window.current.uid != item.uid:
                raise RuntimeError(f"Unexpected result for {field}, {item.code}")
            if n:
                times.append(elapsed)
        print(f"{field}: p95 {sorted(times)[28]:.1f} ms, max {max(times):.1f} ms", flush=True)
    window.close()


if __name__ == "__main__":
    run()
