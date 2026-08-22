"""Builds the month's deliverables: the workbook, the commentary and the readout deck.

The workbook keeps its arithmetic as formulas rather than as values written by Python, so
a reviewer can change a number in the detail and watch the summary move. That is the point
of sending a spreadsheet rather than a PDF.
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches, Pt

import reconcile

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "outputs" / "packs"

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(name="Arial", bold=True, color="FFFFFF", size=10)
BODY_FONT = Font(name="Arial", size=10)
BREACH_FILL = PatternFill("solid", fgColor="FFC7CE")
BREACH_FONT = Font(name="Arial", size=10, color="9C0006")

MONEY = "#,##0.00;(#,##0.00);-"
PERCENT = "0.0%"


def write_sheet(sheet, header, rows, widths, number_formats):
    sheet.append(header)
    for cell in sheet[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for row in rows:
        sheet.append(row)

    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width

    for column, fmt in number_formats.items():
        for cell in sheet[column][1:]:
            cell.number_format = fmt

    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            if cell.font is None or cell.font.color is None:
                cell.font = BODY_FONT
            elif cell.font.color.rgb != "FF9C0006":
                cell.font = BODY_FONT

    sheet.freeze_panes = "A2"
    sheet.row_dimensions[1].height = 28


def build_workbook(month, tie, exposures, exceptions, variance, limits, path):
    book = Workbook()

    summary = book.active
    summary.title = "Summary"
    limit_by_entity = limits.set_index("entity_id")["limit_amount"].to_dict()
    names = (exposures.drop_duplicates("entity_id").set_index("entity_id")["entity_name"]
             .to_dict())

    rows = []
    for r in tie.itertuples():
        rows.append([r.entity_id, names.get(r.entity_id, "not in detail"),
                     r.detail_total, r.summary_total, None,
                     limit_by_entity.get(r.entity_id), None])
    write_sheet(summary,
                ["Entity", "Name", "Detail total", "Summary total", "Difference",
                 "Aggregate limit", "Utilisation"],
                rows, [12, 30, 18, 18, 18, 18, 13],
                {"C": MONEY, "D": MONEY, "E": MONEY, "F": MONEY, "G": PERCENT})

    last = summary.max_row
    for row in range(2, last + 1):
        summary[f"E{row}"] = f"=C{row}-D{row}"
        summary[f"G{row}"] = f'=IFERROR(C{row}/F{row},"")'
    total_row = last + 1
    summary[f"B{total_row}"] = "Portfolio"
    summary[f"C{total_row}"] = f"=SUM(C2:C{last})"
    summary[f"D{total_row}"] = f"=SUM(D2:D{last})"
    summary[f"E{total_row}"] = f"=SUM(E2:E{last})"
    summary[f"F{total_row}"] = f"=SUM(F2:F{last})"
    for column in "BCDEF":
        summary[f"{column}{total_row}"].font = Font(name="Arial", bold=True, size=10)
        summary[f"{column}{total_row}"].number_format = MONEY
    summary[f"B{total_row}"].number_format = "General"

    summary.conditional_formatting.add(
        f"E2:E{last}",
        CellIsRule(operator="notBetween", formula=["-1", "1"], fill=BREACH_FILL,
                   font=BREACH_FONT))
    summary.conditional_formatting.add(
        f"G2:G{last}",
        CellIsRule(operator="greaterThan", formula=["1"], fill=BREACH_FILL, font=BREACH_FONT))
    summary[f"A{total_row + 2}"] = (
        "Difference is detail minus summary. Tie tolerance is 1.00, set in "
        "src/reconcile.py. Limits come from the monthly limit extract.")
    summary[f"A{total_row + 2}"].font = Font(name="Arial", size=9, italic=True)

    detail = book.create_sheet("Detail")
    detail_rows = [[r.entity_id, r.entity_name, r.facility_type, r.currency,
                    r.exposure_amount, r.as_of_date.date() if r.as_of_date is not None else None,
                    r.rating, r.exposure_amount_raw, r.entity_id_raw]
                   for r in exposures.itertuples()]
    write_sheet(detail,
                ["Entity", "Name", "Facility", "Ccy", "Exposure", "As of", "Rating",
                 "Amount as written", "Key as written"],
                detail_rows, [12, 30, 10, 7, 18, 12, 9, 20, 16],
                {"E": MONEY, "F": "yyyy-mm-dd"})
    if detail.max_row > 1:
        detail.conditional_formatting.add(
            f"E2:E{detail.max_row}",
            CellIsRule(operator="lessThan", formula=["0"], fill=BREACH_FILL,
                       font=BREACH_FONT))

    exception_sheet = book.create_sheet("Exceptions")
    exception_rows = [[r.control_id, r.control_name, r.entity_id, r.period,
                       str(r.observed_value), str(r.expected_value), r.severity]
                      for r in exceptions.itertuples()]
    write_sheet(exception_sheet,
                ["Control", "Control name", "Entity", "Period", "Observed", "Expected",
                 "Severity"],
                exception_rows, [10, 34, 12, 10, 34, 30, 10], {})
    if exception_sheet.max_row > 1:
        exception_sheet.conditional_formatting.add(
            f"G2:G{exception_sheet.max_row}",
            CellIsRule(operator="equal", formula=['"high"'], fill=BREACH_FILL,
                       font=BREACH_FONT))

    variance_sheet = book.create_sheet("Variance")
    variance_rows = [[r.entity_id, r.prior, r.current, None, r.pct_change,
                      r.like_for_like, r.added, r.removed, r.root_cause]
                     for r in variance.itertuples()]
    write_sheet(variance_sheet,
                ["Entity", "Prior month", "This month", "Change", "Change %",
                 "Like for like", "Facilities added", "Facilities removed", "Root cause"],
                variance_rows, [12, 18, 18, 18, 11, 18, 18, 18, 46],
                {"B": MONEY, "C": MONEY, "D": MONEY, "E": PERCENT, "F": MONEY, "G": MONEY,
                 "H": MONEY})
    for row in range(2, variance_sheet.max_row + 1):
        variance_sheet[f"D{row}"] = f"=C{row}-B{row}"
    if variance_sheet.max_row > 1:
        variance_sheet.conditional_formatting.add(
            f"E2:E{variance_sheet.max_row}",
            CellIsRule(operator="notBetween",
                       formula=[str(-reconcile.MOVEMENT_PCT), str(reconcile.MOVEMENT_PCT)],
                       fill=BREACH_FILL, font=BREACH_FONT))

    chart = BarChart()
    chart.title = f"Exposure by entity {month}"
    chart.y_axis.title = "Exposure"
    chart.height, chart.width = 8, 18
    chart.add_data(Reference(summary, min_col=3, min_row=1, max_row=last), titles_from_data=True)
    chart.set_categories(Reference(summary, min_col=1, min_row=2, max_row=last))
    summary.add_chart(chart, f"A{total_row + 4}")

    book.save(path)
    return path


def write_commentary(month, tie, exceptions, variance, results, path):
    breaches = variance[variance["breach"]]
    ties_broken = tie[~tie["ties"]]
    high = exceptions[exceptions["severity"] == "high"]
    failed = results[~results["passed"]]

    lines = [f"# Variance commentary {month}", ""]
    lines.append(f"{len(exceptions)} exceptions were raised by {len(failed)} of "
                 f"{len(results)} controls. {len(high)} carry a high severity and go back to "
                 f"the source team before the pack is signed.")
    lines.append("")
    lines.append(f"{len(ties_broken)} entities have detail that does not tie to the summary "
                 f"extract. The largest single break is "
                 f"{ties_broken['difference'].abs().max():,.2f} if there are any, and the "
                 f"portfolio-level difference is "
                 f"{(tie['detail_total'].sum() - tie['summary_total'].sum()):,.2f}.")
    lines.append("")
    lines.append("## Movements over threshold")
    lines.append("")
    if breaches.empty:
        lines.append("No entity moved more than "
                     f"{reconcile.MOVEMENT_PCT:.0%} and {reconcile.MOVEMENT_ABS:,.0f} "
                     "against the prior month.")
    else:
        lines.append("| Entity | Prior | This month | Change | Change % | Root cause |")
        lines.append("|---|---|---|---|---|---|")
        for r in breaches.itertuples():
            lines.append(f"| {r.entity_id} | {r.prior:,.0f} | {r.current:,.0f} | "
                         f"{r.change:,.0f} | {r.pct_change:+.1%} | {r.root_cause} |")
    lines.append("")
    lines.append("Root cause is read off the exception log rather than written by hand. A "
                 "movement with no other control against it is the one to look at, because "
                 "nothing in the data explains it and it is often the prior month's error "
                 "washing back out.")
    lines.append("")
    lines.append("## Controls that failed")
    lines.append("")
    for r in failed.itertuples():
        lines.append(f"- {r.control_id} {r.control_name}: {r.exception_count}")
    if failed.empty:
        lines.append("- none")
    lines.append("")
    path.write_text("\n".join(lines) + "\n")
    return path


def build_deck(month, exceptions, results, tie, variance, path):
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    navy = RGBColor(0x1F, 0x38, 0x64)
    grey = RGBColor(0x44, 0x44, 0x44)

    def title_box(slide, text, size=32):
        box = slide.shapes.add_textbox(Inches(0.7), Inches(0.5), Inches(11.9), Inches(1.0))
        frame = box.text_frame
        frame.text = text
        run = frame.paragraphs[0].runs[0]
        run.font.size = Pt(size)
        run.font.bold = True
        run.font.color.rgb = navy
        run.font.name = "Arial"

    blank = deck.slide_layouts[6]

    cover = deck.slides.add_slide(blank)
    title_box(cover, f"Monthly risk pack readout {month}", size=40)
    body = cover.shapes.add_textbox(Inches(0.7), Inches(2.0), Inches(11.9), Inches(4.0))
    frame = body.text_frame
    frame.word_wrap = True
    high = int((exceptions["severity"] == "high").sum())
    failed = int((~results["passed"]).sum())
    stats = [
        f"{len(exceptions)} exceptions raised, {high} of them high severity",
        f"{failed} of {len(results)} controls failed this month",
        f"{int((~tie['ties']).sum())} entities where detail does not tie to summary",
        f"{int(variance['breach'].sum())} movements over the 15 percent threshold",
    ]
    for index, line in enumerate(stats):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = line
        paragraph.runs[0].font.size = Pt(20)
        paragraph.runs[0].font.color.rgb = grey
        paragraph.runs[0].font.name = "Arial"
        paragraph.space_after = Pt(14)

    chart_slide = deck.slides.add_slide(blank)
    title_box(chart_slide, "Exceptions by control")
    counts = results[results["exception_count"] > 0].sort_values("exception_count",
                                                                 ascending=False)
    data = CategoryChartData()
    data.categories = list(counts["control_id"])
    data.add_series("Exceptions", tuple(int(v) for v in counts["exception_count"]))
    graphic = chart_slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.9), Inches(1.7),
        Inches(11.5), Inches(5.0), data)
    chart = graphic.chart
    chart.has_legend = False
    chart.plots[0].has_data_labels = True

    table_slide = deck.slides.add_slide(blank)
    title_box(table_slide, "High severity exceptions")
    high_rows = exceptions[exceptions["severity"] == "high"].head(12)
    columns = ["control_id", "entity_id", "observed_value", "expected_value"]
    shape = table_slide.shapes.add_table(len(high_rows) + 1, len(columns), Inches(0.7),
                                         Inches(1.7), Inches(11.9),
                                         Inches(0.4 * (len(high_rows) + 1)))
    table = shape.table
    for index, label in enumerate(["Control", "Entity", "Observed", "Expected"]):
        cell = table.cell(0, index)
        cell.text = label
        cell.text_frame.paragraphs[0].runs[0].font.size = Pt(13)
        cell.text_frame.paragraphs[0].runs[0].font.bold = True
    for row_index, r in enumerate(high_rows.itertuples(), start=1):
        for column_index, column in enumerate(columns):
            cell = table.cell(row_index, column_index)
            cell.text = str(getattr(r, column))
            cell.text_frame.paragraphs[0].runs[0].font.size = Pt(11)

    cause_slide = deck.slides.add_slide(blank)
    title_box(cause_slide, "Movements over threshold and what explains them")
    box = cause_slide.shapes.add_textbox(Inches(0.7), Inches(1.7), Inches(11.9), Inches(5.0))
    frame = box.text_frame
    frame.word_wrap = True
    breaches = variance[variance["breach"]]
    lines = [f"{r.entity_id}: {r.change:,.0f} ({r.pct_change:+.1%}), {r.root_cause}"
             for r in breaches.itertuples()] or ["No movement over threshold this month"]
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = line
        paragraph.runs[0].font.size = Pt(15)
        paragraph.runs[0].font.color.rgb = grey
        paragraph.runs[0].font.name = "Arial"
        paragraph.space_after = Pt(9)

    deck.save(path)
    return path


def verify_workbook(path):
    """Re-opens what was written. Formatting that was set but not saved looks identical
    to formatting that was never set at all until you go and look."""
    from openpyxl import load_workbook

    book = load_workbook(path)
    findings = {}
    for name in ("Summary", "Detail", "Exceptions", "Variance"):
        sheet = book[name]
        findings[name] = {
            "rows": sheet.max_row,
            "frozen": sheet.freeze_panes,
            "conditional_ranges": [str(r.sqref) for r in sheet.conditional_formatting],
            "widths_set": sum(1 for d in sheet.column_dimensions.values() if d.width),
            "header_font": sheet["A1"].font.name,
        }
    findings["Summary"]["formulas"] = [
        book["Summary"]["E2"].value, book["Summary"]["G2"].value]
    findings["Variance"]["formulas"] = [book["Variance"]["D2"].value]
    book.close()
    return findings


def build_month(month, ctx, exceptions, results, variance):
    PACKS.mkdir(parents=True, exist_ok=True)
    workbook = build_workbook(month, ctx["tie"], ctx["exposures"], exceptions, variance,
                              ctx["limits"], PACKS / f"risk_pack_{month}.xlsx")
    commentary = write_commentary(month, ctx["tie"], exceptions, variance, results,
                                  PACKS / f"variance_commentary_{month}.md")
    deck = build_deck(month, exceptions, results, ctx["tie"], variance,
                      PACKS / f"risk_readout_{month}.pptx")
    return workbook, commentary, deck
