"""Read local Oracle column exports into an in-memory catalog."""
import argparse
import csv
from pathlib import Path
from typing import NamedTuple
from zipfile import BadZipFile, ZipFile

XLSX_BYTES = 64 * 1024 * 1024

FIELDS = 'OWNER TABLE_NAME COLUMN_NAME DATA_TYPE NULLABLE'.split()


class Column(NamedTuple):
    data_type: str
    nullable: bool


def parse_rows(rows):
    catalog = {}
    indices = None
    for number, row in enumerate(rows, 1):
        values = ['' if x is None else str(x).strip() for x in row]
        if not any(values):
            continue
        if indices is None:
            header = [x.upper() for x in values]
            for field in FIELDS:
                if header.count(field) != 1:
                    raise ValueError(f'Row {number}: expected exactly one {field} header')
            indices = [header.index(field) for field in FIELDS]
            continue
        if len(values) != len(header):
            raise ValueError(f'Row {number}: unexpected field count')
        for name, i in zip(FIELDS, indices):
            if not isinstance(row[i], str) or not values[i] or values[i].startswith('='):
                raise ValueError(f'Row {number}: expected plain text for {name}')
        owner, table, column, dtype, flag = (values[i] for i in indices)
        if flag.upper() not in ('Y', 'N'):
            raise ValueError(f'Row {number}: NULLABLE must be Y or N')
        key = owner, table, column
        if key in catalog:
            raise ValueError(f'Row {number}: duplicate column')
        catalog[key] = Column(dtype, flag.upper() == 'Y')
    if not catalog:
        raise ValueError('No column records found')
    return catalog


def bounded_rows(sheet):
    max_rows, max_columns, max_cells = 200001, 128, 2000000
    rows, columns = sheet.max_row or 0, sheet.max_column or 0
    if rows > max_rows or columns > max_columns or rows * columns > max_cells:
        raise ValueError('Worksheet dimensions exceed import limits. Export only the required fields as CSV.')
    cells = 0
    for number, row in enumerate(sheet.iter_rows(values_only=True), 1):
        cells += len(row)
        if number > max_rows or len(row) > max_columns or cells > max_cells:
            raise ValueError('Worksheet exceeds import limits. Export a smaller schema as CSV.')
        yield row


def load_metadata(path):
    path = Path(path)
    if path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as stream:
            first = next((line for line in stream if line.strip()), '')
            stream.seek(0)
            delimiter = max(',;\t', key=first.count)
            return parse_rows(csv.reader(stream, delimiter=delimiter, strict=True))
    if path.suffix.lower() != '.xlsx':
        raise ValueError('Expected .csv or .xlsx')
    try:
        with ZipFile(path) as archive:
            if sum(item.file_size for item in archive.infolist()) > XLSX_BYTES:
                raise ValueError('Workbook exceeds the expanded size limit. Export a smaller schema as CSV.')
    except BadZipFile as exc:
        raise ValueError('Invalid XLSX file.') from exc
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise ValueError('Excel support requires openpyxl. Run python3 -m pip install openpyxl') from exc
    try:
        book = load_workbook(path, read_only=True, data_only=False, keep_links=False)
        try:
            if not book.worksheets:
                raise ValueError('No worksheet found')
            sheet = book.worksheets[0]
            return parse_rows(bounded_rows(sheet))
        finally:
            book.close()
    except (ValueError, OSError):
        raise
    except Exception as exc:
        raise ValueError('Cannot read XLSX workbook') from exc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    try:
        columns = load_metadata(parser.parse_args().file)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f'Schemas: {len({k[0] for k in columns})}, '
          f'tables: {len({k[:2] for k in columns})}, '
          f'columns: {len(columns)}, nullable: {sum(c.nullable for c in columns.values())}')
