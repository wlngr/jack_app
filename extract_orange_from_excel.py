# Extract orange-highlighted customer names from an Excel sheet.
# Usage: python extract_orange_from_excel.py input.xlsx "Sheet1" A > orange_customers.csv
# (Assumes customer names are in column A; tweak the column letter if needed.)
import sys
from openpyxl import load_workbook

if len(sys.argv) < 4:
    print("Usage: python extract_orange_from_excel.py <file.xlsx> <sheet-name> <column-letter>", file=sys.stderr)
    sys.exit(1)

path, sheet_name, col = sys.argv[1], sys.argv[2], sys.argv[3].upper()

wb = load_workbook(path, data_only=True)
ws = wb[sheet_name]

def is_orange(cell):
    fill = cell.fill
    if not fill or fill.fgColor is None:
        return False
    rgb = None
    if fill.fgColor.type == 'rgb':
        rgb = fill.fgColor.rgb  # e.g., 'FFFFC000'
    elif fill.start_color is not None and fill.start_color.type == 'rgb':
        rgb = fill.start_color.rgb
    if not rgb:
        return False
    rgb = rgb.upper()
    # Common oranges (Excel theme/orange): FFC000, FFFFCC00, FFF4B084, etc.
    return rgb.endswith("C000") or rgb in {"FFFFC000", "FFCC9900", "FFFF9900", "FFF4B084"}

names = set()
for row in ws.iter_rows(min_row=1):
    cell = row[ord(col) - ord('A')]
    if is_orange(cell):
        val = (cell.value or "").strip()
        if val:
            names.add(val)

for n in sorted(names):
    print(n)
