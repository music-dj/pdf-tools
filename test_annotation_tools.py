"""Regression checks for canvas color sampling and alternating page numbers."""
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pymupdf
from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication


def check_color(window, folder):
    source = folder / "green.png"
    image = QImage(180, 150, QImage.Format.Format_RGB32)
    image.fill(QColor("#278451"))
    assert image.save(str(source))
    window.load_canvas_file(str(source))
    scene = window.draw_view.scene()
    window.btn_mode_srect.click()
    window.btn_sample_color.click()

    def click(x, y):
        return window.draw_view.mapFromScene(QPointF(x, y))

    viewport = window.draw_view.viewport()
    QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=click(30, 30))
    assert window.btn_draw_color.text() == "#278451"
    assert window.current_draw_mode == "solid_rect"
    assert not scene.get_user_items()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=click(30, 40))
    QTest.mouseMove(viewport, click(80, 75))
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=click(80, 75))
    assert scene.get_user_items()[0].brush().color().name() == "#278451"

    window.btn_mode_draw.click()
    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, pos=click(90, 75))
    QTest.mouseMove(viewport, click(110, 80))
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=click(110, 80))
    assert scene.get_user_items()[0].pen().color().name() == "#278451"


def check_numbering(window, folder):
    source = folder / "book.pdf"
    with pymupdf.open() as book:
        for rotation in (0, 0, 0, 90, 0, 270):
            page = book.new_page(width=300, height=420)
            page.set_rotation(rotation)
        book.save(source)

    window.load_pdf_for_numbering(str(source))
    try:
        assert len(window.page_numbering_data) == 6
        window.num_first_page.setValue(3)
        window.num_start.setValue(7)
        window.num_layout.setCurrentIndex(1)
        window.generate_numbering_data()
        data = window.page_numbering_data
        assert list(data) == [2, 3, 4, 5]
        assert [row["side"] for row in data.values()] == ["right", "left", "right", "left"]
        assert [row["text"] for row in data.values()] == ["Page 7", "Page 8", "Page 9", "Page 10"]

        window.num_text_item.setPos(220, 335)
        window.next_num_page()
        assert (round(data[4]["x"]), round(data[4]["y"])) == (220, 335)
        assert data[5]["x"] == 24
        window.num_text_item.setPos(45, 220)
        window.next_num_page()
        assert (round(data[5]["x"]), round(data[5]["y"])) == (45, 220)
        assert (round(data[4]["x"]), round(data[4]["y"])) == (220, 335)

        window.num_layout.setCurrentIndex(2)
        assert window.page_numbering_data[2]["side"] == "left"
        window.num_layout.setCurrentIndex(1)
        data = window.page_numbering_data
        window.prev_num_page()
        assert window.num_text_item is None
        assert "Not numbered" in window.lbl_num_page.text()
        window.run_background_task = lambda title, work, done: work(lambda _: None)
        window.save_final_numbering()
        with pymupdf.open(folder / "book_numbered.pdf") as book:
            assert len(book) == 6
            assert not book[0].get_text() and not book[1].get_text()
            for index, row in data.items():
                page = book[index]
                assert page.get_text().strip() == row["text"]
                bounds = pymupdf.Rect(page.search_for(row["text"])[0]) * page.rotation_matrix
                assert abs(bounds.x0 - row["x"]) < 1, (index, bounds, row)
                assert abs(bounds.y0 - row["y"]) < 5, (index, bounds, row)
    finally:
        window.num_doc.close()


def main():
    module = runpy.run_path(str(Path(__file__).with_name("PDF editor tool.py")))
    app = QApplication([])
    window = module["ModernUI"]()
    window.tabs.setCurrentIndex(2)
    window.show()
    app.processEvents()
    with TemporaryDirectory() as temp:
        check_color(window, Path(temp))
        page_tabs = window.tabs.widget(2).findChildren(module["QTabWidget"])[0]
        page_tabs.setCurrentIndex(1)
        check_numbering(window, Path(temp))
    print("PASS: sampled drawing color, pen and filled box; late numbering, independent sides and rotated PDF export")


if __name__ == "__main__":
    main()
