#!/usr/bin/env python
# coding=utf-8
'''
FilePath     : /medical-record-report-stats/main_pyqt.py
Description  : PyQt5版本
Author       : BNDou
Date         : 2026-01-21 00:27:47
LastEditTime : 2026-01-21 20:38:09
'''
import sys
import os
from datetime import datetime
import threading

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QFileDialog, QProgressBar,
    QTextEdit, QListWidget, QLineEdit, QMessageBox, QGroupBox,
    QGridLayout, QSplitter
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QThread
from PyQt5.QtGui import QFont, QIcon

from database import DatabaseManager
from data_processor import DataProcessor


class WorkerSignals(QObject):
    """线程信号类"""
    finished = pyqtSignal()
    error = pyqtSignal(str)
    progress = pyqtSignal(int)
    status = pyqtSignal(str)
    result = pyqtSignal(bool, str)


class FileProcessor(QThread):
    """文件处理线程"""
    
    def __init__(self, file_list, current_year, db_manager, data_processor):
        super().__init__()
        self.file_list = file_list
        self.current_year = current_year
        self.db_manager = db_manager
        self.data_processor = data_processor
        self.signals = WorkerSignals()
        
    def run(self):
        """运行文件处理"""
        try:
            processed_files = 0
            total_files = len(self.file_list)
            
            for i, file_path in enumerate(self.file_list):
                # 更新进度
                progress = int((i / total_files) * 100)
                self.signals.progress.emit(progress)
                self.signals.status.emit(f"正在处理: {os.path.basename(file_path)}")
                
                processed_successfully = False
                month = None
                
                try:
                    # 验证文件结构
                    is_valid, message = self.data_processor.validate_excel_structure(file_path)
                    if not is_valid:
                        self.signals.error.emit(f"文件 {os.path.basename(file_path)} 格式错误: {message}")
                        continue
                    
                    # 提取数据
                    success, message, data, first_row = self.data_processor.extract_data_from_excel(file_path)
                    if not success:
                        self.signals.error.emit(f"文件 {os.path.basename(file_path)} 处理失败: {message}")
                        continue
                    
                    # 过滤科室数据
                    department_config = self.db_manager.get_department_config()
                    if department_config:
                        data = self.data_processor.filter_data_by_departments(data, department_config)
                        if not data:
                            self.signals.status.emit(f"文件 {os.path.basename(file_path)} 中没有配置科室的数据")
                            continue
                    
                    # 验证数据完整性
                    is_valid, message = self.data_processor.validate_data_integrity(data)
                    if not is_valid:
                        self.signals.error.emit(f"文件 {os.path.basename(file_path)} 数据验证失败: {message}")
                        continue
                    
                    # 确定月份
                    month = self.data_processor.determine_month_from_filename_or_content(file_path, first_row)
                    if not month:
                        self.signals.error.emit(f"文件 {os.path.basename(file_path)} 无法确定月份信息，跳过处理")
                        continue
                    
                    # 保存到数据库
                    try:
                        self.db_manager.save_statistics(self.current_year, month, data)
                        processed_successfully = True
                        processed_files += 1
                        self.signals.status.emit(f"成功处理文件: {os.path.basename(file_path)} ({month}月)")
                    except Exception as db_error:
                        self.signals.error.emit(f"文件 {os.path.basename(file_path)} 保存到数据库失败: {str(db_error)}")
                        continue
                    
                except Exception as e:
                    error_msg = f"处理文件 {os.path.basename(file_path)} 时发生错误: {str(e)}"
                    if month:
                        error_msg += f" (月份: {month})"
                    self.signals.error.emit(error_msg)
                    continue
            
            # 更新年份统计
            self.db_manager.update_year_statistics(self.current_year)
            
            # 完成处理
            self.signals.progress.emit(100)
            self.signals.status.emit(f"处理完成，成功处理 {processed_files}/{total_files} 个文件")
            
            if processed_files > 0:
                self.signals.result.emit(True, f"成功处理 {processed_files} 个文件，数据已保存到数据库")
            else:
                self.signals.result.emit(False, "没有成功处理任何文件")
                
        except Exception as e:
            self.signals.error.emit(f"处理文件时发生错误: {str(e)}")
        
        self.signals.finished.emit()


