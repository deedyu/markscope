"""원시 이벤트와 공개 집계 데이터를 구분하는 읽기 전용 탐색 계산."""
from datetime import date
import pandas as pd

LABELS={'purchase':'구매','session_start':'세션 시작','view_item':'상품 조회','add_to_cart':'장바구니 추가','begin_checkout':'결제 시작','user_engagement':'사용자 활동','page_view':'페이지 조회','view_item_list':'상품 목록 조회','select_item':'상품 선택'}


def prepare(frame: pd.DataFrame, kind: str) -> pd.DataFrame:
    """원본을 복사해 날짜와 이벤트 건수를 표준화한다. 집계 고유 사용자는 합산하지 않는다."""
    result=frame.copy(deep=True)
    raw=result['event_date'].astype('string').str.replace(r'^(\d{4})(\d{2})(\d{2})$',r'\1-\2-\3',regex=True)
    result['date']=pd.to_datetime(raw,errors='coerce')
    result['count']=pd.to_numeric(result['events'],errors='coerce') if kind=='aggregate' else 1
    return result


def filter_data(frame: pd.DataFrame, start: date, end: date, devices: list[str] | None=None, names: list[str] | None=None) -> pd.DataFrame:
    """양끝 날짜와 선택된 기기·이벤트를 포함한 사본을 반환한다."""
    if start>end: raise ValueError('시작일은 종료일보다 빠르거나 같아야 합니다.')
    mask=frame.date.between(pd.Timestamp(start),pd.Timestamp(end))
    if devices is not None and 'device_category' in frame: mask &= frame.device_category.fillna('미상').astype(str).isin(devices)
    if names is not None: mask &= frame.event_name.isin(names)
    return frame.loc[mask].copy()


def aggregate(frame: pd.DataFrame, grain: str, *, by_device: bool=False) -> pd.DataFrame:
    """이벤트 수를 날짜/기기 단위로 합한다. users 열은 의도적으로 합산하지 않는다."""
    columns=['period','event_name']+(['device_category'] if by_device and 'device_category' in frame else [])
    if frame.empty: return pd.DataFrame(columns=columns+['count'])
    data=frame.copy(); dates=data.date
    if by_device and 'device_category' in data: data['device_category']=data['device_category'].fillna('미상')
    if grain=='주별': data['period']=dates.dt.to_period('W-SUN').dt.start_time
    elif grain=='월별': data['period']=dates.dt.to_period('M').dt.start_time
    elif grain=='요일별': data['period']=dates.dt.day_of_week
    elif grain=='일별': data['period']=dates.dt.normalize()
    else: raise ValueError('지원하지 않는 집계 단위입니다.')
    return data.groupby(columns,dropna=False,as_index=False)['count'].sum(min_count=1)


def metrics(frame: pd.DataFrame) -> dict:
    """이벤트 건수와 세션 시작·구매 이벤트 비율을 반환한다."""
    counts=frame.groupby('event_name')['count'].sum(min_count=1)
    sessions=counts.get('session_start',0); purchases=counts.get('purchase',0)
    return {'rows':len(frame),'events':frame['count'].sum(min_count=1), 'session_start':sessions,'purchase':purchases,
            'purchase_per_session_start': purchases/sessions if pd.notna(sessions) and sessions>0 and pd.notna(purchases) else None}


def aggregate_periods(frame: pd.DataFrame, grain: str, *, by_device: bool = False,
                      expected_devices: list[str] | None = None) -> pd.DataFrame:
    """주·월별 관측일과 완전한 달력 기간 여부를 계열별로 계산한다.

    관측되지 않은 이벤트나 기기는 0으로 추정하지 않는다. 기기를 합산할 때는
    선택한 모든 기기에 값이 있는 날짜만 비교 가능한 관측일로 센다.
    """
    if grain not in ('주별', '월별'):
        raise ValueError('관측 일수 비교는 주별 또는 월별만 지원합니다.')
    has_device = 'device_category' in frame.columns
    series = ['event_name'] + (['device_category'] if by_device and has_device else [])
    columns = ['period', *series, 'count', 'observed_days', 'valid_days', 'expected_days',
               'period_end', 'is_complete', 'valid_count', 'daily_average']
    if frame.empty:
        return pd.DataFrame(columns=columns)
    data = frame.copy(deep=True)
    data['date'] = pd.to_datetime(data['date'], errors='coerce').dt.normalize()
    data = data.dropna(subset=['date'])
    if data.empty:
        return pd.DataFrame(columns=columns)
    if has_device:
        data['device_category'] = data['device_category'].fillna('미상').astype(str)
    data['period'] = data.date.dt.to_period('W-SUN' if grain == '주별' else 'M').dt.start_time
    keys = ['period', *series]
    rows = []
    for key, group in data.groupby(keys, dropna=False, sort=True):
        if not isinstance(key, tuple): key = (key,)
        start = key[0]
        end = start + pd.Timedelta(days=6) if grain == '주별' else start + pd.offsets.MonthEnd(0)
        expected_days = (end - start).days + 1
        valid_total = 0.0
        observed_days = 0
        valid_days = 0
        for _, daily in group.groupby('date', sort=False):
            if daily['count'].notna().any():
                observed_days += 1
            if daily['count'].isna().any():
                continue
            if has_device and not by_device and expected_devices is not None:
                if not set(expected_devices).issubset(set(daily['device_category'])):
                    continue
            valid_days += 1
            valid_total += daily['count'].sum()
        total = group['count'].sum(min_count=1)
        rows.append({**dict(zip(keys, key)), 'count': total, 'observed_days': observed_days,
                     'valid_days': valid_days, 'expected_days': expected_days, 'period_end': end,
                     'is_complete': valid_days == expected_days,
                     'valid_count': valid_total if valid_days else float('nan'),
                     'daily_average': valid_total / valid_days if valid_days else float('nan')})
    return pd.DataFrame(rows, columns=columns)


def normalize_periods(frame: pd.DataFrame, *, value_column: str,
                      series_columns: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """각 계열의 첫 완전 기간을 100으로 환산한다. 0·미상 기준은 계산하지 않는다."""
    result = frame.copy(deep=True)
    result['normalized_index'] = float('nan')
    references = []
    if result.empty:
        return result, pd.DataFrame(columns=[*series_columns, 'period', 'period_end', 'count', value_column, 'reason'])
    for key, group in result.groupby(series_columns, dropna=False, sort=False):
        if not isinstance(key, tuple): key = (key,)
        complete = group[group['is_complete']].sort_values('period')
        reference = complete.iloc[0] if not complete.empty else None
        value = reference[value_column] if reference is not None else None
        reason = ('완전한 기준 기간 없음' if reference is None else
                  '기준값이 0 또는 결측' if pd.isna(value) or value == 0 else '')
        references.append({**dict(zip(series_columns, key)),
                           'period': reference['period'] if reference is not None else pd.NaT,
                           'period_end': reference['period_end'] if reference is not None else pd.NaT,
                           'count': reference['count'] if reference is not None else float('nan'),
                           value_column: value, 'reason': reason})
        if not reason:
            result.loc[group.index, 'normalized_index'] = group[value_column] / value * 100
    return result, pd.DataFrame(references)
