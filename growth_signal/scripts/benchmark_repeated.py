"""동일 시드 조건의 단계별 반복 측정. 결과는 표준 출력에만 기록한다."""
import platform
import statistics
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from growth_signal.src.data_generator import SimulationConfig, generate_data
from growth_signal.src.fault_injector import inject_faults
from growth_signal.src.validator import validate
from growth_signal.src.monitoring import volume_anomalies

print(platform.platform(), platform.python_version(), flush=True)
for size in (150, 1500, 15000):
    measurements = []
    for repeat in range(3):
        start=time.perf_counter(); data=generate_data(SimulationConfig(customers=size,seed=42,max_events=150000)); generated=time.perf_counter()
        events,manifest=inject_faults(data['events'],['purchase_missing'],.2,42); injected=time.perf_counter()
        results=validate(events,data['orders'],data['products']); validated=time.perf_counter()
        volume_anomalies(events); diagnosed=time.perf_counter()
        timings=[generated-start,injected-generated,validated-injected,diagnosed-validated]
        measurements.append(timings)
        print(f'customers={size} repeat={repeat+1} events={len(events)} orders={len(data["orders"])} findings={len(results)} times={timings}',flush=True)
    for index,name in enumerate(('generate','inject','validate','volume_diagnosis')):
        values=[x[index] for x in measurements]
        print(f'{name}: median={statistics.median(values):.4f}s range={min(values):.4f}–{max(values):.4f}s',flush=True)
