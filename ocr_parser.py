import re
from paddleocr import PaddleOCR
import os

# 初始化OCR（只初始化一次，提高性能）
ocr = None

def get_ocr():
    global ocr
    if ocr is None:
        # 使用中文和英文模型
        ocr = PaddleOCR(use_angle_cls=True, lang='ch')
    return ocr

def parse_bill_image(image_path):
    """
    解析账单图片，识别商户名、金额、日期
    支持支付宝和微信账单
    """
    ocr_instance = get_ocr()
    result = ocr_instance.ocr(image_path, cls=True)
    
    # 提取所有文本
    all_text = []
    if result and len(result) > 0:
        for line in result:
            if line:
                # PaddleOCR返回格式: [[[坐标], (文本, 置信度)], ...]
                for item in line:
                    if isinstance(item, list) and len(item) >= 2:
                        text_info = item[1]
                        if isinstance(text_info, tuple) and len(text_info) >= 1:
                            text = text_info[0]
                            if text:
                                all_text.append(text)
                        elif isinstance(text_info, str):
                            all_text.append(text_info)
    
    full_text = '\n'.join(all_text)
    
    # 判断账单类型
    bill_type = detect_bill_type(full_text)
    
    # 根据类型解析
    if bill_type == 'alipay':
        return parse_alipay_bill(full_text, image_path)
    elif bill_type == 'wechat':
        return parse_wechat_bill(full_text, image_path)
    else:
        return parse_generic_bill(full_text, image_path)

def detect_bill_type(text):
    """检测账单类型"""
    text_lower = text.lower()
    
    # 支付宝特征
    alipay_keywords = ['支付宝', 'alipay', '蚂蚁', '花呗', '余额宝']
    if any(keyword in text for keyword in alipay_keywords):
        return 'alipay'
    
    # 微信特征
    wechat_keywords = ['微信支付', 'wechat', 'weixin', '财付通']
    if any(keyword in text for keyword in wechat_keywords):
        return 'wechat'
    
    return 'unknown'

def parse_alipay_bill(text, image_path):
    """解析支付宝账单"""
    merchant_name = ''
    amount = 0.0
    date = ''
    
    # 提取商户名 - 优化匹配模式，更准确地识别商户信息
    merchant_patterns = [
        r'收款方[：:]\s*([^\n\r]{2,30}?)(?:\n|$|收款|支付|金额)',
        r'商户[：:]\s*([^\n\r]{2,30}?)(?:\n|$|收款|支付|金额)',
        r'商家[：:]\s*([^\n\r]{2,30}?)(?:\n|$|收款|支付|金额)',
        r'([^\n\r]{2,30}?)\s*收款',
        r'向\s*([^\n\r]{2,30}?)\s*付款',
        r'付款给\s*([^\n\r]{2,30}?)(?:\n|$|收款|支付|金额)',
        # 查找独立行中的商户名（通常较短且不含数字）
        r'^([^\n\r]{2,25}?)$',
    ]
    
    lines = text.split('\n')
    for pattern in merchant_patterns:
        match = re.search(pattern, text, re.MULTILINE)
        if match:
            candidate = match.group(1).strip()
            # 清理常见后缀和符号
            candidate = re.sub(r'[收款方商户商家：:付款给]+', '', candidate).strip()
            # 过滤掉明显不是商户名的内容（包含太多数字、特殊符号等）
            if (len(candidate) >= 2 and len(candidate) <= 30 and 
                not re.search(r'^\d+[\.\d]*$', candidate) and  # 不是纯数字
                not re.search(r'[￥¥]\s*\d', candidate) and   # 不包含金额
                candidate not in ['支付宝', 'Alipay', '微信', 'WeChat', '支付', '收款']):
                merchant_name = candidate
                break
    
    # 如果还没找到，尝试从文本行中查找（排除包含金额、日期的行）
    if not merchant_name:
        for line in lines:
            line = line.strip()
            if (2 <= len(line) <= 30 and 
                not re.search(r'[￥¥]\d', line) and  # 不包含金额
                not re.search(r'\d{4}[-/年]', line) and  # 不包含日期
                not re.search(r'^\d+[\.\d]*$', line) and  # 不是纯数字
                line not in ['支付宝', 'Alipay', '微信', 'WeChat', '支付', '收款', '成功', '失败']):
                merchant_name = line
                break
    
    # 提取金额 - 优化金额提取逻辑，优先提取支付金额
    amount_patterns = [
        r'支付[：:]\s*[￥¥]?\s*(\d+\.?\d*)',  # 支付金额优先
        r'金额[：:]\s*[￥¥]?\s*(\d+\.?\d*)',  # 金额
        r'[￥¥]\s*(\d+\.?\d*)',  # 带货币符号的金额
        r'(\d+\.?\d*)\s*元',  # 带"元"的金额
        r'实付[：:]\s*[￥¥]?\s*(\d+\.?\d*)',  # 实付金额
    ]
    
    amounts = []
    for pattern in amount_patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            try:
                amt = float(match)
                if 0.01 <= amt <= 999999:  # 合理范围
                    amounts.append(amt)
            except:
                pass
    
    if amounts:
        # 如果有多个金额，优先选择较大的（通常是实际支付金额）
        # 但如果只有一个，直接使用
        amount = max(amounts) if len(amounts) > 1 else amounts[0]
    
    # 提取日期 - 优化日期提取，保留完整日期时间信息
    date_patterns = [
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s+\d{1,2}[:：]\d{2}[:：]?\d{0,2})',  # 完整日期时间
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?)',  # 仅日期
        r'(\d{4}\.\d{1,2}\.\d{1,2}\s+\d{1,2}[:：]\d{2})',  # 点分隔日期
        r'支付时间[：:]\s*(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s*\d{1,2}[:：]\d{2})',  # 支付时间
        r'交易时间[：:]\s*(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s*\d{1,2}[:：]\d{2})',  # 交易时间
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, text)
        if match:
            date = match.group(1).strip()
            # 标准化日期格式
            date = normalize_date(date)
            if date:
                break
    
    return {
        'merchant_name': merchant_name or '未知商户',
        'amount': amount,
        'date': date,
        'bill_type': 'alipay',
        'raw_text': text
    }

