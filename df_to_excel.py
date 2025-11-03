import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side
from openpyxl.styles.numbers import FORMAT_NUMBER_00

# ---------- 1. Create fake data ----------
cols = ["Book"] + [f"Col{i}" for i in range(2, 11)]

df1 = pd.DataFrame({
    "Book": [f"Book {i+1}" for i in range(3)],
    **{c: [1000.12, -500.45, 300.67] for c in cols[1:]}
})
df2 = pd.DataFrame({
    "Book": [f"Book {i+1}" for i in range(4)],
    **{c: [200.45, 0.0, -120.89, 75.25] for c in cols[1:]}
})
df3 = pd.DataFrame({
    "Book": [f"Book {i+1}" for i in range(5)],
    **{c: [0.0, -50.12, 0.0, 150.34, 0.0] for c in cols[1:]}
})

# ---------- 2. Initialize workbook ----------
wb = Workbook()
ws = wb.active
ws.title = "Trading_PnL"

# Styles
header_font = Font(bold=True)
center_align = Alignment(horizontal="center")
number_fmt = "#,##0.00;[Red](#,##0.00)"
thin_border = Border(left=Side(style="thin"),
                     right=Side(style="thin"),
                     top=Side(style="thin"),
                     bottom=Side(style="thin"))
separator_border = Border(bottom=Side(style="medium"))  # horizontal separator
vertical_border = Border(right=Side(style="medium"))    # for first column

# Keep track of sum rows for total sum calculation
sum_rows = []

# ---------- 3. Helper function ----------
def write_table(ws, df, start_row, show_header=True, hide_zeros=False):
    """Write df to ws starting at start_row. Returns next empty row."""
    current_row = start_row

    # Header
    if show_header:
        for col_idx, col_name in enumerate(df.columns, 1):
            cell = ws.cell(row=current_row, column=col_idx, value=col_name)
            cell.font = header_font
            cell.alignment = center_align
            cell.border = thin_border
        current_row += 1

    # Data
    for _, row in df.iterrows():
        for col_idx, value in enumerate(row, 1):
            if col_idx == 1:  # Book column
                cell_value = str(value)
                fmt = None
            else:
                if hide_zeros and abs(value) < 1e-9:
                    cell_value = None
                else:
                    cell_value = value
                fmt = number_fmt
            cell = ws.cell(row=current_row, column=col_idx, value=cell_value)
            if fmt:
                cell.number_format = fmt
            cell.border = thin_border
        # Add vertical border on right side of Book column
        ws.cell(row=current_row, column=1).border = Border(
            right=Side(style="medium"),
            top=Side(style="thin"),
            bottom=Side(style="thin"),
            left=Side(style="thin")
        )
        current_row += 1

    # Sum row
    sum_row = current_row
    ws.cell(row=sum_row, column=1, value="Sum").font = header_font
    ws.cell(row=sum_row, column=1).border = vertical_border
    for col_idx in range(2, len(df.columns) + 1):
        col_letter = chr(64 + col_idx)
        start_data = start_row + (1 if show_header else 0)
        end_data = current_row - 1
        formula = f"=SUM({col_letter}{start_data}:{col_letter}{end_data})"
        cell = ws.cell(row=sum_row, column=col_idx, value=formula)
        cell.number_format = number_fmt
        cell.font = header_font
        cell.border = thin_border

    sum_rows.append(sum_row)

    # Draw horizontal separator below the sum row
    for col_idx in range(1, len(df.columns) + 1):
        ws.cell(row=sum_row, column=col_idx).border = Border(
            bottom=Side(style="medium"),
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin")
        )

    current_row += 2  # leave blank line
    return current_row


# ---------- 4. Write tables ----------
next_row = 1
next_row = write_table(ws, df1, next_row, show_header=True)
next_row = write_table(ws, df2, next_row, show_header=False)
next_row = write_table(ws, df3, next_row, show_header=False, hide_zeros=True)

# ---------- 5. Write Total Sum ----------
ws.cell(row=next_row, column=1, value="Total Sum").font = Font(bold=True)
ws.cell(row=next_row, column=1).border = vertical_border

for col_idx in range(2, len(cols) + 1):
    col_letter = chr(64 + col_idx)
    sum_refs = [f"{col_letter}{r}" for r in sum_rows]
    formula = f"=SUM({','.join(sum_refs)})"
    cell = ws.cell(row=next_row, column=col_idx, value=formula)
    cell.number_format = number_fmt
    cell.font = Font(bold=True)
    cell.border = thin_border

# Draw bottom separator for the final total
for col_idx in range(1, len(cols) + 1):
    ws.cell(row=next_row, column=col_idx).border = Border(
        bottom=Side(style="medium"),
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin")
    )

# ---------- 6. Auto-fit column widths ----------
for col in ws.columns:
    max_len = 0
    col_letter = col[0].column_letter
    for cell in col:
        val = str(cell.value) if cell.value is not None else ""
        max_len = max(max_len, len(val))
    ws.column_dimensions[col_letter].width = max_len + 2

# ---------- 7. Save ----------
wb.save("Trading_PnL_Report.xlsx")
print("✅ Excel export completed → Trading_PnL_Report.xlsx")
