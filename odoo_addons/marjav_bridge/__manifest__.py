{
    'name': 'MarJav — puente y operación',
    'version': '19.0.2.0.0',
    'license': 'LGPL-3',
    'author': 'MarJav',
    'depends': ['contacts', 'stock', 'sale_management', 'purchase', 'mrp', 'web'],
    'data': ['security/ir.model.access.csv', 'security/rules.xml', 'views/migration.xml', 'views/marjav_ops.xml'],
    'application': True,
    'installable': True,
}
