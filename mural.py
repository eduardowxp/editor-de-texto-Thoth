"""Mural de notas do Thoth. O catálogo guarda caminhos, sem copiar documentos."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import re
import sqlite3
import stat
import threading

from PySide6.QtCore import QPoint, Qt, QObject, Signal, QRunnable, QThreadPool, QTimer
from PySide6.QtGui import QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QWidget, QGridLayout, QHBoxLayout, QVBoxLayout,
                               QSizePolicy, QScrollArea, QFileDialog, QMessageBox)
from silica4 import Button, Field, Menu, Surface, label


class Catalogo:
    def __init__(self, raiz):
        self.banco = raiz / 'mural.sqlite3'

    def executar(self, caminhos=(), fixar=None, remover=None):
        self.banco.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.banco, timeout=.3)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS notas (caminho TEXT PRIMARY KEY, fixa INTEGER DEFAULT 0)')
            db.executemany('INSERT OR IGNORE INTO notas(caminho) VALUES (?)',
                           ((str(p),) for p in caminhos))
            if fixar is not None:
                db.execute('UPDATE notas SET fixa = NOT fixa WHERE caminho = ?', (str(fixar),))
            if remover is not None:
                db.execute('DELETE FROM notas WHERE caminho = ?', (str(remover),))
            if not caminhos and fixar is None and remover is None:
                return [(Path(p), bool(f)) for p, f in db.execute('SELECT caminho, fixa FROM notas')]
            if fixar is not None:
                return bool(db.execute('SELECT fixa FROM notas WHERE caminho = ?', (str(fixar),)).fetchone()[0])
            return True


@dataclass
class Nota:
    caminho: Path | None
    fixa: bool
    trecho: str
    data: float
    atual: bool = False
    indisponivel: bool = False

    @property
    def nome(self):
        return self.caminho.name if self.caminho else 'Sem título'


def resumo(texto):
    trecho = texto[:4096].split('data:image/', 1)[0]
    trecho = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', trecho)
    trecho = re.sub(r'(?m)^#{1,6}\s+|\*\*|__|==', '', trecho)
    return ' '.join(trecho.split())[:260]


def ler_nota(caminho, fixa):
    try:
        fd = os.open(caminho, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as arquivo:
            info = os.fstat(arquivo.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ValueError
            texto = arquivo.read(4096).decode('utf-8-sig', errors='replace')
            if '\0' in texto:
                raise ValueError
            return Nota(caminho, fixa, resumo(texto), info.st_mtime)
    except (OSError, ValueError):
        return Nota(caminho, fixa, 'Arquivo indisponível', 0, indisponivel=True)


class Resultado(QObject):
    pronto = Signal(object, object)


class Leitor(QRunnable):
    def __init__(self, caminhos, atual, cancelar, resultado):
        super().__init__()
        self.caminhos = caminhos
        self.atual = atual
        self.cancelar = cancelar
        self.resultado = resultado

    def run(self):
        notas = []
        for caminho, fixa in self.caminhos:
            if self.cancelar.is_set():
                return
            if self.atual and self.atual.caminho == caminho:
                self.atual.fixa = fixa
            else:
                notas.append(ler_nota(caminho, fixa))
        notas.sort(key=lambda n: n.data, reverse=True)
        if self.atual:
            notas.insert(0, self.atual)
        if not self.cancelar.is_set():
            self.resultado.pronto.emit(self.cancelar, notas)


def icone(tipo, cor):
    mapa = QPixmap(48, 48)
    mapa.fill(Qt.transparent)
    with QPainter(mapa) as p:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(cor, 3.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if tipo == 'mural':
            for x in (5, 27):
                for y in (5, 27):
                    p.drawRoundedRect(x, y, 16, 16, 4, 4)
        elif tipo == 'voltar':
            p.drawLine(6, 24, 42, 24)
            p.drawLine(6, 24, 21, 9)
            p.drawLine(6, 24, 21, 39)
        else:
            p.translate(24, 24)
            p.rotate(32)
            if tipo == 'fixa':
                p.setBrush(cor)
            p.drawPolygon(_alfinete())
            p.drawLine(0, 6, 0, 21)
    return QIcon(mapa)


def _alfinete():
    return [QPoint(x, y) for x, y in ((-10,-17),(10,-17),(7,-13),(7,-3),
                                     (14,4),(14,6),(-14,6),(-14,4),(-7,-3),(-7,-13))]


class Bloco(Surface):
    def __init__(self, nota, mural):
        super().__init__()
        self.nota = nota
        self.setFixedHeight(148)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.body.setContentsMargins(3, 2, 3, 5)
        self.abrir = Button('')
        self.abrir.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.abrir.setObjectName('abrirNota')
        self.abrir.setAccessibleName('Abrir ' + nota.nome)
        self.abrir.setToolTip(str(nota.caminho or 'Nota em edição'))
        self.abrir.setAccessibleDescription(nota.trecho)
        self.abrir.clicked.connect(lambda: mural.abrir(nota))
        self.body.addWidget(self.abrir)
        linhas = QVBoxLayout(self.abrir)
        linhas.setContentsMargins(15, 11, 15, 13)
        linhas.setSpacing(5)
        self.titulo = label('', 'heading')
        self.trecho = label('', 'hint')
        self.trecho.setWordWrap(False)
        self.trecho.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        if nota.atual:
            info = 'Em edição'
        elif nota.indisponivel:
            info = 'Indisponível'
        else:
            info = datetime.fromtimestamp(nota.data).strftime('%d/%m/%Y   ·   %H:%M')
        self.info = label(info, 'meta')
        for campo in (self.titulo, self.trecho, self.info):
            campo.setTextFormat(Qt.PlainText)
            campo.setAttribute(Qt.WA_TransparentForMouseEvents)
            campo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            linhas.addWidget(campo, int(campo is self.trecho))
        self.fixar = Button('')
        self.fixar.setParent(self)
        self.fixar.setFixedSize(30, 30)
        self.fixar.setObjectName('alfinete')
        self.fixar.setIcon(icone('fixa' if nota.fixa else 'fixar', mural.palette().windowText().color()))
        acao = 'Desafixar' if nota.fixa else 'Fixar'
        self.fixar.setAccessibleName(acao + ' ' + nota.nome)
        self.fixar.setToolTip(acao)
        self.fixar.clicked.connect(lambda: mural.fixar(nota))
        self.abrir.setContextMenuPolicy(Qt.CustomContextMenu)
        self.abrir.customContextMenuRequested.connect(lambda pos: mural.menu(self, pos))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fixar.move(self.width()-41, 9)
        self.fixar.raise_()
        self.titulo.setText(self.titulo.fontMetrics().elidedText(
            self.nota.nome, Qt.ElideMiddle, max(1, self.width()-66)))
        fm = self.trecho.fontMetrics()
        texto = self.nota.trecho or 'Nota vazia'
        largura = max(1, self.width()-38)
        linhas = []
        for _ in range(3):
            if fm.horizontalAdvance(texto) <= largura:
                linhas.append(texto)
                break
            if len(linhas) == 2:
                linhas.append(fm.elidedText(texto, Qt.ElideRight, largura))
                break
            fim = len(fm.elidedText(texto, Qt.ElideRight, largura)) - 1
            corte = texto.rfind(' ', 0, fim+1)
            corte = corte if corte > 0 else max(1, fim)
            linhas.append(texto[:corte])
            texto = texto[corte:].lstrip()
        self.trecho.setText('\n'.join(linhas))


class Mural(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.notas = []
        self.cancelar = threading.Event()
        self.resultado = Resultado()
        self.resultado.pronto.connect(self.receber)
        self.carregando = False
        self.colunas = 0
        self.limite = 60
        corpo = QVBoxLayout(self)
        corpo.setContentsMargins(2, 6, 2, 0)
        barra = QHBoxLayout()
        corpo.addLayout(barra)
        self.busca = Field('Buscar notas', 'Buscar notas', search=True)
        self.busca.setMinimumWidth(60)
        self.busca.textChanged.connect(self.filtrar)
        barra.addWidget(self.busca, 1)
        adicionar = Button('Adicionar notas…')
        adicionar.clicked.connect(self.adicionar)
        barra.addWidget(adicionar)
        self.area = QScrollArea()
        self.area.setFrameShape(QScrollArea.NoFrame)
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.area.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget {background:transparent}')
        corpo.addWidget(self.area, 1)
        painel = QWidget()
        self.grade = QGridLayout(painel)
        self.grade.setAlignment(Qt.AlignTop)
        self.grade.setContentsMargins(0, 4, 0, 8)
        self.grade.setSpacing(7)
        self.area.setWidget(painel)
        self.atraso = QTimer(self, singleShot=True, interval=80)
        self.atraso.timeout.connect(self.desenhar)

    def carregar(self):
        self.cancelar.set()
        self.cancelar = threading.Event()
        self.notas = []
        self.carregando = True
        self.limite = 60
        self.busca.clear()
        self.busca.setFocus()
        self.area.verticalScrollBar().setValue(0)
        self.limpar()
        self.grade.addWidget(label('Carregando notas…', 'hint'), 0, 0)
        caminhos = self.editor.catalogar()
        atual = None
        if self.editor.arquivo or not self.editor.ed.document().isEmpty():
            cursor = self.editor.ed.textCursor()
            cursor.setPosition(0)
            cursor.setPosition(min(4096, self.editor.ed.document().characterCount()-1),
                               cursor.MoveMode.KeepAnchor)
            atual = Nota(self.editor.arquivo, False, resumo(cursor.selectedText()), 0, atual=True)
        QThreadPool.globalInstance().start(Leitor(caminhos or [], atual, self.cancelar, self.resultado))

    def receber(self, token, notas):
        if token is self.cancelar and not token.is_set():
            self.carregando = False
            self.notas = notas
            self.desenhar()

    def limpar(self):
        while self.grade.count():
            widget = self.grade.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()

    def filtrar(self):
        self.limite = 60
        self.area.verticalScrollBar().setValue(0)
        self.atraso.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.colunas != self.numero_colunas():
            self.atraso.start()

    def numero_colunas(self):
        return max(1, min(6, (self.width()-20)//254))

    def desenhar(self):
        self.atraso.stop()
        if self.cancelar.is_set() or self.carregando:
            return
        self.limpar()
        termo = self.busca.text().strip().casefold()
        notas = [n for n in self.notas if termo in (n.nome+' '+n.trecho).casefold()]
        self.colunas = self.numero_colunas()
        if not notas:
            texto = ('Nenhuma nota encontrada.' if termo else
                     'Suas notas aparecerão aqui. Abra ou salve uma nota, ou adicione arquivos existentes.')
            vazio = label(texto, 'hint')
            vazio.setWordWrap(True)
            self.grade.addWidget(vazio, 0, 0, 1, self.colunas)
            return
        linha = 0
        restantes = self.limite
        outras = 'Outras notas' if any(n.fixa for n in notas) else 'Minhas notas'
        for fixa, titulo in ((True, 'Fixadas'), (False, outras)):
            grupo = [n for n in notas if n.fixa == fixa]
            if not grupo or not restantes:
                continue
            cabecalho = label(f'  {titulo}  ·  {len(grupo)}', 'heading')
            cabecalho.setFixedHeight(32)
            self.grade.addWidget(cabecalho, linha, 0, 1, self.colunas)
            linha += 1
            for i, nota in enumerate(grupo[:restantes]):
                self.grade.addWidget(Bloco(nota, self), linha+i//self.colunas, i%self.colunas)
            linha += (min(len(grupo), restantes)+self.colunas-1)//self.colunas
            restantes -= min(len(grupo), restantes)
        if len(notas) > self.limite:
            mais = Button('Mostrar mais')
            mais.clicked.connect(self.mais)
            self.grade.addWidget(mais, linha, 0, 1, self.colunas)
        for i in range(self.grade.columnCount()):
            self.grade.setColumnStretch(i, int(i < self.colunas))

    def mais(self):
        self.limite += 60
        self.desenhar()

    def adicionar(self):
        arquivos, _ = QFileDialog.getOpenFileNames(self, 'Adicionar notas', '',
                                                   'Notas (*.txt *.md *.markdown *.TXT *.MD *.MARKDOWN)')
        if arquivos and self.editor.catalogar([Path(p).absolute() for p in arquivos]):
            self.carregar()

    def abrir(self, nota):
        if nota.atual:
            self.editor.alternar_mural()
        elif nota.indisponivel or not nota.caminho.is_file():
            QMessageBox.warning(self, 'Nota indisponível', 'Confira se o arquivo ainda está no local original.')
        elif self.editor.confirmar() and self.editor.carregar(nota.caminho):
            self.editor.alternar_mural()

    def fixar(self, nota):
        if not nota.caminho:
            if not self.editor.salvar():
                return
            nota.caminho = self.editor.arquivo
        fixa = self.editor.catalogar([nota.caminho], fixar=nota.caminho)
        if fixa is not None:
            nota.fixa = fixa
            self.notas = [n for n in self.notas if n is nota or n.caminho != nota.caminho]
            self.desenhar()
            if fixa:
                self.area.verticalScrollBar().setValue(0)

    def menu(self, bloco, pos):
        menu = Menu(self)
        nota = bloco.nota
        menu.addAction('Desafixar' if nota.fixa else 'Fixar', lambda: self.fixar(nota))
        if not nota.atual:
            menu.addAction('Remover do mural', lambda: self.remover(nota))
        menu.exec(bloco.abrir.mapToGlobal(pos))
        menu.deleteLater()

    def remover(self, nota):
        if self.editor.catalogar(remover=nota.caminho):
            self.notas.remove(nota)
            self.desenhar()
