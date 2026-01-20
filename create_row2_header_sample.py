#!/usr/bin/env python
# coding=utf-8
'''
FilePath     : /medical-record-report-stats/create_row2_header_sample.py
Description  : 创建第二行标题格式的示例Excel文件
Author       : BNDou
Date         : 2026-01-20 23:59:34
LastEditTime : 2026-01-21 05:52:24
'''

import pandas as pd
import numpy as np

def create_row2_header_excel():
    """创建第二行标题的Excel文件"""
    
    # 示例数据
    data = {
        '科室': ['内科', '外科', '儿科', '妇产科', '骨科'],
        '出院人数': [120, 95, 80, 65, 70],
        '当日回收率': [85.5, 88.2, 92.1, 90.5, 87.3],
        '二日回收率': [93.2, 94.5, 96.8, 95.2, 93.7],
        '三日回收率': [96.8, 97.3, 98.5, 97.9, 96.8],
        '七日回收率': [98.5, 98.9, 99.2, 99.1, 98.7]
    }
    
    # 创建DataFrame
    df = pd.DataFrame(data)
    
    # 创建一个新的Excel文件，第一行是文件总称和月份
    output_file = '病历统计_2026年3月_第二行标题.xlsx'
    
    # 使用ExcelWriter创建文件
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        # 先写入第一行（文件总称）
        title_row = pd.DataFrame([['2026年3月病历回收率统计报表'] + [''] * (len(data.keys()) - 1)], 
                                columns=['科室'] + [''] * (len(data.keys()) - 1))
        title_row.to_excel(writer, index=False, header=False)
        
        # 再写入数据（从第二行开始，包含真实的列标题）
        df.to_excel(writer, index=False, startrow=1)
    
    print(f"已创建第二行标题格式文件: {output_file}")
    
    # 读取并显示文件内容进行验证
    print("\n文件内容预览:")
    df_check = pd.read_excel(output_file, header=1)  # 使用第二行作为标题
    print(df_check.head())
    
    return output_file

if __name__ == "__main__":
    create_row2_header_excel()
