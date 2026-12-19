"""Local synthetic fixtures only; never connects to production."""
import importlib.util
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/odoo/migration.py'
spec = importlib.util.spec_from_file_location('migration', SCRIPT)
migration = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = migration
spec.loader.exec_module(migration)


class MigrationTests(unittest.TestCase):
    def test_firestore_types_are_preserved_or_rejected(self):
        value = {'mapValue': {'fields': {
            'price': {'doubleValue': 123.45},
            'ids': {'arrayValue': {'values': [{'integerValue': '9007199254740993'}]}},
            'none': {'nullValue': None},
        }}}
        self.assertEqual(migration.decode_value(value), {
            'price': 123.45, 'ids': [9007199254740993], 'none': None})
        with self.assertRaises(ValueError):
            migration.decode_value({'referenceValue': 'unresolved/reference'})

    def test_plan_does_not_infer_price_or_import_without_review(self):
        data = {'productos': [{'id': 'p1', 'nombre': 'Prueba', 'familia': 'Secos',
                              'costo': 123.45, 'esUnidad': False}],
                'familias': ['Secos'], 'clientes': [],
                'listas': [{'id': 'l1', 'nombre': 'Lista', 'columnas': ['100g', '500g']}],
                'pres_manuales': {'l1_p1_100g': '125g'},
                'precios_manuales': {'l1_p1_100g': 200}}
        rows = migration.review_rows(data)
        product = next(row for row in rows if row['kind'] == 'product')
        self.assertEqual(product['decision'], 'pending')
        self.assertEqual(product['payload']['costo'], 123.45)
        self.assertEqual(data['pres_manuales']['l1_p1_100g'], '125g')
        self.assertFalse(any(row['kind'] in ('stock', 'invoice', 'sale') for row in rows))

    def test_duplicate_ids_fail_instead_of_overwriting(self):
        data = {'productos': [{'id': 'same'}, {'id': 'same'}]}
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            migration.review_rows(data)

    def test_history_is_counted_but_not_turned_into_transactions(self):
        data = {'productos': [], 'clientes': [], 'listas': [], 'familias': [],
                'ventas': [{'id': 'v1', 'total': 100}],
                'historial_consignacion': [{'id': 'h1'}], 'gastos': [{'id': 'g1'}]}
        report = migration.inspect(data)
        self.assertEqual(report['counts']['ventas'], 1)
        self.assertEqual(migration.review_rows(data), [])

    def test_source_is_not_mutated(self):
        import copy
        data = {'productos': [{'id': 'p1', 'nombre': 'Prueba', 'esUnidad': True,
                              'costo': 500, 'costoReal': 300}]}
        previous = copy.deepcopy(data)
        migration.review_rows(data)
        self.assertEqual(data, previous)


if __name__ == '__main__':
    unittest.main()
