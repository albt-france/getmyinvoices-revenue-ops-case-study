"""Excel kit: header style, recalculation (Excel via pywin32, then LibreOffice headless) and metadata scrub.
Write formulas with openpyxl (never pasted values for computed cells); XLOOKUP / LET need the _xlfn. prefix:
    ws["C2"] = f"={X}(A2, FX!A:A, FX!B:B)"   with X = XLOOKUP below.
Typical end of build_workbook.py:
    wb.save(OUT); how = recalc(OUT); scrub_metadata(OUT)
"""
from __future__ import annotations

import re
import shutil
import subprocess
import zipfile
from pathlib import Path

from openpyxl.styles import Alignment, Font, PatternFill

HEAD = PatternFill("solid", fgColor="E1E0D9")
BOLD = Font(bold=True)
WRAP = Alignment(wrap_text=True, vertical="top")
X = "_xlfn.XLOOKUP"
LET = "_xlfn.LET"


def header(ws, cols: list[str], widths: list[int] | None = None) -> None:
    ws.append(cols)
    for c in ws[1]:
        c.fill, c.font = HEAD, BOLD
    ws.freeze_panes = "A2"
    for i, w in enumerate(widths or [], 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w


def recalc(path: Path) -> str:
    """One attempt with Excel, then LibreOffice; otherwise values compute when the file is opened."""
    try:
        import win32com.client  # noqa: PLC0415
        xl = win32com.client.DispatchEx("Excel.Application")
        xl.Visible, xl.DisplayAlerts = False, False
        b = xl.Workbooks.Open(str(path.resolve()))
        xl.CalculateFull()
        b.Save()
        b.Close(False)
        xl.Quit()
        return "Excel (pywin32)"
    except Exception as exc:  # noqa: BLE001
        print("Excel recalculation not available:", str(exc)[:120])
    soffice = shutil.which("soffice")
    if soffice:
        tmp = path.parent / "_lo"
        subprocess.run([soffice, "--headless", "--convert-to", "xlsx", "--outdir", str(tmp), str(path)], check=False)
        if (tmp / path.name).exists():
            shutil.move(tmp / path.name, path)
            shutil.rmtree(tmp, ignore_errors=True)
            return "LibreOffice headless"
    return "none (values compute on opening)"


def scrub_metadata(path: Path) -> None:
    """Empty creator / lastModifiedBy / company / manager (Excel writes the Windows user name on save)."""
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename in ("docProps/core.xml", "docProps/app.xml"):
                t = data.decode("utf-8")
                for tag in ("dc:creator", "cp:lastModifiedBy", "Company", "Manager", "cp:lastPrinted"):
                    t = re.sub(rf"<{tag}>[^<]*</{tag}>", f"<{tag}></{tag}>", t)
                data = t.encode("utf-8")
            if item.filename == "docProps/custom.xml":
                continue
            zout.writestr(item, data)
    tmp.replace(path)
