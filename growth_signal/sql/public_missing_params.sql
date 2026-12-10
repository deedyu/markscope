-- purchase의 거래 ID 및 통화 결측 탐색. 원장 누락률이 아니다.
SELECT COUNT(*) AS purchase_events,
 COUNTIF(ecommerce.transaction_id IS NULL OR ecommerce.transaction_id = '') AS missing_transaction_id,
 COUNTIF((SELECT ANY_VALUE(value.string_value) FROM UNNEST(event_params) WHERE key='currency') IS NULL) AS missing_currency
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131' AND event_name='purchase';
