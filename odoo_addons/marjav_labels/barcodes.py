"""Strict XLSX/EAN helpers; no guessed codes or network access."""
import io
import re
import unicodedata
import zipfile
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree

NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def normalise_name(value):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD', value)
                           if not unicodedata.combining(c)).casefold().split())


def validate_ean13(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{13}', value):
        raise ValueError('El código debe contener exactamente 13 dígitos, conservando ceros iniciales.')
    expected = (-sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(value[:12]))) % 10
    if expected != int(value[-1]):
        raise ValueError('El dígito verificador EAN-13 es incorrecto; no se modifica automáticamente.')
    return value


def read_workbook(raw):
    if len(raw) > 2_000_000:
        raise ValueError('El archivo excede 2 MB.')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if len(archive.infolist()) > 1000 or sum(i.file_size for i in archive.infolist()) > 20_000_000:
            raise ValueError('Libro demasiado grande.')
        strings = []
        if 'xl/sharedStrings.xml' in archive.namelist():
            strings = [''.join(node.itertext()) for node in ElementTree.fromstring(
                archive.read('xl/sharedStrings.xml')).findall('s:si', NS)]
        sheet = ElementTree.fromstring(archive.read('xl/worksheets/sheet1.xml'))
        rows, seen = [], set()
        for index, row in enumerate(sheet.findall('s:sheetData/s:row', NS)):
            cells = {}
            for cell in row.findall('s:c', NS):
                column = re.sub(r'[0-9]', '', cell.get('r', ''))
                if column not in ('A', 'B'):
                    continue
                if cell.find('s:f', NS) is not None:
                    raise ValueError('No se admiten fórmulas en productos o códigos.')
                kind = cell.get('t')
                node = cell.find('s:v', NS)
                value = node.text if node is not None and node.text else ''
                if kind == 's': value = strings[int(value)]
                elif kind == 'inlineStr':
                    value = ''.join(cell.find('s:is', NS).itertext())
                elif column == 'B' and value:
                    try:
                        number = Decimal(value)
                        if not number.is_finite() or number != number.to_integral_value():
                            raise ValueError('Código numérico no entero.')
                        value = str(int(number))
                    except InvalidOperation as exc:
                        raise ValueError('Código numérico inválido.') from exc
                cells[column] = value.strip()
            if index == 0:
                if normalise_name(cells.get('A', '')) != 'producto' or normalise_name(cells.get('B', '')) != 'codigo ean-13':
                    raise ValueError('Encabezados esperados: Producto / Código EAN-13.')
                continue
            if not any(cells.values()): continue
            if not cells.get('A'): raise ValueError('Producto sin nombre.')
            code = validate_ean13(cells.get('B', ''))
            if code in seen: raise ValueError('Código duplicado dentro del Excel.')
            seen.add(code)
            rows.append({'name': cells['A'], 'barcode': code})
        if not rows: raise ValueError('El libro no contiene productos con códigos.')
        return rows


def barcode_bars(code):
    validate_ean13(code)
    from reportlab.graphics.barcode.eanbc import Ean13BarcodeWidget
    widget = Ean13BarcodeWidget(code, humanReadable=False, barWidth=1,
                                barHeight=60, quiet=False)
    # ReportLab versions disagree on numeric lquiet/rquiet validation.
    # Render the 95 symbol modules and add the standard 11/7-module margins.
    return [[11 + round(shape.x), round(shape.width)] for shape in widget.draw().contents
            if getattr(shape, 'fillColor', None) is not None]
