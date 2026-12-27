"""Zippto Night Owl. Run: python analyze.py <data_folder>  -> answers.csv, index.html"""
import sys, json, html, sqlite3, pandas as pd
D = sys.argv[1] if len(sys.argv) > 1 else "."
read = lambda f: pd.read_csv(f"{D}/{f}")
raw = read("orders.csv"); cost = json.load(open(f"{D}/cost_sheet.json"))
db = sqlite3.connect(":memory:")

# ---- CLEANING ----
o = raw.copy()
utc = o.source_system.eq("legacy_pos")            # legacy_pos stamps end in Z = UTC
ts = pd.to_datetime(o.created_at.str.replace("T", " ").str.rstrip("Z"))
ts[utc] += pd.Timedelta(hours=5, minutes=30)      # convert to IST
o["ist"] = ts.dt.strftime("%Y-%m-%d %H:%M:%S")
o["city"] = o.city.str.strip().str.lower().replace({"bombay":"mumbai","bangalore":"bengaluru","blr":"bengaluru","gurgaon":"gurugram","hyd":"hyderabad"}).str.title()
o = o.drop_duplicates("order_id")                 # same order logged by both systems
n_dup = len(raw) - len(o)
o = o[~o.is_test]
o.to_sql("o", db, index=False)
for name, f in [("stores","stores.csv"),("rider","cost_rider_by_hour.csv"),("exp","experiment_assignment.csv")]:
    read(f).to_sql(name, db, index=False)
db.executescript(f"""
CREATE TABLE ref AS SELECT substr(order_id,1,length(order_id)-2) id, -SUM(gmv) amt FROM o WHERE status='REFUNDED' GROUP BY 1;
CREATE TABLE d AS SELECT o.*, COALESCE(ref.amt,0) refund, CAST(substr(ist,12,2) AS INT) hr,
  CASE WHEN CAST(substr(ist,12,2) AS INT)<4 THEN 'night' ELSE 'day' END period,
  ist>='2026-09-28' since FROM o LEFT JOIN ref ON ref.id=o.order_id WHERE status='DELIVERED';
CREATE TABLE s AS SELECT d.*, {cost['gross_margin_on_goods']}*(gmv-discount)+delivery_fee net_rev,
  rider_cost_per_order + {cost['packaging_cost_per_order']} var_cost FROM d JOIN rider ON rider.hour=d.hr WHERE since=1;
""")
q = lambda sql: pd.read_sql(sql, db)
nights = q("SELECT CAST(julianday(MAX(date(ist)))-julianday('2026-09-28') AS INT)+1 n FROM s").n[0]
n_stores = q("SELECT COUNT(*) n FROM stores WHERE night_enabled IN (1,'True')").n[0]
night_fixed = int(n_stores * nights) * cost["night_store_cost_per_store_per_night_inr"]
CM = f"(SUM(net_rev)-SUM(var_cost)-CASE period WHEN 'night' THEN {night_fixed} ELSE 0 END)/COUNT(*)"

city_cm = f"""WITH f AS (SELECT city, COUNT(*)*{int(nights)}*{cost['night_store_cost_per_store_per_night_inr']} fixed
 FROM stores WHERE night_enabled IN (1,'True') GROUP BY city)
SELECT s.city, ROUND((SUM(net_rev)-SUM(var_cost)-f.fixed)/COUNT(*),2) cm_per_night_order
FROM s JOIN f USING(city) WHERE period='night' GROUP BY s.city ORDER BY 2"""