class MedicalRecordStatisticsApp(QMainWindow):
    """病历送报统计工具主应用类 - PyQt5版本"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("病历送报统计工具 v2.0")
        self.setGeometry(0, 0, 1000, 700)  # 固定在左上角
        
        # 设置窗口图标
        self.setWindowIcon(QIcon('logo.ico'))
        
        # 初始化数据库和数据处理器
        self.db_manager = DatabaseManager()
        self.data_processor = DataProcessor()
        
        # 当前选择的年份
        self.current_year = datetime.now().year
        
        # 初始化UI
        self.init_ui()
        
        # 加载数据
        self.load_available_years()
        self.load_department_config()
        self.update_display()
    
    def init_ui(self):
        """初始化用户界面"""
        # 主窗口部件
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        
        # 作者信息（左上角）
        author_layout = QHBoxLayout()
        author_label = QLabel()
        author_label.setText('<a href="https://github.com/BNDou" style="color: blue; text-decoration: none;">by BNDou. v20260120</a>')
        author_label.setOpenExternalLinks(True)
        author_label.setFont(QFont('微软雅黑', 9))
        author_layout.addWidget(author_label)
        author_layout.addStretch()  # 右侧留空
        main_layout.addLayout(author_layout)
        
        # 标题
        title_label = QLabel("病历送报统计工具 v2.0")
        title_label.setFont(QFont('微软雅黑', 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)
        
        # 创建上下分布的主要区域
        top_layout = QHBoxLayout()
        main_layout.addLayout(top_layout)
        
        # 上方左侧：控制和操作面板
        left_panel = QVBoxLayout()
        # 设置stretch因子，使左侧更窄，右侧更宽 (1:6)
        top_layout.addLayout(left_panel, 1)
        
        # 上方右侧：结果显示面板
        right_panel = QVBoxLayout()
        # 设置stretch因子，使左侧更窄，右侧更宽
        top_layout.addLayout(right_panel, 6)
        
        # 添加控制区域到左侧
        left_panel.addLayout(self.create_year_selection())
        left_panel.addLayout(self.create_department_config())
        left_panel.addLayout(self.create_file_operations())
        left_panel.addLayout(self.create_action_buttons())
        
        # 添加结果显示到右侧
        right_panel.addWidget(self.create_results_display())
        
        # 创建独立的下方日志区域
        log_group = QGroupBox("运行日志")
        log_layout = QVBoxLayout()
        
        # 日志文本框
        self.log_text = QTextEdit()
        self.log_text.setFont(QFont('Courier New', 9))
        self.log_text.setReadOnly(True)
        
        log_layout.addWidget(self.log_text)
        log_group.setLayout(log_layout)
        main_layout.addWidget(log_group)
        
        # 添加状态栏
        main_layout.addWidget(self.create_status_bar())
    
    def create_year_selection(self):
        """创建年份选择区域"""
        layout = QHBoxLayout()
        group = QGroupBox("年份选择")
        group_layout = QHBoxLayout()
        
        label = QLabel("选择年份:")
        
        self.year_combobox = QLineEdit()
        self.year_combobox.setMinimumWidth(120)
        self.year_combobox.setPlaceholderText("请输入年份")
        self.year_combobox.textChanged.connect(self.on_year_changed)
        
        group_layout.addWidget(label)
        group_layout.addWidget(self.year_combobox)
        group_layout.addStretch()
        group.setLayout(group_layout)
        
        layout.addWidget(group)
        return layout
    
    def create_department_config(self):
        """创建科室配置区域"""
        layout = QHBoxLayout()
        group = QGroupBox("科室配置")
        group_layout = QGridLayout()
        
        # 科室输入框
        label = QLabel("科室名称:")
        self.dept_input = QLineEdit()
        self.dept_input.setPlaceholderText("请输入科室名称")
        
        # 增加按钮
        self.add_dept_btn = QPushButton("增加")
        self.add_dept_btn.clicked.connect(self.add_department)
        
        # 科室计数标签和下拉列表
        self.dept_count_label = QLabel("科室数: 0")
        self.dept_combobox = QComboBox()
        self.dept_combobox.setMinimumWidth(150)
        
        # 删除按钮
        self.remove_dept_btn = QPushButton("删除")
        self.remove_dept_btn.clicked.connect(self.remove_department)
        
        # 添加到布局
        group_layout.addWidget(label, 0, 0)
        group_layout.addWidget(self.dept_input, 0, 1)
        group_layout.addWidget(self.add_dept_btn, 0, 2)
        group_layout.addWidget(self.dept_count_label, 1, 0)
        group_layout.addWidget(self.dept_combobox, 1, 1)
        group_layout.addWidget(self.remove_dept_btn, 1, 2)
        group_layout.setColumnStretch(1, 1)
        
        group.setLayout(group_layout)
        layout.addWidget(group)
        return layout
    
    def create_file_operations(self):
        """创建文件操作区域"""
        layout = QVBoxLayout()
        group = QGroupBox("文件操作")
        group_layout = QVBoxLayout()
        
        # 文件操作按钮
        button_layout = QHBoxLayout()
        self.upload_btn = QPushButton("上传Excel文件")
        self.upload_btn.clicked.connect(self.upload_files)
        
        self.clear_files_btn = QPushButton("清除文件列表")
        self.clear_files_btn.clicked.connect(self.clear_file_list)
        
        self.process_btn = QPushButton("开始处理文件")
        self.process_btn.clicked.connect(self.start_processing)
        
        button_layout.addWidget(self.upload_btn)
        button_layout.addWidget(self.clear_files_btn)
        button_layout.addWidget(self.process_btn)
        
        # 文件列表
        self.file_listwidget = QListWidget()
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        
        group_layout.addLayout(button_layout)
        group_layout.addWidget(self.file_listwidget)
        group_layout.addWidget(self.progress_bar)
        group.setLayout(group_layout)
        
        layout.addWidget(group)
        return layout
    
    def create_results_display(self):
        """创建结果显示区域"""
        group = QGroupBox("统计结果")
        group_layout = QVBoxLayout()
        
        # 第一行：左侧年度统计汇总，右侧整体回收率
        top_row_layout = QHBoxLayout()
        
        # 左侧：年度统计汇总
        left_group = QGroupBox("年度统计汇总")
        left_layout = QVBoxLayout()
        self.summary_label = QLabel("请选择年份并上传数据文件")
        self.summary_label.setFont(QFont('微软雅黑', 10))
        left_layout.addWidget(self.summary_label)
        left_group.setLayout(left_layout)
        
        # 右侧：整体回收率
        right_group = QGroupBox("整体回收率")
        right_layout = QVBoxLayout()
        self.recovery_rate_label = QLabel("暂无数据")
        self.recovery_rate_label.setFont(QFont('微软雅黑', 10))
        right_layout.addWidget(self.recovery_rate_label)
        right_group.setLayout(right_layout)
        
        # 添加到第一行，设置比例 3:2
        top_row_layout.addWidget(left_group, 3)
        top_row_layout.addWidget(right_group, 2)
        
        # 第二行：详细数据显示
        bottom_group = QGroupBox("详细数据")
        bottom_layout = QVBoxLayout()
        self.result_text = QTextEdit()
        self.result_text.setFont(QFont('Courier New', 9))
        self.result_text.setReadOnly(True)
        bottom_layout.addWidget(self.result_text)
        bottom_group.setLayout(bottom_layout)
        
        # 将两行添加到主布局
        group_layout.addLayout(top_row_layout, 1)  # 第一行占1/4高度
        group_layout.addWidget(bottom_group, 3)     # 第二行占3/4高度
        group.setLayout(group_layout)
        
        return group
    
    def create_action_buttons(self):
        """创建操作按钮区域"""
        layout = QHBoxLayout()
        
        self.export_btn = QPushButton("导出当前年份统计结果")
        self.export_btn.clicked.connect(self.export_results)
        
        self.clear_data_btn = QPushButton("清空当前年份数据")
        self.clear_data_btn.clicked.connect(self.clear_current_year_data)
        
        layout.addWidget(self.export_btn)
        layout.addWidget(self.clear_data_btn)
        layout.addStretch()
        
        return layout
    
    def create_status_bar(self):
        """创建状态栏"""
        self.status_label = QLabel("就绪")
        self.status_label.setFrameStyle(QLabel.Panel | QLabel.Sunken)
        return self.status_label
    
    def load_available_years(self):
        """加载可用的年份推荐"""
        try:
            years = self.db_manager.get_available_years()
            current_year = datetime.now().year
            common_years = [current_year - 2, current_year - 1, current_year, current_year + 1]
            
            all_years = list(set(years + common_years))
            all_years.sort(reverse=True)
            
            # 为新用户界面创建年份历史列表（用于后续可能的自动完成功能）
            self.available_years = [str(year) for year in all_years]
            
            # 设置默认年份
            self.year_combobox.setText(str(current_year))
            self.current_year = current_year
            
            # 显示推荐年份信息
            available_recommendation = "支持年份: " + "、".join([str(year) for year in all_years[:6]])  # 限制显示数量
            if len(all_years) > 6:
                available_recommendation += "..."
            self.set_status(available_recommendation)
            
        except Exception as e:
            self.show_error(f"加载年份列表失败: {str(e)}")
    
    def update_dept_count_display(self):
        """更新科室计数显示（排除空选项）"""
        count = max(0, self.dept_combobox.count() - 1)  # 减去空选项
        self.dept_count_label.setText(f"科室数: {count}")

    def load_department_config(self):
        """加载科室配置"""
        try:
            departments = self.db_manager.get_department_config()
            self.dept_combobox.clear()
            
            # 添加空选项作为默认选择
            self.dept_combobox.addItem("请选择科室...")
            
            if departments:
                self.dept_combobox.addItems(departments)
                self.set_status(f"已加载 {len(departments)} 个科室配置")
            else:
                self.set_status("暂无科室配置")
            
            # 设置默认选择为空选项
            self.dept_combobox.setCurrentIndex(0)
            
            # 连接选择变化信号
            if not hasattr(self, '_dept_combobox_connected'):
                self.dept_combobox.currentIndexChanged.connect(self.on_department_selection_changed)
                self._dept_combobox_connected = True
            
            # 更新科室计数显示和删除按钮状态
            self.update_dept_count_display()
            self.update_delete_button_state()
                
        except Exception as e:
            self.show_error(f"加载科室配置失败: {str(e)}")
    
    def on_year_changed(self, year_text):
        """年份变化处理"""
        if year_text:
            try:
                year_num = int(year_text)
                current_year = datetime.now().year
                if year_num >= 1900 and year_num <= current_year + 10:  # 合理年份范围
                    self.current_year = year_num
                    self.update_display()
                    self.set_status(f"切换到 {year_text} 年")
                else:
                    self.set_status("年份格式不正确，请输入合理的年份")
            except ValueError:
                self.set_status("年份格式不正确，请输入数字")

    def validate_year_input(self, year_text):
        """验证年份输入是否有效"""
        if not year_text:
            return False
        
        try:
            year_num = int(year_text)
            current_year = datetime.now().year
            return 1900 <= year_num <= current_year + 10
        except ValueError:
            return False
    
    def add_department(self):
        """添加科室"""
        dept_name = self.dept_input.text().strip()
        if not dept_name:
            self.show_warning("请输入科室名称")
            return
        
        # 检查是否已存在
        current_items = [self.dept_combobox.itemText(i) for i in range(self.dept_combobox.count())]
        if dept_name in current_items:
            self.show_warning("该科室已存在")
            return
        
        try:
            # 保存到数据库
            self.db_manager.add_department(dept_name)
            
            # 更新界面
            self.dept_combobox.addItem(dept_name)
            self.dept_input.clear()
            
            # 更新科室计数显示
            self.update_dept_count_display()
            
            self.set_status(f"已添加科室: {dept_name}")
            
        except Exception as e:
            self.show_error(f"添加科室失败: {str(e)}")
    
    def remove_department(self):
        """删除科室"""
        current_index = self.dept_combobox.currentIndex()
        if current_index <= 0:  # 空选项或无效选择
            self.show_warning("请选择要删除的科室")
            return
        
        dept_name = self.dept_combobox.currentText()
        
        if self.show_confirmation(f"确定要删除科室 '{dept_name}' 吗？"):
            try:
                # 从数据库删除
                self.db_manager.remove_department(dept_name)
                
                # 更新界面（删除选中的项目，索引会自动调整回空选项）
                self.dept_combobox.removeItem(current_index)
                
                # 更新科室计数显示和按钮状态
                self.update_dept_count_display()
                self.update_delete_button_state()
                
                self.set_status(f"已删除科室: {dept_name}")
            
            except Exception as e:
                self.show_error(f"删除科室失败: {str(e)}")
    
    def on_department_selection_changed(self, index):
        """处理科室选择变化"""
        self.update_delete_button_state()
    
    def update_delete_button_state(self):
        """更新删除按钮状态"""
        current_index = self.dept_combobox.currentIndex()
        # 如果选择的是第一个空选项（索引为0），则禁用删除按钮
        if current_index <= 0:
            self.remove_dept_btn.setEnabled(False)
        else:
            self.remove_dept_btn.setEnabled(True)
    
    def upload_files(self):
        """上传文件"""
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "选择Excel文件", "", "Excel文件 (*.xlsx *.xls)"
        )
        
        if not file_paths:
            return
        
        # 添加到列表
        for file_path in file_paths:
            if not self.is_file_in_list(file_path):
                self.file_listwidget.addItem(file_path)
        
        self.set_status(f"已添加 {len(file_paths)} 个文件")
    
    def clear_file_list(self):
        """清除文件列表"""
        self.file_listwidget.clear()
        self.set_status("已清除文件列表")
    
    def is_file_in_list(self, file_path):
        """检查文件是否已在列表中"""
        for i in range(self.file_listwidget.count()):
            if self.file_listwidget.item(i).text() == file_path:
                return True
        return False
    
    def start_processing(self):
        """开始处理文件"""
        file_count = self.file_listwidget.count()
        if file_count == 0:
            self.show_warning("请先添加要处理的文件")
            return
        
        # 获取文件列表
        file_list = []
        for i in range(file_count):
            file_list.append(self.file_listwidget.item(i).text())
        
        # 检查年份数据
        try:
            year_data = self.db_manager.get_year_data(self.current_year)
            if year_data:
                if not self.show_confirmation(
                    f"{self.current_year} 年已有数据，是否清除并重新导入？"
                ):
                    self.set_status("操作已取消")
                    return
                
                # 清除现有数据
                self.db_manager.clear_year_data(self.current_year)
        except Exception as e:
            self.show_error(f"检查年份数据失败: {str(e)}")
            return
        
        # 创建并启动处理线程
        self.processor = FileProcessor(
            file_list, self.current_year, self.db_manager, self.data_processor
        )
        
        # 连接信号
        self.processor.signals.progress.connect(self.progress_bar.setValue)
        self.processor.signals.status.connect(self.set_status)
        self.processor.signals.error.connect(self.append_error)
        self.processor.signals.result.connect(self.on_processing_result)
        self.processor.signals.finished.connect(self.on_processing_finished)
        
        # 禁用按钮，开始处理
        self.set_controls_enabled(False)
        self.processor.start()
    
    def set_controls_enabled(self, enabled):
        """设置控件启用状态"""
        self.upload_btn.setEnabled(enabled)
        self.clear_files_btn.setEnabled(enabled)
        self.process_btn.setEnabled(enabled)
        self.year_combobox.setEnabled(enabled)
        self.export_btn.setEnabled(enabled)
        self.clear_data_btn.setEnabled(enabled)
    
    def append_log(self, message):
        """添加日志信息到日志窗口"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        current_text = self.log_text.toPlainText()
        self.log_text.setPlainText(current_text + "\n" + f"[{timestamp}] {message}")
        # 滚动到底部
        self.log_text.verticalScrollBar().setValue(self.log_text.verticalScrollBar().maximum())
    
    def append_error(self, message):
        """添加错误信息到结果窗口和日志窗口"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # 添加到结果窗口
        current_text = self.result_text.toPlainText()
        self.result_text.setPlainText(current_text + "\n" + f"[错误] {message}")
        
        # 添加到日志窗口
        current_log = self.log_text.toPlainText()
        self.log_text.setPlainText(current_log + "\n" + f"[{timestamp}] [错误] {message}")
        # 滚动到底部
        self.log_text.verticalScrollBar().setValue(self.log_text.verticalScrollBar().maximum())
    
    def append_status_to_log(self, message):
        """添加状态信息到日志窗口"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        current_log = self.log_text.toPlainText()
        self.log_text.setPlainText(current_log + "\n" + f"[{timestamp}] [状态] {message}")
        # 滚动到底部
        self.log_text.verticalScrollBar().setValue(self.log_text.verticalScrollBar().maximum())
    
    def on_processing_result(self, success, message):
        """处理结果信号"""
        if success:
            self.show_info(message)
        else:
            self.show_warning(message)
    
    def on_processing_finished(self):
        """处理完成信号"""
        # 启用控件
        self.set_controls_enabled(True)
        
        # 清除文件列表
        self.clear_file_list()
        
        # 更新显示
        self.update_display()
        
        self.set_status("处理完成")
    
    def update_display(self):
        """更新显示内容"""
        try:
            # 获取年份汇总数据
            summary = self.db_manager.get_year_summary(self.current_year)
            
            if summary:
                # 年度统计汇总（左侧）
                summary_text = f"{self.current_year} 年\n"
                summary_text += f"总出院人数: {summary['总出院人数']:,}\n"
                summary_text += f"总当日回收: {summary['总当日回收']:,}\n"
                summary_text += f"总二日回收: {summary['总二日回收']:,}\n"
                summary_text += f"总三日回收: {summary['总三日回收']:,}\n"
                summary_text += f"总七日回收: {summary['总七日回收']:,}"
            else:
                summary_text = f"{self.current_year} 年暂无数据\n请上传Excel文件进行统计"
            
            self.summary_label.setText(summary_text)
            
            # 整体回收率（右侧）
            if summary and summary['总出院人数'] > 0:
                discharge_total = summary['总出院人数']
                recovery_text = f"{self.current_year} 年\n"
                recovery_text += f"当日回收率: {summary['总当日回收']/discharge_total*100:.2f}%\n"
                recovery_text += f"二日回收率: {summary['总二日回收']/discharge_total*100:.2f}%\n"
                recovery_text += f"三日回收率: {summary['总三日回收']/discharge_total*100:.2f}%\n"
                recovery_text += f"七日回收率: {summary['总七日回收']/discharge_total*100:.2f}%"
            else:
                recovery_text = f"{self.current_year} 年\n暂无数据\n无法计算回收率"
            
            self.recovery_rate_label.setText(recovery_text)
            
            # 获取详细数据并显示（下方）
            detailed_data = self.db_manager.get_year_data(self.current_year)
            
            if detailed_data:
                # 表格标题
                result_text = f"{'月份':<6}{'科室':<15}{'出院人数':<10}{'当日回收':<10}{'二日回收':<10}{'三日回收':<10}{'七日回收':<10}\n"
                result_text += "-" * 80 + "\n"
                
                # 表格数据
                for row in detailed_data:
                    result_text += f"{row[0]:<6}{row[1]:<15}{row[2]:<10}{row[3]:<10}{row[4]:<10}{row[5]:<10}{row[6]:<10}\n"
            else:
                result_text = "暂无详细数据"
            
            self.result_text.setPlainText(result_text)
            
        except Exception as e:
            self.show_error(f"更新显示时发生错误: {str(e)}")
    
    def export_results(self):
        """导出统计结果为Excel文件"""
        try:
            # 获取当前年份的汇总和详细数据
            year_summary = self.db_manager.get_year_summary(self.current_year)
            year_data = self.db_manager.get_year_data(self.current_year)
            
            if not year_data:
                self.show_warning(f"{self.current_year} 年暂无数据可导出")
                return
            
            # 创建导出对话框
            file_path, _ = QFileDialog.getSaveFileName(
                self, "导出Excel文件", 
                f"出院病历送报统计_{self.current_year}年.xlsx", 
                "Excel文件 (*.xlsx)"
            )
            
            if not file_path:
                return
            
            import pandas as pd
            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                dept_totals = {}
                for row in year_data:
                    month, department, discharges, day1, day2, day3, day7 = row
                    if department not in dept_totals:
                        dept_totals[department] = {'出院人数': 0, '当日回收': 0, '二日回收': 0, '三日回收': 0, '七日回收': 0}
                    dept_totals[department]['出院人数'] += discharges
                    dept_totals[department]['当日回收'] += day1
                    dept_totals[department]['二日回收'] += day2
                    dept_totals[department]['三日回收'] += day3
                    dept_totals[department]['七日回收'] += day7
                export_data = []
                for department, totals in dept_totals.items():
                    discharges = totals['出院人数']
                    day1_count = totals['当日回收']
                    day2_count = totals['二日回收']
                    day3_count = totals['三日回收']
                    day7_count = totals['七日回收']
                    day1_rate = (day1_count / discharges * 100) if discharges > 0 else 0
                    day2_rate = (day2_count / discharges * 100) if discharges > 0 else 0
                    day3_rate = (day3_count / discharges * 100) if discharges > 0 else 0
                    day7_rate = (day7_count / discharges * 100) if discharges > 0 else 0
                    export_data.append([department, discharges, f"{day1_rate:.2f}%", f"{day2_rate:.2f}%", f"{day3_rate:.2f}%", f"{day7_rate:.2f}%"])
                if year_summary:
                    total_discharges = year_summary['总出院人数']
                    total_day1_rate = year_summary['当日回收率']
                    total_day2_rate = year_summary['二日回收率']
                    total_day3_rate = year_summary['三日回收率']
                    total_day7_rate = year_summary['七日回收率']
                    export_data.append(["总计", total_discharges, f"{total_day1_rate:.2f}%", f"{total_day2_rate:.2f}%", f"{total_day3_rate:.2f}%", f"{total_day7_rate:.2f}%"])
                df = pd.DataFrame(export_data, columns=['科室', '出院人数', '当日回收率', '二日回收率', '三日回收率', '七日回收率'])
                df.to_excel(writer, index=False, startrow=1, sheet_name='全年汇总')
                workbook = writer.book
                worksheet = writer.sheets['全年汇总']
                from openpyxl.styles import Alignment, Font, PatternFill
                worksheet.merge_cells('A1:F1')
                title_cell = worksheet['A1']
                title_cell.value = f"{self.current_year}年出院病历报送情况"
                title_cell.font = Font(name='仿宋', size=20, bold=True)
                title_cell.alignment = Alignment(horizontal='center', vertical='center')
                worksheet.row_dimensions[1].height = 34
                header_font = Font(name='宋体', size=12, bold=True)
                header_fill = PatternFill(start_color='D2D2D2', end_color='D2D2D2', fill_type='solid')
                header_alignment = Alignment(horizontal='center', vertical='center')
                for col_idx in range(1, 7):
                    cell = worksheet.cell(row=2, column=col_idx)
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = header_alignment
                worksheet.row_dimensions[2].height = 22.5
                data_font = Font(name='宋体', size=12)
                totals_font = Font(name='宋体', size=12, bold=True)
                data_alignment = Alignment(horizontal='center', vertical='center')
                for row_idx in range(3, len(export_data) + 3):
                    worksheet.row_dimensions[row_idx].height = 17
                    is_totals_row = (row_idx == len(export_data) + 2)
                    row_font = totals_font if is_totals_row else data_font
                    for col_idx in range(1, 7):
                        cell = worksheet.cell(row=row_idx, column=col_idx)
                        cell.font = row_font
                        cell.alignment = data_alignment
                from openpyxl.styles import Border, Side
                thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
                for row_idx in range(2, len(export_data) + 3):
                    for col_idx in range(1, 7):
                        cell = worksheet.cell(row=row_idx, column=col_idx)
                        cell.border = thin_border
                worksheet.column_dimensions['A'].width = 19
                worksheet.column_dimensions['B'].width = 11
                worksheet.column_dimensions['C'].width = 13
                worksheet.column_dimensions['D'].width = 13
                worksheet.column_dimensions['E'].width = 13
                worksheet.column_dimensions['F'].width = 13
                quarters = [
                    ('第一季度', {'01', '02', '03'}),
                    ('第二季度', {'04', '05', '06'}),
                    ('第三季度', {'07', '08', '09'}),
                    ('第四季度', {'10', '11', '12'}),
                ]
                for q_name, q_months in quarters:
                    q_dept = {}
                    q_total_discharges = 0
                    q_total_day1 = 0
                    q_total_day2 = 0
                    q_total_day3 = 0
                    q_total_day7 = 0
                    for row in year_data:
                        month, department, discharges, day1, day2, day3, day7 = row
                        if month in q_months:
                            if department not in q_dept:
                                q_dept[department] = {'出院人数': 0, '当日回收': 0, '二日回收': 0, '三日回收': 0, '七日回收': 0}
                            q_dept[department]['出院人数'] += discharges
                            q_dept[department]['当日回收'] += day1
                            q_dept[department]['二日回收'] += day2
                            q_dept[department]['三日回收'] += day3
                            q_dept[department]['七日回收'] += day7
                            q_total_discharges += discharges
                            q_total_day1 += day1
                            q_total_day2 += day2
                            q_total_day3 += day3
                            q_total_day7 += day7
                    if not q_dept:
                        continue
                    q_export = []
                    for department, totals in q_dept.items():
                        discharges = totals['出院人数']
                        day1_count = totals['当日回收']
                        day2_count = totals['二日回收']
                        day3_count = totals['三日回收']
                        day7_count = totals['七日回收']
                        day1_rate = (day1_count / discharges * 100) if discharges > 0 else 0
                        day2_rate = (day2_count / discharges * 100) if discharges > 0 else 0
                        day3_rate = (day3_count / discharges * 100) if discharges > 0 else 0
                        day7_rate = (day7_count / discharges * 100) if discharges > 0 else 0
                        q_export.append([department, discharges, f"{day1_rate:.2f}%", f"{day2_rate:.2f}%", f"{day3_rate:.2f}%", f"{day7_rate:.2f}%"])
                    q_day1_rate = (q_total_day1 / q_total_discharges * 100) if q_total_discharges > 0 else 0
                    q_day2_rate = (q_total_day2 / q_total_discharges * 100) if q_total_discharges > 0 else 0
                    q_day3_rate = (q_total_day3 / q_total_discharges * 100) if q_total_discharges > 0 else 0
                    q_day7_rate = (q_total_day7 / q_total_discharges * 100) if q_total_discharges > 0 else 0
                    q_export.append(["总计", q_total_discharges, f"{q_day1_rate:.2f}%", f"{q_day2_rate:.2f}%", f"{q_day3_rate:.2f}%", f"{q_day7_rate:.2f}%"])
                    q_df = pd.DataFrame(q_export, columns=['科室', '出院人数', '当日回收率', '二日回收率', '三日回收率', '七日回收率'])
                    q_df.to_excel(writer, index=False, startrow=1, sheet_name=q_name)
                    q_ws = writer.sheets[q_name]
                    q_ws.merge_cells('A1:F1')
                    t_cell = q_ws['A1']
                    t_cell.value = f"{self.current_year}年{q_name}统计结果"
                    t_cell.font = Font(name='仿宋', size=20, bold=True)
                    t_cell.alignment = Alignment(horizontal='center', vertical='center')
                    q_ws.row_dimensions[1].height = 34
                    for col_idx in range(1, 7):
                        cell = q_ws.cell(row=2, column=col_idx)
                        cell.font = header_font
                        cell.fill = header_fill
                        cell.alignment = header_alignment
                    q_ws.row_dimensions[2].height = 22.5
                    for row_idx in range(3, len(q_export) + 3):
                        q_ws.row_dimensions[row_idx].height = 17
                        is_totals_row = (row_idx == len(q_export) + 2)
                        row_font = totals_font if is_totals_row else data_font
                        for col_idx in range(1, 7):
                            cell = q_ws.cell(row=row_idx, column=col_idx)
                            cell.font = row_font
                            cell.alignment = data_alignment
                    for row_idx in range(2, len(q_export) + 3):
                        for col_idx in range(1, 7):
                            cell = q_ws.cell(row=row_idx, column=col_idx)
                            cell.border = thin_border
                    q_ws.column_dimensions['A'].width = 19
                    q_ws.column_dimensions['B'].width = 11
                    q_ws.column_dimensions['C'].width = 13
                    q_ws.column_dimensions['D'].width = 13
                    q_ws.column_dimensions['E'].width = 13
                    q_ws.column_dimensions['F'].width = 13
                all_df = pd.DataFrame(year_data, columns=['月份', '科室', '出院人数', '当日回收', '二日回收', '三日回收', '七日回收'])
                all_df.to_excel(writer, index=False, startrow=1, sheet_name='当年全部数据')
                all_ws = writer.sheets['当年全部数据']
                all_ws.merge_cells('A1:G1')
                a_cell = all_ws['A1']
                a_cell.value = f"{self.current_year}年全部数据"
                a_cell.font = Font(name='仿宋', size=20, bold=True)
                a_cell.alignment = Alignment(horizontal='center', vertical='center')
                all_ws.row_dimensions[1].height = 34
                for col_idx in range(1, 8):
                    cell = all_ws.cell(row=2, column=col_idx)
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = header_alignment
                all_ws.row_dimensions[2].height = 22.5
                for row_idx in range(3, len(year_data) + 3):
                    all_ws.row_dimensions[row_idx].height = 17
                    for col_idx in range(1, 8):
                        cell = all_ws.cell(row=row_idx, column=col_idx)
                        cell.font = data_font
                        cell.alignment = data_alignment
                for row_idx in range(2, len(year_data) + 3):
                    for col_idx in range(1, 8):
                        cell = all_ws.cell(row=row_idx, column=col_idx)
                        cell.border = thin_border
                all_ws.column_dimensions['A'].width = 8
                all_ws.column_dimensions['B'].width = 19
                all_ws.column_dimensions['C'].width = 11
                all_ws.column_dimensions['D'].width = 11
                all_ws.column_dimensions['E'].width = 11
                all_ws.column_dimensions['F'].width = 11
                all_ws.column_dimensions['G'].width = 11
            self.show_info(f"导出成功！\n已保存到: {file_path}")
            self.set_status(f"已导出 {self.current_year} 年统计结果")
        except Exception as e:
            self.show_error(f"导出失败: {str(e)}")
    
    def clear_current_year_data(self):
        """清空当前年份数据"""
        if not self.show_confirmation(
            f"确定要清空 {self.current_year} 年的所有数据吗？\n此操作不可撤销。"
        ):
            return
        
        try:
            self.db_manager.clear_year_data(self.current_year)
            self.db_manager.update_year_statistics(self.current_year)
            self.update_display()
            self.set_status(f"已清空 {self.current_year} 年数据")
            self.show_info(f"{self.current_year} 年数据已清空")
        except Exception as e:
            self.show_error(f"清空数据时发生错误: {str(e)}")
    
    def set_status(self, message):
        """设置状态栏信息并记录到日志"""
        self.status_label.setText(message)
        self.append_status_to_log(message)
    
    def show_error(self, message):
        """显示错误消息"""
        QMessageBox.critical(self, "错误", message)
        self.set_status("错误发生")
    
    def show_warning(self, message):
        """显示警告消息"""
        QMessageBox.warning(self, "警告", message)
    
    def show_info(self, message):
        """显示信息消息"""
        QMessageBox.information(self, "信息", message)
    
    def show_confirmation(self, message):
        """显示确认对话框"""
        reply = QMessageBox.question(
            self, "确认操作", message,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        return reply == QMessageBox.Yes


def main():
    """主函数"""
    app = QApplication(sys.argv)
    
    # 设置应用程序样式
    app.setStyle('Fusion')
    
    # 创建主窗口
    window = MedicalRecordStatisticsApp()
    window.show()
    
    # 运行应用程序
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
