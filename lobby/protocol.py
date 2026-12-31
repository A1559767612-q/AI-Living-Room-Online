import unicodedata
from security import require


def text(value, limit):
    require(isinstance(value, str) and 0 < len(value.strip()) <= limit, '文本长度无效')
    require(not any(unicodedata.category(ch) in ('Cc', 'Cs', 'Cf') and ch != '\n'
                    for ch in value), '不支持控制字符')
    return value.strip()
