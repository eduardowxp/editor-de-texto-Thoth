"""Ajustes específicos do editor sobre a janela compartilhada."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QPen
from silica4 import Window, ACCENTS, Dark, Surface

def icone_foco(claro):
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor('#203840' if claro else Dark.text), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.translate(24, 24)
    for _ in range(4):
        p.drawLine(-17, -17, -6, -17)
        p.drawLine(-17, -17, -17, -6)
        p.rotate(90)
    p.end()
    return QIcon(pixmap)


class Folha(Surface):
    """No modo vidro a escrita fica diretamente sobre o fundo da janela."""
    def paintEvent(self, event):
        if self.window().dense:
            super().paintEvent(event)


class Moldura(Window):
    def __init__(self):
        super().__init__('Thoth', app_id='thoth', light=True, dense=True)
        self.windowTitleChanged.disconnect(self.caption.setText)
        self.topo = self.titlebar
        self.marca = self.caption

    def extra_style(self):
        base, hint = ('#f3f7f7', '#465b63') if self.light else (Dark.elevated, Dark.muted)
        selecionado = ACCENTS[self.accent][0]
        return f"""
        QDialog,QAbstractItemView,QMessageBox {{background:{base}}}
        QAbstractItemView {{selection-background-color:{selecionado}; selection-color:white}}
        QComboBox,QSpinBox {{border:1px solid {hint}; border-radius:8px; padding:6px}}
        QPushButton#foco,QPushButton#mais,QPushButton#mural,QPushButton#alfinete,QPushButton#abrirNota {{padding:0}}
        QPushButton::menu-indicator {{image:none}}
        QPlainTextEdit,QPlainTextEdit:focus,QTextBrowser {{
            background:transparent; border:none; padding:0;
            selection-color:white; selection-background-color:{selecionado}
        }}
        QLabel#meta {{color:{hint};font-size:12px}}
        QLabel#documento {{color:{hint};font-size:14px}}
        QWidget#toolGroup QPushButton {{padding:0; border-radius:12px; font-size:14px}}
        QPushButton#mais {{font-size:20px; border-radius:14px}}
        QPushButton#primary {{padding:4px 14px; border-radius:14px}}
        QPushButton#primary:focus {{padding:3px 13px}}
        QPushButton#abrirNota {{border-radius:13px}}
        QPushButton#alfinete, QPushButton#mural {{border-radius:14px}}
        QMenu::separator {{height:1px;background:{hint};margin:5px 10px}}
        """

    def set_light(self, enabled, **options):
        super().set_light(enabled, **options)
        if hasattr(self, 'md'):
            self.foco_btn.setIcon(icone_foco(self.light))
            self.icone_mural()
            self.md.rehighlight()
