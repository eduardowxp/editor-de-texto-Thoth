if __name__ == "__main__":
    from ambiente_thoth import iniciar
    iniciar()
import tempfile
import unittest
from unittest.mock import patch
from notas import *
from PySide6.QtGui import QKeyEvent, QTextCharFormat
from PySide6.QtCore import QEvent

def tecla(campo, tecla, mods=Qt.KeyboardModifier.NoModifier):
    for tipo in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(campo,QKeyEvent(tipo,tecla,mods))

from PySide6.QtCore import QTimer

tmp = tempfile.TemporaryDirectory()
os.environ['XDG_DATA_HOME'] = tmp.name
os.environ['XDG_CONFIG_HOME'] = tmp.name
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
app = QApplication([])
app.setStyle('Fusion')


class TestNotas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = Notas()
        cls.w.show()
        app.processEvents()

    def test_edicao(self):
        w = self.w
        w.carregar()
        w.ed.insertPlainText('Olá')
        w.ed.selectAll()
        tecla(w.ed, Qt.Key.Key_B, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.ed.toPlainText(),'**Olá**')
        w.ed.copy()
        w.ed.moveCursor(QTextCursor.MoveOperation.End)
        w.ed.paste()
        self.assertEqual(w.ed.toPlainText(),'**Olá**Olá')
        w.previa.click()
        self.assertEqual(w.leitura.toPlainText(),'OláOlá')
        w.previa.click()
        self.assertTrue(w.ed.document().isModified())

    def test_arquivo(self):
        w = self.w
        caminho = Path(tmp.name)/'texto.md'
        caminho.write_bytes(b'\xef\xbb\xbf# Teste\r\n')
        w.carregar(caminho)
        w.ed.insertPlainText('🙂')
        self.assertTrue(w.salvar())
        self.assertEqual(caminho.read_bytes(),'\ufeff🙂# Teste\r\n'.encode())
        caminho.write_text('externo')
        with patch.object(Msg,'question',return_value=Msg.StandardButton.No):
            self.assertFalse(w.salvar())
        self.assertEqual(caminho.read_text(),'externo')

    def test_corretor(self):
        self.assertTrue(self.w.ed.dic.aceita('coração'))
        self.assertIn('texto',self.w.ed.dic.sugerir('texxto'))

    def test_imagens(self):
        from PySide6.QtGui import QImage
        from PySide6.QtCore import QMimeData, QUrl
        w = self.w
        w.carregar()
        foto = QImage(100,50,QImage.Format.Format_RGB32)
        foto.fill(Qt.GlobalColor.red)
        app.clipboard().setImage(foto)
        w.ed.paste()
        destino = Path(tmp.name)/'diário.md'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(destino),'')):
            self.assertTrue(w.salvar())
        self.assertIn('data:image/png;base64,',destino.read_text())
        self.assertFalse((destino.parent/'imagens').exists())
        arquivo = destino.parent/'origem.png'
        foto.save(str(arquivo))
        pasta = destino.parent/'copia'
        pasta.mkdir()
        destino = destino.rename(pasta/destino.name)
        w.carregar(destino)
        w.ed.moveCursor(QTextCursor.MoveOperation.End)
        app.processEvents()
        bloco = w.ed.document().firstBlock()
        self.assertIsNotNone(bloco.userData())
        self.assertEqual(w.ed.anexos.miniatura(next(iter(w.ed.anexos.pendentes))).width(),100)
        w.ed.moveCursor(QTextCursor.MoveOperation.Start)
        self.assertIsNone(bloco.userData())
        dados = QMimeData()
        dados.setUrls([QUrl.fromLocalFile(str(arquivo))])
        w.ed.insertFromMimeData(dados)
        self.assertEqual(w.ed.toPlainText().count('![Imagem]'),2)
        w.previa.click()
        self.assertTrue(w.leitura.anexos.miniatura('https://example.com/test.png').isNull())
        w.previa.click()

    def test_diagramacao_previa(self):
        from PySide6.QtGui import QImage
        w = self.w
        w.carregar()
        w.ed.insertPlainText('# Título\n\n- Um\n- Dois\n\n')
        foto = QImage(600,200,QImage.Format.Format_RGB32)
        foto.fill(Qt.GlobalColor.blue)
        w.ed.inserir([foto])
        texto = w.ed.toPlainText()
        tamanho = w.size()
        try:
            w.resize(440,300)
            w.previa.click()
            w.centralizar.setChecked(True)
            app.processEvents()
            leitura = w.leitura
            doc = leitura.document()
            self.assertEqual(leitura.verticalScrollBar().value(), 0)
            self.assertGreater(doc.documentMargin(), 4)
            self.assertGreater(doc.begin().blockFormat().lineHeight(), 100)
            def imagem():
                c = doc.find('\ufffc')
                self.assertFalse(c.isNull())
                self.assertTrue(c.blockFormat().alignment() & Qt.AlignmentFlag.AlignHCenter)
                return c.charFormat().toImageFormat()
            self.assertLess(imagem().width(),600)
            self.assertAlmostEqual(imagem().width()/imagem().height(),3)
            self.assertEqual(leitura.horizontalScrollBar().maximum(),0)
            w.resize(940,720)
            app.processEvents()
            self.assertEqual(imagem().width(),600)
            w.centralizar.setChecked(False)
            self.assertFalse(doc.begin().blockFormat().alignment() & Qt.AlignmentFlag.AlignHCenter)
            self.assertEqual(w.ed.toPlainText(),texto)
        finally:
            w.centralizar.setChecked(False)
            if w.previa.isChecked():
                w.previa.click()
            w.resize(tamanho)

    def test_dinamico(self):
        w = self.w
        w.carregar()
        w.ed.insertPlainText('# Título\n1. Primeiro')
        tecla(w.ed,Qt.Key.Key_Return)
        self.assertTrue(w.ed.toPlainText().endswith('2. '))
        tecla(w.ed,Qt.Key.Key_Return)
        self.assertTrue(w.ed.toPlainText().endswith('Primeiro\n'))
        bloco = w.ed.document().firstBlock()
        formatos = bloco.layout().formats()
        self.assertEqual(formatos[0].format.foreground().color().alpha(),0)
        w.ed.moveCursor(QTextCursor.MoveOperation.Start)
        formatos = bloco.layout().formats()
        self.assertEqual(formatos[0].format.foreground().color().alpha(),255)
        self.assertTrue(w.ed.toPlainText().startswith('# Título'))

    def test_markdown_ao_digitar(self):
        w = self.w
        w.carregar()
        ed = w.ed
        def formato(pos):
            for f in ed.document().firstBlock().layout().formats():
                if f.start <= pos < f.start + f.length:
                    return QTextCharFormat(f.format)
            self.fail(f'Sem formato na posição {pos}')

        for letra in '🙂 **texto**':
            ed.insertPlainText(letra)
        self.assertEqual(formato(3).foreground().color().alpha(), 0)
        self.assertEqual(formato(5).fontWeight(), QFont.Weight.Bold)
        ed.insertPlainText(' *fim*')
        self.assertEqual(formato(13).foreground().color().alpha(), 0)
        ed.document().setModified(False)
        c = ed.textCursor()
        c.setPosition(7)
        ed.setTextCursor(c)
        self.assertEqual(formato(3).foreground().color().alpha(), 255)
        self.assertEqual(formato(13).foreground().color().alpha(), 0)
        self.assertFalse(ed.document().isModified())
        self.assertEqual(ed.toPlainText(), '🙂 **texto** *fim*')
        ed.moveCursor(QTextCursor.MoveOperation.End)
        self.assertEqual(formato(3).foreground().color().alpha(), 0)

        for trecho in ['# Título', '`valor`', '==marca==', '~~risco~~',
                       '[site](https://example.org)', '__forte__', '_leve_']:
            with self.subTest(trecho=trecho):
                ed.clear()
                ed.insertPlainText(trecho)
                self.assertEqual(formato(0).foreground().color().alpha(), 0)
                self.assertEqual(ed.toPlainText(), trecho)
                ed.undo()
                self.assertEqual(ed.toPlainText(), '')

    def test_auto(self):
        w = self.w
        arquivo = Path(tmp.name)/'a.md'
        arquivo.write_text('antigo')
        w.carregar(arquivo)
        w.ed.insertPlainText('novo ')
        self.assertTrue(w.timer.isActive())
        w.automatico()
        self.assertEqual(arquivo.read_text(),'novo antigo')
        self.assertEqual(w.memoria.versoes(arquivo)[0].read_text(),'antigo')
        w.ed.insertPlainText('mais ')
        arquivo.write_text('externo')
        w.automatico()
        self.assertEqual(arquivo.read_text(),'externo')
        self.assertEqual(w.memoria.ler(w.memoria.rascunho)[0],'novo mais antigo')
        self.assertEqual(w.memoria.rascunho.stat().st_mode & 0o777,0o600)

    def test_marca(self):
        w = self.w
        w.carregar()
        w.ed.insertPlainText('🙂 palavra')
        w.destacar()
        self.assertEqual(w.texto(),'🙂 ==palavra==')
        w.previa.click()
        self.assertEqual(w.leitura.toPlainText(),'🙂 palavra')
        w.previa.click()
        w.destacar()
        self.assertEqual(w.texto(),'🙂 palavra')

    def test_recuperar(self):
        from PySide6.QtGui import QImage
        w = self.w
        w.carregar()
        w.ed.insertPlainText('estudo')
        foto = QImage(30,20,QImage.Format.Format_RGB32)
        foto.fill(Qt.GlobalColor.red)
        w.ed.inserir([foto])
        w.automatico()
        texto = w.texto()
        w.memoria.rascunho.rename(w.memoria.raiz/'99999999-teste.zip')
        w.carregar()
        with patch.object(Msg,'question',return_value=Msg.StandardButton.Open):
            w.recuperar()
        self.assertEqual(w.texto(),texto)
        self.assertTrue(w.ed.document().isModified())
        self.assertEqual(w.ed.anexos.verificar(texto),[])
        nome = next(iter(w.ed.anexos.pendentes))
        w.ed.anexos.pendentes[nome] = b'corrompida'
        self.assertEqual(w.ed.anexos.verificar(texto),[nome])

    def test_mural(self):
        from mural import Bloco, Catalogo
        from PySide6.QtTest import QTest
        import time

        def esperar(condicao):
            for _ in range(150):
                QTest.qWait(10)
                time.sleep(.003)
                if condicao():
                    return
            self.fail('Mural não terminou de carregar')

        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            w = Notas()
            w.catalogo = Catalogo(raiz)
            w.show()
            self.addCleanup(w.deleteLater)
            a, b = raiz/'A.md', raiz/'B.txt'
            a.write_text('Texto de origem')
            b.write_text('Visitar a estação')
            w.carregar(a)
            w.ed.insertPlainText('Rascunho ')
            w.timer.stop()
            w.mural_btn.click()
            m = w.mural
            esperar(lambda: not m.carregando)
            self.assertEqual(len(m.notas), 1)
            self.assertIn('Rascunho', m.notas[0].trecho)
            with patch.object(QFileDialog, 'getOpenFileNames', return_value=([str(a), str(b)], '')):
                m.adicionar()
            esperar(lambda: not m.carregando)
            self.assertEqual(len(m.notas), 2)
            m.busca.setText('ESTAÇÃO')
            esperar(lambda: m.grade.count() == 2)
            bloco = m.grade.itemAt(1).widget()
            self.assertIsInstance(bloco, Bloco)
            self.assertEqual(bloco.nota.caminho, b)
            self.assertTrue(bloco.titulo.isVisible())
            bloco.fixar.click()
            self.assertTrue(dict(Catalogo(raiz).executar())[b])
            m.busca.clear()
            esperar(lambda: m.grade.count() == 4)
            self.assertEqual(m.grade.itemAt(1).widget().nota.caminho, b)
            with patch.object(Msg, 'question', return_value=Msg.StandardButton.Cancel):
                m.grade.itemAt(1).widget().abrir.click()
            self.assertTrue(w.no_mural)
            self.assertTrue(w.texto().startswith('Rascunho'))
            m.grade.itemAt(1).widget().fixar.click()
            self.assertFalse(dict(w.catalogar())[b])
            m.remover(next(n for n in m.notas if n.caminho == b))
            self.assertNotIn(b, dict(w.catalogar()))
            self.assertEqual(b.read_text(), 'Visitar a estação')
            w.escapar()
            self.assertFalse(w.no_mural)
            self.assertEqual(w.arquivo, a)
            w.carregar()
            w.close()
            self.w.activateWindow()

    def test_mural_sem_titulo(self):
        from mural import Catalogo, Nota, ler_nota, resumo
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            w = Notas()
            self.addCleanup(w.deleteLater)
            w.catalogo = Catalogo(raiz)
            w.ed.insertPlainText('Nota nova')
            nota = Nota(None, False, 'Nota nova', 0, atual=True)
            with patch.object(QFileDialog, 'getSaveFileName', return_value=('', '')):
                w.mural.fixar(nota)
            self.assertEqual(w.catalogar(), [])
            destino = raiz/'nova.md'
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(destino), '')):
                w.mural.fixar(nota)
            self.assertEqual(destino.read_text(), 'Nota nova')
            self.assertEqual(w.catalogar(), [(destino, True)])
            self.assertTrue(ler_nota(raiz/'ausente.md', False).indisponivel)
            self.assertNotIn('base64', resumo('Foto ![](data:image/png;base64,abc)'))
            w.close()

    def test_folha(self):
        w = self.w
        w.carregar()
        anterior = w.dense
        tamanho = w.size()
        try:
            w.set_dense(True)
            for largura in (420, 540, 940):
                w.resize(largura, 480)
                app.processEvents()
                self.assertTrue(w.folha.isAncestorOf(w.ed))
                self.assertTrue(w.folha.isAncestorOf(w.leitura))
                self.assertLess(w.pilha.geometry().bottom(), w.rodape.y())
                self.assertTrue(w.salvar_btn.isVisible())
                self.assertEqual(w.visualizacao.isVisible(), largura >= 510)
                self.assertEqual(w.previa.isVisible(), largura >= 590)
                self.assertLess(w.salvar_btn.geometry().right(), w.minimize_button.x())
            w.mostrar_busca()
            app.processEvents()
            self.assertLess(w.busca.geometry().bottom(), w.pilha.y())
        finally:
            w.sair_busca()
            w.resize(tamanho)
            w.set_dense(anterior)

    def test_foco(self):
        w = self.w
        w.carregar()
        w.ed.insertPlainText('Leitura')
        tecla(w.ed,Qt.Key.Key_F11)
        app.processEvents()
        self.assertTrue(w.foco)
        self.assertFalse(w.topo.isVisible() or w.rodape.isVisible())
        self.assertGreaterEqual(w.pilha.y(),24)
        tecla(w.ed,Qt.Key.Key_Escape)
        self.assertTrue(w.topo.isVisible() and w.rodape.isVisible())
        self.assertEqual(w.texto(),'Leitura')

    def test_vidro_foco(self):
        w = self.w
        w.carregar()
        def opacidade():
            imagem = w.grab().toImage()
            return imagem.pixelColor(imagem.rect().center()).alpha()

        anterior = w.dense
        w.modo_foco()
        try:
            for _ in range(2):
                w.set_dense(False)
                self.assertTrue(250 <= opacidade() < 255)
                w.set_dense(True)
                self.assertEqual(opacidade(), 255)
                w.previa.click()
        finally:
            w.set_dense(anterior)
            w.modo_foco()

    def test_legado(self):
        from imagens import Anexos, LINK
        anexos = Anexos()
        link = anexos.adicionar(str(BASE/'design/previa-cassete.png'))
        nome = LINK.fullmatch(link)[1]
        raiz = Path(tmp.name)/'legado'
        (raiz/'imagens').mkdir(parents=True)
        arquivo = raiz/'antiga.md'
        (raiz/nome).write_bytes(anexos.dados(nome))
        arquivo.write_text(link)
        self.w.carregar(arquivo)
        self.assertTrue(self.w.salvar())
        self.assertIn('data:image/',arquivo.read_text())
        self.assertTrue((raiz/nome).exists())

    def test_grade(self):
        from PySide6.QtCore import QEventLoop
        d = Seletor(self.w)
        d.setDirectory(str(BASE/'design'))
        d.show()
        loop = QEventLoop()
        QTimer.singleShot(700,loop.quit)
        loop.exec()
        self.assertEqual(sum(bool(i) for i in d.miniaturas.icones.values()),2)
        d.close()
        d.deleteLater()

    def test_aparencia_sem_desfoque(self):
        w = self.w
        w.carregar()
        w.ed.setPlainText("# Título")
        w.ed.document().setModified(True)
        w.set_dense(False)
        self.assertEqual(w.grab().toImage().pixelColor(220,180).alpha(), 250)
        w.set_dense(True)
        self.assertEqual(w.grab().toImage().pixelColor(220,180).alpha(), 255)
        self.assertTrue(w.ed.document().isModified())
        self.assertEqual(w.ed.toPlainText(), "# Título")

    def test_tema(self):
        w = self.w
        def testar():
            d = app.activeModalWidget()
            try:
                tema, cor = d.findChildren(Choice)
                tema.select(1)
                cor.select(list(ACCENTS).index("Malva"))
                d.findChild(Switch).setChecked(True)
            finally:
                d.accept()
        QTimer.singleShot(10,testar)
        w.aparencia()
        outra = Notas()
        self.assertFalse(outra.light)
        self.assertFalse(outra.dense)
        self.assertEqual(outra.accent, "Malva")
        outra.deleteLater()
        w.activateWindow()
        w.ed.setFocus()
        for largura in [440,1000]:
            w.resize(largura,500)
            app.processEvents()
            self.assertFalse(w.grab().isNull())
            self.assertLessEqual(w.width(),largura)
            self.assertTrue(w.salvar_btn.isVisible())
            self.assertEqual(w.previa.isVisible(), largura == 1000)
            self.assertEqual(w.foco_btn.isVisible(), largura == 1000)
            tecla(w.ed, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
            self.assertIs(w.pilha.currentWidget(), w.leitura)
            tecla(w.leitura, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
            self.assertIs(w.pilha.currentWidget(), w.ed)

if __name__=='__main__':
    unittest.main()
