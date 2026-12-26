"""Qt drawing and typography for the local workspace."""
from src.i18n import tr
from src.ui.atlas import Theme, color

from PySide6.QtCore import QPointF, QRectF, Qt, QSize
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QApplication, QStyle, QStyledItemDelegate, QWidget

BLUE = "#2454d6"
INK = "#182641"
MUTED = "#586986"


def configure_app(app, root=None):
    app.setStyle("Fusion")
    app.atlas_theme = Theme(app, root)
    app.atlas_theme.apply()


def polygon(painter, points, fill, outline=None):
    painter.setPen(QPen(QColor(color(outline)), 1.2) if outline else Qt.NoPen)
    painter.setBrush(QColor(color(fill)))
    painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))


def mark(size):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    ink = color("ink")
    if ink != "ink" and QApplication.instance().atlas_theme.appearance == "atlas":
        p.scale(size / 36, size / 36)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ink))
        for x, y, width in ((2, 3, 19), (2, 14, 9), (14, 14, 20), (2, 25, 19), (24, 25, 10)):
            p.drawRect(x, y, width, 8)
        polygon(p, [(24, 3), (29, 3), (34, 8), (34, 11), (24, 11)], color("dim"))
        p.end()
        return pix
    p.scale(size / 40, size / 40)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1749ae"))
    p.drawRoundedRect(QRectF(0, 0, 40, 40), 8, 8)
    for x, y, w, fill in [(4, 6, 15, '#ffffff'), (21, 6, 15, '#56e1cc'), (4, 16, 6, '#8ebdff'), (12, 16, 16, '#ffffff'), (30, 16, 6, '#8ebdff'), (4, 26, 15, '#ffffff'), (21, 26, 15, '#ffffff')]:
        polygon(p, [(x,y), (x+w-3,y), (x+w,y+3), (x+w,y+8), (x,y+8)], fill)
        polygon(p, [(x+w-3,y), (x+w-3,y+3), (x+w,y+3)], "#91afe0")
    p.end()
    return pix


def themed_image(widget, refresh):
    widget.atlas_refresh_image = refresh
    refresh()


def brand_mark(label, size):
    themed_image(label, lambda: label.setPixmap(mark(size)))


def button_icon(button, kind, tone=BLUE):
    themed_image(button, lambda: button.setIcon(icon(kind, tone)))


