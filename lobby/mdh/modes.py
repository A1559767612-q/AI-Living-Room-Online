"""Frozen match configuration and one authority matrix for all action paths."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from math import isfinite
from security import require

LOCAL_MODELS=('balanced','rush','value')
CONTROL={
    'hybrid':dict(bid='ai',buy='human',select_item='human'),
    'human_only':dict(bid='human',buy='human',select_item='human'),
    'ai_only':dict(bid='ai',buy='ai',select_item='ai'),
}


@dataclass(frozen=True)
class Config:
    mode:str='hybrid'
    multiplier:float=1
    players:int | None=None
    funds:int=100
    income:int=30
    models:tuple=()
    legacy:bool=False

    @classmethod
    def parse(cls,data,available=LOCAL_MODELS):
        mode=data.get('gameMode','hybrid')
        require(type(mode) is str and mode in CONTROL,'游戏模式无效')
        legacy=not any(k in data for k in ('gameMode','itemPriceMultiplier','players','models'))
        count=data.get('players',2 if mode=='ai_only' else None)
        require(count is None or type(count) is int and 2<=count<=5,'人数须为 2 至 5')
        funds,income=data.get('funds',100),data.get('income',30)
        require(type(funds) is int and 1<=funds<=100000,'初始资金无效')
        require(type(income) is int and 0<=income<=100000,'每轮收入无效')
        ratio=data.get('itemPriceMultiplier',1)
        require(type(ratio) in (float,int) and 0<=ratio<=100000 and isfinite(ratio),'倍率须为 0 至 100000 的有限数值')
        models=data.get('models',[])
        require(type(models) is list,'席位配置无效')
        if mode=='ai_only':
            require(count is not None,'请指定席位数量')
            if 'models' not in data:
                models=[LOCAL_MODELS[i%3] for i in range(count)]
            require(len(models)==count and all(type(m) is str and m in available for m in models),'请为每席选择有效模型')
        else:
            require(not models,'仅观战房可设置模型')
        return cls(mode,ratio,count,funds,income,tuple(models),legacy)

    def public(self):
        return dict(gameMode=self.mode,itemPriceMultiplier=self.multiplier,players=self.players,
                    funds=self.funds,income=self.income,models=list(self.models),legacy=self.legacy)

    def price(self,base):
        if not self.multiplier or not base:
            return 0
        exact=Decimal(base)*Decimal(str(self.multiplier))
        return max(1,int(exact.quantize(Decimal(1),rounding=ROUND_HALF_UP)))

    def permits(self,op,ai):
        if self.legacy and self.mode=='hybrid' and op=='bid':
            return True
        return CONTROL[self.mode].get(op)==('ai' if ai else 'human')
