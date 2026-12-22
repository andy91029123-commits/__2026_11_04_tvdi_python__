
import yaml; 
from src.mt5_connector import MT5Client; 
from src.executor import send_market_order; 
cfg=yaml.safe_load(open('config.yaml',encoding='utf-8')); 
sym=cfg['broker']['symbol']; 
c=MT5Client(sym,cfg['broker']['magic_number']); 
c.connect(); 
spec=c.get_symbol_spec(); 
tick=c.get_current_tick(); 
buf=max(spec.stops_level*spec.point, 40.0); 
ok=send_market_order(sym,-1,spec.volume_min,tick.bid+buf,tick.bid-buf,spec,cfg['broker']['magic_number'],cfg['broker']['deviation_points']); 
print('SELL test order result:',ok); 
c.shutdown()