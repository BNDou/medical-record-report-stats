#!/usr/bin/env python
# coding=utf-8
'''
FilePath     : /medical-record-report-stats/database.py
Description  : 数据库模块
Author       : BNDou
Date         : 2026-01-20 23:07:24
LastEditTime : 2026-01-21 05:52:28
'''
import sqlite3
import os
import time
from contextlib import contextmanager


class DatabaseManager:
    """数据库管理类"""
    
    def __init__(self, db_path="病历送报统计表.db"):
        """初始化数据库连接"""
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """初始化数据库和表结构"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建病历统计主表（移除id列）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS 病历统计 (
                年份 INTEGER NOT NULL,
                月份 TEXT NOT NULL,
                科室 TEXT NOT NULL,
                出院人数 INTEGER NOT NULL,
                当日回收率 REAL NOT NULL,
                二日回收率 REAL NOT NULL,
                三日回收率 REAL NOT NULL,
                七日回收率 REAL NOT NULL,
                当日回收 INTEGER NOT NULL,
                二日回收 INTEGER NOT NULL,
                三日回收 INTEGER NOT NULL,
                七日回收 INTEGER NOT NULL,
                导入时间 TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (年份, 月份, 科室)
            )
        ''')
        
        # 创建科室配置表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS 科室配置 (
                科室名称 TEXT PRIMARY KEY,
                添加时间 TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建年份统计表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS 年份统计 (
                年份 INTEGER PRIMARY KEY,
                总出院人数 INTEGER DEFAULT 0,
                总当日回收 INTEGER DEFAULT 0,
                总二日回收 INTEGER DEFAULT 0,
                总三日回收 INTEGER DEFAULT 0,
                总七日回收 INTEGER DEFAULT 0,
                当日回收率 REAL DEFAULT 0,
                二日回收率 REAL DEFAULT 0,
                三日回收率 REAL DEFAULT 0,
                七日回收率 REAL DEFAULT 0,
                最后更新时间 TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        print(f"数据库初始化完成: {self.db_path}")
    
    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器"""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)  # 增加超时时间
            conn.execute("PRAGMA journal_mode=WAL")  # 使用WAL模式提高并发性
            yield conn
        except sqlite3.Error as e:
            if conn:
                conn.rollback()
            raise e
        finally:
            if conn:
                conn.close()
    
    def clear_year_data(self, year):
        """清除指定年份的数据"""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                with self.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("DELETE FROM 病历统计 WHERE 年份 = ?", (year,))
                    cursor.execute("DELETE FROM 年份统计 WHERE 年份 = ?", (year,))
                    conn.commit()
                    print(f"已清除 {year} 年数据")
                    return True
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    print(f"数据库锁定，重试 {attempt + 1}/{max_retries}")
                    time.sleep(1)  # 等待1秒后重试
                    continue
                else:
                    raise Exception(f"清除年份数据失败: {str(e)}")
            except Exception as e:
                raise Exception(f"清除年份数据失败: {str(e)}")

    def save_statistics(self, year, month, data):
        """保存统计数据到数据库"""
        if not data:
            return
            
        max_retries = 3
        for attempt in range(max_retries):
            try:
                with self.get_connection() as conn:
                    cursor = conn.cursor()
                    
                    for row in data:
                        try:
                            # 确保月份数据的一致性
                            if not month or not str(month).strip():
                                raise Exception(f"无效的月份数据: {month}")
                                
                            cursor.execute('''
                                INSERT OR REPLACE INTO 病历统计 (
                                    年份, 月份, 科室, 出院人数,
                                    当日回收率, 二日回收率, 三日回收率, 七日回收率,
                                    当日回收, 二日回收, 三日回收, 七日回收
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ''', (
                                year, str(month).strip(), row['科室'], row['出院人数'],
                                row['当日回收率'], row['二日回收率'], row['三日回收率'], row['七日回收率'],
                                row['当日回收'], row['二日回收'], row['三日回收'], row['七日回收']
                            ))
                        except sqlite3.IntegrityError as e:
                            # 记录具体的重复数据问题
                            print(f"数据冲突 - 年份: {year}, 月份: {month}, 科室: {row['科室']}, 错误: {str(e)}")
                            continue  # 跳过这条记录，继续处理其他数据
                    
                    conn.commit()
                    print(f"成功保存 {len(data)} 条数据到数据库")
                    return True
                    
            except sqlite3.OperationalError as e:
                if "database is locked" in str(e) and attempt < max_retries - 1:
                    print(f"数据库锁定，重试 {attempt + 1}/{max_retries}")
                    time.sleep(1)
                    continue
                else:
                    raise Exception(f"保存统计数据失败: {str(e)}")
            except Exception as e:
                raise Exception(f"保存统计数据失败: {str(e)}")
    
    def update_year_statistics(self, year):
        """更新年份统计数据"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # 计算年度汇总数据
                cursor.execute('''
                    SELECT 
                        SUM(出院人数) as 总出院人数,
                        SUM(当日回收) as 总当日回收,
                        SUM(二日回收) as 总二日回收,
                        SUM(三日回收) as 总三日回收,
                        SUM(七日回收) as 总七日回收
                    FROM 病历统计 
                    WHERE 年份 = ?
                ''', (year,))
                
                result = cursor.fetchone()
                total_discharges, total_day1, total_day2, total_day3, total_day7 = result
                
                # 计算回收率
                total_discharges = total_discharges or 0
                day1_rate = (total_day1 or 0) / total_discharges * 100 if total_discharges > 0 else 0
                day2_rate = (total_day2 or 0) / total_discharges * 100 if total_discharges > 0 else 0
                day3_rate = (total_day3 or 0) / total_discharges * 100 if total_discharges > 0 else 0
                day7_rate = (total_day7 or 0) / total_discharges * 100 if total_discharges > 0 else 0
                
                # 插入或更新年份统计表，包含回收率
                cursor.execute('''
                    INSERT OR REPLACE INTO 年份统计 (
                        年份, 总出院人数, 总当日回收, 总二日回收, 总三日回收, 总七日回收,
                        当日回收率, 二日回收率, 三日回收率, 七日回收率, 最后更新时间
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (year, total_discharges, total_day1 or 0, total_day2 or 0, total_day3 or 0, 
                      total_day7 or 0, day1_rate, day2_rate, day3_rate, day7_rate))
                
                conn.commit()
                print(f"已更新 {year} 年统计数据（包含回收率）")
        except Exception as e:
            raise Exception(f"更新年份统计数据失败: {str(e)}")
    
    def get_year_data(self, year):
        """获取指定年份的数据"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT 月份, 科室, 出院人数, 当日回收, 二日回收, 三日回收, 七日回收
                    FROM 病历统计 
                    WHERE 年份 = ?
                    ORDER BY 月份, 科室
                """, (year,))
                
                rows = cursor.fetchall()
                return rows
        except Exception as e:
            raise Exception(f"获取年份数据失败: {str(e)}")
    
    def get_available_years(self):
        """获取可用的年份列表"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("SELECT DISTINCT 年份 FROM 病历统计 ORDER BY 年份 DESC")
                years = [row[0] for row in cursor.fetchall()]
                
                return years
        except Exception as e:
            raise Exception(f"获取可用年份列表失败: {str(e)}")
    
    def get_year_summary(self, year):
        """获取指定年份的汇总统计"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT 总出院人数, 总当日回收, 总二日回收, 总三日回收, 总七日回收,
                           当日回收率, 二日回收率, 三日回收率, 七日回收率
                    FROM 年份统计 
                    WHERE 年份 = ?
                """, (year,))
                
                result = cursor.fetchone()
                
                if result:
                    return {
                        '总出院人数': result[0] or 0,
                        '总当日回收': result[1] or 0,
                        '总二日回收': result[2] or 0,
                        '总三日回收': result[3] or 0,
                        '总七日回收': result[4] or 0,
                        '当日回收率': result[5] or 0,
                        '二日回收率': result[6] or 0,
                        '三日回收率': result[7] or 0,
                        '七日回收率': result[8] or 0
                    }
                return None
        except Exception as e:
            raise Exception(f"获取年份汇总统计失败: {str(e)}")
    
    def get_department_config(self):
        """获取科室配置列表"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("SELECT 科室名称 FROM 科室配置 ORDER BY 科室名称")
                departments = [row[0] for row in cursor.fetchall()]
                
                return departments
        except Exception as e:
            raise Exception(f"获取科室配置失败: {str(e)}")
    
    def add_department(self, department_name):
        """添加科室到配置"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute(
                    "INSERT OR REPLACE INTO 科室配置 (科室名称) VALUES (?)",
                    (department_name,)
                )
                
                conn.commit()
        except Exception as e:
            raise Exception(f"添加科室配置失败: {str(e)}")
    
    def remove_department(self, department_name):
        """从配置中删除科室"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute(
                    "DELETE FROM 科室配置 WHERE 科室名称 = ?",
                    (department_name,)
                )
                
                conn.commit()
        except Exception as e:
            raise Exception(f"删除科室配置失败: {str(e)}")
    
    def clear_year_month_data(self, year, month):
        """清除指定年份和月份的数据"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                cursor.execute("DELETE FROM 病历统计 WHERE 年份 = ? AND 月份 = ?", (year, month))
                deleted_count = cursor.rowcount
                
                conn.commit()
                print(f"已清除 {year} 年 {month} 月数据 ({deleted_count} 条记录)")
                return deleted_count
        except Exception as e:
            raise Exception(f"清除年月数据失败: {str(e)}")


# 测试代码
if __name__ == "__main__":
    db = DatabaseManager()
    print("数据库测试完成")
