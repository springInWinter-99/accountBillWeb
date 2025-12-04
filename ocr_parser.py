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
    
    # 提取商户名 - 通常在"收款方"、"商户"等关键词附近
    merchant_patterns = [
        r'收款方[：:]\s*([^\n]+)',
        r'商户[：:]\s*([^\n]+)',
        r'商家[：:]\s*([^\n]+)',
        r'([^\n]{2,20})\s*收款',
    ]
    
    for pattern in merchant_patterns:
        match = re.search(pattern, text)
        if match:
            merchant_name = match.group(1).strip()
            # 清理常见后缀
            merchant_name = re.sub(r'[收款方商户商家：:]+', '', merchant_name).strip()
            if len(merchant_name) > 1:
                break
    
    # 提取金额 - 查找金额模式
    amount_patterns = [
        r'[￥¥]\s*(\d+\.?\d*)',
        r'(\d+\.?\d*)\s*元',
        r'金额[：:]\s*[￥¥]?\s*(\d+\.?\d*)',
        r'支付[：:]\s*[￥¥]?\s*(\d+\.?\d*)',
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
        # 取最大的金额（通常是实际支付金额）
        amount = max(amounts)
    
    # 提取日期
    date_patterns = [
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s*\d{1,2}[:：]\d{2}[:：]?\d{0,2})',
        r'(\d{4}\.\d{1,2}\.\d{1,2}\s*\d{1,2}[:：]\d{2})',
        r'(\d{1,2}[-/月]\d{1,2}[-/日]\s*\d{1,2}[:：]\d{2})',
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
    
    # 提取商户名
    merchant_patterns = [
        r'收款方[：:]\s*([^\n]+)',
        r'商户[：:]\s*([^\n]+)',
        r'([^\n]{2,20})\s*收款',
        r'向\s*([^\n]{2,20})\s*付款',
    ]
    
    for pattern in merchant_patterns:
        match = re.search(pattern, text)
        if match:
            merchant_name = match.group(1).strip()
            merchant_name = re.sub(r'[收款方商户：:]+', '', merchant_name).strip()
            if len(merchant_name) > 1:
                break
    
    # 提取金额
    amount_patterns = [
        r'[￥¥]\s*(\d+\.?\d*)',
        r'(\d+\.?\d*)\s*元',
        r'金额[：:]\s*[￥¥]?\s*(\d+\.?\d*)',
        r'支付[：:]\s*[￥¥]?\s*(\d+\.?\d*)',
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
        amount = max(amounts)
    
    # 提取日期
    date_patterns = [
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?\s*\d{1,2}[:：]\d{2}[:：]?\d{0,2})',
        r'(\d{4}\.\d{1,2}\.\d{1,2}\s*\d{1,2}[:：]\d{2})',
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
        if 2 <= len(line) <= 20 and not re.search(r'\d+\.?\d*', line):
            merchant_name = line
            break
    
    # 提取金额
    amount_patterns = [
        r'[￥¥]\s*(\d+\.?\d*)',
        r'(\d+\.?\d*)\s*元',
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
        amount = max(amounts)
    
    # 提取日期
    date_patterns = [
        r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}[日]?)',
        r'(\d{4}\.\d{1,2}\.\d{1,2})',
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
    """标准化日期格式"""
    if not date_str:
        return ''
    
    # 替换中文日期单位
    date_str = date_str.replace('年', '-').replace('月', '-').replace('日', '').replace('/', '-')
    
    # 提取日期部分（去掉时间）
    date_match = re.search(r'(\d{4}-\d{1,2}-\d{1,2})', date_str)
    if date_match:
        date_parts = date_match.group(1).split('-')
        # 补齐月份和日期
        date_parts[1] = date_parts[1].zfill(2)
        date_parts[2] = date_parts[2].zfill(2)
        return '-'.join(date_parts)
    
    return date_str
