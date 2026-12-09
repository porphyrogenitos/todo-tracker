import sys
import json
import os
import csv
import ctypes
import re
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QPushButton,
                             QWidget, QTextEdit, QHeaderView, QHBoxLayout,
                             QMenu, QAction, QInputDialog, QDialog, 
                             QCalendarWidget, QStyledItemDelegate,
                             QAbstractItemView, QTabWidget, QComboBox, QMessageBox,
                             QFileDialog, QFrame)
from PyQt5.QtGui import (QDesktopServices, QTextCursor, QColor, QFont, 
                           QKeySequence, QTextCharFormat, QBrush, QTextListFormat,
                           QTextBlockFormat, QPalette, QTextDocument)
from PyQt5.QtCore import QUrl, Qt, QDate, QTimer


def html_to_clean_text(html_str, export_format="csv"):
    """
    Parses PyQt's rich text format using Qt's native document engine to produce clean text.
    It tracks nested bullet levels and applies Markdown asterisks for CSV exports.
    """
    if not html_str or not isinstance(html_str, str):
        return ""
        
    doc = QTextDocument()
    doc.setHtml(html_str)
    
    out_text = ""
    block = doc.begin()
    
    while block.isValid():
        list_obj = block.textList()
        if list_obj:
            lvl = list_obj.format().indent()
            indent = "  " * (lvl - 1)
            bullet = "• " if lvl == 1 else "◦ "
            out_text += f"{indent}{bullet}"
        
        it = block.begin()
        while not it.atEnd():
            fragment = it.fragment()
            if fragment.isValid():
                txt = fragment.text().replace('\u2028', '\n').replace('\u2029', '\n').replace('\xa0', ' ')
                
                if txt.strip() and export_format == "csv":
                    fmt = fragment.charFormat()
                    is_bold = fmt.fontWeight() >= QFont.Bold
                    is_italic = fmt.fontItalic()
                    
                    if is_bold and is_italic:
                        txt = f"***{txt}***"
                    elif is_bold:
                        txt = f"**{txt}**"
                    elif is_italic:
                        txt = f"*{txt}*"
                        
                out_text += txt
            it += 1
            
        block = block.next()
        if block.isValid():
            out_text += "\n"
            
    return out_text.strip('\n')

# ==========================================
# CUSTOM WIDGETS & DELEGATES
# ==========================================

class DateTableItem(QTableWidgetItem):
    """
    Custom QTableWidgetItem for Dates. 
    It overrides the less-than operator (__lt__) so that sorting by date works chronologically,
    but forces empty date items (those just showing "▼") to always stay at the bottom of the list.
    """
    def __init__(self, text=""):
        super().__init__(text)
        
    def __lt__(self, other):
        t1 = self.text().replace("▼", "").strip()
        t2 = other.text().replace("▼", "").strip()
        
        table = self.tableWidget()
        if table:
            sort_order = table.horizontalHeader().sortIndicatorOrder()
            if sort_order == Qt.DescendingOrder:
                v1 = t1 if t1 else "0000-00-00"
                v2 = t2 if t2 else "0000-00-00"
            else:
                v1 = t1 if t1 else "9999-99-99"
                v2 = t2 if t2 else "9999-99-99"
        else:
            v1 = t1 if t1 else "9999-99-99"
            v2 = t2 if t2 else "9999-99-99"
            
        return v1 < v2

class CenteredCheckBox(QWidget):
    def __init__(self, parent=None, checked=False, on_change=None, read_only=False):
        super().__init__(parent)
        self.button = QPushButton()
        self.button.setCheckable(True)
        self.button.setChecked(checked)
        self.update_button_appearance(checked)
        
        if read_only:
            self.button.setEnabled(False)
            
        self.button.clicked.connect(self._on_clicked)
        
        layout = QHBoxLayout(self)
        layout.addWidget(self.button)
        layout.setAlignment(Qt.AlignCenter)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)
        
        self.on_change_callback = on_change

    def update_button_appearance(self, checked):
        if checked:
            self.button.setText("●")
            self.button.setStyleSheet("""
                QPushButton { background-color: #14360a; color: white; border: 1px solid #092404;
                              border-radius: 0px; font-size: 8px; width: 15px; height: 15px; }
            """)
        else:
            self.button.setText("")
            self.button.setStyleSheet("""
                QPushButton { background-color: #ffffff; border: 1px solid #777777; 
                              border-radius: 0px; width: 15px; height: 15px; }
                QPushButton:hover { border: 1px solid #14360a; }
                QPushButton:disabled { background-color: #e0e0e0; border: 1px solid #aaaaaa; }
            """)

    def _on_clicked(self, checked):
        self.update_button_appearance(checked)
        if self.on_change_callback:
            self.on_change_callback(checked)

    def isChecked(self): return self.button.isChecked()
    def setChecked(self, checked):
        self.button.setChecked(checked)
        self.update_button_appearance(checked)

class PriorityComboBox(QComboBox):
    def __init__(self, parent=None, read_only=False):
        super().__init__(parent)
        self.addItems(["", "Low", "Medium", "High"])
        if read_only: self.setEnabled(False)
        self.setStyleSheet("QComboBox { border: none; background-color: transparent; font-family: 'Segoe UI'; }")

class ActiveInactiveComboBox(QComboBox):
    def __init__(self, parent=None, read_only=False):
        super().__init__(parent)
        self.addItems(["", "Active", "Inactive"])
        if read_only: self.setEnabled(False)
        self.setStyleSheet("QComboBox { border: none; background-color: transparent; font-family: 'Segoe UI'; }")

class CalendarDialog(QDialog):
    def __init__(self, parent=None, initial_date=None, is_dark_mode=False):
        super().__init__(parent)
        self.setWindowTitle("Select Date")
        self.setFixedSize(400, 300)
        self.cleared = False
        
        layout = QVBoxLayout(self)
        self.calendar = QCalendarWidget(self)
        self.calendar.setGridVisible(True)
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.calendar.setHorizontalHeaderFormat(QCalendarWidget.SingleLetterDayNames)
        
        if is_dark_mode:
            self.setStyleSheet("""
                QDialog { background-color: #1e1e1e; color: #e0e0e0; }
                QPushButton { background-color: #333333; color: #ffffff; border: 1px solid #555555; padding: 6px; }
                QPushButton:hover { background-color: #444444; }
            """)
            self.calendar.setStyleSheet("""
                QCalendarWidget QWidget { background-color: #252526; color: #e0e0e0; }
                QCalendarWidget QWidget#qt_calendar_navigationbar { background-color: #333333; }
                QCalendarWidget QToolButton { color: #ffffff; background-color: #333333; border: none; font-weight: bold; padding-right: 14px; }
                QCalendarWidget QToolButton::menu-indicator { subcontrol-origin: padding; subcontrol-position: center right; right: 2px; }
                QCalendarWidget QToolButton:hover { background-color: #444444; }
                QCalendarWidget QMenu { background-color: #2b2b2b; color: #ffffff; }
                QCalendarWidget QSpinBox { background-color: #333333; color: #ffffff; }
                QCalendarWidget QTableView { background-color: #1e1e1e; color: #e0e0e0; selection-background-color: #1976D2; selection-color: #ffffff; gridline-color: #444444; }
                QCalendarWidget QTableView QHeaderView::section { background-color: #333333; color: #ffffff; border: 1px solid #444444; padding: 2px; font-weight: bold; }
            """)
            
            header_fmt = QTextCharFormat()
            header_fmt.setBackground(QBrush(QColor("#333333")))
            header_fmt.setForeground(QBrush(QColor("#ffffff")))
            header_fmt.setFontWeight(QFont.Bold)
            self.calendar.setHeaderTextFormat(header_fmt)
        else:
            self.setStyleSheet("""
                QDialog { background-color: #f5f5f5; color: #000000; }
                QPushButton { background-color: #e0e0e0; color: #000000; border: 1px solid #cccccc; padding: 6px; }
                QPushButton:hover { background-color: #d0d0d0; }
            """)
            self.calendar.setStyleSheet("")
            self.calendar.setHeaderTextFormat(QTextCharFormat())
        
        if initial_date and initial_date.isValid():
            self.calendar.setSelectedDate(initial_date)
            
        layout.addWidget(self.calendar)
        self.calendar.activated.connect(self.accept)
        
        btn_layout = QHBoxLayout()
        select_btn = QPushButton("Select", self)
        select_btn.clicked.connect(self.accept)
        btn_layout.addWidget(select_btn)
        
        clear_btn = QPushButton("Clear Date", self)
        clear_btn.clicked.connect(self.clear_date)
        btn_layout.addWidget(clear_btn)
        layout.addLayout(btn_layout)

    def clear_date(self):
        self.cleared = True
        self.accept()

    def get_selected_date(self):
        if self.cleared:
            return "  ▼"
        return self.calendar.selectedDate().toString("yyyy-MM-dd")