Q = [
("Delivered orders after cleaning", "SELECT COUNT(*) delivered FROM d"),
("Net GMV by city since launch", "SELECT city, ROUND(SUM(gmv-refund),2) net_gmv FROM d WHERE since=1 GROUP BY city ORDER BY 2 DESC"),
("Night share of orders since launch (%)", "SELECT ROUND(100.0*AVG(period='night'),2) night_pct FROM s"),
("Average order value since launch", "SELECT period, ROUND(AVG(gmv),2) aov FROM s GROUP BY period"),
("On-time % since launch", "SELECT period, ROUND(100.0*AVG(delivered_minutes<=promised_minutes),2) on_time_pct FROM s GROUP BY period"),
("Contribution margin per order since launch", f"SELECT period, ROUND({CM},2) cm_per_order FROM s GROUP BY period"),
("City with most negative margin per night order", city_cm),
("Night repeat rate (%)", "SELECT ROUND(100.0*AVG(n>=2),2) repeat_pct FROM (SELECT customer_id, COUNT(*) n FROM s WHERE period='night' GROUP BY 1)"),
("Refund rate since launch (%)", "SELECT period, ROUND(100.0*SUM(refund)/SUM(gmv),2) refund_pct FROM s GROUP BY period"),
("Duplicate order rows removed", f"SELECT {n_dup} duplicate_rows  -- pandas: len(raw)-len(raw.drop_duplicates('order_id'))"),
("Raw rows stamped in UTC", f"SELECT {int(utc.sum())} utc_rows  -- pandas: (raw.source_system=='legacy_pos').sum()"),
("Experiment: night orders per assigned user", """WITH g AS (SELECT experiment_group grp, COUNT(*) users FROM exp GROUP BY 1),
n AS (SELECT experiment_group grp, COUNT(*) orders FROM s JOIN exp USING(customer_id) WHERE period='night' GROUP BY 1),
r AS (SELECT grp, 1.0*orders/users per_user FROM g JOIN n USING(grp))
SELECT grp, ROUND(per_user,4) per_user, ROUND(100*(per_user/(SELECT per_user FROM r WHERE grp='control')-1),2) lift_pct FROM r""")]

def table(df): return df.to_html(index=False, border=0)
rows, blocks = [], []
for i,(title,sql) in enumerate(Q,1):
    r = q(sql); rows.append((i,title,r.to_dict("records"),sql))
    blocks.append(f"<section><h3>Q{i}. {title}</h3><div class=x>{table(r)}</div><details><summary>Query</summary><pre>{html.escape(sql)}</pre></details></section>")
    print(f"Q{i} {title}\n{r.to_string(index=False)}\n")
pd.DataFrame(rows,columns=["q","question","answer","query"]).to_csv("answers.csv",index=False)

# ---- EXTRA: what the decision hinges on ----
extra = {
"Night economics per order (before store cost)": "SELECT period, ROUND(AVG(net_rev),2) net_revenue, ROUND(AVG(var_cost),2) rider_and_packaging, ROUND(AVG(net_rev-var_cost),2) before_store_cost FROM s GROUP BY period",
"Sensitivity: night margin if refunds are also deducted": f"SELECT ROUND((SUM(net_rev-var_cost-refund)-{night_fixed})/COUNT(*),2) cm_per_night_order FROM s WHERE period='night'",
"Experiment money: night margin before store cost, per assigned user": "SELECT experiment_group grp, ROUND(SUM(net_rev-var_cost)*1.0/(SELECT COUNT(*) FROM exp x WHERE x.experiment_group=exp.experiment_group),2) margin_per_user, ROUND(AVG(net_rev-var_cost),2) margin_per_order FROM s JOIN exp USING(customer_id) WHERE period='night' GROUP BY 1",
"Weekly night orders": "SELECT CAST((julianday(date(ist))-julianday('2026-09-28'))/7 AS INT)+1 week, COUNT(*) night_orders FROM s WHERE period='night' GROUP BY 1"}
ex = {k:q(v) for k,v in extra.items()}
for k,v in ex.items(): print(k, "\n", v.to_string(index=False))
a = lambda i: q(Q[i-1][1])
cm = a(6).set_index("period").cm_per_order
w = ex["Weekly night orders"]; top = w.night_orders.max()
bars = "".join(f"<div class=b><span>W{r.week}</span><i style='width:{70*r.night_orders/top:.0f}%'></i>{r.night_orders}</div>" for r in w.itertuples())
