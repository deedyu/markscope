"""로컬 재현 실험: 결과를 표준 출력으로 기록한다."""
import sys,time,platform
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from growth_signal.src.data_generator import SimulationConfig,generate_data
from growth_signal.src.fault_injector import FAULTS,inject_faults
from growth_signal.src.validator import validate
from growth_signal.src.evaluation import evaluate
from growth_signal.src.experiment_simulator import simulate_ab
print(platform.platform(),platform.python_version())
for n in (150,1500,15000):
 t=time.perf_counter(); d=generate_data(SimulationConfig(customers=n,seed=42,max_events=150000)); gen=time.perf_counter()-t
 t=time.perf_counter(); e,m=inject_faults(d['events'],['purchase_missing'],.2,42); inj=time.perf_counter()-t
 t=time.perf_counter(); r=validate(e,d['orders'],d['products']); val=time.perf_counter()-t
 print(f'BENCH customers={n} events={len(e)} orders={len(d["orders"])} injected={len(m)} generate={gen:.4f}s inject={inj:.4f}s validate={val:.4f}s')
for seed in (42,73):
 d=generate_data(SimulationConfig(customers=150,seed=seed))
 for f in FAULTS:
  e,m=inject_faults(d['events'],[f],.2,seed); r=validate(e,d['orders'],d['products']); row=evaluate(m,r,e,d['orders']).set_index('fault_type').loc[f]
  print(f"EVAL seed={seed} fault={f} n={len(m)} unit={row['unit']} TP={row.TP} FP={row.FP} FN={row.FN} TN={row.TN} precision={row.precision} recall={row.recall} f1={row.f1} fpr={row.fpr}")
print('AB',simulate_ab(10000,.1,.12,.5,42).to_dict('records'))
