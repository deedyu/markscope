-- 구매 ID 누락·중복 및 상품 합계 탐색. 이벤트 레벨을 유지하기 위해 상관 서브쿼리 사용.
WITH purchases AS (
 SELECT event_date, ecommerce.transaction_id AS transaction_id,
        ecommerce.purchase_revenue AS revenue,
        (SELECT SUM(i.price * i.quantity) FROM UNNEST(items) AS i) AS item_total
 FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
 WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131' AND event_name='purchase'
)
SELECT transaction_id, COUNT(*) AS purchase_events, COUNTIF(revenue IS NULL) AS missing_revenue,
       COUNTIF(item_total IS NULL) AS missing_items, COUNTIF(ABS(revenue-item_total)>0.01) AS amount_mismatch
FROM purchases GROUP BY transaction_id ORDER BY purchase_events DESC;
