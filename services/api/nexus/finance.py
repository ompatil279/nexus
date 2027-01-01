"""Hypothetical INR cash flows. Formula construction uses only fixed references."""

from io import BytesIO
from typing import Annotated, Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Amount = Annotated[int, Field(ge=0, le=10**10)]


class Assumptions(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=60,
            pattern=r"^[^\x00-\x1f]+$",
        ),
    ]
    opening: int = Field(ge=-(10**10), le=10**10)
    receipts: Amount
    fixed: Amount
    hires: int = Field(ge=0, le=10000)
    salary: Amount


def forecast(a: Assumptions) -> dict[str, Any]:
    cost = a.hires * a.salary
    change = a.receipts - a.fixed - cost
    months = [a.opening + change * m for m in range(1, 13)]
    return {
        "monthly": months,
        "change": change,
        "runway": 0 if a.opening <= 0 else a.opening / -change if change < 0 else None,
        "sensitivity": [
            months[-1] - 12 * cost * i / 100 for i in (-20, -10, 0, 10, 20)
        ],
    }


def label(value: str) -> str:
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


currency = "#,##0;[Red](#,##0);0"


def design(sheet: Any, title: str, columns: list[str], widths: list[int]) -> None:
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "B5"
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(columns))
    sheet["A1"] = title
    sheet["A1"].font = Font(name="Calibri", size=16, bold=True, color="FFFFFF")
    sheet["A1"].fill = PatternFill("solid", fgColor="15233D")
    sheet.row_dimensions[1].height = 33
    sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(columns))
    sheet["A2"] = "PROJECTION   /   INR   •   Hypothetical monthly cash flows"
    sheet["A2"].font = Font(color="5541A8", bold=True)
    sheet.row_dimensions[4].height = 25
    for col, name in enumerate(columns, 1):
        sheet.column_dimensions[get_column_letter(col)].width = widths[col - 1]
        cell = sheet.cell(4, col, name)
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="5843AF")
        cell.alignment = Alignment(vertical="center")


def workbook(a: Assumptions) -> bytes:
    book = Workbook()
    inputs = book.active
    inputs.title = "Inputs"
    cash = book.create_sheet("Cash flow")
    stress = book.create_sheet("Sensitivity")
    design(
        inputs,
        "01    /    Planning assumptions",
        ["Assumption", "Editable value", "How it is used"],
        [28, 26, 55],
    )
    values = [
        ("Scenario", label(a.name), "Blue cells are editable."),
        ("Opening cash", a.opening, "Balance before the first month."),
        ("Monthly receipts", a.receipts, "Constant cash collected each month."),
        ("Other monthly costs", a.fixed, "Excludes the new hires listed below."),
        ("Hires", a.hires, "All hires start in month one."),
        ("Cost per hire", a.salary, "Monthly cost per new hire, including benefits."),
    ]
    for i, row in enumerate(values, 5):
        inputs.append(row)
        cell = inputs[f"B{i}"]
        cell.fill = PatternFill("solid", fgColor="E9F4FF")
        cell.font = Font(bold=True, color="155DA0")
        inputs.row_dimensions[i].height = 23
        if i > 5:
            cell.number_format = currency
            validation = DataValidation(
                type="whole",
                operator="between",
                formula1=str(-(10**10) if i == 6 else 0),
                formula2=str(10000 if i == 9 else 10**10),
                showErrorMessage=True,
            )
            validation.error = "Enter a whole number in range."
            inputs.add_data_validation(validation)
            validation.add(cell)
    inputs["A12"] = "Opening runway (months)"
    inputs["B12"] = '=IF(B6<=0,0,IF(B8+B9*B10<=B7,"No burn",B6/(B8+B9*B10-B7)))'
    inputs["B12"].number_format = "0.00"
    inputs["C12"] = "Opening cash divided by constant positive monthly burn."
    design(
        cash,
        "02    /    Monthly cash flow",
        [
            "Month",
            "Opening",
            "Receipts",
            "Fixed costs",
            "Hiring costs",
            "Net change",
            "Closing",
            "Runway left",
        ],
        [12, 20, 19, 19, 19, 19, 20, 18],
    )
    for i in range(5, 17):
        cash.append(
            [
                i - 4,
                "=Inputs!B6" if i == 5 else f"=G{i - 1}",
                "=Inputs!$B$7",
                "=Inputs!$B$8",
                "=Inputs!$B$9*Inputs!$B$10",
                f"=C{i}-D{i}-E{i}",
                f"=B{i}+F{i}",
                f'=IF(G{i}<=0,0,IF(F{i}>=0,"No burn",G{i}/-F{i}))',
            ]
        )
        for c in cash[i][1:]:
            c.number_format = currency
        cash[f"H{i}"].number_format = "0.00"
        cash[f"G{i}"].fill = PatternFill("solid", fgColor="DFF6F3")
    design(
        stress,
        "03    /    Hiring cost sensitivity",
        ["Cost change", "Monthly cost per hire", "Month 12 cash"],
        [21, 28, 27],
    )
    for i, rate in enumerate((-0.2, -0.1, 0, 0.1, 0.2), 5):
        stress.append(
            [
                rate,
                f"=Inputs!$B$10*(1+A{i})",
                f"=Inputs!$B$6+12*(Inputs!$B$7-Inputs!$B$8-Inputs!$B$9*B{i})",
            ]
        )
        stress[f"A{i}"].number_format = "0%"
        stress[f"B{i}"].number_format = stress[f"C{i}"].number_format = currency
    for sheet, chart, col, end, anchor, title in [
        (cash, LineChart(), 7, 16, "A19", "Projected closing cash by month"),
        (stress, BarChart(), 3, 9, "A12", "Month 12 cash by cost change"),
    ]:
        chart.title = title
        chart.y_axis.title = "INR"
        chart.legend = None
        chart.add_data(
            Reference(sheet, min_col=col, min_row=4, max_row=end), titles_from_data=True
        )
        chart.set_categories(Reference(sheet, min_col=1, min_row=5, max_row=end))
        sheet.add_chart(chart, anchor)
    out = BytesIO()
    book.save(out)
    return out.getvalue()
