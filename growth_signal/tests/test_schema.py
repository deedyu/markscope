"""설정과 가상 샘플의 구조 및 대조 관계를 검사한다."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import yaml
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def read_csv(name: str) -> list[dict[str, str]]:
    """기준정보 CSV를 문자열 행으로 읽는다."""
    with (ROOT / 'data/reference' / name).open(encoding='utf-8', newline='') as file:
        return list(csv.DictReader(file))


def read_events(path: Path) -> list[dict]:
    """JSONL 이벤트를 읽는다."""
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def test_configuration() -> None:
    """설정 파일이 읽히고 필수 메타데이터 및 고유 ID를 갖는다."""
    schema = json.loads((ROOT / 'config/event_schema.json').read_text())
    rules = yaml.safe_load((ROOT / 'config/validation_rules.yaml').read_text())['rules']
    assert len(schema['events']) == 10
    assert {'event_id', 'event_timestamp', 'items', 'event_params'} <= schema['common_fields'].keys()
    required = {'rule_id', 'rule_name', 'description', 'applicable_events', 'severity', 'required_fields', 'validation_method', 'expected_condition', 'error_message', 'business_impact', 'evidence_required', 'official_or_project_policy'}
    assert all(required <= rule.keys() for rule in rules)
    assert len({rule['rule_id'] for rule in rules}) == len(rules)


def test_sample_reconciliation() -> None:
    """상품·고객 참조와 원장·이벤트의 수량 및 금액이 일치한다."""
    products, users, orders, items = (read_csv(name) for name in ['sample_products.csv', 'sample_users.csv', 'sample_orders.csv', 'sample_order_items.csv'])
    events = read_events(ROOT / 'data/raw/sample_events.jsonl')
    assert len(products) == 5 and len(users) == 10
    product_ids = {row['product_id'] for row in products}
    user_ids = {row['user_id'] for row in users}
    order_map = {row['transaction_id']: row for row in orders}
    assert len(product_ids) == len(products) and len(user_ids) == len(users) and len(order_map) == len(orders)
    assert all(row['user_id'] in user_ids for row in orders)
    sums = defaultdict(int)
    for item in items:
        assert item['transaction_id'] in order_map and item['product_id'] in product_ids
        assert int(item['quantity']) > 0
        assert int(item['unit_price']) * int(item['quantity']) == int(item['item_value'])
        sums[item['transaction_id']] += int(item['item_value'])
    purchases = [e for e in events if e['event_name'] == 'purchase']
    assert Counter(e['transaction_id'] for e in purchases) == Counter(order_map.keys())
    for e in purchases:
        order = order_map[e['transaction_id']]
        assert e['currency'] == order['currency'] == 'KRW'
        assert e['value'] == sum(i['price'] * i['quantity'] for i in e['items']) == sums[e['transaction_id']] == int(order['order_value'])
        assert e['session_id'] == order['session_id'] and e['user_pseudo_id'] == 'anon-' + order['user_id']
        expected_items = Counter((x['product_id'], int(x['unit_price']), int(x['quantity'])) for x in items if x['transaction_id'] == e['transaction_id'])
        assert Counter((x['item_id'], x['price'], x['quantity']) for x in e['items']) == expected_items
    assert len({e['event_id'] for e in events}) == len(events)
    assert len({e['user_pseudo_id'] for e in events}) == 10
    assert {e['event_id'] for e in events}.isdisjoint(e['event_id'] for e in read_events(ROOT / 'tests/fixtures/invalid_events.jsonl'))


def test_views() -> None:
    """모든 조회 화면과 샘플 선택을 앱 테스트로 실행한다."""
    app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=15).run()
    for view in ['데이터 모델', 'Tracking Plan', 'Data Dictionary', '검증 규칙', '샘플 데이터']:
        app.session_state['_pending_page']=view; app.run()
        assert not app.exception
        if view == '샘플 데이터':
            for dataset in ['상품', '고객', '주문', '주문 상세', '이벤트']:
                app.selectbox[0].set_value(dataset).run()
                assert not app.exception and len(app.dataframe) == 1 and len(app.dataframe[0].value) > 0
        elif view == '검증 규칙':
            assert len(app.dataframe[0].value) > 0
        else:
            assert len(app.markdown) > 0
