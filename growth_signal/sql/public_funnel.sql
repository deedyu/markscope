-- 사용자별 이벤트 발생 시각의 순서 조건. 동일 시각은 순서 불확실하므로 제외.
WITH events AS (
 SELECT user_pseudo_id,event_name,event_timestamp
 FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
 WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131' AND user_pseudo_id IS NOT NULL
 AND event_name IN ('view_item','add_to_cart','begin_checkout','purchase')
), first_view AS (SELECT user_pseudo_id,MIN(event_timestamp) AS t FROM events WHERE event_name='view_item' GROUP BY 1),
cart AS (SELECT v.user_pseudo_id,MIN(e.event_timestamp) AS t FROM first_view v JOIN events e USING(user_pseudo_id) WHERE e.event_name='add_to_cart' AND e.event_timestamp>v.t GROUP BY 1),
checkout AS (SELECT c.user_pseudo_id,MIN(e.event_timestamp) AS t FROM cart c JOIN events e USING(user_pseudo_id) WHERE e.event_name='begin_checkout' AND e.event_timestamp>c.t GROUP BY 1),
purchase AS (SELECT c.user_pseudo_id,MIN(e.event_timestamp) AS t FROM checkout c JOIN events e USING(user_pseudo_id) WHERE e.event_name='purchase' AND e.event_timestamp>c.t GROUP BY 1)
SELECT (SELECT COUNT(*) FROM first_view) AS view_users, (SELECT COUNT(*) FROM cart) AS cart_users,
(SELECT COUNT(*) FROM checkout) AS checkout_users, (SELECT COUNT(*) FROM purchase) AS purchase_users;