def icon(kind, tone=BLUE):
    pix = QPixmap(44, 44)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    foreground = color("on" if tone == "white" else tone)
    p.setPen(QPen(QColor("white" if foreground == "on" else foreground), 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if kind == "new":
        p.drawLine(4, 11, 18, 11)
        p.drawLine(11, 4, 11, 18)
    elif kind == "storage":
        p.drawRoundedRect(2, 3, 18, 13, 2, 2)
        p.drawLine(8, 19, 14, 19)
        p.drawLine(11, 16, 11, 19)
    elif kind == "folder":
        p.drawPolyline(QPolygonF([QPointF(x,y) for x,y in [
            (2,17),(2,5),(8,5),(10,7),(20,7),(20,17),(2,17)]]))
    elif kind == "library":
        for x in (4, 9):
            p.drawRoundedRect(x, 4, 4, 14, 1, 1)
        p.drawLine(14, 4, 18, 18)
        p.drawLine(5, 14, 7, 14)
    elif kind == "refresh":
        p.drawArc(QRectF(3,3,16,16), 45*16, 275*16)
        p.drawLine(17, 2, 17, 7)
        p.drawLine(17, 7, 12, 7)
    elif kind == "check":
        p.drawPolyline(QPolygonF([QPointF(4,11),QPointF(9,16),QPointF(18,6)]))
    p.end()
    return QIcon(pix)


class Blueprint(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(166, 100)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(color("#e3ecfc")), 1))
        for x in range(-3, 4):
            for d in (1, -1):
                p.drawLine(83 + x*19 - 26, 52 + d*(x*9+12),
                           83 + x*19 + 26, 52 + d*(x*9-12))
        p.translate(83, 0)
        for y, fill in [(65, "#c7dbff"), (48, "#dfecff"), (31, "#f4f9ff")]:
            polygon(p, [(-42,y),(0,y-20),(42,y),(0,y+20)], fill, "#6086ee")
        for x,y in [(-42,31), (0,51), (42,31)]:
            p.setPen(QPen(QColor(color("#5880e6")), 1, Qt.DashLine))
            p.drawLine(x,y,x,y+34)
            p.setBrush(QColor(color("#ffffff")))
            p.setPen(QPen(QColor(color(BLUE)), 1.6))
            p.drawEllipse(QPointF(x,y),2.5,2.5)
        polygon(p,[(-17,31),(0,23),(17,31),(0,39)],BLUE)
        p.end()


class ProjectRow(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return QSize(160, 66)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        rect = option.rect.adjusted(1, 2, -1, -2)
        selected = index.data(Qt.UserRole + 1)
        hover = option.state & QStyle.State_MouseOver
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(color("#e1ebff" if selected else "#eef2f9" if hover else "#f5f7fb")))
        painter.drawRoundedRect(rect, 8, 8)
        project = index.data(Qt.UserRole)
        icon("folder", BLUE if selected else MUTED).paint(painter, rect.left()+11, rect.top()+10, 21, 21)
        area = rect.adjusted(41, 7, -8, -8)
        for i, (line, size, tone) in enumerate([
            (project.name, 15, BLUE if selected else INK),
            (f"{project.code or tr('No code')}  ·  {project.id[:8]}", 13, MUTED),
        ]):
            font = option.font
            font.setPixelSize(size)
            font.setBold(i == 0)
            painter.setFont(font)
            painter.setPen(QColor(color(tone)))
            line = painter.fontMetrics().elidedText(line, Qt.ElideRight, area.width())
            painter.drawText(area.left(), area.top()+17+i*21, line)
        painter.restore()


STYLE = """
QWidget { font-family: "Segoe UI"; font-size: 15px; color: #182641; }
QWidget#surface, QWidget#body { background-color: white; }
QFrame#rail { background: #f5f7fb; border-right: 1px solid #dce3ee; }
QLabel#brand { font-size: 21px; font-weight: 700; color: #182641; }
QLabel#title { font-size: 28px; font-weight: 650; }
QLabel#caption { font-size: 14px; font-weight: 600; }
QLabel#muted, QLabel#storage { color: #586986; font-size: 14px; }
QLabel#hint { color: #586986; font-size: 13px; }
QLabel#error { color: #b22938; font-size: 14px; }
QLabel#saved { color: #13705f; font-size: 14px; }
QFrame#divider { background: #e1e6ef; border: none; }
QPushButton { padding: 0 16px; height: 40px; border: 1px solid #cdd7e5;
    border-radius: 7px; background: white; font-weight: 600; font-size: 14px; }
QPushButton:hover { background: #edf3ff; color: #193faa; }
QPushButton:focus { border: 2px solid #4777ed; }
QPushButton#primary { background: #2454d6; color: white; border: 1px solid #2454d6; }
QPushButton#primary:hover { background: #1a43b5; }
QPushButton#primary:pressed { background: #15378f; }
QPushButton#primary:focus { border: 2px solid #142e73; }
QPushButton:disabled, QPushButton#primary:disabled { background: #ebeff5; border-color: #ebeff5; color: #697996; }
QPushButton#refresh { background: transparent; border: none; padding: 0; }
QPushButton#refresh:hover, QPushButton#refresh:focus { background: #e2ebfc; }
QLineEdit, QPlainTextEdit { background: white; border: 1px solid #c6d1e0; border-radius: 7px;
    selection-background-color: #2454d6; selection-color: white; padding: 9px 11px;
    color: #182641; placeholder-text-color: #74819a; }
QLineEdit { min-height: 22px; }
QLineEdit:focus, QPlainTextEdit:focus { border: 2px solid #3565e0; padding: 8px 10px; }
QListWidget { background: transparent; border: 1px solid transparent; border-radius: 8px; }
QListWidget:focus { border-color: #95b2f5; }
QToolTip { background: #182641; color: white; padding: 4px; }
"""