def parse_wechat_bill(text, image_path):
    """解析微信账单"""
    merchant_name = ''
    amount = 0.0
    date = ''
    
    # 提取商户名 - 优化微信账单商户名提取
    merchant_patterns = [
        r'收款方[：:]\s*([^\n\r]{2,30}?)(?:\n|$|收款|支付|金额)',
        r'商户[：:]\s*([^\n\r]{2,30}?)(?:\n|$|收款|支付|金额)',
        r'([^\n\r]{2,30}?)\s*收款',
        r'向\s*([^\n\r]{2,30}?)\s*付款',
        r'付款给\s*([^\n\r]{2,30}?)(?:\n|$|收款|支付|金额)',
    ]
    
    lines = text.split('\n')
    for pattern in merchant_patterns:
        match = re.search(pattern, text, re.MULTILINE)
        if match:
            candidate = match.group(1).strip()
            candidate = re.sub(r'[收款方商户：:付款给]+', '', candidate).strip()
            if (len(candidate) >= 2 and len(candidate) <= 30 and 
                not re.search(r'^\d+[\.\d]*$', candidate) and
                not re.search(r'[￥¥]\s*\d', candidate) and
                candidate not in ['微信', 'WeChat', '支付', '收款']):
                merchant_name = candidate
                break
    
    # 如果还没找到，尝试从文本行中查找
    if not merchant_name:
        for line in lines:
            line = line.strip()
            if (2 <= len(line) <= 30 and 
                not re.search(r'[￥¥]\d', line) and
                not re.search(r'\d{4}[-/年]', line) and
                not re.search(r'^\d+[\.\d]*$', line) and
                line not in ['微信', 'WeChat', '支付', '收款', '成功', '失败']):
                merchant_name = line
                break
    
    # 提取金额 - 优化金额提取
    amount_patterns = [
        r'支付[：:]\s*[￥¥]?\s*(\d+\.?\d*)',  # 支付金额优先
        r'金额[：:]\s*[￥¥]?\s*(\d+\.?\d*)',  # 金额
        r'[￥¥]\s*(\d+\.?\d*)',  # 带货币符号的金额
        r'(\d+\.?\d*)\s*元',  # 带"元"的金额
    ]
    
    amounts = []
    for pattern in amount_patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            try:
                amt = float(match)
                if 0.01 <= amt <= 999999:
                    amounts.append(amt)
            except:
                pass
    
    if amounts:
        amount = max(amounts) if len(amounts) > 1 else amounts[0]
    
    # 提取日期 - 优化日期提取
    date_patterns = [
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s+\d{1,2}[:：]\d{2}[:：]?\d{0,2})',  # 完整日期时间
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?)',  # 仅日期
        r'(\d{4}\.\d{1,2}\.\d{1,2}\s+\d{1,2}[:：]\d{2})',  # 点分隔日期
        r'支付时间[：:]\s*(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s*\d{1,2}[:：]\d{2})',  # 支付时间
        r'交易时间[：:]\s*(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s*\d{1,2}[:：]\d{2})',  # 交易时间
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, text)
        if match:
            date = match.group(1).strip()
            date = normalize_date(date)
            if date:
                break
    
    return {
        'merchant_name': merchant_name or '未知商户',
        'amount': amount,
        'date': date,
        'bill_type': 'wechat',
        'raw_text': text
    }