class DateDelegate(QStyledItemDelegate):
    def __init__(self, table_widget, app_ref=None):
        super().__init__(table_widget)
        self.table = table_widget
        self.app_ref = app_ref

    def createEditor(self, parent, option, index):
        current_text = index.model().data(index, Qt.DisplayRole)
        
        if not current_text or "▼" in current_text:
            initial_date = QDate.currentDate()
        else:
            initial_date = QDate.fromString(current_text, "yyyy-MM-dd")
            if not initial_date.isValid():
                initial_date = QDate.currentDate()
                
        is_dark = self.app_ref.is_dark_mode if self.app_ref else False
        dlg = CalendarDialog(parent, initial_date, is_dark_mode=is_dark)
        
        if dlg.exec_() == QDialog.Accepted:
            selected_date = dlg.get_selected_date()
            index.model().setData(index, selected_date, Qt.EditRole)
            if self.app_ref:
                self.app_ref.refresh_row_style(self.table, index.row())
        return None

# ==========================================
# RICH TEXT EDITOR (CORE LOGIC)
# ==========================================

class HyperlinkTextEdit(QTextEdit):
    def __init__(self, text="", table_ref=None, read_only=False, is_dark_mode=False):
        super().__init__()
        self.table_ref = table_ref
        self.setAcceptRichText(True)
        self.setReadOnly(read_only)
        self.is_dark_mode = is_dark_mode
        
        self.document().setIndentWidth(30)
        self.setTabStopDistance(12)
        
        self.update_style_and_links(text)

    def update_style_and_links(self, text="", text_color=None):
        if not text_color:
            text_color = "#e0e0e0" if self.is_dark_mode else "#000000"
            
        link_color_hex = "#64b5f6" if self.is_dark_mode else "#0000ff"
        scroll_thumb_color = "#555555" if self.is_dark_mode else "#c1c1c1"
        scroll_thumb_hover = "#777777" if self.is_dark_mode else "#a8a8a8"

        self.setStyleSheet(f"""
            QTextEdit {{
                border: none; 
                background-color: transparent;
                color: {text_color};
                font-family: 'Segoe UI';
                font-size: 15px; 
                selection-background-color: #b0d0ff;
                selection-color: #000000;
            }}
            QScrollBar:vertical {{ border: none; background: transparent; width: 6px; margin: 2px 0px 2px 0px; }}
            QScrollBar::handle:vertical {{ background: {scroll_thumb_color}; min-height: 15px; border-radius: 3px; }}
            QScrollBar::handle:vertical:hover {{ background: {scroll_thumb_hover}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ border: none; background: none; height: 0px; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ border: none; background: none; }}
        """)
        
        if text:
            self.setHtml(text)
            
        cursor = QTextCursor(self.document())
        cursor.beginEditBlock()
        block = self.document().begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                if fragment.isValid():
                    fmt = fragment.charFormat()
                    if fmt.isAnchor() or fmt.underlineStyle() != QTextCharFormat.NoUnderline:
                        fmt.setForeground(QColor(link_color_hex))
                    else:
                        fmt.setForeground(QColor(text_color))
                    fmt.clearBackground()
                    
                    temp_cursor = QTextCursor(self.document())
                    temp_cursor.setPosition(fragment.position())
                    temp_cursor.setPosition(fragment.position() + fragment.length(), QTextCursor.KeepAnchor)
                    temp_cursor.setCharFormat(fmt)
                it += 1
            block = block.next()
        cursor.endEditBlock()

    def remove_formatting(self):
        cursor = self.textCursor()
        has_selection = cursor.hasSelection()
        if not has_selection:
            cursor.select(QTextCursor.Document)
            
        text_color = "#e0e0e0" if self.is_dark_mode else "#000000"
        link_color = "#64b5f6" if self.is_dark_mode else "#0000ff"
            
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        cursor.setPosition(start)
        
        cursor.beginEditBlock()
        while cursor.position() < end:
            cursor.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
            fmt = cursor.charFormat()
            
            clean_fmt = QTextCharFormat()
            if fmt.isAnchor():
                clean_fmt.setAnchor(True)
                clean_fmt.setAnchorHref(fmt.anchorHref())
                clean_fmt.setFontUnderline(True)
                clean_fmt.setForeground(QColor(link_color))
            else:
                clean_fmt.setForeground(QColor(text_color))
                
            cursor.setCharFormat(clean_fmt)
            cursor.setPosition(cursor.position())
        cursor.endEditBlock()
        
        if not has_selection:
            cursor.clearSelection()
            self.setTextCursor(cursor)

    def create_bullet_list(self, level=1):
        cursor = self.textCursor()
        list_fmt = QTextListFormat()
        
        if level == 1:
            list_fmt.setStyle(QTextListFormat.ListDisc)
            list_fmt.setIndent(1)
        else:
            list_fmt.setStyle(QTextListFormat.ListCircle)
            list_fmt.setIndent(2)
        
        cursor.createList(list_fmt)
        
        block_fmt = cursor.blockFormat()
        block_fmt.setLeftMargin(0)
        block_fmt.setTopMargin(8) 
        cursor.setBlockFormat(block_fmt)
        
        cursor.movePosition(QTextCursor.StartOfBlock)
        if not cursor.block().text().startswith("\t"):
            cursor.insertText("\t")

    def is_cursor_at_end_of_link(self):
        cursor = self.textCursor()
        if cursor.hasSelection():
            return False
            
        fmt_before = cursor.charFormat()
        is_link_before = fmt_before.isAnchor() or bool(fmt_before.anchorHref()) or (fmt_before.underlineStyle() != QTextCharFormat.NoUnderline)
        if not is_link_before:
            return False
            
        pos = cursor.position()
        doc = self.document()
        if pos < doc.characterCount() - 1:
            next_cursor = QTextCursor(doc)
            next_cursor.setPosition(pos)
            next_cursor.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
            fmt_after = next_cursor.charFormat()
            is_link_after = fmt_after.isAnchor() or bool(fmt_after.anchorHref()) or (fmt_after.underlineStyle() != QTextCharFormat.NoUnderline)
            if is_link_after:
                return False
                
        return True

    def reset_link_format(self):
        cursor = self.textCursor()
        fmt = cursor.charFormat()
        clean_fmt = QTextCharFormat()
        text_color = "#e0e0e0" if self.is_dark_mode else "#000000"
        clean_fmt.setForeground(QColor(text_color))
        clean_fmt.setFontUnderline(False)
        clean_fmt.setAnchor(False)
        clean_fmt.setAnchorHref("")
        clean_fmt.setFontWeight(fmt.fontWeight())
        clean_fmt.setFontItalic(fmt.fontItalic())
        self.setCurrentCharFormat(clean_fmt)

    def keyPressEvent(self, event):
        if not self.isReadOnly():
            cursor = self.textCursor()
            
            if event.matches(QKeySequence.Bold):
                self.toggle_bold()
                event.accept(); return
            elif event.matches(QKeySequence.Italic):
                self.toggle_italic()
                event.accept(); return

            current_list = cursor.currentList()

            if event.key() == Qt.Key_Backspace:
                if current_list and cursor.positionInBlock() <= 1:
                    block = cursor.block()
                    current_list.remove(block)
                    
                    block_fmt = cursor.blockFormat()
                    block_fmt.setObjectIndex(-1)
                    block_fmt.setIndent(0)
                    block_fmt.setLeftMargin(0)
                    block_fmt.setTopMargin(8) 
                    cursor.setBlockFormat(block_fmt)
                    
                    if block.text().startswith("\t"):
                        tc = QTextCursor(cursor)
                        tc.movePosition(QTextCursor.StartOfBlock)
                        tc.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
                        if tc.selectedText() == "\t":
                            tc.removeSelectedText()
                    event.accept()
                    return

            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                if self.is_cursor_at_end_of_link():
                    self.reset_link_format()
                    
                if current_list:
                    block = cursor.block()
                    if block.text().strip() == "":
                        if current_list.format().indent() > 1:
                            self.create_bullet_list(level=1)
                        else:
                            current_list.remove(block)
                            block_fmt = cursor.blockFormat()
                            block_fmt.setObjectIndex(-1)
                            block_fmt.setIndent(0)
                            block_fmt.setLeftMargin(0)
                            block_fmt.setTopMargin(8)
                            cursor.setBlockFormat(block_fmt)
                            
                            cursor.movePosition(QTextCursor.StartOfBlock)
                            cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
                            cursor.removeSelectedText()
                        event.accept()
                        return
                    else:
                        super().keyPressEvent(event)
                        new_cursor = self.textCursor()
                        block_fmt = new_cursor.blockFormat()
                        block_fmt.setTopMargin(8)
                        new_cursor.setBlockFormat(block_fmt)
                        if new_cursor.currentList() and not new_cursor.block().text().startswith("\t"):
                            new_cursor.insertText("\t")
                        return
                else:
                    super().keyPressEvent(event)
                    new_cursor = self.textCursor()
                    block_fmt = new_cursor.blockFormat()
                    block_fmt.setTopMargin(8) 
                    new_cursor.setBlockFormat(block_fmt)
                    return

            if event.key() == Qt.Key_Tab and not (event.modifiers() & Qt.ShiftModifier):
                if current_list and current_list.format().indent() < 2:
                    self.create_bullet_list(level=2)
                    event.accept()
                    return

            if event.key() == Qt.Key_Backtab or (event.key() == Qt.Key_Tab and (event.modifiers() & Qt.ShiftModifier)):
                if current_list:
                    current_indent = current_list.format().indent()
                    if current_indent > 1:
                        self.create_bullet_list(level=1)
                    else:
                        block = cursor.block()
                        current_list.remove(block)
                        
                        block_fmt = cursor.blockFormat()
                        block_fmt.setObjectIndex(-1)
                        block_fmt.setIndent(0)
                        block_fmt.setLeftMargin(0)
                        block_fmt.setTopMargin(8)
                        cursor.setBlockFormat(block_fmt)
                        
                        if block.text().startswith("\t"):
                            tc = QTextCursor(cursor)
                            tc.movePosition(QTextCursor.StartOfBlock)
                            tc.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
                            if tc.selectedText() == "\t":
                                tc.removeSelectedText()
                    event.accept()
                    return

            if event.key() == Qt.Key_Space:
                cursor = self.textCursor()
                block = cursor.block()
                if cursor.positionInBlock() == 1 and block.text().startswith("*"):
                    tc = QTextCursor(cursor)
                    tc.movePosition(QTextCursor.StartOfBlock)
                    tc.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
                    tc.removeSelectedText() 
                    self.create_bullet_list(level=1)
                    event.accept()
                    return
                
                if self.is_cursor_at_end_of_link():
                    self.reset_link_format()

        super().keyPressEvent(event)

    def toggle_bold(self):
        cursor = self.textCursor()
        fmt = QTextCharFormat()
        
        if cursor.hasSelection():
            start, end = cursor.selectionStart(), cursor.selectionEnd()
            is_bold = False
            tc = QTextCursor(cursor)
            tc.setPosition(start)
            while tc.position() < end:
                if tc.charFormat().fontWeight() == QFont.Bold:
                    is_bold = True
                    break
                if not tc.movePosition(QTextCursor.NextCharacter):
                    break
            
            fmt.setFontWeight(QFont.Normal if is_bold else QFont.Bold)
            cursor.mergeCharFormat(fmt)
        else:
            is_currently_bold = cursor.charFormat().fontWeight() == QFont.Bold
            fmt.setFontWeight(QFont.Normal if is_currently_bold else QFont.Bold)
            self.mergeCurrentCharFormat(fmt)

    def toggle_italic(self):
        cursor = self.textCursor()
        fmt = QTextCharFormat()
        
        if cursor.hasSelection():
            start, end = cursor.selectionStart(), cursor.selectionEnd()
            is_italic = False
            tc = QTextCursor(cursor)
            tc.setPosition(start)
            while tc.position() < end:
                if tc.charFormat().fontItalic():
                    is_italic = True
                    break
                if not tc.movePosition(QTextCursor.NextCharacter):
                    break
            
            fmt.setFontItalic(not is_italic)
            cursor.mergeCharFormat(fmt)
        else:
            is_currently_italic = cursor.charFormat().fontItalic()
            fmt.setFontItalic(not is_currently_italic)
            self.mergeCurrentCharFormat(fmt)

    def insertFromMimeData(self, source):
        if self.isReadOnly(): return
        
        if source.hasHtml():
            self.insertHtml(source.html())
        elif source.hasText():
            text = source.text()
            url_pattern = r'((?:https?://|onenote:)[^\s]+)'
            if re.search(url_pattern, text):
                def make_anchor(match):
                    url = match.group(0)
                    link_color_hex = "#64b5f6" if self.is_dark_mode else "#0000ff"
                    return f'<a href="{url}" style="color: {link_color_hex};">{url}</a>'
                converted_html = re.sub(url_pattern, make_anchor, text).replace('\n', '<br>')
                self.insertHtml(converted_html)
            else:
                self.insertPlainText(text)
        else:
            super().insertFromMimeData(source)

    def mouseReleaseEvent(self, event):
        anchor = self.anchorAt(event.pos())
        if anchor:
            QDesktopServices.openUrl(QUrl(anchor))
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event):
        click_cursor = self.cursorForPosition(event.pos())
        current_cursor = self.textCursor()
        
        if current_cursor.hasSelection():
            start, end = current_cursor.selectionStart(), current_cursor.selectionEnd()
            if not (start <= click_cursor.position() <= end):
                self.setTextCursor(click_cursor)
        else:
            self.setTextCursor(click_cursor)

        menu = self.createStandardContextMenu()
        menu.setStyleSheet("""
            QMenu { background-color: #2b2b2b; color: #ffffff; border: 1px solid #555555; font-family: 'Segoe UI'; }
            QMenu::item { padding: 6px 20px; }
            QMenu::item:selected { background-color: #444444; color: #ffffff; }
        """)
        menu.addSeparator()

        if not self.isReadOnly():
            remove_fmt_action = QAction("Remove Formatting", self)
            remove_fmt_action.triggered.connect(self.remove_formatting)
            menu.addAction(remove_fmt_action)
            
            convert_bullet_action = QAction("Convert to Bullet", self)
            convert_bullet_action.triggered.connect(lambda: self.create_bullet_list(level=1))
            menu.addAction(convert_bullet_action)
            
            insert_link_action = QAction("Insert Link...", self)
            insert_link_action.triggered.connect(self.prompt_insert_link)
            menu.addAction(insert_link_action)

        delete_action = QAction("Delete Row", self)
        delete_action.triggered.connect(self.delete_this_row)
        menu.addAction(delete_action)

        menu.exec_(event.globalPos())

    def prompt_insert_link(self):
        cursor = self.textCursor()
        selected_text = cursor.selectedText()
        url, ok = QInputDialog.getText(
            self, "Insert Link", "Enter URL (e.g. https://... or onenote:...):", text="https://"
        )
        if ok and url:
            display_text = selected_text if selected_text else url
            link_color_hex = "#64b5f6" if self.is_dark_mode else "#0000ff"
            html_link = f'<a href="{url}" style="color: {link_color_hex};">{display_text}</a>'
            cursor.insertHtml(html_link)

    def to_minimal_html(self):
        doc = self.document()
        first_block = doc.begin()
        if doc.blockCount() == 1 and not first_block.textList() and first_block.text() == "":
            return ""

        parts = []
        current_indent = 0
        block = first_block

        while block.isValid():
            list_obj = block.textList()
            target_indent = list_obj.format().indent() if list_obj else 0

            while current_indent < target_indent:
                parts.append("<ul>")
                current_indent += 1
            while current_indent > target_indent:
                parts.append("</ul>")
                current_indent -= 1

            inner_parts = []
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                if frag.isValid():
                    txt = frag.text()
                    if txt:
                        escaped = (
                            txt.replace("&", "&amp;")
                               .replace("<", "&lt;")
                               .replace(">", "&gt;")
                               .replace("\u2028", "<br>")
                               .replace("\u2029", "<br>")
                        )
                        fmt = frag.charFormat()
                        if fmt.fontWeight() >= QFont.Bold:
                            escaped = f"<b>{escaped}</b>"
                        if fmt.fontItalic():
                            escaped = f"<i>{escaped}</i>"
                        if fmt.fontStrikeOut():
                            escaped = f"<s>{escaped}</s>"
                        href = fmt.anchorHref() if (fmt.isAnchor() or fmt.anchorHref()) else ""
                        if href:
                            safe_href = (
                                href.replace("&", "&amp;")
                                    .replace("<", "&lt;")
                                    .replace(">", "&gt;")
                                    .replace('"', "&quot;")
                            )
                            escaped = f'<a href="{safe_href}">{escaped}</a>'
                        elif fmt.underlineStyle() != QTextCharFormat.NoUnderline:
                            escaped = f"<u>{escaped}</u>"
                        inner_parts.append(escaped)
                it += 1

            inner_html = "".join(inner_parts)
            top_margin = int(round(block.blockFormat().topMargin()))

            if target_indent > 0:
                if top_margin > 0:
                    parts.append(f'<li style="margin-top:{top_margin}px;margin-bottom:0;">{inner_html}</li>')
                else:
                    parts.append(f'<li style="margin:0;">{inner_html}</li>')
            else:
                if not inner_html:
                    inner_html = "<br>"
                if top_margin > 0:
                    parts.append(f'<p style="margin-top:{top_margin}px;margin-bottom:0;">{inner_html}</p>')
                else:
                    parts.append(f'<p style="margin:0;">{inner_html}</p>')

            block = block.next()

        while current_indent > 0:
            parts.append("</ul>")
            current_indent -= 1

        return '<style>p,li{white-space:pre-wrap;}</style>' + "".join(parts)

    def delete_this_row(self):
        if self.table_ref:
            for row in range(self.table_ref.rowCount()):
                for col in range(self.table_ref.columnCount()):
                    if self.table_ref.cellWidget(row, col) == self:
                        self.table_ref.removeRow(row)
                        return

