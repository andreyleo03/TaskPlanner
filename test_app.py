import unittest
from datetime import date,timedelta
from app import priority,Store

class Tests(unittest.TestCase):
    def test_priority(self):
        today=date(2026,12,15)
        for days,label in [(-1,'Просрочено'),(0,'Критический'),(1,'Критический'),(2,'Высокий'),(3,'Высокий'),(4,'Средний'),(7,'Средний'),(8,'Низкий')]:
            self.assertEqual(priority((today+timedelta(days=days)).isoformat(),today=today),label)
        self.assertEqual(priority('2020-01-01',True,today),'Завершено')
    def test_crud(self):
        s=Store(':memory:'); s.save('B','2026-12-20'); s.save('A','2026-12-15')
        self.assertEqual([r[1] for r in s.rows()],['A','B'])
        i=s.rows()[0][0]; s.save('C','2026-12-16',i); s.toggle(i)
        self.assertEqual(s.rows()[-1][1:],('C','2026-12-16',1)); s.delete(i)
        self.assertEqual(len(s.rows()),1); s.db.close()
    def test_validation(self):
        s=Store(':memory:')
        with self.assertRaises(ValueError): s.save('','2026-12-15')
        with self.assertRaises(ValueError): s.save('A','bad')
        s.db.close()

    def test_persistence(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'tasks.db'
            s = Store(path)
            s.save('  Задача  ', '2026-12-24')
            s.close()
            s = Store(path)
            self.assertEqual(s.rows()[0][1:], ('Задача', '2026-12-24', 0))
            s.close()

    def test_toggle_and_ties(self):
        s = Store(':memory:')
        try:
            s.save('A', '2026-12-24')
            s.save('B', '2026-12-24')
            i = s.rows()[0][0]
            s.toggle(i)
            self.assertEqual(s.rows()[0][1], 'B')
            s.toggle(i)
            self.assertEqual(s.rows()[0][1], 'A')
            with self.assertRaises(ValueError):
                s.save('A', '2026-02-30')
        finally:
            s.close()
