"""BigQuery Export의 중첩 JSON을 프로젝트 행으로 변환한다. 실제 쿼리는 수행하지 않는다."""
import json
from datetime import datetime, timezone
from typing import Any
import pandas as pd
from growth_signal.src.monitoring import EVENT_FIELDS


def _params(entries: Any) -> dict:
    if entries is None: return {}
    if not isinstance(entries, list): raise ValueError('event_params는 key/value 객체 배열이어야 합니다.')
    out = {}
    for entry in entries:
        if not isinstance(entry, dict) or 'key' not in entry: raise ValueError('event_params 항목에 key가 필요합니다.')
        value = entry.get('value', {})
        if isinstance(value, dict):
            out[entry['key']] = next((value[k] for k in ('string_value', 'int_value', 'double_value', 'float_value') if value.get(k) is not None), None)
        else: out[entry['key']] = value
    return out


def adapt_bigquery_json(content: bytes) -> pd.DataFrame:
    """중첩 원시 이벤트 JSON 배열 또는 JSONL을 변환한다. 원래 입력은 변경하지 않는다.

    event_timestamp는 수신 시각이며 event_date는 속성 시간대 기준이다. 내부 UTC 날짜와
    다를 수 있으므로 원본 날짜를 event_params에 보존한다. ID는 가져온 행에만 유효하다.
    """
    try:
        raw = content.decode('utf-8-sig').strip()
        try: rows = json.loads(raw)
        except json.JSONDecodeError: rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    except (UnicodeError, json.JSONDecodeError) as exc: raise ValueError('유효한 JSON 배열 또는 JSONL이 필요합니다.') from exc
    if not isinstance(rows, list) or not rows: raise ValueError('이벤트 객체 배열이 비었습니다.')
    output = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or not row.get('event_name') or row.get('event_timestamp') is None: raise ValueError('event_name과 마이크로초 event_timestamp가 필요합니다.')
        try: stamp = datetime.fromtimestamp(int(row['event_timestamp']) / 1_000_000, timezone.utc)
        except (TypeError, ValueError, OverflowError, OSError) as exc: raise ValueError('event_timestamp가 유효한 UTC 마이크로초가 아닙니다.') from exc
        params = _params(row.get('event_params'))
        params['_export_event_date_property_timezone'] = row.get('event_date')
        params['_timestamp_semantics'] = 'GA 수신 시각 UTC'
        ecommerce = row.get('ecommerce') or {}; device = row.get('device') or {}
        if not isinstance(ecommerce, dict) or not isinstance(device, dict): raise ValueError('ecommerce와 device는 객체여야 합니다.')
        output.append({'event_id': f'bq-import-row-{i+1:08}', 'event_name': row['event_name'],
            'event_timestamp': stamp.strftime('%Y-%m-%dT%H:%M:%SZ'), 'event_date': stamp.date().isoformat(),
            'user_pseudo_id': row.get('user_pseudo_id'), 'session_id': str(params['ga_session_id']) if params.get('ga_session_id') is not None else None,
            'source': params.get('source'), 'medium': params.get('medium'), 'device_category': device.get('category') or row.get('device_category'),
            'transaction_id': ecommerce.get('transaction_id') or params.get('transaction_id'), 'currency': params.get('currency'),
            'value': params.get('value'), 'items': row.get('items'), 'event_params': params})
    return pd.DataFrame(output, columns=EVENT_FIELDS)
