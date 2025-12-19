import sys
import os
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QTableView, QPushButton, QFileDialog, 
                             QListWidget, QMessageBox, QLabel, QSplitter, 
                             QDialog, QTableWidget, QTableWidgetItem, QHeaderView,
                             QToolBar, QStatusBar)
from PyQt6.QtGui import QAction
from PyQt6.QtSql import QSqlDatabase, QSqlTableModel, QSqlQuery
from PyQt6.QtCore import Qt, QSize

class StructureDialog(QDialog):
    def __init__(self, table_name, db_conn, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Структура таблицы: {table_name}")
        self.resize(600, 400)
        layout = QVBoxLayout(self)
        table_widget = QTableWidget()
        layout.addWidget(table_widget)
        query = QSqlQuery(db_conn)
        if query.exec(f"PRAGMA table_info({table_name})"):
            headers = ["ID", "Name", "Type", "Not Null", "Default", "PK"]
            table_widget.setColumnCount(len(headers))
            table_widget.setHorizontalHeaderLabels(headers)
            rows = []
            while query.next():
                row_data = [str(query.value(i)) for i in range(6)]
                rows.append(row_data)
            table_widget.setRowCount(len(rows))
            for i, row in enumerate(rows):
                for j, val in enumerate(row):
                    table_widget.setItem(i, j, QTableWidgetItem(val))
        table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

class DBManagerApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SQLite Manager PyQt6")
        self.resize(1200, 800)
        self.setAcceptDrops(True)
        
        self.db = None
        self.model = None
        self.current_table = None
        self.fk_map = {} 

        self.setup_ui()

    def setup_ui(self):
        toolbar = QToolBar("Main Toolbar")
        toolbar.setIconSize(QSize(16, 16))
        self.addToolBar(toolbar)

        open_action = QAction("📂 Открыть БД", self)
        open_action.triggered.connect(self.open_file_dialog)
        toolbar.addAction(open_action)

        self.action_structure = QAction("ℹ️ Структура", self)
        self.action_structure.triggered.connect(self.show_structure)
        self.action_structure.setEnabled(False)
        toolbar.addAction(self.action_structure)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Готово к работе")

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.setCentralWidget(splitter)
        
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(5, 5, 5, 5)
        left_layout.addWidget(QLabel("<b>Таблицы:</b>"))
        self.table_list = QListWidget()
        self.table_list.currentTextChanged.connect(self.load_table_data)
        left_layout.addWidget(self.table_list)
        splitter.addWidget(left_widget)

        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(5, 5, 5, 5)
        

        tools_layout = QHBoxLayout()
        
        self.btn_save = QPushButton("💾 Сохранить изменения")
        self.btn_save.clicked.connect(self.save_changes)
        
        self.btn_revert = QPushButton("↩️ Отменить")
        self.btn_revert.clicked.connect(self.revert_changes)

        self.btn_add = QPushButton("➕ Добавить строку")
        self.btn_add.clicked.connect(self.add_row)
        
        self.btn_del = QPushButton("❌ Удалить строку")
        self.btn_del.clicked.connect(self.delete_row)
        
        self.btn_reset_filter = QPushButton("🔄 Сброс фильтра")
        self.btn_reset_filter.clicked.connect(self.reset_filter)
        self.btn_reset_filter.hide()
        
        tools_layout.addWidget(self.btn_save)
        tools_layout.addWidget(self.btn_revert)

        line = QLabel("|")
        tools_layout.addWidget(line)
        tools_layout.addWidget(self.btn_add)
        tools_layout.addWidget(self.btn_del)
        tools_layout.addWidget(self.btn_reset_filter)
        tools_layout.addStretch()
        
        right_layout.addLayout(tools_layout)

        self.data_view = QTableView()
        self.data_view.setAlternatingRowColors(True)
        self.data_view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.data_view.doubleClicked.connect(self.on_cell_double_clicked)
        right_layout.addWidget(self.data_view)
        
        splitter.addWidget(right_widget)
        splitter.setSizes([200, 800]) 

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls(): event.accept()
        else: event.ignore()

    def dropEvent(self, event):
        files = [u.toLocalFile() for u in event.mimeData().urls()]
        if files: self.load_database(files[0])

    def open_file_dialog(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Открыть БД", "", "SQLite (*.db *.sqlite *.sqlite3);;All (*)")
        if file_path: self.load_database(file_path)

    def load_database(self, file_path):
        if not os.path.exists(file_path): return
        if self.db and self.db.isOpen():
            self.db.close()
            QSqlDatabase.removeDatabase(QSqlDatabase.database().connectionName())

        self.db = QSqlDatabase.addDatabase("QSQLITE")
        self.db.setDatabaseName(file_path)
        
        if not self.db.open():
            QMessageBox.critical(self, "Ошибка", f"Не удалось открыть: {file_path}")
            return

        self.statusBar().showMessage(f"Файл: {file_path}")
        self.refresh_table_list()
        self.action_structure.setEnabled(True)
        
        if self.model:
            self.model.clear()
            self.model = None
        self.current_table = None
        self.data_view.setModel(None)

    def refresh_table_list(self):
        self.table_list.clear()
        tables = self.db.tables()
        for table in tables:
            if not table.startswith("sqlite_"): self.table_list.addItem(table)

    def load_table_data(self, table_name):
        if not table_name: return
        self.current_table = table_name
        self.btn_reset_filter.hide()
        self.statusBar().showMessage(f"Таблица: {table_name}")

        self.model = QSqlTableModel(db=self.db)
        self.model.setTable(table_name)
        
        self.model.setEditStrategy(QSqlTableModel.EditStrategy.OnManualSubmit)
        
        self.model.select()
        self.data_view.setModel(self.model)
        self.data_view.resizeColumnsToContents()
        self.analyze_foreign_keys(table_name)

    def save_changes(self):
        if not self.model: return
        
        if self.model.submitAll():
            self.statusBar().showMessage("Изменения успешно сохранены в БД", 3000)
        else:
            db_err = self.model.lastError().text()
            QMessageBox.warning(self, "Ошибка сохранения", f"Не удалось сохранить данные:\n{db_err}")
            self.statusBar().showMessage("Ошибка сохранения!", 5000)

    def revert_changes(self):
        if self.model:
            self.model.revertAll()
            self.statusBar().showMessage("Изменения отменены", 3000)

    def add_row(self):
        if self.model:
            row = self.model.rowCount()
            self.model.insertRow(row)
            index = self.model.index(row, 0)
            self.data_view.setCurrentIndex(index)
            self.data_view.edit(index)
            self.statusBar().showMessage("Добавлена новая строка. Не забудьте нажать 'Сохранить'!")

    def delete_row(self):
        if not self.model: return
        selection = self.data_view.selectionModel().selectedRows()
        if not selection: return
        
        for index in selection:
            self.model.removeRow(index.row())
            
        self.statusBar().showMessage("Строки помечены на удаление. Нажмите 'Сохранить' для подтверждения.")

    def analyze_foreign_keys(self, table_name):
        self.fk_map = {}
        query = QSqlQuery(self.db)
        if query.exec(f"PRAGMA foreign_key_list({table_name})"):
            while query.next():
                target_table = query.value(2)
                from_col = query.value(3)
                to_col = query.value(4)
                record = self.model.record()
                col_index = record.indexOf(from_col)
                if col_index != -1:
                    self.fk_map[col_index] = (target_table, to_col)

    def on_cell_double_clicked(self, index):
        if self.model.isDirty():
            QMessageBox.information(self, "Внимание", "Сначала сохраните или отмените изменения.")
            return

        col_idx = index.column()
        if col_idx in self.fk_map:
            target_table, target_pk_col = self.fk_map[col_idx]
            fk_value = index.data()
            if fk_value is None: return

            reply = QMessageBox.question(self, "Переход", f"Перейти к {target_table} ({target_pk_col}={fk_value})?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.jump_to_foreign_record(target_table, target_pk_col, fk_value)

    def jump_to_foreign_record(self, table, pk_col, value):
        items = self.table_list.findItems(table, Qt.MatchFlag.MatchExactly)
        if items:
            self.table_list.setCurrentItem(items[0])
            filter_str = f"{pk_col} = '{value}'" if isinstance(value, str) else f"{pk_col} = {value}"
            self.model.setFilter(filter_str)
            self.model.select()
            self.btn_reset_filter.show()
            self.statusBar().showMessage(f"Фильтр: {filter_str} >> {table}")

    def reset_filter(self):
        self.model.setFilter("")
        self.model.select()
        self.btn_reset_filter.hide()
        self.statusBar().showMessage(f"Таблица: {self.current_table}")
    
    def show_structure(self):
        if self.table_list.currentItem():
            table_name = self.table_list.currentItem().text()
            dialog = StructureDialog(table_name, self.db, self)
            dialog.exec()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = DBManagerApp()
    window.show()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
         window.load_database(sys.argv[1])
    sys.exit(app.exec())
