"""Thermal label composition shared by draft previews and frozen print jobs."""
import base64
from datetime import date
import io
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

SCALE = 203 / 25.4


def validate_design(design, cell_width_mm=22):
    limits = {'logo_width_mm': (2, cell_width_mm - 1.5), 'logo_height_mm': (1, 10),
              'date_font_mm': (1, 3), 'barcode_height_mm': (5, 15), 'spacing_mm': (0, 2)}
    reference = design.get('template') == 'reference'
    if reference: limits['product_font_mm'] = (1, 3)
    for name, (low, high) in limits.items():
        value = design.get(name)
        if not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError('Tamaño fuera de rango. Revisá ancho/alto del logo, fecha, barras y separación.')
    try:
        if design.get('date') or not reference: date.fromisoformat(design['date'])
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError('Indicá una fecha de impresión/embolsado válida.') from exc
    logo = round(design['logo_height_mm'] * SCALE)
    if reference: logo = max(logo, round(design['product_font_mm'] * SCALE) + 2)
    font = round(design['date_font_mm'] * SCALE)
    bars = round(design['barcode_height_mm'] * SCALE)
    spacing = round(design['spacing_mm'] * SCALE)
    heights = [logo, font + 2, bars] + ([14] if design.get('show_barcode_text', True) else [])
    total = sum(heights) + spacing * (len(heights) - 1) + 12
    if total > 160:
        raise ValueError('El diseño supera los 20 mm de alto. Reducí logo, texto, barras o separación.')
    return heights, spacing, total


def _font(size):
    path = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default()


def load_logo(raw):
    if not raw:
        return None
    try:
        data = base64.b64decode(raw, validate=True)
        if len(data) > 2_000_000:
            raise ValueError('Logo demasiado grande.')
        with Image.open(io.BytesIO(data)) as source:
            if source.width * source.height > 2_000_000:
                raise ValueError('Logo demasiado grande.')
            image = source.convert('RGBA')
        white = Image.new('RGBA', image.size, 'white')
        white.alpha_composite(image)
        return white.convert('RGB')
    except (ValueError, UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError('Usá un logo PNG o JPG válido, de hasta 2 MB y 2 millones de píxeles.') from exc


def render_brand_row(labels, layout):
    design = layout['design']
    heights, spacing, total = validate_design(design, layout['cell_width_mm'])
    logo = load_logo(design.get('logo'))
    image = Image.new('RGB', (384, 160), 'white')
    draw = ImageDraw.Draw(image)
    date_font = _font(round(design['date_font_mm'] * SCALE))
    number_font = _font(12)
    reference = design.get('template') == 'reference'
    date_text = date.fromisoformat(design['date']).strftime('%d/%m/%Y') if design.get('date') else ''
    columns = layout['columns']
    cell_mm = layout['cell_width_mm']
    total_mm = columns * cell_mm + (columns - 1) * layout['gap_mm']
    for column, label in enumerate(labels):
        if label is None:
            continue
        left = round(((50 - total_mm) / 2 + column * (cell_mm + layout['gap_mm'])) * SCALE - 8)
        x = max(0, left)
        width = min(384, left + round(cell_mm * SCALE)) - x
        y = (160 - total) // 2 + 6
        logo_width = min(round(design['logo_width_mm'] * SCALE), round((width - 12) * .42) if reference else width - 12)
        logo_center = x + 6 + logo_width / 2 if reference else x + width / 2
        if logo is not None:
            stamp = logo.copy()
            stamp.thumbnail((logo_width, heights[0]), Image.Resampling.LANCZOS)
            stamp = stamp.convert('L').point(lambda value: 0 if value < 170 else 255).convert('RGB')
            logo_x = round(logo_center - stamp.width / 2) if reference else x + (width - stamp.width) // 2
            image.paste(stamp, (logo_x, y + (heights[0] - stamp.height) // 2))
        else:
            size = heights[0]
            font = _font(size)
            while size > 6 and draw.textlength('MarJav', font=font) > logo_width:
                size -= 1
                font = _font(size)
            bounds = draw.textbbox((0, 0), 'MarJav', font=font)
            draw.text((logo_center - draw.textlength('MarJav', font=font) / 2,
                       y + (heights[0] - (bounds[3] - bounds[1])) / 2 - bounds[1]), 'MarJav', font=font, fill='black')
        if reference:
            title_font = _font(round(design['product_font_mm'] * SCALE))
            title_x = x + 6 + logo_width + 4
            title_width = x + width - 6 - title_x
            words = label.get('name','').split(); lines = []; current = ''
            for word in words:
                candidate = (current + ' ' + word).strip()
                if current and draw.textlength(candidate,font=title_font) > title_width:
                    lines.append(current); current = word
                else: current = candidate
            if current: lines.append(current)
            step = round(design['product_font_mm'] * SCALE) + 2
            lines = lines[:max(1,min(2,heights[0] // step))]
            for index,text in enumerate(lines):
                while text and draw.textlength(text,font=title_font) > title_width: text = text[:-1]
                bounds = draw.textbbox((0,0),text,font=title_font)
                draw.text((title_x,y + (heights[0] - len(lines)*step)//2 + index*step - bounds[1]),
                          text,font=title_font,fill='black')
            expiry = label.get('date') or design.get('date')
            date_text = 'venc ' + (date.fromisoformat(expiry).strftime('%d/%m/%y') if expiry else '—/—/—')
        y += heights[0] + spacing
        bounds = draw.textbbox((0, 0), date_text, font=date_font)
        draw.text((x + (width - draw.textlength(date_text, font=date_font)) / 2, y - bounds[1]),
                  date_text, font=date_font, fill='black')
        y += heights[1] + spacing
        standard = design.get('ean13_style') == 'standard'
        module = (width - 12) / 113 if standard else max(1, (width - 12) // 113)
        origin = x + (width - 113 * module) / 2 if standard else x + (width - 113 * module) // 2
        for start, length in label['bars']:
            guard = standard and start in (11,13,57,59,103,105)
            extension = round(5 * module) if guard and design.get('show_barcode_text', True) else 0
            draw.rectangle((round(origin + start * module), y, round(origin + (start + length) * module) - 1,
                            y + heights[2] - 1 + extension), fill='black')
        if design.get('show_barcode_text', True):
            y += heights[2] + spacing
            bounds = draw.textbbox((0, 0), label['barcode'], font=number_font)
            if standard:
                for text, center in ((label['barcode'][0], 5), (label['barcode'][1:7],35), (label['barcode'][7:],82)):
                    draw.text((origin + center * module - draw.textlength(text,font=number_font)/2,
                               y - bounds[1]),text,font=number_font,fill='black')
            else:
                draw.text((x + (width - draw.textlength(label['barcode'], font=number_font)) / 2,
                           y - bounds[1]), label['barcode'], font=number_font, fill='black')
    stream = io.BytesIO()
    image.save(stream, 'PNG', dpi=(203, 203))
    return stream.getvalue()
