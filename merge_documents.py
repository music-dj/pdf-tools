"""Convert supported inputs locally and merge them in list order."""
from io import BytesIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory

IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".jfif", ".webp", ".bmp", ".tif", ".tiff", ".ico", ".gif", ".svg")
OFFICE_TYPES = {
    "Word": (".doc", ".docx", ".rtf", ".odt", ".txt"),
    "Excel": (".xls", ".xlsx", ".xlsb", ".ods", ".csv"),
    "PowerPoint": (".ppt", ".pptx", ".pps", ".ppsx", ".odp"),
}
MERGE_TYPES = (".pdf", *IMAGE_TYPES, *(ext for group in OFFICE_TYPES.values() for ext in group))


def export_office_pdf(kind, source, target):
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    app = document = None
    quit_app = False
    previous_alerts = previous_links = None
    try:
        try:
            app = win32com.client.DispatchEx(f"{kind}.Application")
        except pythoncom.com_error as exc:
            raise RuntimeError(f"Microsoft {kind} is required. Install it or export this file to PDF first.") from exc

        collection = getattr(app, {"Word": "Documents", "Excel": "Workbooks",
                                   "PowerPoint": "Presentations"}[kind])
        quit_app = kind != "PowerPoint" and not app.Visible and collection.Count == 0
        if any(os.path.normcase(item.FullName) == os.path.normcase(str(source)) for item in collection):
            raise ValueError(f"Close this file in Microsoft {kind} before merging.")

        if kind != "PowerPoint":
            previous_alerts = app.DisplayAlerts
            app.DisplayAlerts = 0
        if kind == "Word":
            previous_links = app.Options.UpdateLinksAtOpen
            app.Options.UpdateLinksAtOpen = False

        previous_security = app.AutomationSecurity
        app.AutomationSecurity = 3  # Force-disable macros when opening files.
        try:
            if kind == "Word":
                options = {"Encoding": 65001} if source.suffix.lower() == ".txt" else {}
                document = collection.Open(str(source), ConfirmConversions=False, ReadOnly=True,
                                           AddToRecentFiles=False, NoEncodingDialog=True, **options)
            elif kind == "Excel":
                document = collection.Open(str(source), UpdateLinks=0, ReadOnly=True,
                                           IgnoreReadOnlyRecommended=True, AddToMru=False, Local=True)
            else:
                document = collection.Open(str(source), -1, 0, 0)
        finally:
            app.AutomationSecurity = previous_security

        if kind == "Word":
            document.ExportAsFixedFormat(str(target), 17)
        elif kind == "Excel":
            document.ExportAsFixedFormat(0, str(target))
        else:
            document.SaveCopyAs(str(target), 32)
    finally:
        try:
            if document is not None:
                if kind == "PowerPoint":
                    document.Close()
                else:
                    document.Close(False)
        finally:
            try:
                if previous_links is not None:
                    app.Options.UpdateLinksAtOpen = previous_links
                if previous_alerts is not None:
                    app.DisplayAlerts = previous_alerts
                if quit_app and collection.Count == 0:
                    app.Quit()
            finally:
                document = collection = app = None
                pythoncom.CoUninitialize()


def append_image(result, source):
    import pymupdf
    from PIL import Image, ImageOps

    if source.suffix.lower() == ".svg":
        with pymupdf.open(str(source)) as image:
            with pymupdf.open("pdf", image.convert_to_pdf()) as pdf:
                result.insert_pdf(pdf)
        return

    with Image.open(source) as image:
        frame_count = image.n_frames if image.format == "TIFF" else 1
        for index in range(frame_count):
            image.seek(index)
            frame = ImageOps.exif_transpose(image)
            dpi = frame.info.get("dpi", (96, 96))
            width, height = [pixels * 72 / (value if value >= 10 else 96)
                             for pixels, value in zip(frame.size, dpi)]
            with BytesIO() as png:
                frame.convert("RGBA").save(png, format="PNG")
                page = result.new_page(width=width, height=height)
                page.insert_image(page.rect, stream=png.getvalue())


def merge_files(inputs, output, progress_cb):
    import pymupdf

    output = Path(output)
    with TemporaryDirectory(prefix=".pdf-merge-", dir=output.parent) as temp, pymupdf.open() as result:
        for index, name in enumerate(inputs):
            source = Path(name).resolve()
            suffix = source.suffix.lower()
            try:
                if suffix in IMAGE_TYPES:
                    append_image(result, source)
                else:
                    pdf = source
                    if suffix != ".pdf":
                        kind = next((name for name, types in OFFICE_TYPES.items() if suffix in types), None)
                        if kind is None:
                            raise ValueError("Unsupported file type.")
                        pdf = Path(temp) / f"input-{index}.pdf"
                        export_office_pdf(kind, source, pdf)
                    with pymupdf.open(str(pdf)) as document:
                        if document.needs_pass:
                            raise ValueError("This PDF requires a password.")
                        result.insert_pdf(document)
                progress_cb((index + 1) * 95 // len(inputs))
            except Exception as exc:
                raise RuntimeError(f"{source.name}: {exc}") from exc

        partial = Path(temp) / "merged.pdf"
        result.save(str(partial), garbage=3, deflate=True)
        os.rename(partial, output)
