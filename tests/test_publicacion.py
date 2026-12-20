from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from scripts.refresh import version_assets


class Publicacion(TestCase):
    def test_actualiza_solo_archivos_modificados(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / 'index.html'
            page.write_text('<script src="santiago.js"></script>\n'
                            '<script src="app.js"></script>\n'
                            '<link href="styles.css">\n'
                            '<a href="https://example.org/notas.js">Fuente</a>')
            for path in ('santiago.js', 'app.js', 'styles.css'):
                (root / path).write_text('primera')
            version_assets(root)
            initial = page.read_text().splitlines()
            self.assertIn('santiago.js?v=', initial[0])
            self.assertIn('app.js?v=', initial[1])
            self.assertIn('styles.css?v=', initial[2])
            self.assertNotIn('?v=', initial[3])
            (root / 'santiago.js').write_text('segunda')
            version_assets(root)
            current = page.read_text().splitlines()
            self.assertNotEqual(initial[0], current[0])
            self.assertEqual(initial[1:], current[1:])
            self.assertEqual(current[0].count('?v='), 1)