# ==========================================
# MAIN APPLICATION LOGIC
# ==========================================

class TodoApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("To-Do Tracker")
        self.is_dark_mode = False
        
        if getattr(sys, 'frozen', False):
            app_dir = os.path.dirname(sys.executable)
        else:
            app_dir = os.path.dirname(os.path.abspath(__file__))
            
        self.data_file = os.path.join(app_dir, "todo_data.json")
        self.app_dir = app_dir
        
        self.todo_headers = [
            "Category", "Tasks/Subtasks", "Priority", 
            "Date Assigned", "Deadline?", "Completed?", "Updates/Comments"
        ]
        
        self.interest_headers = [
            "Topic", "Comments", "Date assigned", "Active/Inactive?"
        ]

        self.init_ui()
        self.load_data()
        
        header_width = self.todo_table.verticalHeader().width() if self.todo_table.verticalHeader().isVisible() else 30
        columns_width = sum(self.todo_table.columnWidth(i) for i in range(self.todo_table.columnCount()))
        required_width = columns_width + header_width + 25
        
        self.resize(required_width, 650)
        self.setMinimumWidth(required_width)

    def init_ui(self):
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.interests_tab = QWidget()
        self.todo_tab = QWidget()
        self.archive_tab = QWidget()
        
        self.tabs.addTab(self.interests_tab, "Long-Term Interests")
        self.tabs.addTab(self.todo_tab, "To-Do")
        self.tabs.addTab(self.archive_tab, "Archive")
        
        self.tabs.setCurrentIndex(1) # Default to To-Do tab
        self.tabs.currentChanged.connect(lambda idx: self.refresh_visible_rows())

        self.setup_interests_tab()
        self.setup_todo_tab()
        self.setup_archive_tab()

    def create_table(self, headers, is_archive=False):
        table = QTableWidget(0, len(headers) + 1)
        table.setHorizontalHeaderLabels(headers + ["_OriginalOrder"])
        table.setSelectionMode(QAbstractItemView.NoSelection)
        table.setFrameShape(QFrame.NoFrame)  
        table.setColumnHidden(len(headers), True) 
        
        # Dynamically map date sort indexing
        table.sort_state = {i: 0 for i, h in enumerate(headers) if "Date" in h or "Deadline" in h}
        
        if is_archive:
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        else:
            table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)

        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.sectionClicked.connect(lambda idx, t=table: self.on_header_clicked(t, idx))
        
        table.verticalScrollBar().valueChanged.connect(lambda val, t=table: self.on_table_scrolled(t))
        
        if headers == self.todo_headers:
            table.setColumnWidth(0, 130) 
            table.setColumnWidth(1, 380) 
            table.setColumnWidth(2, 90)  
            table.setColumnWidth(3, 130) 
            table.setColumnWidth(4, 130) 
            table.setColumnWidth(5, 110) 
            table.setColumnWidth(6, 350) 
        elif headers == self.interest_headers:
            table.setColumnWidth(0, 200) 
            table.setColumnWidth(1, 450) 
            table.setColumnWidth(2, 130) 
            table.setColumnWidth(3, 130)

        return table

    def on_table_scrolled(self, table):
        idx = self.tabs.currentIndex()
        if idx == 0 and table != self.interests_table: return
        if idx == 1 and table != self.todo_table: return
        if idx == 2 and table != self.archive_table: return
        self.refresh_visible_rows()

    def on_header_clicked(self, table, logicalIndex):
        headers = [table.horizontalHeaderItem(i).text() for i in range(table.columnCount() - 1)]
        if logicalIndex >= len(headers): return
        
        date_indices = [i for i, h in enumerate(headers) if "Date" in h or "Deadline" in h]
        
        if logicalIndex not in date_indices:
            table.horizontalHeader().setSortIndicatorShown(False)
            for i in date_indices: table.sort_state[i] = 0
            table.sortItems(len(headers), Qt.AscendingOrder)
            return
            
        state = table.sort_state
        current_stage = state.get(logicalIndex, 0)
        
        for i in date_indices:
            if i != logicalIndex: state[i] = 0
            
        new_stage = (current_stage + 1) % 3
        state[logicalIndex] = new_stage
        
        header = table.horizontalHeader()
        
        if new_stage == 1:
            header.setSortIndicatorShown(True)
            header.setSortIndicator(logicalIndex, Qt.AscendingOrder)
            table.sortItems(logicalIndex, Qt.AscendingOrder)
        elif new_stage == 2:
            header.setSortIndicatorShown(True)
            header.setSortIndicator(logicalIndex, Qt.DescendingOrder)
            table.sortItems(logicalIndex, Qt.DescendingOrder)
        else:
            header.setSortIndicatorShown(False)
            table.sortItems(len(headers), Qt.AscendingOrder) 
            
        self.refresh_visible_rows()

    def on_item_changed(self, item):
        self.refresh_row_style(item.tableWidget(), item.row())

    def setup_interests_tab(self):
        layout = QVBoxLayout(self.interests_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        self.interests_table = self.create_table(self.interest_headers, is_archive=False)
        self.interests_table.setObjectName("InterestsTable")
        
        date_delegate = DateDelegate(self.interests_table, app_ref=self)
        self.interests_table.setItemDelegateForColumn(2, date_delegate)
        
        self.interests_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.interests_table.customContextMenuRequested.connect(self.open_context_menu)
        self.interests_table.itemChanged.connect(self.on_item_changed)
        
        layout.addWidget(self.interests_table)

        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(10, 10, 10, 10)
        
        add_btn = QPushButton("+ Add New Interest")
        add_btn.clicked.connect(lambda: self.add_row(self.interests_table))
        self.interests_add_btn = add_btn 
        btn_layout.addWidget(add_btn)

        save_btn = QPushButton("Save Data")
        save_btn.setStyleSheet("padding: 8px;")
        save_btn.clicked.connect(self.save_data)
        btn_layout.addWidget(save_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

    def setup_todo_tab(self):
        layout = QVBoxLayout(self.todo_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        self.todo_table = self.create_table(self.todo_headers, is_archive=False)
        self.todo_table.setObjectName("TodoTable")
        
        date_delegate = DateDelegate(self.todo_table, app_ref=self)
        self.todo_table.setItemDelegateForColumn(3, date_delegate)
        self.todo_table.setItemDelegateForColumn(4, date_delegate)
        
        self.todo_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.todo_table.customContextMenuRequested.connect(self.open_context_menu)
        self.todo_table.itemChanged.connect(self.on_item_changed)
        
        layout.addWidget(self.todo_table)

        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(10, 10, 10, 10)
        
        self.add_btn = QPushButton("+ Add New Task")
        self.add_btn.clicked.connect(lambda: self.add_row(self.todo_table))
        btn_layout.addWidget(self.add_btn)

        self.archive_btn = QPushButton("Archive Completed")
        self.archive_btn.clicked.connect(self.archive_completed_rows)
        btn_layout.addWidget(self.archive_btn)

        self.save_btn = QPushButton("Save Data")
        self.save_btn.setStyleSheet("padding: 8px;")
        self.save_btn.clicked.connect(self.save_data)
        btn_layout.addWidget(self.save_btn)

        self.dark_mode_btn = QPushButton("Dark Mode")
        self.dark_mode_btn.setStyleSheet("padding: 8px;")
        self.dark_mode_btn.clicked.connect(self.toggle_dark_mode)
        btn_layout.addWidget(self.dark_mode_btn)

        btn_layout.addStretch()

        self.export_btn = QPushButton("Export...")
        self.export_btn.setFixedWidth(120)
        
        self.export_menu = QMenu(self)
        self.export_menu.setStyleSheet("""
            QMenu { background-color: #2b2b2b; color: #ffffff; border: 1px solid #555555; font-family: 'Segoe UI'; }
            QMenu::item { padding: 8px 25px; }
            QMenu::item:selected { background-color: #444444; color: #ffffff; }
        """)
        
        action_csv = QAction("Export to CSV", self)
        action_csv.triggered.connect(self.export_to_csv)
        self.export_menu.addAction(action_csv)
        
        action_odf = QAction("Export to ODF", self)
        action_odf.triggered.connect(self.export_to_odf)
        self.export_menu.addAction(action_odf)
        
        self.export_btn.setMenu(self.export_menu)
        btn_layout.addWidget(self.export_btn)

        self.backup_btn = QPushButton("Save Back-up")
        self.backup_btn.setFixedWidth(120)
        self.backup_btn.clicked.connect(self.save_backup)
        btn_layout.addWidget(self.backup_btn)

        layout.addLayout(btn_layout)

    def setup_archive_tab(self):
        layout = QVBoxLayout(self.archive_tab)
        layout.setContentsMargins(0, 0, 0, 0)
        self.archive_table = self.create_table(self.todo_headers, is_archive=True)
        self.archive_table.setObjectName("ArchiveTable")
        self.archive_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.archive_table.customContextMenuRequested.connect(self.open_context_menu)
        layout.addWidget(self.archive_table)

    def toggle_dark_mode(self):
        self.is_dark_mode = not self.is_dark_mode
        self.apply_theme()
        QTimer.singleShot(0, self.save_data)

    def showEvent(self, event):
        super().showEvent(event)
        self.apply_theme()

    def apply_theme(self):
        todo_header_color = "#388E3C" if self.is_dark_mode else "#6CBE45"
        interests_header_color = "#1976D2" if self.is_dark_mode else "#2196F3"
        bg_color = "#1e1e1e" if self.is_dark_mode else "#f5f5f5"
        text_color = "#e0e0e0" if self.is_dark_mode else "#000000"
        grid_color = "#444444" if self.is_dark_mode else "#a0a0a0"
        table_bg = "#252526" if self.is_dark_mode else "#ffffff"

        scroll_thumb_color = "#555555" if self.is_dark_mode else "#c1c1c1"
        scroll_thumb_hover = "#777777" if self.is_dark_mode else "#a8a8a8"

        interests_tab_selected = "#1565c0" if self.is_dark_mode else "#bbdefb"
        interests_tab_unselected = "#0d47a1" if self.is_dark_mode else "#e3f2fd"
        
        todo_tab_selected = "#2e6930" if self.is_dark_mode else "#c8e6c9"
        todo_tab_unselected = "#1b3e20" if self.is_dark_mode else "#e8f5e9"
        
        archive_tab_selected = "#7a2829" if self.is_dark_mode else "#ffcdd2"
        archive_tab_unselected = "#4a1c1d" if self.is_dark_mode else "#ffebee"

        tab_text = "#ffffff" if self.is_dark_mode else "#000000"

        add_btn_style = "padding: 8px; font-weight: bold; background-color: #2d4f1e; color: #ffffff;" if self.is_dark_mode else "padding: 8px; font-weight: bold; background-color: #dcedc8; color: #000000;"
        interests_add_btn_style = "padding: 8px; font-weight: bold; background-color: #0d47a1; color: #ffffff;" if self.is_dark_mode else "padding: 8px; font-weight: bold; background-color: #bbdefb; color: #000000;"
        archive_btn_style = "padding: 8px; font-weight: bold; background-color: #5c2427; color: #ffffff;" if self.is_dark_mode else "padding: 8px; font-weight: bold; background-color: #ffcdd2; color: #000000;"
        export_btn_style = "padding: 8px; font-weight: bold; background-color: #4a2859; color: #ffffff;" if self.is_dark_mode else "padding: 8px; font-weight: bold; background-color: #e1bee7; color: #000000;"
        backup_btn_style = "padding: 8px; font-weight: bold; background-color: #1a3c5e; color: #ffffff;" if self.is_dark_mode else "padding: 8px; font-weight: bold; background-color: #bbdefb; color: #000000;"

        self.add_btn.setStyleSheet(add_btn_style)
        if hasattr(self, 'interests_add_btn'): self.interests_add_btn.setStyleSheet(interests_add_btn_style)
        self.archive_btn.setStyleSheet(archive_btn_style)
        self.export_btn.setStyleSheet(export_btn_style + "QPushButton::menu-indicator { image: none; }") 
        self.backup_btn.setStyleSheet(backup_btn_style)

        if sys.platform == "win32" and hasattr(ctypes, "windll") and self.isVisible():
            try:
                hwnd = int(self.winId())
                value = ctypes.c_int(1 if self.is_dark_mode else 0)
                res = ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
                if res != 0:
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(value), ctypes.sizeof(value))
            except Exception:
                pass

        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background-color: {bg_color}; color: {text_color}; }}
            QTabWidget::pane {{ border: 1px solid {grid_color}; background-color: {table_bg}; }}
            QTabBar::tab {{ padding: 10px 20px; font-weight: bold; font-size: 14px; min-width: 160px; border: 1px solid {grid_color}; border-bottom: none; }}
            QTabBar::tab:first {{ background-color: {interests_tab_unselected}; color: {tab_text}; }}
            QTabBar::tab:first:selected {{ background-color: {interests_tab_selected}; color: {tab_text}; }}
            QTabBar::tab:middle {{ background-color: {todo_tab_unselected}; color: {tab_text}; }}
            QTabBar::tab:middle:selected {{ background-color: {todo_tab_selected}; color: {tab_text}; }}
            QTabBar::tab:last {{ background-color: {archive_tab_unselected}; color: {tab_text}; }}
            QTabBar::tab:last:selected {{ background-color: {archive_tab_selected}; color: {tab_text}; }}
        """)

        base_table_style = f"""
            QTableWidget {{ background-color: {table_bg}; gridline-color: {grid_color}; font-size: 14px; outline: 0; border: none; }}
            QScrollBar:vertical {{ border: none; background: transparent; width: 6px; margin: 2px 0px 2px 0px; }}
            QScrollBar::handle:vertical {{ background: {scroll_thumb_color}; min-height: 15px; border-radius: 3px; }}
            QScrollBar::handle:vertical:hover {{ background: {scroll_thumb_hover}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ border: none; background: none; height: 0px; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ border: none; background: none; }}
        """
        
        interests_style = base_table_style + f"""
            #InterestsTable QTableCornerButton::section {{ background-color: {interests_header_color}; border: 1px solid {grid_color}; }}
            #InterestsTable QHeaderView::section {{ background-color: {interests_header_color}; color: white; font-weight: bold; font-size: 13px; border: 1px solid {grid_color}; padding: 6px; }}
        """

        todo_style = base_table_style + f"""
            #TodoTable QTableCornerButton::section {{ background-color: {todo_header_color}; border: 1px solid {grid_color}; }}
            #TodoTable QHeaderView::section {{ background-color: {todo_header_color}; color: white; font-weight: bold; font-size: 13px; border: 1px solid {grid_color}; padding: 6px; }}
        """

        archive_style = base_table_style + f"""
            #ArchiveTable QTableCornerButton::section {{ background-color: {todo_header_color}; border: 1px solid {grid_color}; }}
            #ArchiveTable QHeaderView::section {{ background-color: {todo_header_color}; color: white; font-weight: bold; font-size: 13px; border: 1px solid {grid_color}; padding: 6px; }}
        """

        self.interests_table.setStyleSheet(interests_style)
        self.todo_table.setStyleSheet(todo_style)
        self.archive_table.setStyleSheet(archive_style)

        for w in [self, self.interests_table, self.todo_table, self.archive_table]:
            w.style().unpolish(w)
            w.style().polish(w)

        self.interests_table.setUpdatesEnabled(False)
        self.todo_table.setUpdatesEnabled(False)
        self.archive_table.setUpdatesEnabled(False)
        try:
            for r in range(self.interests_table.rowCount()): self.refresh_row_style(self.interests_table, r)
            for r in range(self.todo_table.rowCount()): self.refresh_row_style(self.todo_table, r)
            for r in range(self.archive_table.rowCount()): self.refresh_row_style(self.archive_table, r)
        finally:
            self.interests_table.setUpdatesEnabled(True)
            self.todo_table.setUpdatesEnabled(True)
            self.archive_table.setUpdatesEnabled(True)

    def refresh_visible_rows(self):
        idx = self.tabs.currentIndex()
        if idx == 0: table = self.interests_table
        elif idx == 1: table = self.todo_table
        else: table = self.archive_table
        
        if table.rowCount() == 0: return

        viewport_height = table.viewport().height()
        top_row = table.rowAt(0)
        bottom_row = table.rowAt(viewport_height)

        if top_row == -1: top_row = 0
        if bottom_row == -1: bottom_row = table.rowCount() - 1

        start_row = max(0, top_row - 3)
        end_row = min(table.rowCount() - 1, bottom_row + 3)

        for r in range(start_row, end_row + 1):
            self.refresh_row_style(table, r)

    def get_widget_row(self, table, widget):
        for r in range(table.rowCount()):
            for c in range(table.columnCount()):
                if table.cellWidget(r, c) == widget:
                    return r
        return -1

    def add_row(self, table, row_data=None):
        is_archive = (table == self.archive_table)
        table.blockSignals(True) 
        
        row = table.rowCount()
        table.insertRow(row)
        
        headers = [table.horizontalHeaderItem(i).text() for i in range(table.columnCount() - 1)]

        if not hasattr(table, 'row_counter'):
            table.row_counter = 0
            
        if row_data is None:
            row_data = {col: "" for col in headers}
            if "Completed?" in headers:
                row_data["Completed?"] = False
            row_data["row_height"] = 90
            
            date_col = next((h for h in headers if h in ["Date Assigned", "Date assigned"]), None)
            if date_col:
                row_data[date_col] = QDate.currentDate().toString("yyyy-MM-dd")
            
        orig_order = row_data.get("_OriginalOrder", None)
        if orig_order is None:
            table.row_counter += 1
            orig_order = f"{table.row_counter:06d}"
        else:
            table.row_counter = max(table.row_counter, int(orig_order))
            
        row_data["_OriginalOrder"] = orig_order
        table.setRowHeight(row, row_data.get("row_height", 90))

        for col, header_name in enumerate(headers):
            item = DateTableItem() if header_name in ["Date Assigned", "Date assigned", "Deadline?"] else QTableWidgetItem()
            if is_archive: item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            
            if header_name in ["Tasks/Subtasks", "Updates/Comments", "Comments"]:
                editor = HyperlinkTextEdit(row_data.get(header_name, ""), table_ref=table, read_only=is_archive, is_dark_mode=self.is_dark_mode)
                table.setItem(row, col, item)
                table.setCellWidget(row, col, editor)
            
            elif header_name == "Completed?":
                cb_widget = CenteredCheckBox(checked=row_data.get(header_name, False), read_only=is_archive)
                if not is_archive:
                    cb_widget.on_change_callback = lambda state, w=cb_widget, t=table: self.refresh_row_style(t, self.get_widget_row(t, w))
                table.setItem(row, col, item)
                table.setCellWidget(row, col, cb_widget)

            elif header_name == "Priority":
                combo = PriorityComboBox(read_only=is_archive)
                idx = combo.findText(row_data.get(header_name, ""))
                if idx >= 0: combo.setCurrentIndex(idx)
                table.setItem(row, col, item)
                table.setCellWidget(row, col, combo)
                
            elif header_name == "Active/Inactive?":
                combo = ActiveInactiveComboBox(read_only=is_archive)
                idx = combo.findText(row_data.get(header_name, ""))
                if idx >= 0: combo.setCurrentIndex(idx)
                if not is_archive:
                    combo.currentTextChanged.connect(lambda text, w=combo, t=table: self.refresh_row_style(t, self.get_widget_row(t, w)))
                table.setItem(row, col, item)
                table.setCellWidget(row, col, combo)
            
            elif header_name in ["Date Assigned", "Date assigned", "Deadline?"]:
                val = row_data.get(header_name, "").strip()
                item.setText("  ▼" if (not val and not is_archive) else val)
                item.setTextAlignment(Qt.AlignCenter)
                table.setItem(row, col, item)

            else:
                item.setText(row_data.get(header_name, ""))
                table.setItem(row, col, item)
                
        table.setItem(row, len(headers), QTableWidgetItem(orig_order))
        table.blockSignals(False)
        self.refresh_row_style(table, row)

    def archive_completed_rows(self):
        rows_to_archive = []
        
        if "Completed?" not in self.todo_headers: return
        cb_col = self.todo_headers.index("Completed?")
        
        for row in range(self.todo_table.rowCount() - 1, -1, -1):
            cb_widget = self.todo_table.cellWidget(row, cb_col)
            if isinstance(cb_widget, CenteredCheckBox) and cb_widget.isChecked():
                row_data = self.get_row_data(self.todo_table, row)
                if "_OriginalOrder" in row_data:
                    del row_data["_OriginalOrder"] 
                rows_to_archive.append(row_data)
                self.todo_table.removeRow(row)

        for data in reversed(rows_to_archive):
            self.add_row(self.archive_table, data)

    def refresh_row_style(self, table, row):
        if row < 0 or row >= table.rowCount(): return
        
        table.blockSignals(True)
        try:
            is_archive = (table == self.archive_table)
            headers = [table.horizontalHeaderItem(i).text() for i in range(table.columnCount() - 1)]
            
            if is_archive:
                bg_hex = "#2d2d2d" if self.is_dark_mode else "#ffffff"
                fg_hex = "#e0e0e0" if self.is_dark_mode else "#000000"
            elif table == self.interests_table:
                bg_hex = "#252526" if self.is_dark_mode else "#ffffff"
                fg_hex = "#e0e0e0" if self.is_dark_mode else "#000000"
            else:
                # Standard To-Do Table Completion check
                is_completed = False
                if "Completed?" in headers:
                    cb_widget = table.cellWidget(row, headers.index("Completed?"))
                    is_completed = cb_widget.isChecked() if isinstance(cb_widget, CenteredCheckBox) else False

                bg_hex = "#2e5b1c" if (is_completed and self.is_dark_mode) else ("#3B7A24" if is_completed else ("#252526" if self.is_dark_mode else "#ffffff"))
                fg_hex = "#ffffff" if is_completed else ("#e0e0e0" if self.is_dark_mode else "#000000")

            bg_brush = QBrush(QColor(bg_hex))
            fg_brush = QBrush(QColor(fg_hex))
            
            # Helper for To-do Table's Completion logic
            is_completed = False
            if not is_archive and table == self.todo_table and "Completed?" in headers:
                cb_widget = table.cellWidget(row, headers.index("Completed?"))
                is_completed = cb_widget.isChecked() if isinstance(cb_widget, CenteredCheckBox) else False
                
            caret_hex = "#a0dda0" if is_completed else ("#888888" if not self.is_dark_mode else "#aaaaaa")
            caret_brush = QBrush(QColor(caret_hex))
            today = QDate.currentDate()

            for col in range(table.columnCount() - 1):
                cell_item = table.item(row, col)
                header_name = headers[col]

                if cell_item:
                    cell_item.setBackground(bg_brush)
                    
                    if header_name in ["Date Assigned", "Date assigned", "Deadline?"] and "▼" in cell_item.text():
                        cell_item.setForeground(caret_brush)
                        font = cell_item.font(); font.setBold(False); cell_item.setFont(font)
                    
                    elif header_name == "Deadline?" and not is_completed:
                        date_str = cell_item.text().strip()
                        deadline_date = QDate.fromString(date_str, "yyyy-MM-dd")
                        font = cell_item.font()

                        if deadline_date.isValid():
                            days_diff = today.daysTo(deadline_date)
                            if days_diff < 0:
                                cell_item.setForeground(QBrush(QColor("#c084fc" if self.is_dark_mode else "#7B1FA2")))
                                font.setBold(True)
                            elif days_diff == 0:
                                cell_item.setForeground(QBrush(QColor("#ff6b6b" if self.is_dark_mode else "#D32F2F")))
                                font.setBold(True)
                            elif days_diff == 1:
                                cell_item.setForeground(QBrush(QColor("#ffb74d" if self.is_dark_mode else "#FF8C00")))
                                font.setBold(True)
                            else:
                                cell_item.setForeground(fg_brush)
                                font.setBold(False)
                        else:
                            cell_item.setForeground(fg_brush)
                            font.setBold(False)
                        cell_item.setFont(font)

                    else:
                        cell_item.setForeground(fg_brush)
                        font = cell_item.font(); font.setBold(False); cell_item.setFont(font)
                
                widget = table.cellWidget(row, col)
                if isinstance(widget, HyperlinkTextEdit):
                    widget.is_dark_mode = self.is_dark_mode
                    widget.update_style_and_links("", text_color=fg_hex)
                elif isinstance(widget, PriorityComboBox):
                    widget.setStyleSheet(f"""
                        QComboBox {{ border: none; background-color: transparent; color: {fg_hex}; font-family: 'Segoe UI'; font-size: 14px; }}
                        QComboBox QAbstractItemView {{ background-color: {"#333333" if self.is_dark_mode else "#ffffff"}; color: {fg_hex}; font-family: 'Segoe UI'; selection-background-color: #b0d0ff; }}
                    """)
                elif isinstance(widget, ActiveInactiveComboBox):
                    current_text = widget.currentText()
                    if current_text == "Active":
                        combo_fg = "#4caf50" if self.is_dark_mode else "#2e7d32"
                    elif current_text == "Inactive":
                        combo_fg = "#ff5252" if self.is_dark_mode else "#c62828"
                    else:
                        combo_fg = fg_hex
                        
                    widget.setStyleSheet(f"""
                        QComboBox {{ border: none; background-color: transparent; color: {combo_fg}; font-family: 'Segoe UI'; font-size: 14px; font-weight: bold; }}
                        QComboBox QAbstractItemView {{ background-color: {"#333333" if self.is_dark_mode else "#ffffff"}; color: {fg_hex}; font-family: 'Segoe UI'; selection-background-color: #b0d0ff; font-weight: normal; }}
                    """)
        finally:
            table.blockSignals(False)

    def open_context_menu(self, position):
        table = self.sender()
        if not isinstance(table, QTableWidget): table = self.todo_table
        row = table.rowAt(position.y())
        col = table.columnAt(position.x())
        if row < 0: return

        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #2b2b2b; color: #ffffff; border: 1px solid #555555; font-family: 'Segoe UI'; }
            QMenu::item { padding: 6px 20px; }
            QMenu::item:selected { background-color: #444444; color: #ffffff; }
        """)

        clear_date_action = None
        cell_item = None
        if table != self.archive_table and 0 <= col < table.columnCount() - 1:
            header_name = table.horizontalHeaderItem(col).text()
            if header_name in ["Date Assigned", "Date assigned", "Deadline?"]:
                cell_item = table.item(row, col)
                if cell_item and "▼" not in cell_item.text() and cell_item.text().strip():
                    clear_date_action = QAction("Clear Date", self)
                    menu.addAction(clear_date_action)
                    menu.addSeparator()

        delete_action = QAction("Delete Row", self)
        menu.addAction(delete_action)

        action = menu.exec_(table.viewport().mapToGlobal(position))
        if clear_date_action and action == clear_date_action:
            cell_item.setText("  ▼")
            self.refresh_row_style(table, row)
        elif action == delete_action:
            table.removeRow(row)

    def get_row_data(self, table, row):
        row_data = {}
        row_height = table.rowHeight(row)
        if row_height != 90:
            row_data["row_height"] = row_height
        headers = [table.horizontalHeaderItem(i).text() for i in range(table.columnCount() - 1)]
        
        for col, header_name in enumerate(headers):
            if header_name in ["Tasks/Subtasks", "Updates/Comments", "Comments"]:
                widget = table.cellWidget(row, col)
                val = widget.to_minimal_html() if widget else ""
                if val:
                    row_data[header_name] = val
            elif header_name == "Completed?":
                widget = table.cellWidget(row, col)
                val = widget.isChecked() if isinstance(widget, CenteredCheckBox) else False
                if val:
                    row_data[header_name] = val
            elif header_name in ["Priority", "Active/Inactive?"]:
                widget = table.cellWidget(row, col)
                val = widget.currentText() if isinstance(widget, QComboBox) else ""
                if val:
                    row_data[header_name] = val
            elif header_name in ["Date Assigned", "Date assigned", "Deadline?"]:
                item = table.item(row, col)
                val = item.text() if item else ""
                val = "" if "▼" in val else val
                if val:
                    row_data[header_name] = val
            else:
                item = table.item(row, col)
                val = item.text() if item else ""
                if val:
                    row_data[header_name] = val
        return row_data
        
    def get_all_rows_original_order(self, table):
        rows_data = []
        headers_len = table.columnCount() - 1
        for r in range(table.rowCount()):
            data = self.get_row_data(table, r)
            hidden_item = table.item(r, headers_len)
            orig_order = int(hidden_item.text()) if hidden_item else 0
            rows_data.append((orig_order, data))
            
        rows_data.sort(key=lambda x: x[0])
        return [rd[1] for rd in rows_data]

    def save_data(self):
        data = {
            "dark_mode": self.is_dark_mode,
            "interests": self.get_all_rows_original_order(self.interests_table),
            "todo": self.get_all_rows_original_order(self.todo_table),
            "archive": self.get_all_rows_original_order(self.archive_table)
        }
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def save_backup(self):
        self.save_data()
        backup_dir = os.path.join(self.app_dir, "backups")
        os.makedirs(backup_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        backup_file = os.path.join(backup_dir, f"todo_data_backup_{timestamp}.json")
        
        data = {
            "dark_mode": self.is_dark_mode,
            "interests": self.get_all_rows_original_order(self.interests_table),
            "todo": self.get_all_rows_original_order(self.todo_table),
            "archive": self.get_all_rows_original_order(self.archive_table)
        }
        with open(backup_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            
        QMessageBox.information(self, "Backup Saved", f"Backup created successfully:\n{backup_file}")

    def export_to_csv(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Export to CSV", self.app_dir, "CSV Files (*.csv)")
        if not file_path: return

        with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            
            # Export Long-Term Interests
            if self.interests_table.rowCount() > 0:
                writer.writerow(["=== Long-Term Interests ==="])
                writer.writerow(self.interest_headers)
                for row in range(self.interests_table.rowCount()):
                    data = self.get_row_data(self.interests_table, row)
                    row_vals = []
                    for h in self.interest_headers:
                        val = data.get(h, "")
                        if h in ["Comments"]:
                            val = html_to_clean_text(val, "csv")
                        row_vals.append(val)
                    writer.writerow(row_vals)
                writer.writerow([]) # Empty row as a separator
            
            # Export To-Do & Archive
            writer.writerow(["=== To-Do Tracker ==="])
            writer.writerow(self.todo_headers + ["Status"])
            
            for row in range(self.todo_table.rowCount()):
                data = self.get_row_data(self.todo_table, row)
                row_vals = []
                for h in self.todo_headers:
                    val = data.get(h, "")
                    if h in ["Tasks/Subtasks", "Updates/Comments"]:
                        val = html_to_clean_text(val, "csv")
                    row_vals.append(val)
                writer.writerow(row_vals + ["To-Do"])

            for row in range(self.archive_table.rowCount()):
                data = self.get_row_data(self.archive_table, row)
                row_vals = []
                for h in self.todo_headers:
                    val = data.get(h, "")
                    if h in ["Tasks/Subtasks", "Updates/Comments"]:
                        val = html_to_clean_text(val, "csv")
                    row_vals.append(val)
                writer.writerow(row_vals + ["Archived"])

        QMessageBox.information(self, "Export Complete", f"Data exported successfully to CSV:\n{file_path}")

    def export_to_odf(self):
        from odf.opendocument import OpenDocumentText
        from odf.style import Style, TextProperties, ListLevelProperties
        from odf.text import H, P, Span, LineBreak, List, ListItem, ListStyle, ListLevelStyleBullet

        file_path, _ = QFileDialog.getSaveFileName(self, "Export to ODF", self.app_dir, "ODF Document (*.odt)")
        if not file_path: return

        doc = OpenDocumentText()

        # Register ODF Formatting Styles
        s_h1 = Style(name="Heading1", family="paragraph")
        s_h1.addElement(TextProperties(fontweight="bold", fontsize="18pt"))
        doc.styles.addElement(s_h1)

        s_bold = Style(name="Bold", family="text")
        s_bold.addElement(TextProperties(fontweight="bold"))
        doc.automaticstyles.addElement(s_bold)

        s_italic = Style(name="Italic", family="text")
        s_italic.addElement(TextProperties(fontstyle="italic"))
        doc.automaticstyles.addElement(s_italic)

        s_bold_italic = Style(name="BoldItalic", family="text")
        s_bold_italic.addElement(TextProperties(fontweight="bold", fontstyle="italic"))
        doc.automaticstyles.addElement(s_bold_italic)

        bullet_style = ListStyle(name="ExportBulletList")
        
        level1_style = ListLevelStyleBullet(level="1", bulletchar="•")
        level1_style.addElement(ListLevelProperties(spacebefore="0.6cm", minlabelwidth="0.6cm"))
        bullet_style.addElement(level1_style)

        level2_style = ListLevelStyleBullet(level="2", bulletchar="◦")
        level2_style.addElement(ListLevelProperties(spacebefore="1.2cm", minlabelwidth="0.6cm"))
        bullet_style.addElement(level2_style)

        doc.automaticstyles.addElement(bullet_style)

        def add_rich_text_to_doc(odf_doc, html_str):
            if not html_str: return
            qdoc = QTextDocument()
            qdoc.setHtml(html_str)
            
            block = qdoc.begin()
            while block.isValid():
                list_obj = block.textList()
                p = P()
                it = block.begin()
                while not it.atEnd():
                    frag = it.fragment()
                    if frag.isValid():
                        txt = frag.text().replace('\u2028', '\n').replace('\u2029', '\n')
                        if txt:
                            fmt = frag.charFormat()
                            is_bold = fmt.fontWeight() >= QFont.Bold
                            is_italic = fmt.fontItalic()
                            
                            style_name = None
                            if is_bold and is_italic: style_name = "BoldItalic"
                            elif is_bold: style_name = "Bold"
                            elif is_italic: style_name = "Italic"
                            
                            parts = txt.split('\n')
                            for i, part in enumerate(parts):
                                if part:
                                    if style_name:
                                        p.addElement(Span(stylename=style_name, text=part))
                                    else:
                                        p.addElement(Span(text=part))
                                if i < len(parts) - 1:
                                    p.addElement(LineBreak())
                    it += 1

                if list_obj:
                    odf_list = List(stylename=bullet_style)
                    list_item = ListItem()
                    list_item.addElement(p)
                    odf_list.addElement(list_item)
                    odf_doc.text.addElement(odf_list)
                else:
                    odf_doc.text.addElement(p)
                
                block = block.next()

        def sort_date(tasks, date_key="Date Assigned"):
            return sorted(tasks, key=lambda x: x.get(date_key, "") or "0000-00-00", reverse=True)

        def write_section(title, tasks, is_interests=False):
            if not tasks: return
            h = H(outlinelevel=1, stylename="Heading1", text=title)
            doc.text.addElement(h)
            for task in tasks:
                if is_interests:
                    p = P(); p.addElement(Span(stylename="Bold", text="Topic: ")); p.addElement(Span(text=task.get("Topic", ""))); doc.text.addElement(p)
                    p = P(); p.addElement(Span(stylename="Bold", text="Date assigned: ")); p.addElement(Span(text=task.get("Date assigned", ""))); doc.text.addElement(p)
                    p = P(); p.addElement(Span(stylename="Bold", text="Active/Inactive?: ")); p.addElement(Span(text=task.get("Active/Inactive?", ""))); doc.text.addElement(p)
                    
                    p_upd = P(); p_upd.addElement(Span(stylename="Bold", text="Comments:")); doc.text.addElement(p_upd)
                    add_rich_text_to_doc(doc, task.get("Comments", ""))
                else:
                    p = P(); p.addElement(Span(stylename="Bold", text="Category: ")); p.addElement(Span(text=task.get("Category", ""))); doc.text.addElement(p)
                    p = P(); p.addElement(Span(stylename="Bold", text="Date Assigned: ")); p.addElement(Span(text=task.get("Date Assigned", ""))); doc.text.addElement(p)
                    p = P(); p.addElement(Span(stylename="Bold", text="Deadline: ")); p.addElement(Span(text=task.get("Deadline?", ""))); doc.text.addElement(p)
    
                    p_tasks = P(); p_tasks.addElement(Span(stylename="Bold", text="Tasks/Subtasks:")); doc.text.addElement(p_tasks)
                    add_rich_text_to_doc(doc, task.get("Tasks/Subtasks", ""))
    
                    p_upd = P(); p_upd.addElement(Span(stylename="Bold", text="Updates/Comments:")); doc.text.addElement(p_upd)
                    add_rich_text_to_doc(doc, task.get("Updates/Comments", ""))

                doc.text.addElement(P())
                doc.text.addElement(P())

        # Gather and Sort Interests
        interest_tasks = []
        for r in range(self.interests_table.rowCount()):
            interest_tasks.append(self.get_row_data(self.interests_table, r))
        interest_tasks = sort_date(interest_tasks, "Date assigned")
        
        # Gather and Sort To-Do / Archive
        todo_all = []
        for r in range(self.todo_table.rowCount()):
            todo_all.append(self.get_row_data(self.todo_table, r))
        for r in range(self.archive_table.rowCount()):
            todo_all.append(self.get_row_data(self.archive_table, r))

        todo_tasks = sort_date([t for t in todo_all if not t.get("Completed?", False)])
        comp_tasks = sort_date([t for t in todo_all if t.get("Completed?", False)])

        write_section("Long-Term Interests", interest_tasks, is_interests=True)
        write_section("To Do", todo_tasks)
        write_section("Completed", comp_tasks)

        doc.save(file_path)
        QMessageBox.information(self, "Export Complete", f"Data exported successfully to ODF:\n{file_path}")

    def load_data(self):
        if os.path.exists(self.data_file):
            with open(self.data_file, 'r', encoding='utf-8') as f:
                try:
                    data = json.load(f)
                    if isinstance(data, dict):
                        self.is_dark_mode = data.get("dark_mode", False)
                        
                        for row_data in data.get("interests", []):
                            self.add_row(self.interests_table, row_data)
                            
                        for row_data in data.get("todo", []):
                            self.add_row(self.todo_table, row_data)
                            
                        for row_data in data.get("archive", []):
                            self.add_row(self.archive_table, row_data)
                    elif isinstance(data, list):
                        for row_data in data:
                            self.add_row(self.todo_table, row_data)
                except json.JSONDecodeError:
                    self.add_row(self.todo_table)

        self.apply_theme()

    def closeEvent(self, event):
        self.save_data()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    
    window = TodoApp()
    window.show()
    sys.exit(app.exec_())