#!/usr/bin/env python
# coding=utf-8
'''
FilePath     : /medical-record-report-stats/data_processor.py
Description  : 数据处理模块
Author       : BNDou
Date         : 2026-01-20 23:07:48
LastEditTime : 2026-01-21 05:52:26
'''
import pandas as pd
import os
from datetime import datetime


class DataProcessor:
    """数据处理类"""
    
    def __init__(self):
        """初始化数据处理类"""
        self.required_columns = [
            '科室', '出院人数', '当日回收率', '二日回收率', 
            '三日回收率', '七日回收率'
        ]
        
        # 列名的多种可能写法（处理Excel中的格式差异）
        self.column_variants = {
            '科室': ['科室', '科室名称', '部门'],
            '出院人数': ['出院人数', '出院', '出院患者数', '出院患者'],
            '当日回收率': ['当日回收率', '当日回收比例', '当日回收', '一日回收率', '一天回收率'],
            '二日回收率': ['二日回收率', '二日回收比例', '二日回收', '二日回收率%', '第二日回收率'],
            '三日回收率': ['三日回收率', '三日回收比例', '三日回收', '三日回收率%', '第三日回收率'],
            '七日回收率': ['七日回收率', '七日回收比例', '七日回收', '七日回收率%', '第七日回收率']
        }
    
    def validate_excel_structure(self, file_path):
        """验证Excel文件结构是否正确"""
        try:
            # 读取Excel文件的前两行来分析结构
            df = pd.read_excel(file_path, nrows=2, header=None)
            
            # 尝试两种格式：
            # 格式1：列标题在第1行（原有格式）
            # 格式2：列标题在第2行（新格式）
            
            # 检查第二行是否可以作为列标题（包含必需的列名信息）
            second_row = [str(cell).strip().lower() for cell in df.iloc[1].tolist() if pd.notna(cell)]
            column_mapping = self._find_column_mapping(second_row)
            
            if len(column_mapping) >= len(self.required_columns) * 0.8:  # 如果第二行匹配到80%以上的列
                # 确定为第二行标题格式
                return True, "文件格式正确（列标题在第二行）"
            else:
                # 检查第一行是否可以作为列标题
                first_row = [str(cell).strip().lower() for cell in df.iloc[0].tolist() if pd.notna(cell)]
                column_mapping = self._find_column_mapping(first_row)
                
                if len(column_mapping) >= len(self.required_columns) * 0.8:
                    # 确定为第一行标题格式
                    return True, "文件格式正确（列标题在第一行）"
                else:
                    # 两种格式都不匹配
                    first_row_cols = [str(cell) for cell in df.iloc[0].tolist() if pd.notna(cell)][:6]
                    second_row_cols = [str(cell) for cell in df.iloc[1].tolist() if pd.notna(cell)][:6]
                    
                    return False, f"无法识别列标题格式\n第一行: {', '.join(first_row_cols)}\n第二行: {', '.join(second_row_cols)}"
            
        except Exception as e:
            return False, f"文件读取失败: {str(e)}"
    
    def _find_column_mapping(self, excel_columns):
        """找到Excel列名与标准列名的映射关系"""
        column_mapping = {}
        
        for required_col, variants in self.column_variants.items():
            # 将变体转换为小写进行比较
            variants_lower = [v.lower() for v in variants]
            
            for i, excel_col in enumerate(excel_columns):
                if excel_col in variants_lower:
                    column_mapping[required_col] = i
                    break
                
                # 模糊匹配：检查关键词
                excel_col_words = excel_col.replace('%', '').replace('率', '')
                for variant in variants:
                    variant_words = variant.lower().replace('%', '').replace('率', '')
                    if variant_words in excel_col_words or excel_col_words in variant_words:
                        column_mapping[required_col] = i
                        break
                
                if required_col in column_mapping:
                    break
        
        return column_mapping
    
    def extract_data_from_excel(self, file_path):
        """从Excel文件中提取数据"""
        try:
            # 读取Excel文件的原始数据（不指定header）
            df_raw = pd.read_excel(file_path, header=None)
            
            # 分析前两行来确定标题格式
            first_row = [str(cell).strip() for cell in df_raw.iloc[0].tolist() if pd.notna(cell)]
            second_row = [str(cell).strip().lower() for cell in df_raw.iloc[1].tolist() if pd.notna(cell)]
            
            # 尝试在第二行找到列映射
            column_mapping = self._find_column_mapping(second_row)
            
            if len(column_mapping) >= len(self.required_columns) * 0.8:
                # 确定为第二行标题格式，数据从第三行开始
                header_row = 1  # 第二行（0-indexed）
                data_start_row = 2  # 第三行开始是数据
            else:
                # 检查第一行
                first_row_lower = [cell.lower() for cell in first_row]
                column_mapping = self._find_column_mapping(first_row_lower)
                
                if len(column_mapping) >= len(self.required_columns) * 0.8:
                    # 确定为第一行标题格式
                    header_row = 0  # 第一行
                    data_start_row = 1  # 第二行开始是数据
                else:
                    raise ValueError("无法确定列标题的位置")
            
            # 重新读取Excel文件，使用正确的标题行
            df = pd.read_excel(file_path, header=header_row)
            
            # 检查必要的列是否存在
            missing_columns = []
            for col in self.required_columns:
                if col not in column_mapping:
                    missing_columns.append(col)
            
            if missing_columns:
                raise ValueError(f"找不到必需的列: {', '.join(missing_columns)}")
            
            extracted_data = []
            
            # 遍历每一行数据
            for index, row in df.iterrows():
                # 跳过空行
                department_col = column_mapping['科室']
                discharges_col = column_mapping['出院人数']
                
                if pd.isna(row.iloc[department_col]) or pd.isna(row.iloc[discharges_col]):
                    continue
                
                # 提取数据
                department = str(row.iloc[department_col]).strip()
                discharges = int(row.iloc[discharges_col])
                
                # 提取回收率数据
                day1_col = column_mapping['当日回收率']
                day2_col = column_mapping['二日回收率']
                day3_col = column_mapping['三日回收率']
                day7_col = column_mapping['七日回收率']
                
                day1_rate = float(row.iloc[day1_col]) / 100 if pd.notna(row.iloc[day1_col]) else 0.0
                day2_rate = float(row.iloc[day2_col]) / 100 if pd.notna(row.iloc[day2_col]) else 0.0
                day3_rate = float(row.iloc[day3_col]) / 100 if pd.notna(row.iloc[day3_col]) else 0.0
                day7_rate = float(row.iloc[day7_col]) / 100 if pd.notna(row.iloc[day7_col]) else 0.0
                
                # 计算回收数量（四舍五入取整），回收率保持两位小数
                day1_recovery = round(discharges * day1_rate)
                day2_recovery = round(discharges * day2_rate)
                day3_recovery = round(discharges * day3_rate)
                day7_recovery = round(discharges * day7_rate)
                
                # 确保回收率保留两位小数
                day1_rate = round(day1_rate, 4)  # 内部计算用4位，显示用2位
                day2_rate = round(day2_rate, 4)
                day3_rate = round(day3_rate, 4)
                day7_rate = round(day7_rate, 4)
                
                extracted_data.append({
                    '科室': department,
                    '出院人数': discharges,
                    '当日回收率': day1_rate,
                    '二日回收率': day2_rate,
                    '三日回收率': day3_rate,
                    '七日回收率': day7_rate,
                    '当日回收': day1_recovery,
                    '二日回收': day2_recovery,
                    '三日回收': day3_recovery,
                    '七日回收': day7_recovery
                })
            
            return True, "数据提取成功", extracted_data, first_row
            
        except Exception as e:
            return False, f"数据提取失败: {str(e)}", [], []
    
    def extract_month_from_first_row(self, first_row_content):
        """从第一行内容中提取月份信息"""
        if not first_row_content:
            return None
        
        content = ' '.join(first_row_content).lower()
        
        # 常见的月份表示方式 - 添加"月份"后缀的支持
        month_patterns = {
            '01': ['一月', '1月', 'jan', 'january', '01月', '一月份', '1月份', '01月份'],
            '02': ['二月', '2月', 'feb', 'february', '02月', '二月份', '2月份', '02月份'],
            '03': ['三月', '3月', 'mar', 'march', '03月', '三月份', '3月份', '03月份'],
            '04': ['四月', '4月', 'apr', 'april', '04月', '四月份', '4月份', '04月份'],
            '05': ['五月', '5月', 'may', 'may', '05月', '五月份', '5月份', '05月份'],
            '06': ['六月', '6月', 'jun', 'june', '06月', '六月份', '6月份', '06月份'],
            '07': ['七月', '7月', 'jul', 'july', '07月', '七月份', '7月份', '07月份'],
            '08': ['八月', '8月', 'aug', 'august', '08月', '八月份', '8月份', '08月份'],
            '09': ['九月', '9月', 'sep', 'september', '09月', '九月份', '9月份', '09月份'],
            '10': ['十月', '10月', 'oct', 'october', '十月份', '10月份'],
            '11': ['十一月', '11月', 'nov', 'november', '十一月份', '11月份'],
            '12': ['十二月', '12月', 'dec', 'december', '十二月份', '12月份']
        }
        
        for month_num, patterns in month_patterns.items():
            for pattern in patterns:
                if pattern in content:
                    return month_num
        
        return None
    
    def determine_month_from_filename_or_content(self, file_path, first_row_content=None):
        """从文件名或第一行内容中确定月份"""
        
        # 优先从文件名中提取月份（更可靠）
        filename = os.path.basename(file_path)
        month = self.extract_month_from_filename(filename)
        if month:
            return month
        
        # 如果文件名中没有找到，再尝试从第一行内容中提取
        if first_row_content:
            month = self.extract_month_from_first_row(first_row_content)
            if month:
                return month
        
        # 如果都无法判断，返回None让上层处理
        return None
    
    def extract_month_from_filename(self, filename):
        """从文件名中提取月份信息"""
        filename_lower = filename.lower()
        
        # 常见的月份表示方式 - 添加"月份"后缀的支持
        month_patterns = {
            '01': ['一月', '1月', 'jan', 'january', '01月', '一月份', '1月份', '01月份'],
            '02': ['二月', '2月', 'feb', 'february', '02月', '二月份', '2月份', '02月份'],
            '03': ['三月', '3月', 'mar', 'march', '03月', '三月份', '3月份', '03月份'],
            '04': ['四月', '4月', 'apr', 'april', '04月', '四月份', '4月份', '04月份'],
            '05': ['五月', '5月', 'may', 'may', '05月', '五月份', '5月份', '05月份'],
            '06': ['六月', '6月', 'jun', 'june', '06月', '六月份', '6月份', '06月份'],
            '07': ['七月', '7月', 'jul', 'july', '07月', '七月份', '7月份', '07月份'],
            '08': ['八月', '8月', 'aug', 'august', '08月', '八月份', '8月份', '08月份'],
            '09': ['九月', '9月', 'sep', 'september', '09月', '九月份', '9月份', '09月份'],
            '10': ['十月', '10月', 'oct', 'october', '十月份', '10月份'],
            '11': ['十一月', '11月', 'nov', 'november', '十一月份', '11月份'],
            '12': ['十二月', '12月', 'dec', 'december', '十二月份', '12月份']
        }
        
        # 优先查找完整的月份描述
        # 为了处理'12月' vs '2月'的问题，我们先按特定顺序检查容易混淆的模式
        
        # 首先检查带数字前缀的月份（10月、11月、12月），因为它们容易与个位月份混淆
        for month_num in ['10', '11', '12']:
            patterns = month_patterns[month_num]
            for pattern in sorted(patterns, key=len, reverse=True):
                if pattern in filename_lower:
                    return month_num
        
        # 然后检查其他月份
        for month_num in ['01', '02', '03', '04', '05', '06', '07', '08', '09']:
            patterns = month_patterns[month_num]
            for pattern in sorted(patterns, key=len, reverse=True):
                if pattern in filename_lower:
                    return month_num
        
        # 对于纯数字文件名，使用正则表达式确保匹配完整的月份数字
        import re
        
        # 匹配文件名中的数字月份（避免匹配其他数字）
        # 支持格式：11.XLS, 11月.XLS, 11月份.XLS 等
        for month_num in ['01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12']:
            # 构建正则表达式，确保匹配独立的月份数字，前后不能是数字
            pattern = f"(?<![0-9]){month_num}(?![0-9])"
            if re.search(pattern, filename):
                return month_num
        
        return None
    
    def validate_data_integrity(self, data):
        """验证数据完整性"""
        if not data:
            return False, "没有数据需要处理"
        
        issues = []
        
        for i, row in enumerate(data):
            # 检查出院人数是否为正数
            if row['出院人数'] <= 0:
                issues.append(f"第{i+1}行: 出院人数必须大于0")
            
            # 检查回收率是否在合理范围内（0-100%）
            rates = ['当日回收率', '二日回收率', '三日回收率', '七日回收率']
            for rate_field in rates:
                rate = row[rate_field] * 100  # 转换为百分比
                if rate < 0 or rate > 100:
                    issues.append(f"第{i+1}行: {rate_field}超出合理范围(0-100%)")
            
            # 检查科室名称是否为空
            if not row['科室'] or row['科室'].strip() == '':
                issues.append(f"第{i+1}行: 科室名称不能为空")
        
        if issues:
            return False, f"数据验证发现问题:\n" + "\n".join(issues)
        
        return True, "数据验证通过"
    
    def filter_data_by_departments(self, data_list, target_departments):
        """根据科室列表过滤数据"""
        if not target_departments:
            return data_list
        
        filtered_data = [row for row in data_list if row['科室'] in target_departments]
        return filtered_data
    
    def get_statistics_summary(self, data):
        """获取数据汇总统计"""
        if not data:
            return None
        
        total_discharges = sum(row['出院人数'] for row in data)
        total_day1 = sum(row['当日回收'] for row in data)
        total_day2 = sum(row['二日回收'] for row in data)
        total_day3 = sum(row['三日回收'] for row in data)
        total_day7 = sum(row['七日回收'] for row in data)
        
        return {
            '总出院人数': total_discharges,
            '总当日回收': total_day1,
            '总二日回收': total_day2,
            '总三日回收': total_day3,
            '总七日回收': total_day7,
            '科室数量': len(data)
        }


# 测试代码
if __name__ == "__main__":
    processor = DataProcessor()
    
    # 创建测试数据
    test_data = [
        {
            '科室': '内科', '出院人数': 100,
            '当日回收率': 0.8, '二日回收率': 0.9, 
            '三日回收率': 0.95, '七日回收率': 0.98,
            '当日回收': 80, '二日回收': 90, 
            '三日回收': 95, '七日回收': 98
        },
        {
            '科室': '外科', '出院人数': 150,
            '当日回收率': 0.75, '二日回收率': 0.85,
            '三日回收率': 0.92, '七日回收率': 0.96,
            '当日回收': 113, '二日回收': 128,
            '三日回收': 138, '七日回收': 144
        }
    ]
    
    # 测试数据验证
    is_valid, message = processor.validate_data_integrity(test_data)
    print(f"数据验证结果: {is_valid}, 消息: {message}")
    
    # 测试统计汇总
    summary = processor.get_statistics_summary(test_data)
    print(f"统计汇总: {summary}")
    
    print("数据处理模块测试完成")
