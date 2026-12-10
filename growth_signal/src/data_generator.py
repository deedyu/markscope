"""재현 가능한 ORVEN 가상 고객·주문·이벤트 생성."""
from dataclasses import dataclass
from datetime import date, timedelta, datetime, timezone
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SimulationConfig:
    """시뮬레이션 범위와 행동 확률."""
    customers: int = 1000
    days: int = 30
    start_date: str = '2026-11-01'
    seed: int = 42
    max_sessions: int = 3
    view_probability: float = .75
    cart_probability: float = .45
    checkout_probability: float = .65
    purchase_probability: float = .7
    max_quantity: int = 3
    max_events: int = 100000


def generate_data(config: SimulationConfig = SimulationConfig()) -> dict[str, pd.DataFrame]:
    """독립적인 정상 원장과 이벤트를 생성한다. 최대 이벤트 수 초과 시 실패한다."""
    if not (1 <= config.customers <= 100000 and 1 <= config.days <= 366 and 1 <= config.max_sessions <= 20 and 1 <= config.max_quantity <= 20 and config.max_events > 0):
        raise ValueError('고객 수, 날짜, 세션 수, 수량 또는 이벤트 한도가 범위를 벗어났습니다.')
    if any(not 0 <= p <= 1 for p in (config.view_probability, config.cart_probability, config.checkout_probability, config.purchase_probability)):
        raise ValueError('확률은 0부터 1 사이여야 합니다.')
    start = date.fromisoformat(config.start_date)
    rng = np.random.default_rng(config.seed)
    names = ['VEIL Eau de Parfum','GROVE Eau de Parfum','SALT AIR Eau de Parfum','SUEDE Eau de Parfum','EMBER Eau de Parfum','Hand Cream','Lip Balm','Body Wash']
    prices = [89000,92000,85000,99000,95000,24000,15000,32000]
    products = [{'product_id':f'P{i+1:03}', 'product_name':name, 'category':'Fragrance' if i < 5 else 'Lifestyle', 'price':prices[i], 'currency':'KRW'} for i,name in enumerate(names)]
    channels = [('google','organic'),('direct','none'),('google','cpc'),('instagram','social'),('partner','referral'),('newsletter','email')]
    users, orders, order_items, events = [], [], [], []
    def add(name, when, uid, sid, source, medium, device, items=None, tx=None, value=None):
        if len(events) >= config.max_events:
            raise ValueError('최대 이벤트 수를 초과했습니다. 고객 수를 줄이거나 한도를 늘리세요.')
        events.append({'event_id':f'E{len(events)+1:08}', 'event_name':name,'event_timestamp':when.strftime('%Y-%m-%dT%H:%M:%SZ'),'event_date':when.date().isoformat(),'user_pseudo_id':'anon-'+uid,'session_id':sid,'source':source,'medium':medium,'device_category':device,'transaction_id':tx,'currency':'KRW' if value is not None else None,'value':value,'items':items or [],'event_params':{}})
    for i in range(config.customers):
        uid=f'U{i+1:06}'; source, medium = channels[int(rng.integers(len(channels)))]; device=str(rng.choice(['mobile','desktop','tablet'],p=[.6,.3,.1]))
        offsets=sorted(int(x) for x in rng.integers(0,config.days,size=int(rng.integers(1,config.max_sessions+1))))
        users.append({'user_id':uid,'acquisition_source':source,'acquisition_medium':medium,'device_category':device,'first_visit_date':(start+timedelta(days=offsets[0])).isoformat()})
        for j,offset in enumerate(offsets):
            sid=f'S{i+1:06}-{j+1}'; when=datetime.combine(start+timedelta(days=offset),datetime.min.time(),tzinfo=timezone.utc)+timedelta(hours=12)
            add('session_start',when,uid,sid,source,medium,device); add('page_view',when+timedelta(seconds=1),uid,sid,source,medium,device)
            if rng.random() >= config.view_probability: continue
            product=products[int(rng.integers(len(products)))]; quantity=int(rng.integers(1,config.max_quantity+1))
            item={'item_id':product['product_id'],'item_name':product['product_name'],'item_category':product['category'],'price':product['price'],'quantity':quantity}
            add('view_item',when+timedelta(seconds=10),uid,sid,source,medium,device,[item])
            if rng.random() >= config.cart_probability: continue
            add('add_to_cart',when+timedelta(seconds=20),uid,sid,source,medium,device,[item])
            if rng.random() >= config.checkout_probability: continue
            add('begin_checkout',when+timedelta(seconds=30),uid,sid,source,medium,device,[item])
            if rng.random() >= config.purchase_probability: continue
            tx=f'T{len(orders)+1:07}'; value=product['price']*quantity; purchase_time=when+timedelta(seconds=40)
            orders.append({'transaction_id':tx,'user_id':uid,'session_id':sid,'order_timestamp':purchase_time.strftime('%Y-%m-%dT%H:%M:%SZ'),'currency':'KRW','order_value':value})
            order_items.append({'transaction_id':tx,'product_id':product['product_id'],'unit_price':product['price'],'quantity':quantity,'item_value':value})
            add('purchase',purchase_time,uid,sid,source,medium,device,[item],tx,value)
    event_frame = pd.DataFrame(events)
    event_frame['value'] = pd.Series([r['value'] for r in events], dtype=object)
    return {'products':pd.DataFrame(products), 'users':pd.DataFrame(users), 'orders':pd.DataFrame(orders,columns=['transaction_id','user_id','session_id','order_timestamp','currency','order_value']), 'order_items':pd.DataFrame(order_items,columns=['transaction_id','product_id','unit_price','quantity','item_value']), 'events':event_frame}
