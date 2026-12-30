#!/usr/bin/env python3
"""registry/res/paneless-officedlg.xcd: Office 2000 names in the "Files of type" / "Save as type" list. Only UIName (the text
shown) changes; the filters' own names, which macros, defaults and --infilter use, stay."""
import os
N = [   # filter, Office 2000 name
    ("MS Word 97", "Word Document"), ("MS Word 97 Vorlage", "Document Template"), ("HTML (StarWriter)", "Web Page"),
    ("Rich Text Format", "Rich Text Format"), ("Text", "Text Only"), ("Text (encoded)", "Encoded Text"),
    ("writer8", "OpenDocument Text"), ("writer8_template", "OpenDocument Text Template"),
    ("OpenDocument Text Flat XML", "OpenDocument Text (Flat XML)"),
    ("MS Excel 97", "Microsoft Excel Workbook"), ("MS Excel 97 Vorlage/Template", "Template"), ("HTML (StarCalc)", "Web Page (Excel)"),
    ("Text - txt - csv (StarCalc)", "CSV (Comma delimited)"), ("Rich Text Format (StarCalc)", "Rich Text Format (Excel)"),
    ("calc8", "OpenDocument Spreadsheet"), ("calc8_template", "OpenDocument Spreadsheet Template"),
    ("OpenDocument Spreadsheet Flat XML", "OpenDocument Spreadsheet (Flat XML)"),
    ("Orcus JSON", "JSON Document (Excel)"), ("Orcus XML", "XML Document (Excel)"), ("calc_HTML_WebQuery", "Web Query"),
    ("MS PowerPoint 97", "Presentation"), ("MS PowerPoint 97 Vorlage", "Design Template"), ("MS PowerPoint 97 AutoPlay", "PowerPoint Show"),
    ("impress8", "OpenDocument Presentation"), ("impress8_template", "OpenDocument Presentation Template"),
    ("OpenDocument Presentation Flat XML", "OpenDocument Presentation (Flat XML)"), ("impress_html_Export", "Web Page (PowerPoint)"),
    ("impress8_draw", "OpenDocument Drawing (PowerPoint)"),
]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rootfs/usr/lib/libreoffice/share/registry/res/paneless-officedlg.xcd")
assert len({n for _, n in N}) == len(N), "two filters with one name: LibreOffice finds a filter by the name shown"
with open(OUT, "w") as o:
    o.write('<?xml version="1.0"?>\n<oor:data xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xmlns:oor="http://openoffice.org/2001/registry"><dependency file="fcfg_langpack_en-US" optional="true"/>'
            '<oor:component-data oor:package="org.openoffice.TypeDetection" oor:name="Filter"><node oor:name="Filters">\n')
    for f, n in N:
        o.write('<node oor:name="%s"><prop oor:name="UIName"><value xml:lang="en-US">%s</value></prop></node>\n' % (f, n))
    o.write('</node></oor:component-data></oor:data>\n')
