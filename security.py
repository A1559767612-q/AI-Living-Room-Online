import hashlib, re, secrets


def require(condition, msg='无权限'):
    if not condition:
        raise ValueError(msg)


def field(data, key, size=8000):
    value = data.get(key)
    require(isinstance(value,str) and 0 < len(value.strip()) <= size, '无效字段 '+key)
    return value.strip()


def ident(data,key):
    value = field(data,key,100)
    require(re.fullmatch(r'[A-Za-z0-9_-]+',value),'无效 ID')
    return value


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def authenticate(db,key,owner):
    if secrets.compare_digest(key,owner):
        return 'owner'
    row = db.execute("select id from members where secret=?",(digest(key),)).fetchone()
    require(row,'认证失败')
    return row[0]
