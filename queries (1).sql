-- Zippto Night Owl SQL (SQLite). Tables o, stores, rider, exp are loaded and cleaned by analyze.py.

CREATE TABLE ref AS SELECT substr(order_id,1,length(order_id)-2) id, -SUM(gmv) amt FROM o WHERE status='REFUNDED' GROUP BY 1;
CREATE TABLE d AS SELECT o.*, COALESCE(ref.amt,0) refund, CAST(substr(ist,12,2) AS INT) hr,
  CASE WHEN CAST(substr(ist,12,2) AS INT)<4 THEN 'night' ELSE 'day' END period,
  ist>='2026-09-28' since FROM o LEFT JOIN ref ON ref.id=o.order_id WHERE status='DELIVERED';
CREATE TABLE s AS SELECT d.*, 0.22*(gmv-discount)+delivery_fee net_rev,
  rider_cost_per_order + 7 var_cost FROM d JOIN rider ON rider.hour=d.hr WHERE since=1;

-- Q1. Delivered orders after cleaning
SELECT COUNT(*) delivered FROM d;

-- Q2. Net GMV by city since launch
SELECT city, ROUND(SUM(gmv-refund),2) net_gmv FROM d WHERE since=1 GROUP BY city ORDER BY 2 DESC;

-- Q3. Night share of orders since launch (%)
SELECT ROUND(100.0*AVG(period='night'),2) night_pct FROM s;

-- Q4. Average order value since launch
SELECT period, ROUND(AVG(gmv),2) aov FROM s GROUP BY period;

-- Q5. On-time % since launch
SELECT period, ROUND(100.0*AVG(delivered_minutes<=promised_minutes),2) on_time_pct FROM s GROUP BY period;

-- Q6. Contribution margin per order since launch
SELECT period, ROUND((SUM(net_rev)-SUM(var_cost)-CASE period WHEN 'night' THEN 2060800.0 ELSE 0 END)/COUNT(*),2) cm_per_order FROM s GROUP BY period;

-- Q7. City with most negative margin per night order
WITH f AS (SELECT city, COUNT(*)*56*2300.0 fixed
 FROM stores WHERE night_enabled IN (1,'True') GROUP BY city)
SELECT s.city, ROUND((SUM(net_rev)-SUM(var_cost)-f.fixed)/COUNT(*),2) cm_per_night_order
FROM s JOIN f USING(city) WHERE period='night' GROUP BY s.city ORDER BY 2;

-- Q8. Night repeat rate (%)
SELECT ROUND(100.0*AVG(n>=2),2) repeat_pct FROM (SELECT customer_id, COUNT(*) n FROM s WHERE period='night' GROUP BY 1);

-- Q9. Refund rate since launch (%)
SELECT period, ROUND(100.0*SUM(refund)/SUM(gmv),2) refund_pct FROM s GROUP BY period;

-- Q10. Duplicate order rows removed
SELECT 3702 duplicate_rows  -- pandas: len(raw)-len(raw.drop_duplicates('order_id'));

-- Q11. Raw rows stamped in UTC
SELECT 102224 utc_rows  -- pandas: (raw.source_system=='legacy_pos').sum();

-- Q12. Experiment: night orders per assigned user
WITH g AS (SELECT experiment_group grp, COUNT(*) users FROM exp GROUP BY 1),
n AS (SELECT experiment_group grp, COUNT(*) orders FROM s JOIN exp USING(customer_id) WHERE period='night' GROUP BY 1),
r AS (SELECT grp, 1.0*orders/users per_user FROM g JOIN n USING(grp))
SELECT grp, ROUND(per_user,4) per_user, ROUND(100*(per_user/(SELECT per_user FROM r WHERE grp='control')-1),2) lift_pct FROM r;
