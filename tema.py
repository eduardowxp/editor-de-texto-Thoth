"""Ajustes específicos do editor sobre a janela compartilhada."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QPen
from silica3 import Window, ACCENTS

def icone_foco(claro):
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor('#203840' if claro else '#edf1f6'), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.translate(24, 24)
    for _ in range(4):
        p.drawLine(-17, -17, -6, -17)
        p.drawLine(-17, -17, -17, -6)
        p.rotate(90)
    p.end()
    return QIcon(pixmap)


class Moldura(Window):
    def __init__(self):
        super().__init__('Thoth', app_id='thoth', light=True, dense=True)
        self.windowTitleChanged.disconnect(self.caption.setText)
        self.topo = self.titlebar
        self.marca = self.caption

    def extra_style(self):
        base, hint = ('#f3f7f7', '#465b63') if self.light else ('#202426', '#b6c2ca')
        selecionado = ACCENTS[self.accent][0]
        return f"""
        QDialog,QAbstractItemView,QMessageBox {{background:{base}}}
        QAbstractItemView {{selection-background-color:{selecionado}; selection-color:white}}
        QComboBox,QSpinBox {{border:1px solid {hint}; border-radius:8px; padding:6px}}
        QPushButton#foco,QPushButton#mais {{padding:0}}
        QPushButton::menu-indicator {{image:none}}
        QPlainTextEdit,QPlainTextEdit:focus,QTextBrowser {{
            background:transparent; border:none; padding:14px 0 4px;
            selection-color:white; selection-background-color:{selecionado}
        }}
        QLabel#meta,QLabel#documento {{color:{hint};font-size:14px}}
        QMenu::separator {{height:1px;background:{hint};margin:5px 10px}}
        """

    def set_light(self, enabled, **options):
        super().set_light(enabled, **options)
        if hasattr(self, 'md'):
            self.foco_btn.setIcon(icone_foco(self.light))
            self.md.rehighlight()