def parse_generic_bill(text, image_path):
    """解析通用账单（非支付宝/微信）"""
    merchant_name = ''
    amount = 0.0
    date = ''
    
    # 尝试提取商户名（查找较短的文本行，可能是商户名）
    lines = text.split('\n')
    for line in lines:
        line = line.strip()
        # 更严格的商户名判断：不包含金额、日期、特殊符号
        if (2 <= len(line) <= 30 and 
            not re.search(r'[￥¥]\d', line) and  # 不包含金额
            not re.search(r'\d{4}[-/年]', line) and  # 不包含日期
            not re.search(r'^\d+[\.\d]*$', line) and  # 不是纯数字
            not re.search(r'[：:]\s*[￥¥]?\d', line)):  # 不包含"：金额"模式
            merchant_name = line
            break
    
    # 提取金额
    amount_patterns = [
        r'支付[：:]\s*[￥¥]?\s*(\d+\.?\d*)',  # 支付金额
        r'金额[：:]\s*[￥¥]?\s*(\d+\.?\d*)',  # 金额
        r'[￥¥]\s*(\d+\.?\d*)',  # 带货币符号的金额
        r'(\d+\.?\d*)\s*元',  # 带"元"的金额
    ]
    
    amounts = []
    for pattern in amount_patterns:
        matches = re.findall(pattern, text)
        for match in matches:
            try:
                amt = float(match)
                if 0.01 <= amt <= 999999:
                    amounts.append(amt)
            except:
                pass
    
    if amounts:
        amount = max(amounts) if len(amounts) > 1 else amounts[0]
    
    # 提取日期
    date_patterns = [
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s+\d{1,2}[:：]\d{2}[:：]?\d{0,2})',  # 完整日期时间
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?)',  # 仅日期
        r'(\d{4}\.\d{1,2}\.\d{1,2})',  # 点分隔日期
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, text)
        if match:
            date = match.group(1).strip()
            date = normalize_date(date)
            if date:
                break
    
    return {
        'merchant_name': merchant_name or '未知商户',
        'amount': amount,
        'date': date,
        'bill_type': 'unknown',
        'raw_text': text
    }

def normalize_date(date_str):
    """标准化日期格式，保留日期和时间信息"""
    if not date_str:
        return ''
    
    # 替换中文日期单位
    date_str = date_str.replace('年', '-').replace('月', '-').replace('日', '').replace('/', '-')
    
    # 提取日期和时间
    # 格式：YYYY-MM-DD HH:MM:SS 或 YYYY-MM-DD HH:MM
    datetime_match = re.search(r'(\d{4}-\d{1,2}-\d{1,2})\s+(\d{1,2}[:：]\d{2}[:：]?\d{0,2})', date_str)
    if datetime_match:
        date_part = datetime_match.group(1)
        time_part = datetime_match.group(2).replace('：', ':')
        
        # 补齐日期部分
        date_parts = date_part.split('-')
        date_parts[1] = date_parts[1].zfill(2)
        date_parts[2] = date_parts[2].zfill(2)
        normalized_date = '-'.join(date_parts)
        
        # 补齐时间部分
        time_parts = time_part.split(':')
        if len(time_parts) >= 2:
            time_parts[0] = time_parts[0].zfill(2)
            time_parts[1] = time_parts[1].zfill(2)
            if len(time_parts) == 2:
                time_parts.append('00')  # 如果没有秒，添加00
            normalized_time = ':'.join(time_parts[:3])  # 只保留时:分:秒
            return f"{normalized_date} {normalized_time}"
        return normalized_date
    
    # 仅日期格式
    date_match = re.search(r'(\d{4}-\d{1,2}-\d{1,2})', date_str)
    if date_match:
        date_parts = date_match.group(1).split('-')
        date_parts[1] = date_parts[1].zfill(2)
        date_parts[2] = date_parts[2].zfill(2)
        return '-'.join(date_parts)
    
    return date_str
