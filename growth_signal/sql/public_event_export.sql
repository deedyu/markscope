-- BigQuery GA4 public sample: one row per exported event; no cross-join UNNEST.
-- 제한된 날짜와 행 수를 검토하고 BigQuery UI dry run/예상 비용 확인 후 실행한다.
-- 이 저장소에서는 실제 실행하거나 dry run하지 않았다. JSONL로 내보낸다.
SELECT event_date, event_timestamp, event_name, user_pseudo_id,
       event_params, ecommerce, items, device.category AS device_category
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
LIMIT 10000
