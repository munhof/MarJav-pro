"""Inspect a private Firestore REST export; never connects to or writes a database.

Usage: python migration.py EXPORT --output PRIVATE_DIRECTORY
Outputs a review bundle with the unchanged source plus a sanitized summary.
The bundle contains private business data and must not be committed.
"""

import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path


def decode_value(value):
    if len(value) != 1:
        raise ValueError('Expected one Firestore type')
    kind, data = next(iter(value.items()))
    if kind == 'mapValue':
        return {key: decode_value(item) for key, item in data.get('fields', {}).items()}
    if kind == 'arrayValue':
        return [decode_value(item) for item in data.get('values', [])]
    if kind == 'integerValue':
        return int(data)
    if kind == 'doubleValue':
        number = float(data)
        if not math.isfinite(number):
            raise ValueError('Non-finite number')
        return number
    if kind in ('stringValue', 'booleanValue', 'nullValue'):
        return data
    # Timestamp/reference/bytes/geopoint require an explicit mapping. Preserve
    # them in the original typed backup, never silently coerce their meaning.
    raise ValueError('Unsupported Firestore type: ' + kind)


def inspect(data):
    counts = {key: len(value) for key, value in sorted(data.items())
              if isinstance(value, (list, dict))}
    products = data.get('productos', [])
    product_ids = {str(item.get('id')) for item in products}
    clients = {str(item.get('id')) for item in data.get('clientes', [])}
    stock = data.get('stock_consignacion', {})
    return {
        'counts': counts,
        'unit_products': sum(item.get('esUnidad') is True for item in products),
        'products_with_distinct_real_cost': sum('costoReal' in item for item in products),
        'stock_unknown_clients': sum(str(key) not in clients for key in stock),
        'stock_unknown_products': sum(str(key) not in product_ids
                                      for lines in stock.values() for key in lines),
        'requires_review': True,
        'commercial_transactions_to_create': 0,
    }


def review_rows(data):
    rows = []
    for collection, kind in (('familias', 'category'), ('productos', 'product'),
                             ('clientes', 'contact'), ('listas', 'pricelist')):
        seen = set()
        for item in data.get(collection, []):
            identifier = item if kind == 'category' else item.get('id')
            if not isinstance(identifier, (str, int)) or not str(identifier).strip():
                raise ValueError('Missing identifier in ' + collection)
            identifier = str(identifier)
            if identifier in seen:
                raise ValueError('Duplicate identifier in ' + collection)
            seen.add(identifier)
            payload = {'nombre': item} if kind == 'category' else copy.deepcopy(item)
            rows.append({'kind': kind, 'source_id': identifier,
                         'decision': 'pending', 'payload': payload})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    raw = args.export.read_bytes()
    document = json.loads(raw)
    data = decode_value({'mapValue': {'fields': document['fields']}})
    bundle = {'schema_version': 1, 'source_sha256': hashlib.sha256(raw).hexdigest(),
              'source_name': document.get('name'), 'source_update_time': document.get('updateTime'),
              'summary': inspect(data), 'rows': review_rows(data), 'source': data}
    args.output.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name, content in (('review-bundle.json', bundle), ('summary.json', bundle['summary'])):
        path = args.output / name
        with path.open('x', encoding='utf-8') as stream:
            json.dump(content, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
    print(json.dumps(bundle['summary'], ensure_ascii=False))


if __name__ == '__main__':
    main()
